"""VyapaarMitra - Flask backend. Run with:  python app.py"""
import hmac
import re
import secrets
import time
from collections import defaultdict
from functools import wraps

from bson import ObjectId
from flask import Flask, render_template, jsonify, request, session, g, redirect, Response
from pymongo.errors import PyMongoError, DuplicateKeyError
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash, check_password_hash

import config
import database
from services import accounting as acc, assistant, gemini, receipt, reports, speech, tts
from services.errors import AppError
from services.validators import (clean_text, norm_key, norm_mobile, mask_mobile, norm_upi, norm_gstin,
                                 tidy_name, normalize_for, match_business_type)

app = Flask(__name__)
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    PERMANENT_SESSION_LIFETIME=config.SESSION_LIFETIME,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=config.COOKIE_SECURE,
    MAX_CONTENT_LENGTH=config.MAX_AUDIO_BYTES + 512 * 1024,
    JSON_AS_ASCII=False,
)

ANON_PURPOSES = {"name", "mobile", "shop", "business_type", "address", "upi", "gstin", "login_id", "confirm"}
ALL_PURPOSES = ANON_PURPOSES | {"assistant"}


# ------------------------------------------------------------------ helpers
def db():
    return database.get_db()


def jerr(code, status=400, **extra):
    return jsonify({"error": code, **extra}), status


def body():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


_hits = defaultdict(list)


def rate_limited(key, limit, window):
    now = time.time()
    hits = [h for h in _hits[key] if now - h < window]
    if len(hits) >= limit:
        _hits[key] = hits
        return True
    hits.append(now)
    _hits[key] = hits
    return False


_fails = defaultdict(list)
MAX_FAILS, FAIL_WINDOW = 5, 600


def locked(key):
    now = time.time()
    _fails[key] = [t for t in _fails[key] if now - t < FAIL_WINDOW]
    return len(_fails[key]) >= MAX_FAILS


def ip():
    return request.remote_addr or "?"


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


def current_vendor():
    vid = session.get("vendor_id")
    if not vid or not ObjectId.is_valid(vid):
        return None
    return db().vendors.find_one({"_id": ObjectId(vid)})


def login_required(f):
    @wraps(f)
    def wrapper(*a, **k):
        v = current_vendor()           # identity ALWAYS comes from the server-side session
        if not v:
            session.pop("vendor_id", None)
            raise AppError("auth", 401)
        g.vendor, g.vid = v, v["_id"]
        return f(*a, **k)
    return wrapper


def start_session(vendor):
    session.clear()
    session.permanent = True
    session["vendor_id"] = str(vendor["_id"])
    session["csrf"] = secrets.token_urlsafe(32)


def oid(value):
    if not isinstance(value, str) or not ObjectId.is_valid(value):
        raise AppError("notfound", 404)
    return ObjectId(value)


def own_customer(cid):
    c = db().customers.find_one({"_id": oid(cid), "vendor_id": g.vid})
    if not c:
        raise AppError("notfound", 404)
    return c


def page_lang():
    return session.get("lang", "")


# ------------------------------------------------------------------ hooks / errors
@app.before_request
def protect():
    session.permanent = True
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
        sent = request.headers.get("X-CSRF-Token", "")
        if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
            return jerr("csrf", 403)


@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["Permissions-Policy"] = "microphone=(self)"
    if request.path.startswith("/api/") or request.path in ("/dashboard",):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.errorhandler(AppError)
def on_app_error(e):
    return jerr(e.code, e.status, **e.data)


@app.errorhandler(PyMongoError)
def on_db_error(e):
    print("[DB ERROR]", type(e).__name__)
    return jerr("db", 503)


@app.errorhandler(HTTPException)
def on_http(e):
    if request.path.startswith("/api/"):
        code = {413: "audio", 404: "notfound", 405: "invalid"}.get(e.code, "generic")
        return jerr(code, e.code)
    return e


@app.errorhandler(Exception)
def on_error(e):
    print("[ERROR]", type(e).__name__, e)            # never log request bodies, PINs or keys
    if request.path.startswith("/api/"):
        return jerr("generic", 500)
    return "Something went wrong.", 500


