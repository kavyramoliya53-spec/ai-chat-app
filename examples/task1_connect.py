"""Task 1: API key load karo ane LLM ne pahelo sawal puchho."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from llm import chat, LLMError

try:
    result = chat([{"role": "user", "content": "API etle shu? 2 line ma kaho."}])
    print(result["text"])
except LLMError as e:
    print("Error:", e)
