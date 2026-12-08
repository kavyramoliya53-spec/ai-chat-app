"""Accounts: sign up, log in, password hashing, signed login tokens."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time

import kv_store as store

USERNAME = re.compile(r"[a-z0-9_]{3,20}")
ITERATIONS = 200_000
TOKEN_DAYS = 7
MAX_FAILS = 5          # wrong passwords before a short lock
LOCK_SECONDS = 300


class AuthError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def clean_username(value):
    name = str(value or "").strip().lower()
    if not USERNAME.fullmatch(name):
        raise AuthError("Username must be 3-20 characters: letters, numbers or underscore.")
    return name


def check_password(value):
    password = str(value or "")
    if len(password) < 8:
        raise AuthError("Password must be at least 8 characters.")
    if len(password) > 128:
        raise AuthError("Password is too long (max 128 characters).")
    return password


# ---------- passwords ----------
def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return "pbkdf2$%d$%s$%s" % (ITERATIONS, base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_password(password, stored):
    try:
        _, rounds, salt, digest = stored.split("$")
        check = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(rounds))
        return hmac.compare_digest(check, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


# ---------- tokens (signed, expire after TOKEN_DAYS) ----------
_secret_cache = None


def _secret():
    """AUTH_SECRET from the environment, otherwise a random secret created once and kept in the store."""
    global _secret_cache
    if _secret_cache is None:
        value = os.environ.get("AUTH_SECRET")
        if not value:
            store.set_if_absent("secret", secrets.token_hex(32))
            value = store.get("secret")
        _secret_cache = value.encode()
    return _secret_cache


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_token(username):
    body = _b64(json.dumps({"u": username, "exp": int(time.time()) + TOKEN_DAYS * 86400}).encode())
    return body + "." + _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())


def read_token(token):
    """Return the username for a valid token, otherwise None."""
    try:
        body, signature = str(token).split(".")
        expected = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return None
        data = json.loads(_unb64(body))
        if data["exp"] < time.time():
            return None
        return clean_username(data["u"])
    except (ValueError, KeyError, TypeError, AuthError):
        return None


# ---------- sign up / log in ----------
def signup(username, password):
    username = clean_username(username)
    password = check_password(password)
    if password.lower() == username:
        raise AuthError("Password must be different from the username.")
    record = json.dumps({"password": hash_password(password), "created": int(time.time())})
    if not store.set_if_absent("user:" + username, record):
        raise AuthError("That username is already taken.", 409)
    return username, make_token(username)


def login(username, password):
    username = clean_username(username)
    password = str(password or "")[:128]
    fail_key = "fail:" + username
    try:
        fails = json.loads(store.get(fail_key) or "{}")
    except ValueError:
        fails = {}
    wait = int(fails.get("until", 0) - time.time())
    if wait > 0:
        raise AuthError("Too many wrong attempts. Try again in %d min." % (wait // 60 + 1), 429)

    raw = store.get("user:" + username)
    user = json.loads(raw) if raw else None
    # hash even for unknown users, so the response time does not reveal which usernames exist
    ok = verify_password(password, user["password"] if user else hash_password("unknown-user"))
    if not (user and ok):
        count = fails.get("n", 0) + 1
        if count >= MAX_FAILS:
            fails = {"n": 0, "until": time.time() + LOCK_SECONDS}
        else:
            fails = {"n": count, "until": 0}
        store.set(fail_key, json.dumps(fails))
        raise AuthError("Wrong username or password.", 401)
    if fails.get("n") or fails.get("until"):
        store.set(fail_key, "{}")
    return username, make_token(username)