# ------------------------------------------------------------------ pages
@app.route("/")
def index():
    return render_template("index.html", lang=page_lang())


@app.route("/login")
def login_page():
    if session.get("vendor_id"):
        return redirect("/dashboard")
    return render_template("login.html", lang=page_lang())


@app.route("/register")
def register_page():
    if session.get("vendor_id"):
        return redirect("/dashboard")
    return render_template("register.html", lang=page_lang())


@app.route("/dashboard")
def dashboard_page():
    v = current_vendor()
    if not v:
        session.pop("vendor_id", None)
        return redirect("/login")
    return render_template("dashboard.html", lang=v.get("language", "en"), vendor=v)


@app.route("/api/health")
def health():
    ok, message = database.test_connection()
    return jsonify({"database": {"ok": ok, "message": message}, "missing_settings": config.missing_settings(),
                    "otp_configured": bool(config.OTP_PROVIDER)}), (200 if ok else 503)


# ------------------------------------------------------------------ language
@app.post("/api/language")
def set_language():
    lang = body().get("language")
    if lang not in config.LANGUAGES:
        raise AppError("invalid")
    session["lang"] = lang
    v = current_vendor()
    if v:
        db().vendors.update_one({"_id": v["_id"]}, {"$set": {"language": lang}})
    return jsonify({"ok": True})


# ------------------------------------------------------------------ registration
@app.post("/api/register/check")
def register_check():
    if rate_limited(f"chk:{ip()}", 30, 600):
        raise AppError("locked", 429)
    m = norm_mobile(body().get("mobile"))
    if not m:
        raise AppError("mobile")
    return jsonify({"available": db().vendors.find_one({"mobile": m}, {"_id": 1}) is None})


@app.post("/api/register")
def register():
    if rate_limited(f"reg:{ip()}", 10, 3600):
        raise AppError("locked", 429)
    d = body()
    name = tidy_name(d.get("name"), 60)
    mobile = norm_mobile(d.get("mobile"))
    shop = tidy_name(d.get("shop_name"), 80)
    btype, lang = d.get("business_type"), d.get("language")
    pin = d.get("pin")
    if len(name) < 2:
        raise AppError("name")
    if not mobile:
        raise AppError("mobile")
    if len(shop) < 2 or btype not in config.BUSINESS_TYPES or lang not in config.LANGUAGES:
        raise AppError("required")
    if not isinstance(pin, str) or not re.fullmatch(r"\d{4}", pin):
        raise AppError("pin")
    upi = (d.get("upi_id") or "").strip()
    gstin = (d.get("gstin") or "").strip()
    if upi and not norm_upi(upi):
        raise AppError("upi")
    if gstin and not norm_gstin(gstin):
        raise AppError("gstin")
    vendor = {
        "name": name, "name_key": norm_key(name), "mobile": mobile, "pin_hash": generate_password_hash(pin),
        "shop_name": shop, "business_type": btype, "language": lang,
        "address": clean_text(d.get("address"), 200), "upi_id": norm_upi(upi) if upi else "",
        "gstin": norm_gstin(gstin) if gstin else "", "created_at": acc.now_utc(),
    }
    try:
        res = db().vendors.insert_one(vendor)
    except DuplicateKeyError:
        raise AppError("dup_mobile", 409)
    vendor["_id"] = res.inserted_id
    start_session(vendor)
    return jsonify({"ok": True, "language": lang})


# ------------------------------------------------------------------ login
@app.post("/api/login/lookup")
def login_lookup():
    if rate_limited(f"lk:{ip()}", 30, 600):
        raise AppError("locked", 429)
    ident = clean_text(body().get("identifier"), 80)
    m = norm_mobile(ident)
    if m:
        matches = list(db().vendors.find({"mobile": m}))
    else:
        matches = list(db().vendors.find({"name_key": norm_key(ident)})) if ident else []
    if not matches:
        raise AppError("no_account", 404)
    if len(matches) > 1:
        return jsonify({"needs_mobile": True})
    v = matches[0]
    session["pending_login"] = str(v["_id"])
    session["pending_at"] = time.time()
    return jsonify({"found": True, "account": {"name": v["name"], "shop": v["shop_name"], "mobile": mask_mobile(v["mobile"])}})


