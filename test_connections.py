"""Optional: checks your .env settings against the real services (needs internet).  python test_connections.py"""
import requests
import config
import database

print("Missing/placeholder settings:", config.missing_settings() or "none")
ok, msg = database.test_connection()
print("MongoDB:", "OK" if ok else "FAILED", "-", msg)
if ok:
    database.init_indexes()
    print("Indexes and validators created.")
if not config.is_placeholder(config.GROQ_API_KEY):
    r = requests.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"}, timeout=15)
    print("Groq key:", "OK" if r.status_code == 200 else f"FAILED (HTTP {r.status_code})")
if not config.is_placeholder(config.GEMINI_API_KEY):
    from services import gemini
    try:
        out = gemini.extract("I sold vegetables for 300 rupees", "en", "2026-01-01")
        print("Gemini:", "OK", out.get("intent"))
    except Exception as e:
        print("Gemini FAILED:", getattr(e, "code", type(e).__name__))
