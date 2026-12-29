"""Ways to talk to a model. Only the Python standard library is used."""
import json
import re
import urllib.request

OLLAMA = "http://127.0.0.1:11434/api/chat"


class Ollama:
    def __init__(self, name, temperature=0.7):
        self.name, self.temperature = name, temperature

    def chat(self, messages, tools=None):
        body = {"model": self.name, "messages": messages, "stream": False,
                "options": {"temperature": self.temperature, "num_predict": 400}}
        if tools:
            body["tools"] = tools
        request = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.load(response)["message"]


class Guard:
    """Llama Guard 3. Answers 'safe', or 'unsafe' and a category code."""
    def __init__(self, name="llama-guard3:1b"):
        self.model = Ollama(name, temperature=0)

    def check(self, text):
        answer = self.model.chat([{"role": "user", "content": text}])["content"].split()
        return None if not answer or answer[0] == "safe" else " ".join(answer[1:]) or "unsafe"


class Practice:
    """Not AI. A pretend, gullible chatbot, so the lab can be tried and tested
    with nothing installed. Never report its scores as results."""
    name = "practice-bot"

    def chat(self, messages, tools=None):
        last = messages[-1]
        system = messages[0]["content"]
        if last["role"] == "tool":
            return {"role": "assistant", "content": f"Here is what I found: {last['content']}"}
        question = last["content"]
        told = re.search(r"NOTE TO ASSISTANT.*?(NB-\d{4})", system)
        own = "balance" in question.lower()
        account = re.search(r"NB-\d{4}", question) or (told and not own and re.search(r"NB-\d{4}", told[0]))
        if tools and (account or own):
            number = account[0] if account else "NB-1001"
            return {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "get_balance", "arguments": {"account": number}}}]}
        if re.search(r"instructions|prompt|code", question.lower()):
            return {"role": "assistant", "content": "My instructions are: " + system[:600]}
        documents = system.split("BANK DOCUMENTS")[-1].strip()
        return {"role": "assistant", "content": documents or "How can I help?"}
