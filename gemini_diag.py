"""Shows exactly what Google says to your Gemini key. Run:  python gemini_diag.py
Prints the models your key can use for generateContent, then tests the main ones."""
import requests
import config

key = config.GEMINI_API_KEY
if config.is_placeholder(key):
    raise SystemExit("GEMINI_API_KEY is not set in .env")
H = {"x-goog-api-key": key, "Content-Type": "application/json"}
BASE = "https://generativelanguage.googleapis.com/v1beta"

print("Configured GEMINI_MODEL:", config.GEMINI_MODEL)
r = requests.get(f"{BASE}/models?pageSize=200", headers=H, timeout=30)
print("List models -> HTTP", r.status_code)
if r.status_code != 200:
    print(r.text[:600])
    raise SystemExit("\nThe key itself is being rejected (see message above). Create a new key in Google AI Studio "
                     "(https://aistudio.google.com/apikey) and put it in .env as GEMINI_API_KEY.")
usable = [m["name"].split("/", 1)[1] for m in r.json().get("models", [])
          if "generateContent" in m.get("supportedGenerationMethods", [])]
print("Models that support generateContent:")
for m in usable:
    if "gemini" in m:
        print("  ", m)

tests = [config.GEMINI_MODEL, "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash"]
seen = set()
print("\nTrying a tiny request on each:")
for m in tests:
    if m in seen:
        continue
    seen.add(m)
    body = {"contents": [{"role": "user", "parts": [{"text": 'Reply with JSON {"ok": true}'}]}],
            "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 50}}
    rr = requests.post(f"{BASE}/models/{m}:generateContent", json=body, headers=H, timeout=30)
    print(f"  {m:32s} HTTP {rr.status_code}  {rr.text[:160].replace(chr(10), ' ') if rr.status_code != 200 else 'OK'}")
print("\nPut a model marked OK into .env as  GEMINI_MODEL=<name>  and run test_connections.py again.")
