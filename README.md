# VyapaarMitra – voice-first business assistant for small Indian vendors

Telugu · Hindi · English. Voice in, voice out, simple Khata Book, receipts and reports.
Stack: HTML + CSS + vanilla JavaScript, Python + Flask, MongoDB Atlas (PyMongo), Groq Whisper (speech-to-text), Gemini (intent extraction).

```
Speech -> Groq Whisper -> Gemini (extracts fields only) -> Flask validation + questions
       -> vendor confirms -> Python calculates -> MongoDB write -> dashboard refresh -> spoken + visible answer
```

## 1. One-time setup (Windows)

1. Install **Python 3.10+** from python.org (tick "Add python.exe to PATH"). Use **Chrome or Edge**.
2. Open PowerShell in this folder:
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   notepad .env
   ```
3. Fill in `.env` (see below). Generate the Flask secret with
   `python -c "import secrets; print(secrets.token_hex(32))"`.

### Getting the keys
| Setting | Where |
|---|---|
| `MONGO_URI` | Atlas > Database > Connect > Drivers. Create a database user (Database Access) and allow your IP (Network Access). URL-encode special characters in the password. |
| `GROQ_API_KEY` | console.groq.com > API Keys |
| `GEMINI_API_KEY` | aistudio.google.com > Get API key |

`.env` is in `.gitignore`. Keys are only ever read by the Flask backend; the browser never sees them.

### Check your setup, then run
```powershell
python test_connections.py     # checks MongoDB, Groq, Gemini, creates indexes
python app.py                  # open http://127.0.0.1:5000
```
Microphone access works on `http://127.0.0.1` / `localhost`. On a phone you need HTTPS (see "Deploying").

## 2. What each part does
| File | Purpose |
|---|---|
| `app.py` | Flask routes, sessions, CSRF, rate limiting, authorisation |
| `config.py`, `database.py` | Settings from `.env`; Atlas connection, validator and indexes |
| `services/speech.py` | Groq Whisper call (audio stays in memory, never saved) |
| `services/gemini.py` | Business-only system prompt; JSON extraction; advice phrasing |
| `services/assistant.py` | Validates extraction, builds confirmation drafts, answers questions, confirm = the only write path |
| `services/accounting.py` | All money maths (integer paise), balances, summaries, reversals, audit log |
| `services/receipt.py` | Normal receipts, conditional GST invoices, customer statements (ReportLab) |
| `services/reports.py` | Daily/weekly/monthly reports, CSV and PDF export |
| `static/js/app.js` | **Central language dictionary** (te/hi/en), API helper, dialogs |
| `static/js/voice.js` | SpeechSynthesis, MediaRecorder, assistant UI |
| `static/js/auth.js` | Welcome, voice registration, login |
| `static/js/dashboard.js`, `khata.js`, `receipts.js` | Dashboard, Khata Book, receipts |

## 3. Design decisions worth knowing
* **Money** is stored as integer paise, never floats. Profit estimate = **sales - expenses** (optionally minus purchases via the checkbox). Repayments are never new sales; credit given is never counted as cash. Cost of goods sold is not tracked, so profit is labelled an estimate.
* **Credit**: "Ramesh bought 500, paid 200" = one credit sale (500, received 200, credit 300). Later "Ramesh paid 100" = a separate repayment. Balances are recomputed from transactions; nothing is overwritten.
* **Nothing is saved before confirmation.** The assistant creates a short-lived *draft* (expires in 15 min). `POST /api/transactions/confirm` is the only path to a financial record and is idempotent (double taps cannot duplicate). A "similar entry was saved minutes ago" warning is shown for likely duplicates.
* **Corrections** = cancel an entry. The original stays (status `cancelled`) and an `audit_logs` entry records old/new values. To edit, cancel and re-enter.
* **Gemini** only returns structured JSON. It cannot write to MongoDB and does not calculate totals. Unrelated questions get a polite refusal in the vendor's language. Only that vendor's customer *names* are sent to Gemini (to match spellings).
* **PIN**: typed only, hashed with Werkzeug (salted). 5 wrong PINs = 10-minute lock. Vendor identity always comes from the server session; ids sent by the browser are never trusted. All queries include the vendor id. CSRF token on every state-changing request. Session expires after 30 idle minutes.
* **GST**: a *normal receipt* is never called a GST invoice. A GST invoice is made only on request and only after you supply GSTIN, address, HSN/SAC, rate, place of supply and whether the price includes tax. Nothing is guessed. Invoice numbers are sequential per financial year. Always confirm tax details with an accountant.
* **Atomicity**: balances are derived from transactions (no stored running totals), writes are ordered (customer upsert -> unique-keyed transaction insert -> audit log), so a failure cannot leave inconsistent balances. Multi-document MongoDB transactions are not used so the app also runs on a local single-node MongoDB.

