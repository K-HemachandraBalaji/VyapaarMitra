"""Validation + normalisation of typed or spoken input. Pure functions, no I/O."""
import re
import unicodedata

import config

STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra & Nagar Haveli and Daman & Diu", "27": "Maharashtra", "28": "Andhra Pradesh (old)",
    "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
    "34": "Puducherry", "35": "Andaman & Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh",
    "38": "Ladakh", "97": "Other Territory",
}

GSTIN_RE = re.compile(r"^(\d{2})[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
UPI_RE = re.compile(r"^[A-Za-z0-9.\-_]{2,64}@[A-Za-z]{2,32}$")
CTRL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f<>]")

_DIGIT_MAP = {}
for _base in (0x0966, 0x0C66):                       # Devanagari and Telugu digits
    for _i in range(10):
        _DIGIT_MAP[chr(_base + _i)] = str(_i)

_WORD_DIGITS = {}
for _i, _words in enumerate([
    "zero shunya sunna సున్నా शून्य", "one ek ondu okati ఒకటి एक", "two do rendu రెండు दो",
    "three teen tin moodu మూడు तीन", "four char naalugu నాలుగు चार", "five panch paanch aidu ఐదు पांच पाँच",
    "six chhe cheh aaru ఆరు छह छः", "seven saat edu ఏడు सात", "eight aath enimidi ఎనిమిది आठ",
    "nine nau nav tommidi తొమ్మిది नौ",
]):
    for _w in _words.split():
        _WORD_DIGITS[_w] = str(_i)


def clean_text(value, maxlen=100):
    """Strip control characters and angle brackets, collapse whitespace, truncate."""
    if value is None:
        return ""
    s = unicodedata.normalize("NFC", str(value))
    s = CTRL_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:maxlen]


def norm_key(value):
    return re.sub(r"\s+", " ", clean_text(value, 120)).casefold()


def tidy_name(text, maxlen=80):
    s = clean_text(text, maxlen).strip(" .,;:।!?\"'")
    if s and s.isascii() and s == s.lower():
        s = s.title()
    return s


def to_ascii_digits(text):
    out = []
    for token in re.split(r"[\s,\-]+", str(text or "")):
        t = "".join(_DIGIT_MAP.get(ch, ch) for ch in token)
        low = t.lower().strip(".")
        out.append(_WORD_DIGITS.get(low, t))
    return "".join(re.sub(r"\D", "", t) for t in out)


def norm_mobile(text):
    d = to_ascii_digits(text)
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if re.fullmatch(r"[6-9]\d{9}", d) else None


def mask_mobile(m):
    return "XXXXXX" + m[-4:] if m else ""


def norm_upi(text):
    s = clean_text(text, 80).lower()
    s = re.sub(r"\bat the rate( of)?\b|\bat\b", "@", s)
    s = re.sub(r"\bdot\b", ".", s)
    s = re.sub(r"\s+", "", s)
    return s if UPI_RE.match(s) else None


def norm_gstin(text):
    s = re.sub(r"[\s\-]", "", clean_text(text, 40)).upper()
    return s if valid_gstin(s) else None


def valid_gstin(s):
    m = GSTIN_RE.match(s or "")
    return bool(m and m.group(1) in STATE_CODES)


_BIZ_KEYWORDS = [
    ("vegetable", ["vegetable", "veggie", "sabzi", "sabji", "सब्ज", "కూరగాయ"]),
    ("fruit", ["fruit", "phal", "फल", "పండ్ల", "పండు", "పళ్ళ"]),
    ("kirana", ["kirana", "grocery", "किराना", "కిరాణా", "కిరాణ"]),
    ("general", ["general", "जनरल", "జనరల్", "stationery"]),
    ("street", ["street", "thela", "cart", "hawker", "ठेला", "रेहड़ी", "वीधी", "सड़क", "వీధి", "బండి"]),
    ("other", ["other", "अन्य", "दूसरा", "ఇతర", "ఇతరం"]),
]


def match_business_type(text):
    low = clean_text(text, 100).lower()
    for key, words in _BIZ_KEYWORDS:
        if any(w in low for w in words):
            return key
    return None


_YES = {"yes", "yeah", "yep", "ok", "okay", "correct", "right", "sure", "save", "confirm", "haan", "han", "ha",
        "haa", "sahi", "theek", "thik", "avunu", "avnu", "sare", "saree", "అవును", "సరే", "సరైనది", "అవునండి",
        "हाँ", "हां", "जी", "सही", "ठीक", "ठीक है", "कन्फर्म"}
_NO = {"no", "nope", "cancel", "stop", "wrong", "nahi", "nahin", "nako", "kadu", "vaddu", "కాదు", "వద్దు",
       "లేదు", "నో", "नहीं", "नही", "ना", "मत", "रद्द", "गलत", "कैंसल"}


def parse_yes_no(text):
    tokens = re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", clean_text(text, 80).lower())
    if any(t in _NO for t in tokens):
        return "no"
    if any(t in _YES for t in tokens):
        return "yes"
    return None


def normalize_for(purpose, text):
    """Interpret a transcript for a registration/login field. Returns a dict for the frontend."""
    text = clean_text(text, 300)
    res = {"ok": True, "text": text, "value": None, "display": None}

    def fail(code):
        res.update(ok=False, code=code)
        return res

    if purpose == "mobile":
        v = norm_mobile(text)
        if not v:
            return fail("mobile")
        res.update(value=v, display=f"{v[:5]} {v[5:]}")
    elif purpose in ("name", "shop"):
        v = tidy_name(text, 60 if purpose == "name" else 80)
        if len(v) < 2:
            return fail("name")
        res.update(value=v, display=v)
    elif purpose == "business_type":
        v = match_business_type(text)
        if not v:
            return fail("biztype")
        res.update(value=v, display=v)
    elif purpose == "address":
        v = clean_text(text, 200).strip(" .,")
        if not v:
            return fail("required")
        res.update(value=v, display=v)
    elif purpose == "upi":
        v = norm_upi(text)
        if not v:
            return fail("upi")
        res.update(value=v, display=v)
    elif purpose == "gstin":
        v = norm_gstin(text)
        if not v:
            return fail("gstin")
        res.update(value=v, display=v)
    elif purpose == "login_id":
        m = norm_mobile(text)
        v = m or tidy_name(text, 60)
        if not v or len(v) < 2:
            return fail("name")
        res.update(value=v, display=(f"{m[:5]} {m[5:]}" if m else v))
    elif purpose == "confirm":
        res.update(value=parse_yes_no(text), display=text)
    else:  # free text for the assistant
        res.update(value=text, display=text)
    return res
