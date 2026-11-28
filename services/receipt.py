"""Normal receipts, conditional GST tax invoices and customer statements (PDF via ReportLab).

A normal receipt is NEVER labelled as a GST invoice. A GST invoice is produced only when the vendor
asks for it AND supplies the details (nothing is guessed: no rates, HSN/SAC or place of supply)."""
import io
import os
import secrets
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from xml.sax.saxutils import escape

from pymongo import ReturnDocument
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from services import accounting as acc
from services.errors import AppError
from services.validators import STATE_CODES, valid_gstin, clean_text

GREEN = colors.HexColor("#1b7f46")
CHAR = colors.HexColor("#1f2623")
TYPE_LABEL = {"cash_sale": "Cash sale", "upi_sale": "UPI sale", "credit_sale": "Credit sale", "expense": "Expense",
              "purchase": "Purchase", "credit_repayment": "Repayment"}
_fonts = None


def _font_dirs():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [os.path.join(here, "fonts"),                                              # your own fonts folder (see README note)
            os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
            "/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype/freefont"]


# (regular, bold) file stems, matched case-insensitively with .ttf/.otf/.ttc. Nirmala UI covers Latin + Devanagari + Telugu.
_FONT_STEMS = [("regular", "bold"), ("nirmala", "nirmalab"), ("nirmalaui", "nirmalauib"),
               ("notosans-regular", "notosans-bold"), ("freeserif", "freeserifbold")]


def _find_font():
    for d in _font_dirs():
        if not os.path.isdir(d):
            continue
        files = {}
        for f in os.listdir(d):
            stem, ext = os.path.splitext(f.lower())
            if ext in (".ttf", ".otf", ".ttc"):
                files[stem] = os.path.join(d, f)
        for reg, bold in _FONT_STEMS:
            if reg in files:
                return files[reg], files.get(bold, files[reg])
    return None


def fonts():
    """A Unicode font is needed for Telugu/Hindi. Windows' Nirmala UI is used when found; otherwise Helvetica."""
    global _fonts
    if _fonts:
        return _fonts
    found = _find_font()
    if found:
        try:
            pdfmetrics.registerFont(TTFont("VM", found[0]))
            pdfmetrics.registerFont(TTFont("VM-B", found[1]))
            _fonts = ("VM", "VM-B")
            print("[RECEIPT] Using font file:", found[0])
            return _fonts
        except Exception as exc:
            print("[RECEIPT] Could not load font", found[0], "->", type(exc).__name__, exc)
    print("[RECEIPT] No Unicode font found in:", "; ".join(_font_dirs()))
    _fonts = ("Helvetica", "Helvetica-Bold")
    return _fonts


def pdf_name(name, latin=None):
    """Without a Unicode font, prefer the English spelling so names do not print as boxes."""
    if fonts()[0] == "VM":
        return name or latin or ""
    return latin or name or ""


