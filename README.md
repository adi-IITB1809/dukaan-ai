# DukaanAI: voice udhaar ledger for kirana shops
Core flow: speak (Hindi/Hinglish) -> transcript -> parsed entry -> spoken + on-screen confirmation -> saved -> new balance spoken -> History line.
Run: `docker compose up`, open http://localhost:8000 in Chrome (use the microphone; a typing box is the fallback).
Try: "गुप्ता जी के 500 रुपये लिखो", "रमेश ने 100 दिए", "गुप्ता जी का कितना उधार है". Confirm by saying "हाँ" or tapping.
No API keys required. Parsing is rule-based on the server. The browser's speech recognition and synthesis (Chrome) handle voice. The server never saves before confirmation and re-validates every entry.
Not built yet: stock/inventory, LLM parsing, offline sync, multi-phone login.
