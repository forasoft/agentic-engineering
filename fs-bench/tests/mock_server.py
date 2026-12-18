#!/usr/bin/env python3
"""Tiny fake model server for testing the runner without a GPU: speaks enough of the Ollama API
(/api/chat, /api/tags, /api/ps, /api/version, /api/generate) and of the OpenAI API
(/v1/chat/completions, streaming and tools). Answers code tasks with the reference solutions.
Usage: python3 tests/mock_server.py 18080"""
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = {}
for fn in sorted(x for x in os.listdir(os.path.join(HERE, "reference")) if x.endswith(".py")):
    with open(os.path.join(HERE, "reference", fn)) as f:
        code = f.read()
    for name in re.findall(r"^def (\w+)\(", code, re.M):
        if not name.startswith("_"):
            REF[name] = code
SCEN = json.load(open(os.path.join(HERE, "toolcall", "scenarios.json")))


def answer_code(prompt):
    for name, code in REF.items():
        if "`%s(" % name in prompt or "def %s(" % name in prompt:
            return "<think>planning...</think>\nHere you go:\n```python\n%s```\n" % code
    return "I don't know."


def answer_tool(prompt):
    for s in SCEN["scenarios"]:
        if s["user"] == prompt:
            e = s["expect"]
            if e["tool"] is None:
                return None
            args = {k: (r["eq"] if "eq" in r else r["contains_any"][0]) for k, r in e.get("args", {}).items()}
            params = next(t["function"]["parameters"] for t in SCEN["tools"] if t["function"]["name"] == e["tool"])
            for k in params["required"]:
                if k not in args:
                    p = params["properties"][k]
                    args[k] = p["enum"][0] if "enum" in p else "x"
            return {"id": "call_1", "type": "function", "function": {"name": e["tool"], "arguments": json.dumps(args)}}
    return None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/tags":
            return self._json({"models": [{"name": "mock:7b"}, {"name": "mock-big:70b"}]})
        if self.path == "/api/ps":
            return self._json({"models": [{"name": "mock:7b", "size": 5 * 2 ** 30}]})
        if self.path == "/api/version":
            return self._json({"version": "0.0.0-mock"})
        self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/api/generate":
            return self._json({"done": True})
        if self.path == "/api/chat":
            prompt = body["messages"][-1]["content"]
            return self._json({"message": {"role": "assistant", "content": answer_code(prompt)},
                               "prompt_eval_count": 300, "prompt_eval_duration": 150000000,
                               "eval_count": 400, "eval_duration": 8000000000, "load_duration": 10000000})
        if self.path == "/v1/chat/completions":
            prompt = body["messages"][-1]["content"]
            if body.get("tools"):
                call = answer_tool(prompt)
                msg = {"role": "assistant", "content": "" if call else "A keep-alive keeps the RTSP session open.",
                       "tool_calls": [call] if call else None}
                return self._json({"choices": [{"message": msg}]})
            text = answer_code(prompt)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for i in range(0, len(text), 40):
                ch = {"choices": [{"delta": {"content": text[i:i + 40]}}]}
                self.wfile.write(("data: %s\n\n" % json.dumps(ch)).encode())
            self.wfile.write(("data: %s\n\n" % json.dumps({"choices": [], "usage": {"prompt_tokens": 300, "completion_tokens": 400}})).encode())
            self.wfile.write(b"data: [DONE]\n\n")
            return
        self.send_error(404)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 18080), H).serve_forever()
