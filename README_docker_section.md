Run with Docker (one command)
bash
docker compose up --build

Open http://localhost:5000. The app starts without any secret keys and includes its own MongoDB.

Without GROQ_API_KEY and GEMINI_API_KEY, voice features show a "key not set" message. Everything else works, including typed sign-up and the ledger.
To enable voice, copy .env.example to .env, fill in your own keys and run the command again.
Receipt fonts: the image includes a basic font. For best Telugu and Hindi PDF receipts, add regular.ttf and bold.ttf (a Unicode font such as Noto Sans) to a fonts/ folder before building.