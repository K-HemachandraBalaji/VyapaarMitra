"""Server-side text-to-speech so Telugu and Hindi can be spoken on ANY device.

Browsers only speak languages that have a voice installed on the user's computer (often missing for Telugu/Hindi).
This module turns text into an MP3 on the server using gTTS (Google Translate text-to-speech; `pip install gTTS`).
The browser plays the MP3. Notes:
  * The text to be spoken is sent to Google's TTS endpoint by gTTS (prompts, and assistant replies that may
    contain amounts and customer names). Mention this in your privacy note.
  * gTTS is an unofficial wrapper with no API key and no SLA. For production use an official TTS API.
  * Audio is generated in memory; nothing is written to disk or the database.
"""
import io
from collections import OrderedDict

from services.errors import AppError

GTTS_LANG = {"te": "te", "hi": "hi", "en": "en"}
_CACHE = OrderedDict()          # (lang, text) -> mp3 bytes; small in-memory cache so repeated prompts are instant
_CACHE_MAX = 200


def synthesize(text, lang):
    code = GTTS_LANG.get(lang)
    text = (text or "").strip()
    if not code or not text:
        raise AppError("invalid", 400)
    key = (lang, text)
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    try:
        from gtts import gTTS
    except ImportError:
        raise AppError("tts_cfg", 503)           # run:  pip install gTTS
    try:
        buf = io.BytesIO()
        kwargs = {"tld": "co.in"} if lang == "en" else {}       # Indian-accent English
        gTTS(text=text, lang=code, slow=False, **kwargs).write_to_fp(buf)
        audio = buf.getvalue()
    except Exception as exc:                      # network blocked, Google changed endpoint, unsupported text...
        print("[TTS ERROR]", type(exc).__name__, str(exc)[:200])
        raise AppError("tts_fail", 502)
    if len(audio) < 200:
        raise AppError("tts_fail", 502)
    _CACHE[key] = audio
    if len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return audio
