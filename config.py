"""All settings come from environment variables (.env). No secrets live in code."""
import os
import secrets
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


def _env(name, default=""):
    return (os.getenv(name) or default).strip()


GROQ_API_KEY = _env("GROQ_API_KEY")
GROQ_STT_MODEL = _env("GROQ_STT_MODEL", "whisper-large-v3-turbo")
GEMINI_API_KEY = _env("GEMINI_API_KEY")
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-2.5-flash")
MONGO_URI = _env("MONGO_URI")
MONGO_DB_NAME = _env("MONGO_DB_NAME", "vyapaarmitra")
DEBUG = _env("FLASK_DEBUG", "0") == "1"
PORT = int(_env("PORT", "5000"))
SESSION_MINUTES = int(_env("SESSION_MINUTES", "30"))
COOKIE_SECURE = _env("COOKIE_SECURE", "0") == "1"   # set to 1 when served over HTTPS
OTP_PROVIDER = _env("OTP_PROVIDER")                   # no OTP provider is bundled

# If no secret key is configured we generate one for this run only (sessions reset on restart).
SECRET_KEY = _env("FLASK_SECRET_KEY")
SECRET_KEY_GENERATED = False
if not SECRET_KEY or SECRET_KEY.startswith("YOUR_") or SECRET_KEY.startswith("replace"):
    SECRET_KEY = secrets.token_hex(32)
    SECRET_KEY_GENERATED = True

SESSION_LIFETIME = timedelta(minutes=SESSION_MINUTES)

# Backend language configuration (UI strings live in static/js/app.js)
LANGUAGES = {
    "te": {"name": "Telugu", "native": "తెలుగు", "whisper": "te", "bcp47": "te-IN"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "whisper": "hi", "bcp47": "hi-IN"},
    "en": {"name": "English", "native": "English", "whisper": "en", "bcp47": "en-IN"},
}
BUSINESS_TYPES = ["kirana", "vegetable", "fruit", "general", "street", "other"]

MAX_AUDIO_BYTES = 5 * 1024 * 1024


def is_placeholder(value):
    return (not value) or value.upper().startswith("YOUR_")


def missing_settings():
    """Names (never values) of settings that still need to be filled in."""
    required = {"MONGO_URI": MONGO_URI, "GROQ_API_KEY": GROQ_API_KEY, "GEMINI_API_KEY": GEMINI_API_KEY}
    return [k for k, v in required.items() if is_placeholder(v)]
