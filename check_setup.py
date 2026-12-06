"""Run once after adding your key:  python check_setup.py

Checks the key works, lists the Gemini models your key can use, and sends one tiny test request.
"""
from google import genai

import config

if not config.GEMINI_API_KEY:
    raise SystemExit("GEMINI_API_KEY missing. Copy .env.example to .env and paste your key from "
                     "https://aistudio.google.com/apikey")

client = genai.Client(api_key=config.GEMINI_API_KEY)

print("Models your key can use for text generation:")
for m in client.models.list():
    actions = getattr(m, "supported_actions", None) or []
    if "generateContent" in actions and "gemini" in m.name:
        print("  ", m.name.replace("models/", ""))

print(f"\nTesting the configured model: {config.MODEL} ...")
resp = client.models.generate_content(model=config.MODEL, contents="Reply with just the word OK.")
print("Response:", (resp.text or "").strip())
print("\nSetup works. If the model above is missing from the list, change GEMINI_MODEL in .env.")
