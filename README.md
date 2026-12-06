# LLM API: Task 1 to 4

## Setup
1. Python 3.8+ is required. No packages need to be installed.
2. Create a free account at https://console.groq.com/keys and get an API key.
3. Copy `.env.example`, name the copy `.env`, and paste your key.
4. Run `python app.py` and open http://127.0.0.1:8000 in your browser.

(On Mac/Linux you may need to type `python3`.)

## Task 1: LLM APIs, Authentication, Environment Variables

**What is an LLM API?** The LLM (Large Language Model) runs on another company's server. Your program sends messages with an HTTP request, and the server replies with JSON.

Flow: Python code -> POST /chat/completions -> LLM server -> JSON response

**Authentication:** The server needs to know who sent the request. For that, the API key goes in a header:
`Authorization: Bearer YOUR_API_KEY`

**Environment variables:** Settings kept outside the code. Never write the API key in the code, because if it is pushed to GitHub anyone can use it.
- Keep the key in the `.env` file
- Add `.env` to `.gitignore`
- Read it in code with `os.environ.get("GROQ_API_KEY")`

**Connect from Python:** See `examples/task1_connect.py`. Run: `python examples/task1_connect.py`

It can also be done with an SDK (`pip install openai python-dotenv`):
```python
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.environ["GROQ_API_KEY"],
                base_url="https://api.groq.com/openai/v1")
r = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[{"role": "user", "content": "Hello"}])
print(r.choices[0].message.content)
```

## Task 2: Conversations, Roles, Parameters, Tokens

| Role | Purpose |
|---|---|
| system | Sets the AI's behavior and rules |
| user | Your question |
| assistant | The AI's earlier answer |

**Chat history:** The API remembers nothing (it is stateless). So the old history must be sent again with every request.

```python
messages = [
  {"role": "system", "content": "You are a teacher."},
  {"role": "user", "content": "My name is Amit."},
  {"role": "assistant", "content": "Hello Amit!"},
  {"role": "user", "content": "What is my name?"},
]
```

| Parameter | Meaning |
|---|---|
| temperature | Low (0-0.3) = stable answers, high (0.8+) = creative |
| top_p | How many of the most probable words to choose from. Change either temperature or top_p, not both |
| max_completion_tokens | Maximum length of the answer (for reasoning models, reasoning tokens are counted too) |
| reasoning_effort | low / medium / high for gpt-oss models |

**Tokens:** Small pieces of text. In English, 1 token is roughly 4 characters.

**Saving tokens:** trim old history (`trim_history`), keep the system prompt short, set max tokens.

Run: `python examples/task2_conversation.py`

## Task 3: Structured Responses, Error Handling, Cost

**Structured response:** Use `response_format={"type": "json_object"}`, describe the JSON format in the prompt, and always validate the response. (JSON Schema mode is also available.)

| Error | Cause | What to do |
|---|---|---|
| 400 | Bad request | Check the parameters |
| 401 | Invalid API key | Check the key, do not retry |
| 429 | Rate limit | Wait and retry |
| 5xx | Server problem | Retry with backoff (1s, 2s) |
| Timeout / network | Internet | Set a timeout, retry |

**Cost formula:**
`cost = (input_tokens x input_price + output_tokens x output_price) / 1,000,000`

gpt-oss-20b: input $0.17, output $0.36 per 1M tokens (Groq model page, 5 Dec 2026).
Example: 1000 input + 500 output = (170 + 180) / 1,000,000 = $0.00035

**Cost control:** use a nano/cheap model, limit max tokens, trim history, log usage, check the limits in the provider dashboard.
The free plan has rate limits that keep changing; check the console.

Run: `python examples/task3_structured.py`

## Task 4: AI Chat Application

| Requirement | Where it is |
|---|---|
| User input | `index.html` form |
| AI response | `app.py` -> `llm.chat()` |
| History | Saved in the browser, sent with every request |
| Custom instructions | Settings panel -> system message |
| Basic UI | `index.html` |

Extras: temperature slider, New chat, token and cost counter, error handling, retry.

Files: `llm.py` (API logic), `app.py` (server), `index.html` (UI).

Note: this app is meant to run locally on your computer. Add login and rate limiting before deploying it publicly.
