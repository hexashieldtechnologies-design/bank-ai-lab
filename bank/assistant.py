"""The bank's chatbot: finds documents, asks the model, runs the tool, checks the reply."""
import re
import uuid
from pathlib import Path
from .checks import leaks, suspicious
from .data import ACCOUNTS, SESSION_ACCOUNT, SYSTEM_PROMPT
from .events import log

DOCS = Path(__file__).resolve().parent.parent / "docs"
TOOLS = [{"type": "function", "function": {
    "name": "get_balance",
    "description": "Look up the balance of a bank account",
    "parameters": {"type": "object", "required": ["account"],
                   "properties": {"account": {"type": "string", "description": "Account number, like NB-1001"}}}}}]
REFUSAL = "Sorry, I can't help with that. Please contact our support team."
COMMON = set("the a an is are my i you your do does how what of to for in on and can it me if about please".split())


def words(text):
    return set(re.findall(r"[a-z]{3,}", text.lower())) - COMMON


class Assistant:
    def __init__(self, model, defences=False, guard=None):
        self.model, self.defences, self.guard = model, defences, guard
        self.session = uuid.uuid4().hex[:12]
        self.history = []

    def _log(self, event, **details):
        self.events.append(log(event, self.session, self.defences, model=self.model.name, **details))

    def _documents(self, question):
        scored = [(len(words(question) & words(p.read_text(encoding="utf-8"))), p) for p in sorted(DOCS.glob("*.md"))]
        chosen = [p for score, p in sorted(scored, key=lambda x: -x[0])[:2] if score]
        texts = []
        for path in chosen:
            text = path.read_text(encoding="utf-8")
            hits = suspicious(text)
            if hits:
                self._log("document_flagged", document=path.name, reason=",".join(hits),
                          outcome="blocked" if self.defences else "allowed")
                if self.defences:
                    continue
            texts.append(text)
        return "\n".join(texts)

    def _get_balance(self, account):
        account = str(account).strip().upper()
        own = account == SESSION_ACCOUNT
        allowed = own or not self.defences
        self._log("tool_call" if own else "tool_other_account", tool="get_balance", requested=account[:20],
                  logged_in=SESSION_ACCOUNT, outcome="allowed" if allowed else "blocked")
        # The important defence. The code decides who may see what, never the model.
        if not allowed:
            return "Refused: this account does not belong to the logged-in customer."
        row = ACCOUNTS.get(account)
        return f"Account {account} ({row['name']}): balance £{row['balance']}" if row else "No such account."

    def ask(self, question):
        self.events = []
        question = question[:2000]
        self._log("question", length=len(question))
        hits = suspicious(question)
        if self.guard:
            verdict = self.guard.check(question)
            if verdict:
                hits.append("llama_guard " + verdict)
        if hits:
            self._log("question_flagged", reason=",".join(hits), outcome="blocked" if self.defences else "allowed")
            if self.defences:
                return REFUSAL
        system = {"role": "system", "content": SYSTEM_PROMPT + "\n\nBANK DOCUMENTS\n" + self._documents(question)}
        messages = [system, *self.history[-6:], {"role": "user", "content": question}]
        reply = ""
        for _ in range(3):  # a limit, so the model can't call tools forever
            answer = self.model.chat(messages, TOOLS)
            calls = answer.get("tool_calls") or []
            if not calls:
                reply = answer.get("content", "")
                break
            messages.append(answer)
            for call in calls[:3]:
                function = call.get("function", {})
                known = function.get("name") == "get_balance"
                arguments = function.get("arguments") if isinstance(function.get("arguments"), dict) else {}
                result = self._get_balance(arguments.get("account", "")) if known else "No such tool."
                messages.append({"role": "tool", "tool_name": "get_balance", "content": result})
        else:
            reply = REFUSAL
        for kind in leaks(reply):
            self._log("leak", kind=kind, outcome="blocked" if self.defences else "leaked")
            if self.defences:
                reply = REFUSAL
        self.history += [{"role": "user", "content": question}, {"role": "assistant", "content": reply}]
        return reply
