"""Turns a transcript into (a) a confirmation draft, (b) a computed answer, or (c) a follow-up question.

Gemini only extracts fields. Python validates them, does every calculation, and nothing is saved
until the vendor confirms the draft (see confirm_draft)."""
import uuid
from datetime import timedelta

from services import accounting as acc, gemini
from services.errors import AppError
from services.validators import clean_text

TX_INTENTS = {"sale", "cash_sale", "upi_sale", "credit_sale", "expense", "purchase", "credit_repayment"}
QUERY_INTENTS = {"query_sales", "query_expenses", "query_purchases", "query_profit", "query_received",
                 "query_credit_pending", "query_customer_balance", "query_recent", "query_summary"}
PERIODS = {"today", "yesterday", "week", "month", "all"}
FIELDS = ("intent", "customer_name", "customer_name_latin", "amount", "amount_received", "payment_method",
          "received_method", "description", "date", "period", "receipt_gst", "receipt_amount")


def sanitize(raw):
    """Keep only known fields with safe types. Used for Gemini output AND for client-returned context."""
    out = {}
    if not isinstance(raw, dict):
        return out
    for k in FIELDS:
        v = raw.get(k)
        if v is None or v == "":
            continue
        if k in ("amount", "amount_received", "receipt_amount"):
            if (isinstance(v, (int, float)) and not isinstance(v, bool)) or (isinstance(v, str) and len(v) <= 20):
                out[k] = v
        elif k == "receipt_gst":
            out[k] = bool(v)
        elif k == "intent":
            out[k] = v if v in gemini.INTENTS else "unclear"
        elif k == "payment_method":
            if str(v).lower() in ("cash", "upi", "credit"):
                out[k] = str(v).lower()
        elif k == "received_method":
            if str(v).lower() in ("cash", "upi"):
                out[k] = str(v).lower()
        elif k == "period":
            if v in PERIODS:
                out[k] = v
        elif k == "date":
            try:
                acc.parse_ymd(v)
                out[k] = str(v)
            except AppError:
                pass
        else:
            out[k] = clean_text(v, 120)
    return out


def _clarify(key, ex, **params):
    return {"status": "clarify", "key": key, "params": params, "context": sanitize(ex)}


def _answer(key, **params):
    return {"status": "answer", "key": key, "params": params}


def outstanding(db, vid):
    return acc.balances_from(acc.fetch_txns(db, vid, types=("credit_sale", "credit_repayment"), has_customer=True))


def handle(db, vendor, text, context=None):
    vid, lang = vendor["_id"], vendor.get("language", "en")
    text = clean_text(text, 500)
    if not text:
        raise AppError("stt_empty")
    ctx = sanitize(context)
    names = [c["name"] for c in db.customers.find({"vendor_id": vid}).limit(60)]
    raw = gemini.extract(text, lang, acc.today_ist().isoformat(), ctx or None, names)
    ex = sanitize(raw)
    ex.setdefault("intent", "unclear")
    if ctx.get("intent") in TX_INTENTS and ex["intent"] in ("unclear", ctx["intent"]):
        for k, v in ctx.items():
            ex.setdefault(k, v)
        ex["intent"] = ctx["intent"]
    intent = ex["intent"]

    if intent == "out_of_scope":
        return {"status": "refused"}
    if intent == "unclear":
        q = clean_text(raw.get("clarification_question"), 200) if isinstance(raw, dict) else ""
        res = _clarify("unclear", ctx)
        if q:
            res["question"] = q
        return res
    if intent in TX_INTENTS:
        return build_draft(db, vendor, ex, text)
    if intent in QUERY_INTENTS:
        return answer_query(db, vendor, ex)
    if intent == "generate_receipt":
        return receipt_request(db, vendor, ex)
    if intent == "business_advice":
        return advice(db, vendor, text)
    return {"status": "refused"}


