"""Run:  python -m unittest tests.test_app -v
Uses an in-memory fake for MongoDB and a scripted fake for Gemini, so no keys or Atlas needed.
These tests prove the business logic and security rules; they do NOT test real Groq/Gemini/Atlas."""
import io
import re
import unittest
from unittest import mock

from tests import fake_mongo
import app as appmod
import config
from services import accounting as acc, assistant, gemini, receipt, speech, validators as V
from services.errors import AppError

TOKEN = "test-csrf-token"


def fake_extract(text, lang, today, ctx=None, names=None):
    t = text.lower()
    num = re.search(r"(\d+)", t)
    amt = int(num.group(1)) if num else None
    name = next((n for n in ("Ramesh", "Sita", "Unknown") if n.lower() in t), None)
    d = {"customer_name": name, "customer_name_latin": name}
    if "capital of" in t:
        return {"intent": "out_of_scope"}
    if re.fullmatch(r"\s*\d+( rupees)?\s*", t):
        return {"intent": "unclear", "amount": amt}
    if "owes" in t or "who owe" in t:
        return {"intent": "query_credit_pending"}
    if "how much did i sell" in t:
        return {"intent": "query_sales", "period": "today"}
    if "receipt" in t:
        return {"intent": "generate_receipt", "receipt_gst": "gst" in t, **d}
    if "on credit" in t:
        return {"intent": "credit_sale", "amount": amt, "amount_received": 0, **d}
    if "but paid only" in t:
        return {"intent": "credit_sale", "amount": amt, "amount_received": 200, **d}
    if "paid me" in t:
        return {"intent": "credit_repayment", "amount": amt, "payment_method": None, **d}
    if "spent" in t and amt is None:
        return {"intent": "expense", "description": "transport"}
    if "spent" in t:
        return {"intent": "expense", "amount": amt, "description": "transport"}
    if "sold" in t:
        return {"intent": "sale", "amount": amt, "description": "vegetables"}
    return {"intent": "unclear"}


class Base(unittest.TestCase):
    def setUp(self):
        self.db = fake_mongo.with_unique_indexes(fake_mongo.FakeDB())
        self.patches = [mock.patch("database.get_db", return_value=self.db),
                        mock.patch.object(gemini, "extract", side_effect=fake_extract)]
        for p in self.patches:
            p.start()
        appmod._hits.clear(); appmod._fails.clear()
        appmod.app.config["TESTING"] = False
        self.c = self.client()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def client(self):
        c = appmod.app.test_client()
        with c.session_transaction() as s:
            s["csrf"] = TOKEN
        return c

    def tok(self, c):
        with c.session_transaction() as s:      # the token rotates on login, like a fresh page load would pick up
            return s.get("csrf", TOKEN)

    def post(self, c, path, data=None, **kw):
        return c.post(path, json=data if data is not None else {}, headers={"X-CSRF-Token": self.tok(c)}, **kw)

    def register(self, c, mobile="9876543210", name="Balaji", pin="4821"):
        return self.post(c, "/api/register", {"name": name, "mobile": mobile, "shop_name": "Balaji Kirana",
                                              "business_type": "kirana", "language": "te", "pin": pin,
                                              "address": "Hyderabad", "upi_id": "balaji@oksbi"})

    def say(self, c, text, ctx=None):
        return self.post(c, "/api/assistant/query", {"text": text, "context": ctx}).get_json()

    def save(self, c, text, method=None):
        r = self.say(c, text)
        self.assertEqual(r["status"], "confirm", r)
        out = self.post(c, "/api/transactions/confirm", {"draft_id": r["draft_id"], "payment_method": method}).get_json()
        self.assertEqual(out["status"], "saved", out)
        return r, out