@app.post("/api/login")
def login():
    pin = body().get("pin")
    pend = session.get("pending_login")
    if not pend or time.time() - session.get("pending_at", 0) > 600 or not ObjectId.is_valid(pend):
        raise AppError("auth", 401)
    if not isinstance(pin, str) or not re.fullmatch(r"\d{4}", pin):
        raise AppError("pin")
    key = f"{ip()}:{pend}"
    if locked(key):
        raise AppError("locked", 429)
    v = db().vendors.find_one({"_id": ObjectId(pend)})
    if not v or not check_password_hash(v["pin_hash"], pin):
        _fails[key].append(time.time())
        raise AppError("login", 401)
    _fails.pop(key, None)
    start_session(v)
    return jsonify({"ok": True, "language": v.get("language", "en")})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.post("/api/recovery")
def recovery():
    """No OTP/SMS provider is bundled, so we say so honestly instead of pretending to send a code."""
    return jsonify({"available": False})


@app.get("/api/me")
@login_required
def me():
    v = g.vendor
    return jsonify({"name": v["name"], "shop_name": v["shop_name"], "mobile": v["mobile"], "language": v.get("language", "en"),
                    "business_type": v["business_type"], "address": v.get("address", ""), "upi_id": v.get("upi_id", ""),
                    "gstin": v.get("gstin", "")})


# ------------------------------------------------------------------ speech
@app.post("/api/speech/transcribe")
def transcribe():
    purpose = request.form.get("purpose", "assistant")
    lang = request.form.get("language", "en")
    if purpose not in ALL_PURPOSES or lang not in config.LANGUAGES:
        raise AppError("invalid")
    authed = bool(current_vendor())
    if not authed and purpose not in ANON_PURPOSES:
        raise AppError("auth", 401)
    if rate_limited(f"stt:{session.get('vendor_id') or ip()}", 120 if authed else 60, 600):
        raise AppError("locked", 429)
    f = request.files.get("audio")
    if not f:
        raise AppError("stt_empty")
    data = f.read(config.MAX_AUDIO_BYTES + 1)           # processed in memory; no audio file is stored
    if len(data) > config.MAX_AUDIO_BYTES:
        raise AppError("audio", 413)
    if len(data) < 1200:
        raise AppError("stt_empty")
    text = clean_text(speech.transcribe(data, f.filename, f.mimetype, lang), 500)
    if not text:
        raise AppError("stt_empty")
    return jsonify(_normalize(purpose, text))


@app.post("/api/speech/normalize")
def normalize_typed():
    """Same interpretation as voice, for typed corrections."""
    d = body()
    purpose = d.get("purpose")
    if purpose not in ANON_PURPOSES and not current_vendor():
        raise AppError("auth", 401)
    if purpose not in ALL_PURPOSES:
        raise AppError("invalid")
    return jsonify(_normalize(purpose, clean_text(d.get("text"), 300)))
@app.post("/api/speech/tts")
def speak_text():
    """Text -> MP3 so Telugu/Hindi replies can be heard even when the device has no browser voice."""
    d = body()
    lang = d.get("language")
    if lang not in config.LANGUAGES:
        raise AppError("invalid")
    text = clean_text(d.get("text"), 400)
    if not text:
        raise AppError("invalid")
    if rate_limited(f"tts:{session.get('vendor_id') or ip()}", 200, 600):
        raise AppError("locked", 429)
    return Response(tts.synthesize(text, lang), mimetype="audio/mpeg")

def _normalize(purpose, text):
    res = normalize_for(purpose, text)
    if purpose == "business_type" and not res["ok"] and not config.is_placeholder(config.GEMINI_API_KEY):
        try:
            k = gemini.classify_business_type(text)
            if k:
                res.update(ok=True, value=k, display=k)
                res.pop("code", None)
        except AppError:
            pass
    return res


