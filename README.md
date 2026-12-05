# LLM API: Task 1 thi 4

## Setup
1. Python 3.8+ joie. Koi package install karvani jarur nathi.
2. https://console.groq.com/keys par free account banavi API key lo.
3. `.env.example` ni copy karo, naam `.env` rakho, key paste karo.
4. `python app.py` chalavo ane browser ma http://127.0.0.1:8000 kholo.

(Mac/Linux par `python3` lakhvu pade.)

## Task 1: LLM APIs, Authentication, Environment Variables

**LLM API etle shu?** LLM (Large Language Model) bija company na server par chale chhe. Tamaro program HTTP request thi messages mokle chhe, ane server JSON ma jawab aape chhe.

Flow: Python code -> POST /chat/completions -> LLM server -> JSON response

**Authentication:** Server ne khabar padvi joie ke request kone mokli. Te mate API key header ma jay chhe:
`Authorization: Bearer YOUR_API_KEY`

**Environment variables:** Code ni bahar rakheli settings. API key code ma kyarey na lakhvi, karan ke GitHub par push thay to koi pan vapri shake.
- `.env` file ma key rakho
- `.env` ne `.gitignore` ma mukho
- Code ma `os.environ.get("GROQ_API_KEY")` thi vancho

**Python thi connect:** `examples/task1_connect.py` juo. Run: `python examples/task1_connect.py`

SDK thi pan thay (`pip install openai python-dotenv`):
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

| Role | Kaam |
|---|---|
| system | AI nu vartan ane rules nakki kare |
| user | Tamaro sawal |
| assistant | AI no aagalno jawab |

**Chat history:** API ne kai yaad nathi rehtu (stateless). Etle darek request ma juni history pachhi moklvi pade.

```python
messages = [
  {"role": "system", "content": "You are a teacher."},
  {"role": "user", "content": "My name is Amit."},
  {"role": "assistant", "content": "Hello Amit!"},
  {"role": "user", "content": "What is my name?"},
]
```

| Parameter | Arth |
|---|---|
| temperature | Ochhu (0-0.3) = sthir jawab, vadhu (0.8+) = creative |
| top_p | Ketla probable words mathi pasand karvu. temperature athva top_p, ek j badlo |
| max_completion_tokens | Jawab ni max lambai (reasoning model ma reasoning tokens pan aama gany) |
| reasoning_effort | gpt-oss model mate low / medium / high |

**Tokens:** Text na nana tukda. English ma 1 token lagbhag 4 characters. Gujarati ma sadharan rite vadhu tokens vapray.

**Token bachavva:** juni history trim karo (`trim_history`), system prompt tunko rakho, max tokens set karo.

Run: `python examples/task2_conversation.py`

## Task 3: Structured Responses, Error Handling, Cost

**Structured response:** `response_format={"type": "json_object"}` vapro, prompt ma JSON no format lakho, ane response ne hamesha validate karo. (JSON Schema mode pan available chhe.)

| Error | Karan | Shu karvu |
|---|---|---|
| 400 | Khoti request | Parameters check karo |
| 401 | Khoti API key | Key check karo, retry na karo |
| 429 | Rate limit | Raah joi ne retry karo |
| 5xx | Server problem | Backoff sathe retry (1s, 2s) |
| Timeout / network | Internet | Timeout set karo, retry karo |

**Cost formula:**
`cost = (input_tokens x input_price + output_tokens x output_price) / 1,000,000`

gpt-oss-20b: input $0.17, output $0.36 per 1M tokens (Groq model page, 5 Dec 2026).
Dakhlo: 1000 input + 500 output = (170 + 180) / 1,000,000 = $0.00035

**Cost control:** nano/sasto model vapro, max tokens limit karo, history trim karo, usage log karo, provider dashboard ma limit juo.
Free plan ma rate limits hoy chhe ane badlati rahe chhe; console ma check karo.

Run: `python examples/task3_structured.py`

## Task 4: AI Chat Application

| Requirement | Kya chhe |
|---|---|
| User input | `index.html` form |
| AI response | `app.py` -> `llm.chat()` |
| History | Browser ma save thay, darek request sathe jay |
| Custom instructions | Settings panel -> system message |
| Basic UI | `index.html` |

Extra: temperature slider, New chat, token ane cost counter, error handling, retry.

Files: `llm.py` (API logic), `app.py` (server), `index.html` (UI).

Note: aa app tamara computer par local chalava mate chhe. Public deploy karta pahela login ane rate limiting umero.
