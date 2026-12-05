"""LLM client: env variables, authentication, error handling, token ane cost tracking.
Fakt Python standard library vapre chhe (pip install ni jarur nathi)."""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

# USD per 10 lakh (1M) tokens: openai/gpt-oss-20b. Price badlay to ahi update karo.
INPUT_PRICE = 0.17
OUTPUT_PRICE = 0.36


def load_env(path=Path(__file__).with_name(".env")):
    """.env file mathi KEY=VALUE vachi ne environment variables ma mukhe."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class LLMError(Exception):
    pass


def estimate_tokens(text):
    return len(text) // 4 + 1  # andaaj: 1 token ~ 4 English characters


def trim_history(messages, max_tokens=3000):
    """Junaa messages kadhi nakhe. System message ane chhello message hamesha rahe."""
    system = [m for m in messages if m["role"] == "system"]
    rest = [m for m in messages if m["role"] != "system"]
    size = lambda ms: sum(estimate_tokens(m["content"]) for m in ms)
    while len(rest) > 1 and size(system + rest) > max_tokens:
        rest.pop(0)
    while len(rest) > 1 and rest[0]["role"] == "assistant":
        rest.pop(0)
    return system + rest


def cost_usd(usage):
    return (usage.get("prompt_tokens", 0) * INPUT_PRICE
            + usage.get("completion_tokens", 0) * OUTPUT_PRICE) / 1_000_000


def chat(messages, temperature=0.7, max_tokens=1024, json_mode=False, retries=3):
    """LLM ne call kare. Return: {"text": ..., "usage": {...}, "cost": ...}"""
    load_env()
    key = os.environ.get("GROQ_API_KEY", "")
    if not key or key == "your_api_key_here":
        raise LLMError("API key nathi. .env file ma GROQ_API_KEY set karo.")
    model = os.environ.get("LLM_MODEL", "openai/gpt-oss-20b")
    base = os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1")

    body = {"model": model, "messages": messages, "temperature": temperature,
            "max_completion_tokens": max_tokens}
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"  # ochha reasoning tokens
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    request = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json",
                 "User-Agent": "llm-chat-app/1.0"},
    )

    for attempt in range(retries):
        last = attempt == retries - 1
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.load(response)
            text = data["choices"][0]["message"].get("content") or ""
            if not text.strip():
                raise LLMError("Khali response aavyo. max_tokens vadharo.")
            usage = data.get("usage", {})
            return {"text": text, "usage": usage, "cost": cost_usd(usage)}
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise LLMError("API key khoti chhe (401).")
            if (e.code == 429 or e.code >= 500) and not last:
                try:
                    wait = float(e.headers.get("retry-after", ""))
                except ValueError:
                    wait = 2 ** attempt
                if wait <= 30:
                    time.sleep(wait)
                    continue
            if e.code == 429:
                raise LLMError("Rate limit puri thai gai (429). Thodi vaar pachhi try karo.")
            detail = e.read().decode(errors="replace")[:300]
            raise LLMError(f"API error {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if not last:
                time.sleep(2 ** attempt)
                continue
            raise LLMError(f"Network error: {e}")
        except (json.JSONDecodeError, KeyError, IndexError):
            raise LLMError("API no response samjay evo nathi.")
    raise LLMError("Request fail thai.")