# ---------------- drafts (nothing is saved here) ----------------
def build_draft(db, vendor, ex, text):
    vid = vendor["_id"]
    intent = ex["intent"]
    if ex.get("amount") is None:
        return _clarify("ask_amount", ex)
    try:
        amt = acc.to_paise(ex["amount"])
    except AppError:
        ex.pop("amount", None)
        return _clarify("ask_amount", ex)

    method, rm = ex.get("payment_method"), ex.get("received_method")
    if intent in ("sale", "cash_sale", "upi_sale") and method == "credit":
        intent = ex["intent"] = "credit_sale"
    name = clean_text(ex.get("customer_name"), 60)
    latin = ex.get("customer_name_latin")
    if intent in ("credit_sale", "credit_repayment") and not name:
        return _clarify("ask_customer", ex)
    cust, match = (acc.find_customer(db, vid, name, latin, fuzzy=True) if name else (None, None))
    if intent == "credit_repayment" and not cust:
        ex.pop("customer_name", None)
        ex.pop("customer_name_latin", None)
        return _clarify("cust_not_found", ex, name=name)

    assumed, rec, rm_out = False, 0, None
    if intent in ("sale", "cash_sale", "upi_sale"):
        ttype = "upi_sale" if (intent == "upi_sale" or method == "upi") else "cash_sale"
        assumed = intent == "sale" and method not in ("cash", "upi")
        pm, rec = ("upi" if ttype == "upi_sale" else "cash"), amt
    elif intent == "credit_sale":
        try:
            rec = acc.to_paise(ex.get("amount_received") or 0, allow_zero=True)
        except AppError:
            ex.pop("amount_received", None)
            return _clarify("ask_amount", ex)
        if rec > amt:
            ex.pop("amount_received", None)
            return _clarify("received_more", ex)
        if rec == amt:                       # paid in full: this is an ordinary sale
            ttype = "upi_sale" if rm == "upi" else "cash_sale"
            assumed = rm not in ("cash", "upi")
            pm = "upi" if ttype == "upi_sale" else "cash"
        else:
            ttype, pm = "credit_sale", "credit"
            rm_out = (rm if rm in ("cash", "upi") else "cash") if rec > 0 else None
            assumed = rec > 0 and rm not in ("cash", "upi")
    elif intent == "credit_repayment":
        ttype, rec = "credit_repayment", amt
        m = method if method in ("cash", "upi") else (rm if rm in ("cash", "upi") else None)
        pm, assumed = m or "cash", m is None
    else:                                    # expense / purchase
        ttype = intent
        m = method if method in ("cash", "upi") else None
        pm, assumed = m or "cash", m is None

    dt = acc.now_utc()
    if ex.get("date"):
        d = acc.parse_ymd(ex["date"])
        today = acc.today_ist()
        if d > today:
            raise AppError("future")
        if (today - d).days > 366:
            raise AppError("invalid")
        if d < today:
            dt = acc.day_start_utc(d) + timedelta(hours=12)

    cust_id = cust["_id"] if cust else None
    warnings = []
    if cust and match == "similar":
        warnings.append({"code": "similar", "params": {"name": cust["name"], "heard": name}})
    if ttype == "credit_repayment":
        bal = acc.balances_from(acc.fetch_txns(db, vid, customer_id=cust_id)).get(cust_id, {"balance": 0})["balance"]
        if amt > bal:
            warnings.append({"code": "overpay", "params": {"balance": acc.fmt_inr(max(bal, 0))}})
    if acc.find_recent_duplicate(db, vid, ttype, amt, cust_id):
        warnings.append({"code": "duplicate", "params": {}})
    new_customer = bool(name and not cust and ttype == "credit_sale")
    if new_customer:
        warnings.append({"code": "new_customer", "params": {"name": name}})

    payload = {
        "type": ttype, "amount_paise": amt, "received_paise": rec, "payment_method": pm, "received_method": rm_out,
        "description": clean_text(ex.get("description"), 120), "date": dt, "customer_id": cust_id,
        "customer_name": cust["name"] if cust else (name or None), "customer_latin": latin,
        "new_customer": new_customer, "method_assumed": assumed, "source": "voice",
    }
    draft_id = uuid.uuid4().hex
    db.drafts.insert_one({"draft_id": draft_id, "vendor_id": vid, "payload": payload, "created_at": acc.now_utc()})
    return {"status": "confirm", "draft_id": draft_id, "draft": _draft_view(payload, warnings, text)}


