"""Builds the messages sent to the LLM (system rules, history, attached files)."""
import base64
import html
import io
import re
import zipfile

from llm import trim_history

MAX_BODY = 20_000_000       # max size of a request with files
MAX_FILES = 4
MAX_FILE_TEXT = 20_000      # max characters sent to the AI from each file
IMAGE_URL = re.compile(r"data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+")

# fixes the format of every answer (added to the system message)
FORMAT_RULES = """Formatting rules:
- Answer step by step in clear, simple language.
- Use a short heading for each section and numbered steps or bullet points.
- Leave a blank line between sections and keep paragraphs short.
- Do not use tables unless the user asks for one. Never use HTML tags such as <br>.
- Keep the answer focused; do not add extra topics.

File rules:
- When the user attaches a file, answer from the file's contents together with the user's description or question.
- Refer to the relevant parts of the file. Do not invent content that is not in the file.
- If the user gives no question, give a short summary of the file.
- If a file could not be read, say so clearly and tell the user what to try (for example a text-based PDF or DOCX)."""


def pdf_text(data):
    """Extract text from a PDF. Returns None if pypdf is missing or the PDF is broken."""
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


def docx_text(data):
    """Extract text from a .docx (it is a zip file with XML inside). Returns None if it cannot be read."""
    try:
        raw = base64.b64decode(data.split(",", 1)[1])
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > 50_000_000:   # zip bomb protection
                return None
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        xml = re.sub(r"<w:(tab|br)[^>]*/>", " ", xml)
        text = html.unescape(re.sub(r"<[^>]+>", "", xml))
        return re.sub(r"\n{3,}", "\n\n", text).strip() or None
    except Exception:
        return None


def with_files(message, files):
    """Add file text and images to the last message."""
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
            elif kind == "docx":
                body = docx_text(data)
        if body:
            text += f"\n\n--- File: {name} ---\n{body[:MAX_FILE_TEXT]}\n--- End of file ---"
        else:
            text += f"\n\n[File '{name}' is attached but its contents could not be read. Tell the user this.]"
    if images:
        return {"role": "user", "content": [{"type": "text", "text": text}] + images}
    return {"role": "user", "content": text}


def build_messages(payload):
    """Validate the browser data and build the messages for the LLM."""
    messages = [{"role": "system", "content": "You are a helpful assistant.\n\n" + FORMAT_RULES}]
    files = []
    for m in payload["history"]:
        if m["role"] not in ("user", "assistant") or not isinstance(m["content"], str):
            raise ValueError("bad message")
        content = m["content"]
        if m["role"] == "user" and m.get("files"):
            attached = m["files"][:MAX_FILES]
            names = ", ".join(str(f.get("name", "file"))[:200] for f in attached)
            content = content.strip() or f"Summarize the attached file(s): {names}"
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