# ---------------------------------------------------------------- receipt text in the vendor's language
LABELS = {
    "en": {
        "t_cash_sale": "Cash sale", "t_upi_sale": "UPI sale", "t_credit_sale": "Credit sale", "t_expense": "Expense",
        "t_purchase": "Purchase", "t_credit_repayment": "Repayment",
        "mobile": "Mobile", "upi": "UPI", "cash": "Cash", "gstin": "GSTIN", "cust_gstin": "Customer GSTIN",
        "tax_invoice": "TAX INVOICE", "receipt": "RECEIPT",
        "not_gst": "This is a payment receipt. It is not a GST tax invoice.",
        "receipt_no": "Receipt no.", "date": "Date", "txn_id": "Transaction ID", "type": "Type",
        "invoice_no": "Invoice no.", "pos": "Place of supply", "billed_to": "Billed to", "customer": "Customer",
        "description": "Description", "hsn": "HSN/SAC", "rate": "Rate", "taxable": "Taxable value", "amount": "Amount",
        "inv_total": "Invoice total", "desc_repay": "Payment received", "desc_sale": "Goods sold",
        "repay_m": "Repayment received ({m})", "outstanding_bal": "Customer's outstanding balance",
        "st_repay": "Repayment received", "received_now": "Received now ({m})",
        "outstanding_credit": "Outstanding credit (to be paid later)", "st_partly": "Partly paid",
        "st_unpaid": "Unpaid (credit)", "received_m": "Received ({m})", "st_paid": "Paid", "pay_status": "Payment status",
        "gst_note": "Tax rate, HSN/SAC and place of supply were supplied by the vendor and are not verified by "
                    "VyapaarMitra. Please confirm them with a qualified accountant.",
        "generated": "Generated by VyapaarMitra",
        "statement": "CUSTOMER STATEMENT", "statement_date": "Statement date: {d}", "col_details": "Details",
        "col_credit": "Credit given", "col_paid": "Paid", "col_balance": "Balance",
        "tot_purchases": "Total purchases", "tot_credit": "Total credit given", "tot_repaid": "Total repayments",
        "tot_outstanding": "Outstanding balance",
    },
    "hi": {
        "t_cash_sale": "नकद बिक्री", "t_upi_sale": "UPI बिक्री", "t_credit_sale": "उधार बिक्री", "t_expense": "खर्च",
        "t_purchase": "खरीद", "t_credit_repayment": "उधार वापसी",
        "mobile": "मोबाइल", "upi": "UPI", "cash": "नकद", "gstin": "GSTIN", "cust_gstin": "ग्राहक का GSTIN",
        "tax_invoice": "टैक्स इनवॉइस", "receipt": "रसीद",
        "not_gst": "यह भुगतान रसीद है। यह GST टैक्स इनवॉइस नहीं है।",
        "receipt_no": "रसीद संख्या", "date": "तारीख", "txn_id": "लेन-देन आईडी", "type": "प्रकार",
        "invoice_no": "इनवॉइस संख्या", "pos": "आपूर्ति का स्थान", "billed_to": "बिल किसके नाम", "customer": "ग्राहक",
        "description": "विवरण", "hsn": "HSN/SAC", "rate": "दर", "taxable": "कर योग्य मूल्य", "amount": "रकम",
        "inv_total": "इनवॉइस कुल", "desc_repay": "प्राप्त भुगतान", "desc_sale": "बेचा गया सामान",
        "repay_m": "उधार वापसी मिली ({m})", "outstanding_bal": "ग्राहक का बकाया",
        "st_repay": "उधार वापसी मिली", "received_now": "अभी मिला ({m})",
        "outstanding_credit": "बकाया उधार (बाद में चुकाना है)", "st_partly": "आंशिक भुगतान",
        "st_unpaid": "भुगतान बाकी (उधार)", "received_m": "मिला ({m})", "st_paid": "भुगतान हो गया",
        "pay_status": "भुगतान की स्थिति",
        "gst_note": "कर दर, HSN/SAC और आपूर्ति का स्थान विक्रेता ने दिए हैं और VyapaarMitra ने इनकी जाँच नहीं की है। "
                    "कृपया किसी योग्य अकाउंटेंट से पुष्टि करें।",
        "generated": "VyapaarMitra द्वारा बनाया गया",
        "statement": "ग्राहक स्टेटमेंट", "statement_date": "स्टेटमेंट की तारीख: {d}", "col_details": "विवरण",
        "col_credit": "उधार दिया", "col_paid": "चुकाया", "col_balance": "बाकी",
        "tot_purchases": "कुल खरीदारी", "tot_credit": "कुल उधार दिया", "tot_repaid": "कुल वापसी",
        "tot_outstanding": "कुल बकाया",
    },
    "te": {
        "t_cash_sale": "నగదు అమ్మకం", "t_upi_sale": "UPI అమ్మకం", "t_credit_sale": "ఉద్దెర అమ్మకం", "t_expense": "ఖర్చు",
        "t_purchase": "కొనుగోలు", "t_credit_repayment": "ఉద్దెర చెల్లింపు",
        "mobile": "మొబైల్", "upi": "UPI", "cash": "నగదు", "gstin": "GSTIN", "cust_gstin": "కస్టమర్ GSTIN",
        "tax_invoice": "పన్ను ఇన్వాయిస్", "receipt": "రసీదు",
        "not_gst": "ఇది చెల్లింపు రసీదు. ఇది GST పన్ను ఇన్వాయిస్ కాదు.",
        "receipt_no": "రసీదు సంఖ్య", "date": "తేదీ", "txn_id": "లావాదేవీ ID", "type": "రకం",
        "invoice_no": "ఇన్వాయిస్ సంఖ్య", "pos": "సరఫరా స్థలం", "billed_to": "ఎవరికి బిల్లు", "customer": "కస్టమర్",
        "description": "వివరణ", "hsn": "HSN/SAC", "rate": "రేటు", "taxable": "పన్ను విధించదగిన విలువ", "amount": "మొత్తం",
        "inv_total": "ఇన్వాయిస్ మొత్తం", "desc_repay": "అందిన చెల్లింపు", "desc_sale": "అమ్మిన వస్తువులు",
        "repay_m": "ఉద్దెర చెల్లింపు అందింది ({m})", "outstanding_bal": "కస్టమర్ బాకీ",
        "st_repay": "ఉద్దెర చెల్లింపు అందింది", "received_now": "ఇప్పుడు అందింది ({m})",
        "outstanding_credit": "బాకీ ఉద్దెర (తర్వాత చెల్లించాలి)", "st_partly": "పాక్షికంగా చెల్లించారు",
        "st_unpaid": "చెల్లించలేదు (ఉద్దెర)", "received_m": "అందింది ({m})", "st_paid": "చెల్లించారు",
        "pay_status": "చెల్లింపు స్థితి",
        "gst_note": "పన్ను రేటు, HSN/SAC, సరఫరా స్థలం వ్యాపారి ఇచ్చినవి; VyapaarMitra వీటిని ధృవీకరించలేదు. "
                    "దయచేసి అర్హత గల అకౌంటెంట్‌తో నిర్ధారించుకోండి.",
        "generated": "VyapaarMitra ద్వారా రూపొందించబడింది",
        "statement": "కస్టమర్ స్టేట్‌మెంట్", "statement_date": "స్టేట్‌మెంట్ తేదీ: {d}", "col_details": "వివరాలు",
        "col_credit": "ఇచ్చిన ఉద్దెర", "col_paid": "చెల్లింపు", "col_balance": "బాకీ",
        "tot_purchases": "మొత్తం కొనుగోళ్లు", "tot_credit": "మొత్తం ఇచ్చిన ఉద్దెర", "tot_repaid": "మొత్తం తిరిగి చెల్లింపులు",
        "tot_outstanding": "మొత్తం బాకీ",
    },
}


