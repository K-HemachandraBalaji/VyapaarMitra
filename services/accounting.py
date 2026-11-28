"""All money maths lives here, in Python, using integer paise. Gemini never touches these numbers."""
import difflib
import secrets
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from collections import namedtuple

from pymongo.errors import DuplicateKeyError

from services.errors import AppError
from services.validators import clean_text, norm_key

IST = timezone(timedelta(hours=5, minutes=30))   # India has no daylight saving
SALE_TYPES = ("cash_sale", "upi_sale", "credit_sale")
ALL_TYPES = SALE_TYPES + ("expense", "purchase", "credit_repayment")
MAX_PAISE = 10_000_000_000                         # Rs 10 crore sanity limit


# ---------- money ----------
def to_paise(value, allow_zero=False):
    if value is None or isinstance(value, bool):
        raise AppError("amount")
    try:
        d = Decimal(str(value).replace(",", "").replace("₹", "").strip())
    except InvalidOperation:
        raise AppError("amount")
    if not d.is_finite():
        raise AppError("amount")
    p = int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if p < 0 or (p == 0 and not allow_zero) or p > MAX_PAISE:
        raise AppError("amount")
    return p


def _indian(n):
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail, parts = s[:-3], s[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def fmt_inr(paise):
    neg = paise < 0
    rupees, ps = divmod(abs(int(paise)), 100)
    s = "₹" + _indian(rupees) + (f".{ps:02d}" if ps else "")
    return "-" + s if neg else s


def fmt_rs(paise):
    """PDF-safe (standard PDF fonts have no rupee glyph)."""
    return fmt_inr(paise).replace("₹", "Rs. ")


def plain_amount(paise):
    r, p = divmod(abs(int(paise)), 100)
    return f"{'-' if paise < 0 else ''}{r}.{p:02d}"


# ---------- dates ----------
def now_utc():
    return datetime.now(timezone.utc)


def to_ist(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


def today_ist():
    return to_ist(now_utc()).date()


def day_start_utc(d):
    return datetime(d.year, d.month, d.day, tzinfo=IST).astimezone(timezone.utc)


def parse_ymd(s):
    try:
        return datetime.strptime(str(s), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise AppError("invalid")


Range = namedtuple("Range", "kind start end start_utc end_utc")


def make_range(kind, anchor=None, start=None, end=None):
    today = anchor or today_ist()
    if kind in ("today", "daily"):
        s = e = today
    elif kind == "yesterday":
        s = e = today - timedelta(days=1)
    elif kind in ("week", "weekly"):
        s = today - timedelta(days=today.weekday())
        e = s + timedelta(days=6)
    elif kind in ("month", "monthly"):
        s = today.replace(day=1)
        e = (s.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    elif kind == "all":
        s, e = date(2000, 1, 1), today_ist()
    elif kind == "custom":
        s, e = parse_ymd(start), parse_ymd(end)
        if e < s or (e - s).days > 366:
            raise AppError("invalid")
    else:
        raise AppError("invalid")
    return Range(kind, s, e, day_start_utc(s), day_start_utc(e + timedelta(days=1)))


# ---------- ids / audit ----------
def new_txn_id():
    return f"TXN-{today_ist():%Y%m%d}-{secrets.token_hex(3).upper()}"


def audit(db, vendor_id, txn_id, action, old, new):
    db.audit_logs.insert_one({"vendor_id": vendor_id, "transaction_id": txn_id, "action": action,
                              "old_values": old, "new_values": new, "created_at": now_utc()})


# ---------- customers ----------
def find_customer(db, vendor_id, name, latin=None, fuzzy=False):
    """Returns (customer, 'exact'|'similar'|None). Only this vendor's customers are searched."""
    keys = {k for k in (norm_key(name), norm_key(latin) if latin else "") if k}
    if not keys:
        return None, None
    custs = list(db.customers.find({"vendor_id": vendor_id}))
    for c in custs:
        if c.get("name_key") in keys or (c.get("name_latin_key") and c["name_latin_key"] in keys):
            return c, "exact"
    if not fuzzy:
        return None, None
    def one_word_match(k, ck):
        kw, cw = k.split(" "), ck.split(" ") if ck else [""]
        return bool(ck) and ((len(kw) == 1 and kw[0] == cw[0]) or (len(cw) == 1 and cw[0] == kw[0]))

    first_word = [c for c in custs if any(
        one_word_match(k, ck) for k in keys for ck in (c.get("name_key", ""), c.get("name_latin_key") or ""))]
    if len(first_word) == 1:
        return first_word[0], "similar"
    best, best_ratio = None, 0.0
    for c in custs:
        for ck in (c.get("name_key", ""), c.get("name_latin_key") or ""):
            for k in keys:
                r = difflib.SequenceMatcher(None, ck, k).ratio() if ck else 0
                if r > best_ratio:
                    best, best_ratio = c, r
    return (best, "similar") if best and best_ratio >= 0.82 else (None, None)


def create_customer(db, vendor_id, name, latin=None, mobile=None):
    name = clean_text(name, 60)
    if len(name) < 1:
        raise AppError("name")
    doc = {"vendor_id": vendor_id, "name": name, "name_key": norm_key(name),
           "name_latin": clean_text(latin, 60) if latin else None,
           "name_latin_key": norm_key(latin) if latin else None,
           "mobile": mobile, "created_at": now_utc()}
    try:
        db.customers.insert_one(doc)
        return doc, True
    except DuplicateKeyError:
        return db.customers.find_one({"vendor_id": vendor_id, "name_key": doc["name_key"]}), False


# ---------- transactions ----------
def fetch_txns(db, vendor_id, start=None, end=None, types=None, customer_id=None, status="confirmed",
               limit=0, has_customer=False, created_since=None):
    q = {"vendor_id": vendor_id}
    if start and end:
        q["date"] = {"$gte": start, "$lt": end}
    if types:
        q["transaction_type"] = {"$in": list(types)}
    if customer_id is not None:
        q["customer_id"] = customer_id
    elif has_customer:
        q["customer_id"] = {"$ne": None}
    if status:
        q["status"] = status
    if created_since:
        q["created_at"] = {"$gte": created_since}
    cur = db.transactions.find(q).sort("date", -1)
    if limit:
        cur = cur.limit(limit)
    return list(cur)


def credit_part(t):
    return t["amount_paise"] - t["amount_received_paise"] if t["transaction_type"] == "credit_sale" else 0


def ser_txn(t):
    d = to_ist(t["date"])
    cp = credit_part(t)
    return {
        "id": t["transaction_id"], "type": t["transaction_type"],
        "amount_paise": t["amount_paise"], "amount": fmt_inr(t["amount_paise"]),
        "received": fmt_inr(t["amount_received_paise"]), "credit": fmt_inr(cp), "credit_paise": cp,
        "customer_id": str(t["customer_id"]) if t.get("customer_id") else None,
        "customer_name": t.get("customer_name"), "payment_method": t["payment_method"],
        "received_method": t.get("received_method"), "description": t.get("description") or "",
        "date": d.isoformat(), "date_display": d.strftime("%d %b %Y, %I:%M %p"),
        "status": t["status"], "source": t.get("source", ""),
    }


def validate_txn(d):
    """Final invariant check before any financial write."""
    ty, a, r = d["type"], d["amount_paise"], d["received_paise"]
    if ty not in ALL_TYPES or not isinstance(a, int) or not isinstance(r, int) or a <= 0 or a > MAX_PAISE:
        raise AppError("invalid")
    if ty == "cash_sale":
        ok = r == a and d["payment_method"] == "cash"
    elif ty == "upi_sale":
        ok = r == a and d["payment_method"] == "upi"
    elif ty == "credit_sale":
        ok = d["payment_method"] == "credit" and 0 <= r < a and d.get("customer_id") is not None and \
            (r == 0 or d.get("received_method") in ("cash", "upi"))
    elif ty == "credit_repayment":
        ok = r == a and d["payment_method"] in ("cash", "upi") and d.get("customer_id") is not None
    else:  # expense / purchase
        ok = r == 0 and d["payment_method"] in ("cash", "upi")
    if not ok:
        raise AppError("invalid")


def create_transaction(db, vendor_id, d, idem=None, source="voice"):
    """Insert a CONFIRMED transaction. Returns (doc, was_duplicate)."""
    validate_txn(d)
    now = now_utc()
    txn = {
        "transaction_id": new_txn_id(), "vendor_id": vendor_id, "customer_id": d.get("customer_id"),
        "customer_name": d.get("customer_name"), "transaction_type": d["type"],
        "amount_paise": d["amount_paise"], "amount_received_paise": d["received_paise"],
        "payment_method": d["payment_method"], "received_method": d.get("received_method"),
        "description": clean_text(d.get("description"), 120), "date": d["date"], "created_at": now,
        "status": "confirmed", "source": source,
    }
    if idem:
        txn["idempotency_key"] = idem
    try:
        db.transactions.insert_one(txn)
    except DuplicateKeyError:
        if idem:
            existing = db.transactions.find_one({"vendor_id": vendor_id, "idempotency_key": idem})
            if existing:
                return existing, True
        raise
    audit(db, vendor_id, txn["transaction_id"], "create", None,
          {k: (str(v) if k in ("customer_id", "date") else v) for k, v in txn.items()
           if k not in ("_id", "vendor_id", "created_at")})
    return txn, False


def reverse_transaction(db, vendor_id, txn_id, reason):
    old = db.transactions.find_one({"transaction_id": txn_id, "vendor_id": vendor_id})
    if not old:
        raise AppError("notfound", 404)
    if old["status"] != "confirmed":
        raise AppError("already_reversed", 409)
    now = now_utc()
    reason = clean_text(reason, 120)
    res = db.transactions.update_one(
        {"transaction_id": txn_id, "vendor_id": vendor_id, "status": "confirmed"},
        {"$set": {"status": "reversed", "reversed_at": now, "reversal_reason": reason}})
    if res.matched_count != 1:
        raise AppError("already_reversed", 409)
    audit(db, vendor_id, txn_id, "reverse", {"status": "confirmed"}, {"status": "reversed", "reason": reason})
    return db.transactions.find_one({"transaction_id": txn_id, "vendor_id": vendor_id})


def find_recent_duplicate(db, vendor_id, ttype, amount_paise, customer_id, minutes=10):
    since = now_utc() - timedelta(minutes=minutes)
    for t in fetch_txns(db, vendor_id, types=[ttype], created_since=since, limit=20):
        if t["amount_paise"] == amount_paise and t.get("customer_id") == customer_id:
            return True
    return False


# ---------- summaries (pure functions) ----------
def compute_summary(txns, include_purchases=False):
    s = dict(sales=0, cash_received=0, upi_received=0, credit_given=0, repayments=0, expenses=0,
             purchases=0, count=0, cash_sales=0, upi_sales=0)
    for t in txns:
        if t["status"] != "confirmed":
            continue
        a, r, ty = t["amount_paise"], t["amount_received_paise"], t["transaction_type"]
        s["count"] += 1
        if ty == "cash_sale":
            s["sales"] += a; s["cash_received"] += a; s["cash_sales"] += a
        elif ty == "upi_sale":
            s["sales"] += a; s["upi_received"] += a; s["upi_sales"] += a
        elif ty == "credit_sale":
            s["sales"] += a; s["credit_given"] += a - r
            if t.get("received_method") == "upi":
                s["upi_received"] += r
            else:
                s["cash_received"] += r
        elif ty == "credit_repayment":
            s["repayments"] += a
            if t["payment_method"] == "upi":
                s["upi_received"] += a
            else:
                s["cash_received"] += a
        elif ty == "expense":
            s["expenses"] += a
        elif ty == "purchase":
            s["purchases"] += a
    s["profit"] = s["sales"] - s["expenses"] - (s["purchases"] if include_purchases else 0)
    s["total_received"] = s["cash_received"] + s["upi_received"]
    return s


SUMMARY_MONEY_KEYS = ("sales", "cash_received", "upi_received", "credit_given", "repayments", "expenses",
                      "purchases", "profit", "total_received", "cash_sales", "upi_sales")


def summary_view(s):
    v = dict(s)
    for k in SUMMARY_MONEY_KEYS:
        v[k + "_fmt"] = fmt_inr(s[k])
    return v


def balances_from(txns):
    """customer_id -> totals, computed from the underlying transactions (nothing is stored/overwritten)."""
    out = {}
    for t in txns:
        cid = t.get("customer_id")
        if not cid or t["status"] != "confirmed":
            continue
        b = out.setdefault(cid, dict(sales=0, credit=0, paid_at_sale=0, repaid=0, balance=0))
        ty = t["transaction_type"]
        if ty in SALE_TYPES:
            b["sales"] += t["amount_paise"]
            b["paid_at_sale"] += t["amount_received_paise"] if ty == "credit_sale" else 0
            if ty == "credit_sale":
                b["credit"] += credit_part(t)
                b["balance"] += credit_part(t)
        elif ty == "credit_repayment":
            b["repaid"] += t["amount_paise"]
            b["balance"] -= t["amount_paise"]
    return out


def outstanding_total(balances):
    return sum(b["balance"] for b in balances.values() if b["balance"] > 0)


def daily_series(txns, start, end):
    days, d = [], start
    while d <= end:
        days.append(d)
        d += timedelta(days=1)
    sales = {x: 0 for x in days}
    exp = {x: 0 for x in days}
    for t in txns:
        if t["status"] != "confirmed":
            continue
        day = to_ist(t["date"]).date()
        if day not in sales:
            continue
        if t["transaction_type"] in SALE_TYPES:
            sales[day] += t["amount_paise"]
        elif t["transaction_type"] == "expense":
            exp[day] += t["amount_paise"]
    return {"labels": [x.strftime("%d %b") for x in days],
            "sales": [sales[x] / 100 for x in days], "expenses": [exp[x] / 100 for x in days]}


def ledger_rows(txns, include_reversed=True):
    """Oldest->newest running balance for one customer; returns newest-first rows."""
    rows, running = [], 0
    for t in sorted(txns, key=lambda x: x["date"]):
        counted = t["status"] == "confirmed"
        ty = t["transaction_type"]
        delta = credit_part(t) if ty == "credit_sale" else (-t["amount_paise"] if ty == "credit_repayment" else 0)
        if counted:
            running += delta
        if counted or include_reversed:
            r = ser_txn(t)
            r["delta_paise"] = delta
            r["running"] = fmt_inr(running)
            r["running_paise"] = running
            rows.append(r)
    return list(reversed(rows))