# ------------------------------------------------------------------ assistant
@app.post("/api/assistant/query")
@login_required
def assistant_query():
    if rate_limited(f"aq:{g.vid}", 60, 600):
        raise AppError("locked", 429)
    d = body()
    return jsonify(assistant.handle(db(), g.vendor, d.get("text"), d.get("context")))


@app.post("/api/transactions/confirm")
@login_required
def confirm_transaction():
    d = body()
    return jsonify(assistant.confirm_draft(db(), g.vendor, d.get("draft_id"), d.get("payment_method")))


@app.post("/api/transactions/cancel")
@login_required
def cancel_transaction():
    assistant.cancel_draft(db(), g.vendor, body().get("draft_id"))
    return jsonify({"ok": True})


def _range_from_args():
    kind = request.args.get("range", "custom" if request.args.get("from") else "all")
    return acc.make_range(kind, start=request.args.get("from"), end=request.args.get("to"))


@app.get("/api/transactions")
@login_required
def list_transactions():
    rng = _range_from_args()
    ttype = request.args.get("type")
    cid = oid(request.args["customer_id"]) if request.args.get("customer_id") else None
    if ttype and ttype not in acc.ALL_TYPES:
        raise AppError("invalid")
    txns = acc.fetch_txns(db(), g.vid, rng.start_utc, rng.end_utc, types=[ttype] if ttype else None,
                          customer_id=cid, status=None if request.args.get("reversed") == "1" else "confirmed")
    q = clean_text(request.args.get("q"), 60).casefold()
    if q:
        txns = [t for t in txns if q in (t.get("customer_name") or "").casefold() or q in (t.get("description") or "").casefold()
                or q in t["transaction_id"].casefold() or q in acc.plain_amount(t["amount_paise"])]
    limit = min(max(int(request.args.get("limit", 100) or 100), 1), 500)
    return jsonify({"transactions": [acc.ser_txn(t) for t in txns[:limit]], "total": len(txns)})


@app.post("/api/transactions/<tid>/reverse")
@login_required
def reverse(tid):
    t = acc.reverse_transaction(db(), g.vid, clean_text(tid, 40), body().get("reason"))
    return jsonify({"ok": True, "transaction": acc.ser_txn(t)})


# ------------------------------------------------------------------ dashboard
@app.get("/api/dashboard/summary")
@login_required
def dashboard_summary():
    kind = request.args.get("range", "today")
    rng = acc.make_range(kind, start=request.args.get("from"), end=request.args.get("to"))
    incl = request.args.get("include_purchases") == "1"
    D = db()
    selected = acc.fetch_txns(D, g.vid, rng.start_utc, rng.end_utc)
    summary = acc.compute_summary(selected, incl)

    today = acc.today_ist()
    wk, mo = acc.make_range("week"), acc.make_range("month")
    chart_start = today - acc.timedelta(days=6)
    big_start = min(wk.start, mo.start, chart_start)
    big = acc.fetch_txns(D, g.vid, acc.day_start_utc(big_start), acc.day_start_utc(today + acc.timedelta(days=1)))

    def within(r):
        return [t for t in big if r.start_utc <= t["date"] < r.end_utc]
    periods = {k: acc.summary_view(acc.compute_summary(within(r), incl))
               for k, r in (("today", acc.make_range("today")), ("week", wk), ("month", mo))}
    if kind == "today" or (rng.end - rng.start).days < 1 or (rng.end - rng.start).days > 92:
        series = acc.daily_series(big, chart_start, today)
    else:
        series = acc.daily_series(selected, rng.start, rng.end)
    bals = acc.balances_from(acc.fetch_txns(D, g.vid, types=("credit_sale", "credit_repayment"), has_customer=True))
    out = acc.outstanding_total(bals)
    return jsonify({
        "range": {"kind": kind, "from": rng.start.isoformat(), "to": rng.end.isoformat()},
        "summary": acc.summary_view(summary), "include_purchases": incl,
        "outstanding": acc.fmt_inr(out), "customers_owing": sum(1 for b in bals.values() if b["balance"] > 0),
        "periods": periods, "chart": series,
        "split": {"cash": summary["cash_received"] / 100, "upi": summary["upi_received"] / 100, "credit": summary["credit_given"] / 100},
    })