def _lang(vendor):
    """The receipt follows the vendor's chosen app language. Without a Unicode font (Windows Nirmala UI) Hindi/Telugu
    would print as empty boxes, so we fall back to English instead of producing a broken PDF."""
    lang = (vendor or {}).get("language", "en")
    if lang not in LABELS:
        return "en"
    if lang != "en" and fonts()[0] == "Helvetica":
        print("[RECEIPT] No Unicode font found for", lang, "- printing the receipt in English.")
        return "en"
    return lang


def T(lang, key, **kw):
    s = LABELS.get(lang, LABELS["en"]).get(key) or LABELS["en"][key]
    return s.format(**kw) if kw else s


def fmt_dt(d, lang, with_time=True):
    if lang == "en":
        return d.strftime("%d %b %Y, %I:%M %p" if with_time else "%d %b %Y")
    return d.strftime("%d-%m-%Y, %H:%M" if with_time else "%d-%m-%Y")  # numeric: avoids English month names


def styles():
    r, b = fonts()
    return {
        "h1": ParagraphStyle("h1", fontName=b, fontSize=18, leading=22, textColor=CHAR),
        "h2": ParagraphStyle("h2", fontName=b, fontSize=13, leading=17, textColor=GREEN),
        "n": ParagraphStyle("n", fontName=r, fontSize=10, leading=14, textColor=CHAR),
        "s": ParagraphStyle("s", fontName=r, fontSize=8.5, leading=12, textColor=colors.HexColor("#555555")),
        "b": ParagraphStyle("b", fontName=b, fontSize=10, leading=14, textColor=CHAR),
        "r": ParagraphStyle("r", fontName=r, fontSize=10, leading=14, alignment=2, textColor=CHAR),
        "rb": ParagraphStyle("rb", fontName=b, fontSize=11, leading=15, alignment=2, textColor=CHAR),
    }


def P(text, style):
    return Paragraph(escape(str(text if text is not None else "")), style)


def table(rows, widths, head=True, align_right_from=None):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 4),
          ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#cfd8d3"))]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    t.setStyle(TableStyle(st))
    return t


def _doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm,
                             bottomMargin=14 * mm, title=title, author="VyapaarMitra")


