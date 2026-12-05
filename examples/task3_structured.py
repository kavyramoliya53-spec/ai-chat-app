"""Task 3: JSON response, validation, error handling ane cost."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from llm import chat, LLMError

messages = [
    {"role": "system", "content":
        'Reply only in JSON: {"name": string, "skills": [string], "experience_years": number}'},
    {"role": "user", "content": "Riya ne 2 varas no experience chhe, e Python ane React jane chhe."},
]


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("JSON object nathi")
    for field, kind in {"name": str, "skills": list, "experience_years": (int, float)}.items():
        if not isinstance(data.get(field), kind):
            raise ValueError(f"'{field}' field khoto athva missing chhe")
    return data


total = 0.0
for attempt in range(2):
    try:
        result = chat(messages, temperature=0, json_mode=True)
        total += result["cost"]
        print(json.dumps(validate(json.loads(result["text"])), indent=2))
        break
    except ValueError as e:  # JSONDecodeError pan ValueError j chhe
        print("Khoto response:", e)
    except LLMError as e:
        print("Error:", e)
        break
print(f"Andaajit cost: ${total:.6f}")