class UnitTests(unittest.TestCase):
    def test_money(self):
        self.assertEqual(acc.to_paise("500"), 50000)
        self.assertEqual(acc.to_paise(0.1 + 0.2), 30)
        self.assertEqual(acc.to_paise("1,250.50"), 125050)
        for bad in (0, -5, None, "abc", float("nan"), True, 10 ** 12):
            with self.assertRaises(AppError):
                acc.to_paise(bad)
        self.assertEqual(acc.fmt_inr(123456789), "₹12,34,567.89")
        self.assertEqual(acc.fmt_inr(50000), "₹500")

    def test_validators(self):
        self.assertEqual(V.norm_mobile("+91 98765 43210"), "9876543210")
        self.assertEqual(V.norm_mobile("९८७६५४३२१०"), "9876543210")
        self.assertIsNone(V.norm_mobile("12345"))
        self.assertTrue(V.valid_gstin("36ABCDE1234F1Z5"))
        self.assertFalse(V.valid_gstin("99ABCDE1234F1Z5"))
        self.assertEqual(V.norm_upi("balaji at oksbi"), "balaji@oksbi")
        self.assertEqual(V.match_business_type("కూరగాయల దుకాణం"), "vegetable")
        self.assertEqual(V.parse_yes_no("అవును"), "yes")
        self.assertEqual(V.parse_yes_no("नहीं"), "no")
        self.assertNotIn("<", V.clean_text("<script>x</script>"))

    def test_summary_rules(self):
        base = dict(status="confirmed", payment_method="cash", received_method=None)
        tx = [dict(base, transaction_type="credit_sale", amount_paise=50000, amount_received_paise=20000, received_method="cash"),
              dict(base, transaction_type="credit_repayment", amount_paise=10000, amount_received_paise=10000),
              dict(base, transaction_type="expense", amount_paise=3000, amount_received_paise=0)]
        s = acc.compute_summary(tx)
        self.assertEqual((s["sales"], s["credit_given"], s["repayments"], s["cash_received"], s["profit"]),
                         (50000, 30000, 10000, 30000, 47000))   # repayment is not a sale; credit is not cash


