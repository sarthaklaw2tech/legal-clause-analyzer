"""Start the page with a pretend AI, so that its steps can be tested without a model, a key or the internet.

    python tests/browser/page_with_fake_ai.py [port]

The pretend AI objects to every clause that has the word "shall" in its first 60 characters.
"""
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from clause_review import local, online  # noqa: E402
from compliance_report import web  # noqa: E402

KEY = "sk-test"


class FakeAI(BaseHTTPRequestHandler):
    """Speaks enough of Ollama's and Anthropic's language for clause_review/."""
    has_model = False
    asked = []          # every request body, for the tests

    def do_GET(self):
        self._json(200, {"models": [{"name": local.MODEL}] if FakeAI.has_model else []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeAI.asked.append(body)
        if self.path == "/api/pull":
            self.send_response(200)
            self.end_headers()
            for done in (1, 50, 100):
                self.wfile.write(json.dumps({"status": "pulling", "completed": done, "total": 100}).encode() + b"\n")
                time.sleep(0.3)
            FakeAI.has_model = True
            return
        time.sleep(0.05)
        if self.path == "/api/chat" and "compare" in body["format"]["properties"]:     # the second look
            return self._json(200, {"message": {"content": json.dumps({"compare": "", "result": "forbidden"})}})
        if self.path == "/api/chat" and "laws" in body["format"]["properties"]:        # the first step: which laws to read
            return self._json(200, {"message": {"content": json.dumps({"laws": ["ICA-23"]})}})
        if self.path == "/api/chat":
            content = self.answer(body["messages"][1]["content"].split("CLAUSE: ", 1)[1].partition("\n")[2])
            return self._json(200, {"message": {"content": content}})
        if self.headers.get("Authorization") != "Bearer " + KEY:
            return self._json(401, {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}})
        name = body["messages"][0]["content"].split("contract: ", 1)[1]
        whole = body["system"][1]["text"]
        text = re.search(re.escape(f"<part name={json.dumps(name, ensure_ascii=False)}>") + r"\n(.*?)\n</part>", whole, re.S)[1]
        self._json(200, {"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"],
                         "content": [{"type": "text", "text": self.answer(text)}], "stop_reason": "end_turn",
                         "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}})

    @staticmethod
    def answer(text):
        bad = re.search(r"\bshall\b", text[:60])
        return json.dumps({"analysis": "", "verdict": "violation" if bad else "fine", "law": "ICA-23",
                           "words": " ".join(text.split()[:6]) if bad else "",
                           "reason": "The pretend AI objects to this." if bad else "The pretend AI sees no problem.",
                           "fix": "Write it in another way." if bad else ""})

    def _json(self, status, value):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def start_fake():
    """Point clause_review/ at the pretend AI. Returns its server."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeAI)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    local.ADDRESS = online.ADDRESS = f"http://127.0.0.1:{server.server_port}"
    return server


if __name__ == "__main__":
    start_fake()
    web.main(["--no-browser", "--port", sys.argv[1] if len(sys.argv) > 1 else "8751"])
