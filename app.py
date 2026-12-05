"""Task 4: AI Chat Application. Chalavo: python app.py"""
import base64
import io
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from llm import chat, trim_history, LLMError

PORT = 8000
PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 20_000_000       # files sathe ni request
MAX_FILES = 4
MAX_FILE_TEXT = 20_000      # darek file mathi AI ne moklata akshar
IMAGE_URL = re.compile(r"data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+")

# darek jawab nu format nakki karva mate (system message ma umeray chhe)
FORMAT_RULES = """Formatting rules:
- Answer step by step in clear, simple language.
- Use a short heading for each section and numbered steps or bullet points.
- Leave a blank line between sections and keep paragraphs short.
- Do not use tables unless the user asks for one. Never use HTML tags such as <br>.
- Keep the answer focused; do not add extra topics."""


def pdf_text(data):
    """PDF mathi text kadhe. pypdf na hoy athva PDF kharab hoy to None."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(base64.b64decode(data.split(",", 1)[1])))
        text = ""
        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"
            if len(text) >= MAX_FILE_TEXT:
                break
        return text.strip() or None
    except Exception:
        return None


def with_files(message, files):
    """Chhella message ma file nu text ane images jode."""
    text, images = message["content"], []
    for f in files[:MAX_FILES]:
        name = str(f.get("name", "file"))[:200]
        kind, data = f.get("kind"), f.get("data")
        if kind == "image" and isinstance(data, str) and IMAGE_URL.fullmatch(data):
            images.append({"type": "image_url", "image_url": {"url": data}})
            continue
        body = None
        if isinstance(data, str):
            if kind == "text":
                body = data
            elif kind == "pdf":
                body = pdf_text(data)
        if body:
            text += f"\n\n--- File: {name} ---\n{body[:MAX_FILE_TEXT]}\n--- End of file ---"
        else:
            text += f"\n\n[File '{name}' is attached but its contents could not be read. Tell the user this.]"
    if images:
        return {"role": "user", "content": [{"type": "text", "text": text}] + images}
    return {"role": "user", "content": text}


def build_messages(payload):
    """Browser no data check kari ne LLM mate messages banave."""
    messages = [{"role": "system", "content": "You are a helpful assistant.\n\n" + FORMAT_RULES}]
    files = []
    for m in payload["history"]:
        if m["role"] not in ("user", "assistant") or not isinstance(m["content"], str):
            raise ValueError("bad message")
        content = m["content"]
        if m["role"] == "user" and m.get("files"):
            attached = m["files"][:MAX_FILES]
            names = ", ".join(str(f.get("name", "file"))[:200] for f in attached)
            content = content.strip() or f"Please look at the attached file(s): {names}"
            if any("data" in f for f in attached):
                files = attached
        messages.append({"role": m["role"], "content": content})
    last = messages[-1]
    if last["role"] != "user" or not last["content"].strip() or len(last["content"]) > 8000:
        raise ValueError("bad last message")
    messages = trim_history(messages)
    if files:
        messages = messages[:-1] + [with_files(messages[-1], files)]
    return messages


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local_only(self):
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def do_GET(self):
        if self.local_only() and self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html")
        else:
            self.send(404, {"error": "Not found"})

    def do_POST(self):
        if not self.local_only() or self.path != "/chat" \
                or self.headers.get("Content-Type") != "application/json":
            return self.send(403, {"error": "Request allowed nathi."})
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise ValueError("bad size")
            payload = json.loads(self.rfile.read(length))
            messages = build_messages(payload)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            return self.send(400, {"error": "Message khali, bahu lambo, athva khoto chhe."})
        try:
            self.send(200, chat(messages, temperature=0.7, max_tokens=2048))
        except LLMError as e:
            self.send(502, {"error": str(e)})


if __name__ == "__main__":
    print(f"Browser ma kholo: http://127.0.0.1:{PORT}  (band karva Ctrl+C)")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nBandh.")