class ApiTests(Base):
    def test_csrf_and_auth_required(self):
        raw = appmod.app.test_client()
        self.assertEqual(raw.post("/api/login/lookup", json={"identifier": "x"}).status_code, 403)
        self.assertEqual(self.c.get("/api/dashboard/summary").status_code, 401)
        self.assertEqual(self.post(self.c, "/api/assistant/query", {"text": "hi"}).status_code, 401)

    def test_register_login_security(self):
        self.assertEqual(self.register(self.c).status_code, 200)
        self.assertEqual(self.c.get("/api/me").get_json()["shop_name"], "Balaji Kirana")
        self.assertNotIn("pin_hash", self.c.get("/api/me").get_json())
        v = self.db.vendors.find_one({"mobile": "9876543210"})
        self.assertNotIn("4821", v["pin_hash"])
        self.assertEqual(self.register(self.client()).status_code, 409)                      # duplicate mobile
        self.assertEqual(self.register(self.client(), mobile="9000000001", pin="12").get_json()["error"], "pin")
        self.assertEqual(self.register(self.client(), mobile="123").get_json()["error"], "mobile")
        c2 = self.client()
        self.assertEqual(self.post(c2, "/api/login", {"pin": "4821"}).status_code, 401)      # no account chosen
        self.assertTrue(self.post(c2, "/api/login/lookup", {"identifier": "98765 43210"}).get_json()["found"])
        for _ in range(5):
            self.assertEqual(self.post(c2, "/api/login", {"pin": "0000"}).status_code, 401)
        self.assertEqual(self.post(c2, "/api/login", {"pin": "4821"}).status_code, 429)      # locked out
        appmod._fails.clear()
        self.assertEqual(self.post(c2, "/api/login", {"pin": "4821"}).status_code, 200)
        self.assertEqual(c2.get("/api/me").status_code, 200)
        self.post(c2, "/api/logout")
        self.assertEqual(c2.get("/api/me").status_code, 401)

    def test_full_credit_scenario_and_isolation(self):
        self.register(self.c)
        r = self.say(self.c, "I gave Ramesh goods worth 300 rupees on credit")
        self.assertEqual(r["status"], "confirm")
        self.assertIn("new_customer", [w["code"] for w in r["draft"]["warnings"]])
        self.assertEqual(self.db.transactions.docs, [], "nothing may be saved before confirmation")
        out = self.post(self.c, "/api/transactions/confirm", {"draft_id": r["draft_id"]}).get_json()
        self.assertEqual(out["balance"], "₹300")
        again = self.post(self.c, "/api/transactions/confirm", {"draft_id": r["draft_id"]}).get_json()
        self.assertTrue(again["already"])
        self.assertEqual(len(self.db.transactions.docs), 1, "double confirm must not duplicate")

        _, o = self.save(self.c, "Sita purchased goods worth 500 rupees but paid only 200")
        self.assertEqual(o["balance"], "₹300")
        _, rep = self.save(self.c, "Ramesh paid me 100 rupees")
        self.assertEqual(rep["balance"], "₹200")
        _, sale = self.save(self.c, "I sold vegetables for 300 rupees", method="upi")
        self.assertEqual(sale["transaction"]["type"], "upi_sale")
        self.save(self.c, "I spent 100 rupees on transport")

        s = self.c.get("/api/dashboard/summary?range=today").get_json()
        S = s["summary"]
        self.assertEqual((S["sales"], S["cash_received"], S["upi_received"], S["credit_given"], S["repayments"],
                          S["expenses"], S["profit"]), (110000, 30000, 30000, 60000, 10000, 10000, 100000))
        self.assertEqual(s["outstanding"], "₹500")
        self.assertEqual(s["customers_owing"], 2)
        pend = self.say(self.c, "who owes me money")
        self.assertEqual((pend["key"], pend["params"]["total"]), ("ans_pending", "₹500"))
        self.assertEqual(self.say(self.c, "what is the capital of India")["status"], "refused")
        self.assertEqual(self.say(self.c, "how much did I sell today")["params"]["amount"], "₹1,100")

        miss = self.say(self.c, "I spent money on transport")                                  # amount missing
        self.assertEqual((miss["status"], miss["key"]), ("clarify", "ask_amount"))
        done = self.say(self.c, "100 rupees", miss["context"])
        self.assertEqual(done["status"], "confirm")
        unk = self.say(self.c, "Unknown paid me 50 rupees")
        self.assertEqual(unk["key"], "cust_not_found")

        # reversal keeps history and audit trail
        rid = rep["transaction"]["id"]
        self.assertEqual(self.post(self.c, f"/api/transactions/{rid}/reverse", {"reason": "typo"}).status_code, 200)
        self.assertEqual(self.post(self.c, f"/api/transactions/{rid}/reverse", {}).status_code, 409)
        self.assertEqual(len(self.db.transactions.docs), 5)
        self.assertEqual([a["action"] for a in self.db.audit_logs.docs].count("reverse"), 1)
        cid = [c for c in self.c.get("/api/customers").get_json()["customers"] if c["name"] == "Ramesh"][0]
        self.assertEqual(cid["balance"], "₹300")
        led = self.c.get(f"/api/customers/{cid['id']}/ledger").get_json()
        self.assertEqual(len(led["rows"]), 2)                                                  # credit sale + reversed repayment

        # receipts
        sita = [c for c in self.c.get("/api/customers").get_json()["customers"] if c["name"] == "Sita"][0]
        t = self.c.get(f"/api/transactions?customer_id={sita['id']}").get_json()["transactions"][0]
        g1 = self.post(self.c, "/api/receipts/generate", {"transaction_id": t["id"], "type": "normal"}).get_json()
        g2 = self.post(self.c, "/api/receipts/generate", {"transaction_id": t["id"], "type": "normal"}).get_json()
        self.assertEqual(g1["receipt_id"], g2["receipt_id"])
        pdf = self.c.get(g1["url"])
        self.assertEqual(pdf.data[:4], b"%PDF")
        need = self.post(self.c, "/api/receipts/generate", {"transaction_id": t["id"], "type": "gst"}).get_json()
        self.assertEqual(need["status"], "need_gst_details")
        self.assertIn("hsn_sac", need["missing"]); self.assertIn("gst_rate", need["missing"])
        gst = {"gstin": "36ABCDE1234F1Z5", "hsn_sac": "1006", "gst_rate": 5, "place_of_supply": "36", "tax_inclusive": False}
        gr = self.post(self.c, "/api/receipts/generate", {"transaction_id": t["id"], "type": "gst", "gst": gst}).get_json()
        self.assertEqual(gr["status"], "receipt")
        g = self.db.receipts.find_one({"receipt_id": gr["receipt_id"]})["gst"]
        self.assertEqual((g["taxable_paise"], g["cgst_paise"], g["sgst_paise"], g["igst_paise"], g["total_paise"]),
                         (50000, 1250, 1250, 0, 52500))
        self.assertTrue(g["invoice_no"].endswith("/0001"))
        inter = dict(gst, place_of_supply="29", tax_inclusive=True)
        t2 = self.c.get("/api/transactions?type=upi_sale").get_json()["transactions"][0]
        gi = self.post(self.c, "/api/receipts/generate", {"transaction_id": t2["id"], "type": "gst", "gst": inter}).get_json()
        g = self.db.receipts.find_one({"receipt_id": gi["receipt_id"]})["gst"]
        self.assertEqual((g["taxable_paise"], g["igst_paise"], g["cgst_paise"], g["total_paise"]), (28571, 1429, 0, 30000))
        self.assertEqual(self.post(self.c, "/api/receipts/generate", {"transaction_id": rid, "type": "normal"}).status_code, 404)  # reversed
        vr = self.say(self.c, "generate receipt for Sita's last transaction")
        self.assertEqual(vr["status"], "receipt")
        self.assertEqual(self.say(self.c, "generate GST receipt for Sita")["status"], "need_gst_details")

        self.assertEqual(self.c.get(f"/api/customers/{sita['id']}/statement.pdf").data[:4], b"%PDF")
        csvr = self.c.get(f"/api/reports/export?format=csv&from={acc.today_ist()}&to={acc.today_ist()}")
        self.assertTrue(csvr.data.startswith("\ufeffDate".encode()))
        self.assertEqual(self.c.get(f"/api/reports/export?format=pdf&from={acc.today_ist()}&to={acc.today_ist()}").data[:4], b"%PDF")
        self.assertEqual(self.c.get("/api/reports/daily").status_code, 200)

        # a second vendor can see none of it
        b = self.client()
        self.register(b, mobile="9123456789", name="Other")
        self.assertEqual(b.get(f"/api/customers/{sita['id']}/ledger").status_code, 404)
        self.assertEqual(b.get(f"/api/customers/{sita['id']}/statement.pdf").status_code, 404)
        self.assertEqual(b.get(g1["url"]).status_code, 404)
        self.assertEqual(self.post(b, f"/api/transactions/{t['id']}/reverse", {}).status_code, 404)
        self.assertEqual(self.post(b, "/api/receipts/generate", {"transaction_id": t["id"], "type": "normal"}).status_code, 404)
        self.assertEqual(self.post(b, "/api/transactions/confirm", {"draft_id": r["draft_id"]}).status_code, 404)
        self.assertEqual(b.get("/api/customers").get_json()["customers"], [])
        self.assertEqual(b.get("/api/dashboard/summary?range=month").get_json()["summary"]["sales"], 0)

    def test_khata_repayment_idempotent_and_validation(self):
        self.register(self.c)
        self.save(self.c, "I gave Ramesh goods worth 300 rupees on credit")
        cid = self.c.get("/api/customers").get_json()["customers"][0]["id"]
        payload = {"amount": "100", "payment_method": "upi", "request_id": "abcdef1234567890"}
        a = self.post(self.c, f"/api/customers/{cid}/repayment", payload).get_json()
        b = self.post(self.c, f"/api/customers/{cid}/repayment", payload).get_json()
        self.assertFalse(a["already"]); self.assertTrue(b["already"])
        self.assertEqual(self.c.get(f"/api/customers/{cid}/ledger").get_json()["totals"]["balance"], "₹200")
        self.assertEqual(self.post(self.c, f"/api/customers/{cid}/repayment", {"amount": "-5", "payment_method": "cash"}).status_code, 400)
        self.assertEqual(self.post(self.c, f"/api/customers/{cid}/repayment", {"amount": "5", "payment_method": "bitcoin"}).status_code, 400)
        self.assertEqual(self.post(self.c, "/api/customers", {"name": "Ramesh"}).status_code, 409)
        self.assertEqual(self.post(self.c, "/api/customers", {"name": "Gita", "mobile": "12"}).status_code, 400)

    def test_duplicate_warning_and_future_date(self):
        self.register(self.c)
        self.save(self.c, "I sold vegetables for 300 rupees")
        r = self.say(self.c, "I sold vegetables for 300 rupees")
        self.assertIn("duplicate", [w["code"] for w in r["draft"]["warnings"]])
        self.assertTrue(r["draft"]["method_assumed"])
        with mock.patch.object(gemini, "extract", return_value={"intent": "expense", "amount": 5, "date": "2099-01-01"}):
            self.assertEqual(self.post(self.c, "/api/assistant/query", {"text": "x"}).get_json()["error"], "future")

    def test_speech_endpoint(self):
        audio = (io.BytesIO(b"x" * 3000), "speech.webm")
        r = self.c.post("/api/speech/transcribe", data={"audio": audio, "purpose": "mobile", "language": "en"},
                        headers={"X-CSRF-Token": self.tok(self.c)}, content_type="multipart/form-data")
        self.assertEqual(r.get_json()["error"], "stt_cfg")                                       # no key configured
        with mock.patch.object(speech, "transcribe", return_value="nine eight seven six five four three two one zero"):
            r = self.c.post("/api/speech/transcribe", data={"audio": (io.BytesIO(b"x" * 3000), "s.webm"), "purpose": "mobile", "language": "en"},
                            headers={"X-CSRF-Token": self.tok(self.c)}, content_type="multipart/form-data")
            self.assertEqual(r.get_json()["value"], "9876543210")
            r = self.c.post("/api/speech/transcribe", data={"audio": (io.BytesIO(b"x" * 3000), "s.webm"), "purpose": "assistant", "language": "en"},
                            headers={"X-CSRF-Token": self.tok(self.c)}, content_type="multipart/form-data")
            self.assertEqual(r.status_code, 401)                                                  # assistant needs login
        r = self.c.post("/api/speech/transcribe", data={"audio": (io.BytesIO(b"x" * 10), "s.webm"), "purpose": "mobile", "language": "en"},
                        headers={"X-CSRF-Token": self.tok(self.c)}, content_type="multipart/form-data")
        self.assertEqual(r.get_json()["error"], "stt_empty")
        n = self.post(self.c, "/api/speech/normalize", {"purpose": "gstin", "text": "36 abcde 1234 f1z5"}).get_json()
        self.assertEqual(n["value"], "36ABCDE1234F1Z5")


if __name__ == "__main__":
    unittest.main()


class PageTests(Base):
    def test_pages_render_and_protect(self):
        for path in ("/", "/login", "/register"):
            r = self.c.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(b'name="csrf-token"', r.data)
            self.assertNotIn(b"gsk_", r.data)
        self.assertEqual(self.c.get("/dashboard").status_code, 302)            # needs login
        self.register(self.c)
        d = self.c.get("/dashboard")
        self.assertEqual(d.status_code, 200)
        self.assertIn(b"Balaji Kirana", d.data)
        self.assertEqual(self.c.get("/login").status_code, 302)               # already logged in
        self.assertEqual(d.headers["Cache-Control"], "no-store")
        for js in ("app", "voice", "auth", "dashboard", "khata", "receipts"):
            self.assertEqual(self.c.get(f"/static/js/{js}.js").status_code, 200)