## 4. Test checklist
Automated (no keys needed, uses in-memory fakes): `python -m unittest tests.test_app -v`
(covers money maths, registration/login/lockout, CSRF, the full credit scenario, idempotent confirm, reversal + audit, receipts, GST tax maths, reports, vendor isolation, page rendering).

**Manual – you must do these with real services** (not covered by the automated tests):
- [ ] `python test_connections.py` shows MongoDB, Groq and Gemini OK.
- [ ] Register by voice in each language; confirm each answer; PIN typed; account appears in Atlas.
- [ ] Register the same mobile twice -> "already registered".
- [ ] Log in by voice (name, then mobile), confirm the account card, enter PIN; wrong PIN shows an error; logout works.
- [ ] Deny microphone permission -> a clear message and typing still works.
- [ ] Switch to a language with no installed voice -> yellow note, text still shown.
- [ ] Speak each scenario below, confirm, and watch the dashboard update.
- [ ] Ask "capital of India" -> polite business-only refusal.
- [ ] Open two vendor accounts (two browsers): each sees only its own data.
- [ ] Receipt: normal PDF preview/print/download; GST form refuses until details are filled.
- [ ] Switch off Wi-Fi -> "No internet" message, nothing is lost.

### Sample voice scenarios
| Say | Expect |
|---|---|
| "I gave Ramesh goods worth 300 rupees on credit" | Confirm card: credit sale, new customer Ramesh, credit ₹300 |
| "Sita purchased goods worth 500 rupees but paid only 200" | Sale ₹500, paid ₹200, credit ₹300 |
| "Ramesh paid me 100 rupees" | Repayment ₹100 (method shown, change if UPI); Ramesh balance ₹200 |
| "I sold vegetables for 300 rupees" | Sale; payment method assumed cash (change to UPI on the card) |
| "I spent 100 rupees on transport" | Expense ₹100 |
| "How much did I sell today?" / "Who owes me money?" / "Show Ramesh's balance" | Answers computed by Python |
| "Generate a receipt for Ramesh's last transaction" | Receipt PDF preview |
| "Generate a GST invoice for this sale" | GST detail form (never guessed) |
| "Ramesh paid me" (no amount) | Follow-up: "What is the amount?" |
| Telugu / Hindi / mixed sentences | Same flows in your language |

Dashboard check after the first five rows: sales ₹1,100 (incl. the ₹300 sale), credit given ₹600, repayments ₹100, expenses ₹100, estimated profit ₹1,000, customers owe ₹500.

## 5. Known limitations (please read)
* The automated tests use a **fake MongoDB and a scripted Gemini**. They do **not** prove Atlas, Groq or Gemini behaviour, browser microphone behaviour, or Telugu/Hindi recognition quality. Test those yourself with the checklist.
* Browser voices: Telugu/Hindi speech output depends on the device (Android/Chrome and Windows with language packs usually have them). If none exists the app shows text instead; it does not pretend to speak.
* Whisper may mishear numbers or names; that is why every value is read back for confirmation and can be corrected by typing.
* **PIN recovery by OTP is not implemented** (no SMS provider is bundled); the app says so honestly.
* PDFs: Telugu/Hindi names print correctly only when a Unicode font is found (Windows "Nirmala UI" is used automatically). Complex-script shaping in ReportLab is limited, so English spelling is used when the vendor's name was also given in English letters. Labels in PDFs are English.
* Rate limits and drafts' lockout counters live in server memory (reset on restart; use Redis or similar for multiple workers).
* The `gemini-2.5-flash` and `whisper-large-v3-turbo` names are defaults in `.env`; if a provider retires a model, change `GEMINI_MODEL` / `GROQ_STT_MODEL`.
* Inventory is intentionally not included.

## 6. Deploying (optional)
Run behind HTTPS (required for the microphone on phones), set `COOKIE_SECURE=1`, `FLASK_DEBUG=0`, and use a production server (e.g. `waitress-serve --port=8000 app:app` on Windows, `gunicorn app:app` on Linux). Restrict Atlas Network Access to your server's IP.
