# DukaanAI: voice udhaar and stock ledger for kirana shops
Team Back to ARCADE. Core flow: speak (Hindi/Hinglish) -> transcript -> proposed entry -> spoken and on-screen confirmation -> saved -> new balance spoken -> History line.

## Run
`docker compose up --build`, then open http://localhost:8000 in Chrome and allow the microphone. A typing box is the fallback. No API keys are needed, and the app starts without a `.env` file.

## Try these
- Udhaar: "गुप्ता जी के 500 रुपये लिखो", "रमेश ने 100 दिए", "गुप्ता जी का कितना उधार है"
- Sales: "5 किलो चीनी बिकी" (cash), "3 पैकेट मैगी रमेश को उधार दिए" (credit sale)
- Stock: "20 किलो चीनी आई", "चीनी कितनी बची है", "क्या क्या मँगवाना है"
- Summary: "आज का हिसाब"
Confirm by saying "हाँ" or tapping the button.

## How it is built
- `app.py`: a standard-library Python server with SQLite. Parsing only *proposes* an entry. `/api/confirm` validates it again before writing, and corrections are new ledger lines, never edits.
- `index.html`, `style.css`, `app.js`: the screen. The browser handles speech recognition and replies (Chrome, hi-IN).
- Parsing is rule-based, so there are no model or API costs in this prototype.

## Not built yet
LLM fallback for unusual sentences, offline sync, real multi-phone logins, customer reminders, an undo command.
