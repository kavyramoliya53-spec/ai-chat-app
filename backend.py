"""All API logic. Used by the local server (app.py) and by the Vercel functions (api/*.py).

POST /api/auth   {action: "signup"|"login", username, password} -> {token, user}
GET  /api/chats  -> {user, chats}            (needs login)
PUT  /api/chats  {chats: [...]} -> {saved}   (needs login)
POST /api/chat   {history: [...]} -> {text, usage, cost}   (needs login)
"""
import json
import os
import sys
import time
import traceback

import accounts
import kv_store as store
from llm import chat, LLMError
from messages import build_messages, MAX_BODY

DAILY_LIMIT = int(os.environ.get("DAILY_MESSAGE_LIMIT", "100"))   # AI messages per user per day
MAX_CHATS_BYTES = 700_000                                        # saved chat data per user
MAX_CHATS = 200

# route -> (allowed methods, max request size in bytes)
ROUTES = {
    "auth": (("POST",), 10_000),
    "chats": (("GET", "PUT"), 4_000_000),
    "chat": (("POST",), MAX_BODY),
}


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def current_user(headers):
    value = headers.get("Authorization", "")
    user = accounts.read_token(value[7:]) if value.startswith("Bearer ") else None
    if not user:
        raise ApiError("Please log in again.", 401)
    return user


def clean_chats(chats):
    """Check the chats sent by the browser. File contents are not stored, only the file names."""
    if not isinstance(chats, list):
        raise ApiError("Invalid chats.")
    result = []
    for c in chats[:MAX_CHATS]:
        if not isinstance(c, dict) or not isinstance(c.get("messages"), list):
            raise ApiError("Invalid chats.")
        c = json.loads(json.dumps(c, default=str))
        for m in c["messages"]:
            if isinstance(m, dict) and isinstance(m.get("files"), list):
                m["files"] = [{"name": str(f.get("name", "file"))[:200], "kind": f.get("kind")}
                              for f in m["files"] if isinstance(f, dict)]
        result.append(c)
    dropped = 0
    while result and len(json.dumps(result)) > MAX_CHATS_BYTES:
        result.pop()   # the list is newest first, so the oldest chat goes
        dropped += 1
    return result, dropped


def route_auth(method, headers, data):
    action = data.get("action")
    if action == "signup":
        username, token = accounts.signup(data.get("username"), data.get("password"))
    elif action == "login":
        username, token = accounts.login(data.get("username"), data.get("password"))
    else:
        raise ApiError("Unknown action.")
    return 200, {"token": token, "user": username}


def route_chats(method, headers, data):
    user = current_user(headers)
    key = "chats:" + user
    if method == "GET":
        try:
            saved = json.loads(store.get(key) or "[]")
        except ValueError:
            saved = []
        return 200, {"user": user, "chats": saved}
    chats, dropped = clean_chats(data.get("chats"))
    store.set(key, json.dumps(chats))
    return 200, {"saved": len(chats), "dropped": dropped}


def route_chat(method, headers, data):
    user = current_user(headers)
    try:
        messages = build_messages(data)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        raise ApiError("Message is empty, too long, or invalid.")
    day = time.strftime("%Y-%m-%d", time.gmtime())
    if store.incr("usage:%s:%s" % (user, day), 90_000) > DAILY_LIMIT:
        raise ApiError("Daily limit reached (%d messages). Try again tomorrow." % DAILY_LIMIT, 429)
    try:
        return 200, chat(messages, temperature=0.7, max_tokens=2048)
    except LLMError as e:
        raise ApiError(str(e), 502)


HANDLERS = {"auth": route_auth, "chats": route_chats, "chat": route_chat}


def dispatch(route, method, headers, raw):
    try:
        methods, _ = ROUTES[route]
        if method not in methods:
            raise ApiError("Method not allowed.", 405)
        data = {}
        if method in ("POST", "PUT"):
            if "application/json" not in headers.get("Content-Type", ""):
                raise ApiError("Request not allowed.", 403)
            try:
                data = json.loads(raw)
            except ValueError:
                raise ApiError("Invalid request.")
            if not isinstance(data, dict):
                raise ApiError("Invalid request.")
        return HANDLERS[route](method, headers, data)
    except (ApiError, accounts.AuthError) as e:
        return e.status, {"error": str(e)}
    except store.StoreError as e:
        return 503, {"error": str(e)}
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return 500, {"error": "Something went wrong on the server."}


def serve(h, route):
    """Answer one request. h is a BaseHTTPRequestHandler (local server or Vercel function)."""
    max_size = ROUTES[route][1]
    try:
        length = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        length = -1
    if length < 0 or length > max_size:
        status, body = 413, {"error": "Request is too large."}
        length = 0
    else:
        raw = h.rfile.read(length) if length else b""
        status, body = dispatch(route, h.command, h.headers, raw)
    out = json.dumps(body).encode()
    h.send_response(status)
    h.send_header("Content-Type", "application/json; charset=utf-8")
    h.send_header("Content-Length", str(len(out)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.end_headers()
    h.wfile.write(out)