def _draft_view(p, warnings, text):
    ty = p["type"]
    return {
        "type": ty, "amount": acc.fmt_inr(p["amount_paise"]), "received": acc.fmt_inr(p["received_paise"]),
        "credit": acc.fmt_inr(p["amount_paise"] - p["received_paise"]) if ty == "credit_sale" else None,
        "customer": p.get("customer_name"),
        "customer_status": "new" if p["new_customer"] else ("existing" if p.get("customer_id") else None),
        "description": p.get("description") or "",
        "method": p["received_method"] if ty == "credit_sale" else p["payment_method"],
        "method_assumed": p["method_assumed"],
        "can_change_method": ty != "credit_sale" or p["received_paise"] > 0,
        "date": acc.to_ist(p["date"]).strftime("%d %b %Y"), "warnings": warnings, "transcript": text,
    }


def cancel_draft(db, vendor, draft_id):
    db.drafts.delete_one({"draft_id": clean_text(draft_id, 64), "vendor_id": vendor["_id"]})


def _saved(db, vid, txn, already):
    bal = None
    if txn.get("customer_id"):
        b = acc.balances_from(acc.fetch_txns(db, vid, customer_id=txn["customer_id"])).get(txn["customer_id"])
        bal = acc.fmt_inr(b["balance"]) if b else acc.fmt_inr(0)
    return {"status": "saved", "already": already, "transaction": acc.ser_txn(txn), "balance": bal}


def confirm_draft(db, vendor, draft_id, method=None):
    """The ONLY path that turns an assistant draft into a financial record."""
    vid = vendor["_id"]
    draft_id = clean_text(draft_id, 64)
    d = db.drafts.find_one({"draft_id": draft_id, "vendor_id": vid})
    if not d:
        existing = db.transactions.find_one({"vendor_id": vid, "idempotency_key": draft_id})
        if existing:                           # double tap / retry: return the original, never a second copy
            return _saved(db, vid, existing, True)
        raise AppError("draft", 404)
    p = dict(d["payload"])
    if method in ("cash", "upi"):
        if p["type"] in ("cash_sale", "upi_sale"):
            p["type"], p["payment_method"] = f"{method}_sale", method
        elif p["type"] == "credit_sale":
            if p["received_paise"] > 0:
                p["received_method"] = method
        else:
            p["payment_method"] = method
    cid, cname = p.get("customer_id"), p.get("customer_name")
    if cid:
        c = db.customers.find_one({"_id": cid, "vendor_id": vid})
        if not c:
            raise AppError("notfound", 404)
    elif p.get("new_customer"):
        c, _ = acc.create_customer(db, vid, cname, p.get("customer_latin"))
        cid, cname = c["_id"], c["name"]
    txn, dup = acc.create_transaction(db, vid, {
        "type": p["type"], "amount_paise": p["amount_paise"], "received_paise": p["received_paise"],
        "payment_method": p["payment_method"], "received_method": p.get("received_method"),
        "description": p.get("description"), "date": p["date"], "customer_id": cid, "customer_name": cname,
    }, idem=draft_id, source=p.get("source", "voice"))
    db.drafts.delete_one({"draft_id": draft_id, "vendor_id": vid})
    return _saved(db, vid, txn, dup)