def _header(vendor, S, lang="en"):
    out = [P(vendor.get("shop_name", ""), S["h1"]),
           P(f"{vendor.get('name', '')}  |  {T(lang, 'mobile')}: {vendor.get('mobile', '')}", S["n"])]
    if vendor.get("address"):
        out.append(P(vendor["address"], S["n"]))
    if vendor.get("upi_id"):
        out.append(P(f"{T(lang, 'upi')}: {vendor['upi_id']}", S["n"]))
    return out


# ---------------- GST ----------------
def _dec(v):
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def gst_missing(vendor, g, txn=None):
    """Names of details still needed for a GST tax invoice. Nothing here is guessed."""
    g = g or {}
    missing = []
    if not valid_gstin((g.get("gstin") or vendor.get("gstin") or "").upper()):
        missing.append("gstin")
    if not clean_text(g.get("address") or vendor.get("address"), 200):
        missing.append("address")
    if not str(g.get("hsn_sac") or "").isdigit() or not 4 <= len(str(g.get("hsn_sac"))) <= 8:
        missing.append("hsn_sac")
    rate = _dec(g.get("gst_rate")) if g.get("gst_rate") not in (None, "") else None
    if rate is None or not rate.is_finite() or rate < 0 or rate > 40:
        missing.append("gst_rate")
    if str(g.get("place_of_supply") or "") not in STATE_CODES:
        missing.append("place_of_supply")
    if not isinstance(g.get("tax_inclusive"), bool):
        missing.append("tax_inclusive")
    cg = (g.get("customer_gstin") or "").strip().upper()
    if cg and not valid_gstin(cg):
        missing.append("customer_gstin")
    return missing


def compute_gst(vendor, txn, g):
    total = txn["amount_paise"]
    rate = Decimal(str(g["gst_rate"]))
    gstin = (g.get("gstin") or vendor.get("gstin")).upper()
    q = Decimal(1)
    if g["tax_inclusive"]:
        taxable = int((Decimal(total) * 100 / (100 + rate)).quantize(q, ROUND_HALF_UP))
        tax, grand = total - taxable, total
    else:
        taxable = total
        tax = int((Decimal(total) * rate / 100).quantize(q, ROUND_HALF_UP))
        grand = total + tax
    pos = str(g["place_of_supply"])
    if pos == gstin[:2]:
        cgst = int((Decimal(tax) / 2).quantize(q, ROUND_HALF_UP))
        sgst, igst = tax - cgst, 0
    else:
        cgst = sgst = 0
        igst = tax
    return {"supplier_gstin": gstin, "supplier_address": clean_text(g.get("address") or vendor.get("address"), 200),
            "hsn_sac": str(g["hsn_sac"]), "rate": _rate_str(rate),
            "place_of_supply": pos, "pos_name": STATE_CODES[pos], "tax_inclusive": g["tax_inclusive"],
            "taxable_paise": taxable, "cgst_paise": cgst, "sgst_paise": sgst, "igst_paise": igst,
            "total_paise": grand, "customer_gstin": (g.get("customer_gstin") or "").strip().upper() or None}


def _rate_str(d):
    return format(d.normalize(), "f") if d != 0 else "0"


def _fy(d):
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def next_invoice_no(db, vid):
    fy = _fy(acc.today_ist())
    c = db.counters.find_one_and_update({"vendor_id": vid, "fy": fy}, {"$inc": {"seq": 1}}, upsert=True,
                                        return_document=ReturnDocument.AFTER)
    return f"INV/{fy}/{c['seq']:04d}"


def create_receipt(db, vendor, txn, kind="normal", gst=None):
    """One normal receipt and at most one GST invoice per transaction (re-requests return the same document)."""
    vid = vendor["_id"]
    existing = db.receipts.find_one({"vendor_id": vid, "transaction_id": txn["transaction_id"], "receipt_type": kind})
    if existing:
        return existing
    rec = {"receipt_id": f"RCP-{acc.today_ist():%Y%m%d}-{secrets.token_hex(3).upper()}", "vendor_id": vid,
           "transaction_id": txn["transaction_id"], "receipt_type": kind, "created_at": acc.now_utc()}
    if kind == "gst":
        if txn["transaction_type"] not in acc.SALE_TYPES:
            raise AppError("invalid")
        if gst_missing(vendor, gst, txn):
            raise AppError("gst_missing")
        rec["gst"] = compute_gst(vendor, txn, gst)
        rec["gst"]["invoice_no"] = next_invoice_no(db, vid)
        rec["gst"]["customer_name"] = clean_text((gst or {}).get("customer_name"), 80) or txn.get("customer_name")
    db.receipts.insert_one(rec)
    return rec


