"""Storage for accounts and chats.

* On Vercel: Upstash Redis (REST API). Vercel sets these variables when you connect
  an Upstash Redis database to the project: KV_REST_API_URL + KV_REST_API_TOKEN
  (or UPSTASH_REDIS_REST_URL + UPSTASH_REDIS_REST_TOKEN).
* On your computer: a JSON file, data/store.json (no setup needed).
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


class StoreError(Exception):
    pass


def _redis_settings():
    url = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    return (url.rstrip("/"), token) if url and token else None


# ---------- Upstash Redis (REST) ----------
def _redis(*command):
    url, token = _redis_settings()
    request = urllib.request.Request(
        url, data=json.dumps(list(command)).encode(), method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "llm-chat-app/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.load(response)
    except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError):
        raise StoreError("Could not reach the database. Please try again.")
    if "error" in data:
        raise StoreError("Database error. Please try again.")
    return data.get("result")


# ---------- local JSON file ----------
_lock = threading.Lock()
_FILE = Path(__file__).with_name("data") / "store.json"


def _read():
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"kv": {}, "counters": {}}


def _write(db):
    _FILE.parent.mkdir(exist_ok=True)
    temp = _FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(db), encoding="utf-8")
    os.replace(temp, _FILE)  # safe write: the file is never half-written


def _check():
    if _redis_settings():
        return "redis"
    if os.environ.get("VERCEL"):
        raise StoreError("Database is not set up. In Vercel: Storage > Create Database > "
                         "Upstash Redis > Connect to this project, then Redeploy.")
    return "file"


# ---------- public functions ----------
def get(key):
    """Return the stored text or None."""
    if _check() == "redis":
        return _redis("GET", key)
    with _lock:
        return _read()["kv"].get(key)


def set(key, value):
    if _check() == "redis":
        _redis("SET", key, value)
        return
    with _lock:
        db = _read()
        db["kv"][key] = value
        _write(db)


def set_if_absent(key, value):
    """Store value only if key is new. Returns True if it was stored."""
    if _check() == "redis":
        return _redis("SET", key, value, "NX") == "OK"
    with _lock:
        db = _read()
        if key in db["kv"]:
            return False
        db["kv"][key] = value
        _write(db)
        return True


def incr(key, ttl):
    """Add 1 to a counter that resets after ttl seconds. Returns the new value."""
    if _check() == "redis":
        count = int(_redis("INCR", key))
        if count == 1:
            _redis("EXPIRE", key, ttl)
        return count
    with _lock:
        db = _read()
        now = time.time()
        item = db["counters"].get(key)
        if not item or item["exp"] < now:
            item = {"v": 0, "exp": now + ttl}
        item["v"] += 1
        db["counters"][key] = item
        _write(db)
        return item["v"]
