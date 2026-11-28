"""Speech-to-text through the Groq Whisper API. Audio is processed in memory and never written to disk."""
import mimetypes
import requests

import config
from services.errors import AppError

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
ALLOWED_EXT = {"webm", "ogg", "mp4", "m4a", "wav", "mp3", "flac", "mpeg", "mpga"}
# Whisper sometimes "hears" these phrases in silence; treat them as empty.
HALLUCINATIONS = {"thank you.", "thank you", "thanks for watching.", "thanks for watching!", "you", "bye.", "."}

PROMPT_HINTS = {
    "en": "Small shop talk: rupees, UPI, cash, credit, khata, sale, expense, repayment.",
    "hi": "दुकान की बातचीत: रुपये, यूपीआई, नकद, उधार, खाता, बिक्री, खर्च, वापसी।",
    "te": "దుకాణం మాటలు: రూపాయలు, యూపీఐ, నగదు, అప్పు, ఖాతా, అమ్మకం, ఖర్చు.",
}


def _extension(filename, mimetype):
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext in ALLOWED_EXT:
        return ext
    guessed = (mimetypes.guess_extension((mimetype or "").split(";")[0]) or "").lstrip(".")
    return guessed if guessed in ALLOWED_EXT else "webm"


def transcribe(audio_bytes, filename, mimetype, lang):
    if config.is_placeholder(config.GROQ_API_KEY):
        raise AppError("stt_cfg", 503)
    ext = _extension(filename, mimetype)
    whisper_lang = config.LANGUAGES.get(lang, config.LANGUAGES["en"])["whisper"]
    try:
        resp = requests.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            files={"file": (f"speech.{ext}", audio_bytes, (mimetype or "audio/webm").split(";")[0])},
            data={"model": config.GROQ_STT_MODEL, "language": whisper_lang, "temperature": "0",
                  "response_format": "json", "prompt": PROMPT_HINTS.get(lang, "")},
            timeout=40,
        )
    except requests.RequestException:
        raise AppError("stt_fail", 502)
    if resp.status_code in (401, 403):
        raise AppError("stt_cfg", 503)
    if resp.status_code == 429:
        raise AppError("ai_rate", 429)
    if resp.status_code >= 400:
        raise AppError("stt_fail", 502)
    try:
        text = (resp.json().get("text") or "").strip()
    except ValueError:
        raise AppError("stt_fail", 502)
    if text.lower() in HALLUCINATIONS:
        return ""
    return text