# ---------------- PDFs ----------------
def receipt_pdf(vendor, txn, rec, customer=None, balance_paise=None):
    S = styles()
    lang = _lang(vendor)
    print(f"[RECEIPT] vendor language={(vendor or {}).get('language')!r} -> printing in {lang!r}, font={fonts()[0]}")
    buf = io.BytesIO()
    is_gst = rec["receipt_type"] == "gst"
    story = _header(vendor, S, lang)
    if is_gst:
        story.append(P(f"{T(lang, 'gstin')}: {rec['gst']['supplier_gstin']}", S["b"]))
    story += [Spacer(1, 6 * mm), P(T(lang, "tax_invoice" if is_gst else "receipt"), S["h2"])]
    if not is_gst:
        story.append(P(T(lang, "not_gst"), S["s"]))
    d = acc.to_ist(txn["date"])
    meta = [[P(T(lang, "receipt_no"), S["s"]), P(rec["receipt_id"], S["n"]), P(T(lang, "date"), S["s"]), P(fmt_dt(d, lang), S["n"])],
            [P(T(lang, "txn_id"), S["s"]), P(txn["transaction_id"], S["n"]), P(T(lang, "type"), S["s"]), P(T(lang, "t_" + txn["transaction_type"]), S["n"])]]
    if is_gst:
        meta.insert(0, [P(T(lang, "invoice_no"), S["s"]), P(rec["gst"]["invoice_no"], S["b"]), P(T(lang, "pos"), S["s"]),
                        P(f"{rec['gst']['place_of_supply']} - {rec['gst']['pos_name']}", S["n"])])
    story += [Spacer(1, 3 * mm), table(meta, [28 * mm, 55 * mm, 30 * mm, 55 * mm], head=False)]
    cname = pdf_name(txn.get("customer_name"), (customer or {}).get("name_latin")) if txn.get("customer_name") else ""
    if is_gst:
        cname = rec["gst"].get("customer_name") or cname
    if cname or (is_gst and rec["gst"].get("customer_gstin")):
        story += [Spacer(1, 3 * mm), P(T(lang, "billed_to"), S["s"]), P(cname or T(lang, "customer"), S["b"])]
        if is_gst and rec["gst"].get("customer_gstin"):
            story.append(P(f"{T(lang, 'cust_gstin')}: {rec['gst']['customer_gstin']}", S["n"]))
    desc = txn.get("description")
    if not desc or desc == "Repayment":      # the app stores "Repayment" as an English default
        desc = T(lang, "desc_repay" if txn["transaction_type"] == "credit_repayment" else "desc_sale")
    story.append(Spacer(1, 4 * mm))
    fr = acc.fmt_rs
    if is_gst:
        g = rec["gst"]
        rows = [[P(T(lang, "description"), S["b"]), P(T(lang, "hsn"), S["b"]), P(T(lang, "rate"), S["b"]), P(T(lang, "taxable"), S["rb"])],
                [P(desc, S["n"]), P(g["hsn_sac"], S["n"]), P(f"{g['rate']}%", S["n"]), P(fr(g["taxable_paise"]), S["r"])]]
        story.append(table(rows, [74 * mm, 28 * mm, 22 * mm, 48 * mm]))
        tax_rows = []
        if g["place_of_supply"] != g["supplier_gstin"][:2]:
            tax_rows.append(("IGST @ " + g["rate"] + "%", g["igst_paise"]))
        else:
            half = _rate_str(Decimal(g["rate"]) / 2)
            tax_rows += [(f"CGST @ {half}%", g["cgst_paise"]), (f"SGST @ {half}%", g["sgst_paise"])]
        tot = [[P(T(lang, "taxable"), S["n"]), P(fr(g["taxable_paise"]), S["r"])]]
        tot += [[P(n, S["n"]), P(fr(v), S["r"])] for n, v in tax_rows]
        tot.append([P(T(lang, "inv_total"), S["b"]), P(fr(g["total_paise"]), S["rb"])])
        grand = g["total_paise"]
        story += [Spacer(1, 3 * mm), table(tot, [130 * mm, 42 * mm], head=False)]
    else:
        grand = txn["amount_paise"]
        story.append(table([[P(T(lang, "description"), S["b"]), P(T(lang, "amount"), S["rb"])],
                            [P(desc, S["n"]), P(fr(grand), S["r"])]], [130 * mm, 42 * mm]))
    # payment summary
    ty = txn["transaction_type"]
    recv = txn["amount_received_paise"]
    method = {"cash": T(lang, "cash"), "upi": T(lang, "upi")}
    pay = []
    if ty == "credit_repayment":
        pay.append((T(lang, "repay_m", m=method.get(txn["payment_method"], "")), fr(txn["amount_paise"])))
        if balance_paise is not None:
            pay.append((T(lang, "outstanding_bal"), fr(max(balance_paise, 0))))
        status = T(lang, "st_repay")
    else:
        if ty == "credit_sale":
            outstanding = grand - recv
            if recv:
                pay.append((T(lang, "received_now", m=method.get(txn.get("received_method"), T(lang, "cash"))), fr(recv)))
            pay.append((T(lang, "outstanding_credit"), fr(outstanding)))
            status = T(lang, "st_partly") if recv else T(lang, "st_unpaid")
        else:
            pay.append((T(lang, "received_m", m=method.get(txn["payment_method"], "")), fr(grand)))
            status = T(lang, "st_paid")
    pay.append((T(lang, "pay_status"), status))
    story += [Spacer(1, 4 * mm), table([[P(a, S["n"]), P(b, S["rb"])] for a, b in pay], [112 * mm, 60 * mm], head=False)]
    if is_gst:
        story += [Spacer(1, 6 * mm), P(T(lang, "gst_note"), S["s"])]
    story += [Spacer(1, 8 * mm), P(T(lang, "generated"), S["s"])]
    _doc(buf, rec["receipt_id"]).build(story)
    return buf.getvalue()