# ------------------------------------------------------------------ customers / khata
def _customer_totals(cid, bals):
    return bals.get(cid, dict(sales=0, credit=0, paid_at_sale=0, repaid=0, balance=0))


@app.get("/api/customers")
@login_required
def customers():
    D = db()
    bals = acc.balances_from(acc.fetch_txns(D, g.vid, types=acc.SALE_TYPES + ("credit_repayment",), has_customer=True))
    out = []
    for c in D.customers.find({"vendor_id": g.vid}):
        b = _customer_totals(c["_id"], bals)
        out.append({"id": str(c["_id"]), "name": c["name"], "mobile": c.get("mobile") or "", "balance_paise": b["balance"],
                    "balance": acc.fmt_inr(b["balance"]), "sales": acc.fmt_inr(b["sales"]), "credit": acc.fmt_inr(b["credit"]),
                    "repaid": acc.fmt_inr(b["repaid"])})
    out.sort(key=lambda c: (-c["balance_paise"], c["name"].casefold()))
    return jsonify({"customers": out})


@app.post("/api/customers")
@login_required
def add_customer():
    d = body()
    name = clean_text(d.get("name"), 60)
    if len(name) < 1:
        raise AppError("name")
    mobile = None
    if d.get("mobile"):
        mobile = norm_mobile(d["mobile"])
        if not mobile:
            raise AppError("mobile")
    c, created = acc.create_customer(db(), g.vid, name, None, mobile)
    if not created:
        raise AppError("dup_customer", 409)
    return jsonify({"ok": True, "id": str(c["_id"])})


@app.get("/api/customers/<cid>/ledger")
@login_required
def ledger(cid):
    c = own_customer(cid)
    txns = acc.fetch_txns(db(), g.vid, customer_id=c["_id"], status=None)
    b = _customer_totals(c["_id"], acc.balances_from(txns))
    f = acc.fmt_inr
    return jsonify({
        "customer": {"id": str(c["_id"]), "name": c["name"], "mobile": c.get("mobile") or ""},
        "totals": {"sales": f(b["sales"]), "credit": f(b["credit"]), "paid_at_sale": f(b["paid_at_sale"]),
                   "repaid": f(b["repaid"]), "balance": f(b["balance"]), "balance_paise": b["balance"]},
        "rows": acc.ledger_rows(txns),
    })


@app.post("/api/customers/<cid>/repayment")
@login_required
def repayment(cid):
    c = own_customer(cid)
    d = body()
    method = d.get("payment_method")
    if method not in ("cash", "upi"):
        raise AppError("invalid")
    amt = acc.to_paise(d.get("amount"))
    rid = re.sub(r"[^A-Za-z0-9]", "", str(d.get("request_id") or ""))[:40]
    idem = f"{g.vid}:rep:{rid}" if len(rid) >= 12 else None
    txn, dup = acc.create_transaction(db(), g.vid, {
        "type": "credit_repayment", "amount_paise": amt, "received_paise": amt, "payment_method": method,
        "description": clean_text(d.get("description"), 120) or "Repayment", "date": acc.now_utc(),
        "customer_id": c["_id"], "customer_name": c["name"]}, idem=idem, source="manual")
    return jsonify({"ok": True, "already": dup, "transaction": acc.ser_txn(txn)})


@app.get("/api/customers/<cid>/statement.pdf")
@login_required
def statement(cid):
    c = own_customer(cid)
    txns = acc.fetch_txns(db(), g.vid, customer_id=c["_id"], status=None)
    b = _customer_totals(c["_id"], acc.balances_from(txns))
    pdf = receipt.statement_pdf(g.vendor, c, acc.ledger_rows(txns), b)
    return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": 'inline; filename="statement.pdf"'})


