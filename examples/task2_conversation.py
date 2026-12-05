"""Task 2: roles, chat history, parameters ane tokens. Bahar nikalva 'exit' lakho."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from llm import chat, trim_history, LLMError

history = [{"role": "system", "content": "You are a helpful Python teacher."}]

while True:
    question = input("\nTame: ").strip()
    if question.lower() == "exit":
        break
    if not question:
        continue
    history.append({"role": "user", "content": question})
    try:
        result = chat(trim_history(history), temperature=0.3, max_tokens=800)
    except LLMError as e:
        history.pop()  # fail thayelo message history ma na rakhvo
        print("Error:", e)
        continue
    history.append({"role": "assistant", "content": result["text"]})
    print("AI:", result["text"])
    print("Tokens:", result["usage"].get("total_tokens"))
