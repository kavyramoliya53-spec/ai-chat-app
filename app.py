"""AI Chat: local server. Run: python app.py  (then open http://127.0.0.1:8000)

The API logic (login, saved chats, chat + files) lives in backend.py,
the same code that runs on Vercel (api/*.py).
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backend import serve
from llm import load_env

PORT = 8000
PAGE = Path(__file__).with_name("index.html")
ROUTES = {"/api/auth": "auth", "/api/chats": "chats", "/api/chat": "chat"}


class Handler(BaseHTTPRequestHandler):
    def local_only(self):
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def send_json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self):
        path = self.path.split("?")[0]
        if not self.local_only():
            return self.send_json(403, {"error": "Request not allowed."})
        if self.command == "GET" and path == "/":
            data = PAGE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return self.wfile.write(data)
        if path in ROUTES:
            return serve(self, ROUTES[path])
        self.send_json(404, {"error": "Not found"})

    do_GET = do_POST = do_PUT = handle_any


if __name__ == "__main__":
    load_env()
    print(f"Open in your browser: http://127.0.0.1:{PORT}  (press Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