# ------------------------------------------------------------------ receipts
@app.post("/api/receipts/generate")
@login_required
def generate_receipt():
    d = body()
    t = db().transactions.find_one({"transaction_id": clean_text(d.get("transaction_id"), 40), "vendor_id": g.vid})
    if not t or t["status"] != "confirmed":
        raise AppError("notfound", 404)
    if t["transaction_type"] not in acc.SALE_TYPES + ("credit_repayment",):
        raise AppError("receipt_type")
    kind = d.get("type", "normal")
    if kind not in ("normal", "gst"):
        raise AppError("invalid")
    gst = d.get("gst") if isinstance(d.get("gst"), dict) else {}
    if kind == "gst":
        if t["transaction_type"] not in acc.SALE_TYPES:
            raise AppError("receipt_type")
        existing = db().receipts.find_one({"vendor_id": g.vid, "transaction_id": t["transaction_id"], "receipt_type": "gst"})
        if not existing:
            missing = receipt.gst_missing(g.vendor, gst, t)
            if missing:
                return jsonify({"status": "need_gst_details", "transaction_id": t["transaction_id"], "missing": missing})
            upd = {}                              # remember vendor-supplied profile details (validated above)
            if gst.get("gstin") and not g.vendor.get("gstin"):
                upd["gstin"] = norm_gstin(gst["gstin"])
            if gst.get("address") and not g.vendor.get("address"):
                upd["address"] = clean_text(gst["address"], 200)
            if upd:
                db().vendors.update_one({"_id": g.vid}, {"$set": upd})
                g.vendor.update(upd)
    rec = receipt.create_receipt(db(), g.vendor, t, kind, gst)
    return jsonify({"status": "receipt", "receipt_id": rec["receipt_id"], "receipt_type": kind,
                    "url": f"/api/receipts/{rec['receipt_id']}/pdf"})


@app.get("/api/receipts/<rid>/pdf")
@login_required
def receipt_pdf(rid):
    rec = db().receipts.find_one({"receipt_id": clean_text(rid, 40), "vendor_id": g.vid})
    if not rec:
        raise AppError("notfound", 404)
    t = db().transactions.find_one({"transaction_id": rec["transaction_id"], "vendor_id": g.vid})
    if not t:
        raise AppError("notfound", 404)
    cust, bal = None, None
    if t.get("customer_id"):
        cust = db().customers.find_one({"_id": t["customer_id"], "vendor_id": g.vid})
        bal = _customer_totals(t["customer_id"], acc.balances_from(acc.fetch_txns(db(), g.vid, customer_id=t["customer_id"])))["balance"]
    pdf = receipt.receipt_pdf(g.vendor, t, rec, cust, bal)
    disp = "attachment" if request.args.get("download") == "1" else "inline"
    return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": f'{disp}; filename="{rec["receipt_id"]}.pdf"'})


# ------------------------------------------------------------------ reports
@app.get("/api/reports/export")
@login_required
def export_report():
    rng = acc.make_range("custom", start=request.args.get("from"), end=request.args.get("to"))
    rep = reports.build(db(), g.vid, rng, request.args.get("include_purchases") == "1")
    name = f"vyapaarmitra-{rng.start}-{rng.end}"
    if request.args.get("format") == "pdf":
        return Response(reports.pdf_bytes(g.vendor, rep), mimetype="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})
    return Response(reports.csv_bytes(rep), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


@app.get("/api/reports/<kind>")
@login_required
def report(kind):
    if kind not in ("daily", "weekly", "monthly"):
        raise AppError("notfound", 404)
    anchor = acc.parse_ymd(request.args["date"]) if request.args.get("date") else None
    rng = acc.make_range(kind, anchor=anchor)
    return jsonify(reports.build(db(), g.vid, rng, request.args.get("include_purchases") == "1"))


if __name__ == "__main__":
    ok, message = database.test_connection()
    print(("[OK] " if ok else "[ERROR] ") + message)
    if ok:
        database.init_indexes()
        print("[OK] Indexes ready")
    for name in config.missing_settings():
        print(f"[WARN] {name} is not configured in .env")
    if config.SECRET_KEY_GENERATED:
        print("[WARN] FLASK_SECRET_KEY not set: using a temporary key (everyone is logged out on restart).")
    app.run(debug=config.DEBUG, port=config.PORT)
