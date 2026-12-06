"""Vercel serverless function: POST /api/chat  (vercel.json ma /chat -> /api/chat rewrite chhe)."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

# project root (jya app.py ane llm.py chhe) import mate
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import build_messages, MAX_BODY  # noqa: E402
from llm import chat, LLMError  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise ValueError("bad size")
            payload = json.loads(self.rfile.read(length))
            messages = build_messages(payload)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            return self._send(400, {"error": "Message khali, bahu lambo, athva khoto chhe."})
        try:
            self._send(200, chat(messages, temperature=0.7, max_tokens=2048))
        except LLMError as e:
            self._send(502, {"error": str(e)})
