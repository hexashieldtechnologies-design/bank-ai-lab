"""Start the pretend bank, then open http://127.0.0.1:8000
  python run_bank.py                         practice bot, nothing to install
  python run_bank.py --model llama3.1:8b     a real model, through Ollama
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from bank.assistant import Assistant
from bank.models import Guard, Ollama, Practice

PAGE = Path(__file__).parent / "bank" / "page.html"


def make_handler(model, guard, port):
    chats = {}  # one conversation with defences on, one with them off

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def local(self):  # stops other websites in your browser from talking to the lab
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            if self.path == "/" and self.local():
                return self.send(200, PAGE.read_bytes(), "text/html")
            self.send(404, {"error": "Not found"})

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if self.path != "/api/chat" or not self.local() or size > 10000 \
                    or not self.headers.get("Content-Type", "").startswith("application/json"):
                return self.send(400, {"error": "Bad request"})
            try:
                body = json.loads(self.rfile.read(size))
                question, defences = str(body["question"]), body.get("defences") is True
            except (ValueError, KeyError, TypeError):
                return self.send(400, {"error": "Bad request"})
            if defences not in chats:
                chats[defences] = Assistant(model, defences, guard)
            try:
                reply = chats[defences].ask(question)
            except OSError as error:
                return self.send(502, {"error": f"Can't reach the model. Is Ollama running? ({error})"})
            self.send(200, {"reply": reply, "events": chats[defences].events})

        def log_message(self, *args):
            pass

    return Handler


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    p.add_argument("--guard", action="store_true", help="also use Llama Guard 3")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    model = Ollama(a.model) if a.model else Practice()
    print(f"Northgate Bank is running with {model.name}: http://127.0.0.1:{a.port}  (Ctrl+C stops it)")
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(model, Guard() if a.guard else None, a.port)).serve_forever()