def statement_pdf(vendor, customer, rows, totals):
    """rows: ledger rows newest-first (from accounting.ledger_rows)."""
    S = styles()
    lang = _lang(vendor)
    buf = io.BytesIO()
    story = _header(vendor, S, lang) + [Spacer(1, 5 * mm), P(T(lang, "statement"), S["h2"]),
                                  P(pdf_name(customer["name"], customer.get("name_latin")), S["b"])]
    if customer.get("mobile"):
        story.append(P(f"{T(lang, 'mobile')}: {customer['mobile']}", S["n"]))
    story.append(P(T(lang, "statement_date", d=fmt_dt(acc.to_ist(acc.now_utc()), lang, with_time=False)), S["s"]))
    data = [[P(T(lang, "date"), S["b"]), P(T(lang, "type"), S["b"]), P(T(lang, "col_details"), S["b"]), P(T(lang, "col_credit"), S["rb"]),
             P(T(lang, "col_paid"), S["rb"]), P(T(lang, "col_balance"), S["rb"])]]
    for r in reversed(rows):
        if r["status"] != "confirmed":
            continue
        paid = r["amount"] if r["type"] == "credit_repayment" else (r["received"] if r["type"] == "credit_sale" and r["received"] != "₹0" else "")
        given = r["credit"] if r["type"] == "credit_sale" else ""
        data.append([P(r["date_display"][:11], S["n"]), P(T(lang, "t_" + r["type"]), S["n"]), P(r["description"], S["n"]),
                     P(given.replace("₹", "Rs. "), S["r"]), P(paid.replace("₹", "Rs. "), S["r"]),
                     P(r["running"].replace("₹", "Rs. "), S["r"])])
    story += [Spacer(1, 4 * mm), table(data, [24 * mm, 25 * mm, 45 * mm, 28 * mm, 25 * mm, 28 * mm]), Spacer(1, 4 * mm)]
    summ = [[P(T(lang, "tot_purchases"), S["n"]), P(acc.fmt_rs(totals["sales"]), S["r"])],
            [P(T(lang, "tot_credit"), S["n"]), P(acc.fmt_rs(totals["credit"]), S["r"])],
            [P(T(lang, "tot_repaid"), S["n"]), P(acc.fmt_rs(totals["repaid"]), S["r"])],
            [P(T(lang, "tot_outstanding"), S["b"]), P(acc.fmt_rs(totals["balance"]), S["rb"])]]
    story.append(table(summ, [120 * mm, 55 * mm], head=False))
    _doc(buf, T(lang, "statement")).build(story)
    return buf.getvalue()
