"""Daily / weekly / monthly reports plus CSV and PDF export. Every figure is computed in Python."""
import csv
import io

from reportlab.platypus import Spacer

from services import accounting as acc
from services.receipt import (styles, P, table, _doc, _header, TYPE_LABEL, pdf_name)


def build(db, vendor_id, rng, include_purchases=False):
    txns = acc.fetch_txns(db, vendor_id, rng.start_utc, rng.end_utc, status=None)
    summary = acc.compute_summary(txns, include_purchases)
    credit_txns = acc.fetch_txns(db, vendor_id, types=("credit_sale", "credit_repayment"), has_customer=True)
    outstanding = acc.outstanding_total(acc.balances_from(credit_txns))
    return {
        "range": {"kind": rng.kind, "from": rng.start.isoformat(), "to": rng.end.isoformat()},
        "summary": acc.summary_view(summary),
        "outstanding": acc.fmt_inr(outstanding), "outstanding_paise": outstanding,
        "include_purchases": include_purchases,
        "transactions": [acc.ser_txn(t) for t in txns],
    }


def _safe_cell(v):
    """Stop spreadsheet formula injection when a CSV is opened in Excel."""
    s = str(v if v is not None else "")
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def csv_bytes(report):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date", "Transaction ID", "Type", "Customer", "Description", "Payment method",
                "Amount (INR)", "Received (INR)", "Credit (INR)", "Status"])
    for t in report["transactions"]:
        w.writerow([_safe_cell(x) for x in (
            t["date_display"], t["id"], t["type"], t["customer_name"] or "", t["description"], t["payment_method"],
            acc.plain_amount(t["amount_paise"]), t["received"].replace("₹", "").replace(",", "") or "0",
            acc.plain_amount(t["credit_paise"]), t["status"])])
    return ("\ufeff" + out.getvalue()).encode("utf-8")   # BOM so Excel shows Telugu/Hindi correctly


def pdf_bytes(vendor, report):
    S = styles()
    buf = io.BytesIO()
    r, s = report["range"], report["summary"]
    title = f"Business report: {r['from']}" + (f" to {r['to']}" if r["to"] != r["from"] else "")
    story = _header(vendor, S) + [Spacer(1, 5 * 1), P(title, S["h2"])]
    rows = [("Total sales", s["sales_fmt"]), ("Cash received", s["cash_received_fmt"]),
            ("UPI received", s["upi_received_fmt"]), ("Credit given", s["credit_given_fmt"]),
            ("Credit repayments received", s["repayments_fmt"]), ("Expenses", s["expenses_fmt"]),
            ("Purchases", s["purchases_fmt"]), ("Estimated profit", s["profit_fmt"]),
            ("Outstanding customer credit (today)", report["outstanding"])]
    story += [Spacer(1, 8), table([[P(a, S["n"]), P(b.replace("₹", "Rs. "), S["rb"])] for a, b in rows],
                                  [120 * 2.83, 60 * 2.83], head=False)]
    note = ("Estimated profit = sales - expenses" + (" - purchases" if report["include_purchases"] else "") +
            ". Repayments are not new sales. Cost of goods sold is not tracked, so this is an estimate.")
    story += [Spacer(1, 6), P(note, S["s"]), Spacer(1, 10)]
    data = [[P("Date", S["b"]), P("Type", S["b"]), P("Customer / details", S["b"]), P("Amount", S["rb"]), P("Status", S["b"])]]
    for t in report["transactions"][:300]:
        who = " ".join(x for x in (pdf_name(t["customer_name"] or ""), t["description"]) if x)
        data.append([P(t["date_display"], S["n"]), P(TYPE_LABEL[t["type"]], S["n"]), P(who, S["n"]),
                     P(t["amount"].replace("₹", "Rs. "), S["r"]), P(t["status"], S["n"])])
    if len(data) > 1:
        story.append(table(data, [38 * 2.83, 28 * 2.83, 60 * 2.83, 30 * 2.83, 22 * 2.83]))
    _doc(buf, "Business report").build(story)
    return buf.getvalue()