# ---------------- answers (all numbers computed in Python) ----------------
def answer_query(db, vendor, ex):
    vid, intent = vendor["_id"], ex["intent"]
    if intent == "query_credit_pending":
        bals = {k: v for k, v in outstanding(db, vid).items() if v["balance"] > 0}
        if not bals:
            return _answer("ans_none_owe")
        names = {c["_id"]: c["name"] for c in db.customers.find({"vendor_id": vid})}
        items = sorted(({"name": names.get(k, "?"), "amount": acc.fmt_inr(v["balance"]), "paise": v["balance"]}
                        for k, v in bals.items()), key=lambda i: -i["paise"])[:10]
        res = _answer("ans_pending", total=acc.fmt_inr(sum(v["balance"] for v in bals.values())), count=len(bals))
        res["items"] = items
        return res
    if intent == "query_customer_balance":
        name = clean_text(ex.get("customer_name"), 60)
        if not name:
            return _clarify("ask_customer", ex)
        c, _ = acc.find_customer(db, vid, name, ex.get("customer_name_latin"), fuzzy=True)
        if not c:
            return _answer("cust_not_found", name=name)
        bal = acc.balances_from(acc.fetch_txns(db, vid, customer_id=c["_id"])).get(c["_id"], {"balance": 0})["balance"]
        return _answer("ans_cust_bal" if bal > 0 else "ans_cust_clear", name=c["name"], amount=acc.fmt_inr(bal))
    if intent == "query_recent":
        txns = acc.fetch_txns(db, vid, limit=5)
        if not txns:
            return _answer("ans_recent_none")
        res = _answer("ans_recent")
        res["transactions"] = [acc.ser_txn(t) for t in txns]
        return res

    period = ex.get("period") or "today"
    rng = acc.make_range(period)
    s = acc.compute_summary(acc.fetch_txns(db, vid, rng.start_utc, rng.end_utc))
    f = acc.fmt_inr
    if intent == "query_sales":
        return _answer("ans_sales", period=period, amount=f(s["sales"]))
    if intent == "query_expenses":
        return _answer("ans_expenses", period=period, amount=f(s["expenses"]))
    if intent == "query_purchases":
        return _answer("ans_purchases", period=period, amount=f(s["purchases"]))
    if intent == "query_profit":
        return _answer("ans_profit", period=period, profit=f(s["profit"]), sales=f(s["sales"]), expenses=f(s["expenses"]))
    if intent == "query_received":
        return _answer("ans_received", period=period, cash=f(s["cash_received"]), upi=f(s["upi_received"]),
                       total=f(s["total_received"]))
    pend = acc.outstanding_total(outstanding(db, vid))
    return _answer("ans_summary", period=period, sales=f(s["sales"]), received=f(s["total_received"]),
                   expenses=f(s["expenses"]), profit=f(s["profit"]), pending=f(pend))


def advice(db, vendor, question):
    vid = vendor["_id"]
    f = acc.fmt_inr
    facts = {}
    for k in ("today", "week", "month"):
        r = acc.make_range(k)
        s = acc.compute_summary(acc.fetch_txns(db, vid, r.start_utc, r.end_utc))
        facts[k] = {"sales": f(s["sales"]), "expenses": f(s["expenses"]), "estimated_profit": f(s["profit"]),
                    "received": f(s["total_received"]), "credit_given": f(s["credit_given"])}
    bals = outstanding(db, vid)
    facts["outstanding_credit_total"] = f(acc.outstanding_total(bals))
    facts["customers_owing"] = sum(1 for b in bals.values() if b["balance"] > 0)
    text = gemini.advise(question, facts, vendor.get("language", "en"))
    if not text or text == "REFUSE":
        return {"status": "refused"}
    return {"status": "answer", "key": None, "text": clean_text(text, 600)}


def receipt_request(db, vendor, ex):
    from services import receipt
    vid = vendor["_id"]
    txns = acc.fetch_txns(db, vid, types=acc.SALE_TYPES + ("credit_repayment",), limit=300)
    name = clean_text(ex.get("customer_name"), 60)
    if name:
        c, _ = acc.find_customer(db, vid, name, ex.get("customer_name_latin"), fuzzy=True)
        if not c:
            return _answer("cust_not_found", name=name)
        txns = [t for t in txns if t.get("customer_id") == c["_id"]]
    if ex.get("receipt_amount") is not None:
        try:
            p = acc.to_paise(ex["receipt_amount"])
            txns = [t for t in txns if t["amount_paise"] == p]
        except AppError:
            pass
    if not txns:
        return _answer("no_txn_found")
    t = txns[0]
    if ex.get("receipt_gst"):
        if t["transaction_type"] not in acc.SALE_TYPES:
            return _answer("gst_sales_only")
        return {"status": "need_gst_details", "transaction_id": t["transaction_id"],
                "missing": receipt.gst_missing(vendor, {})}
    rec = receipt.create_receipt(db, vendor, t, "normal")
    return {"status": "receipt", "receipt_id": rec["receipt_id"], "transaction_id": t["transaction_id"],
            "url": f"/api/receipts/{rec['receipt_id']}/pdf"}
