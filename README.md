PDM LIVE DEMO v6.5 — Groq + ElevenLabs + Web Speech fallback

FILES TO REPLACE
================

1. app/main.py
2. app/schemas.py
3. app/static/app.js
4. requirements.txt

Also copy the ElevenLabs variables from .env.example into your existing .env.

DO NOT replace your existing .env with the example file if it already contains
your GROQ_API_KEY.

WHAT THIS UPDATE DOES
=====================

- Groq remains responsible for grounded natural-language reasoning.
- ElevenLabs becomes the primary TTS engine.
- Browser Web Speech is the automatic fallback.
- The selected operator language is sent to the backend with every chat request.
- When a language is explicitly selected, Groq is instructed to answer only in
  that language.
- Speech recognition uses the selected language.
- Normal voice replies use ElevenLabs when Voice replies is ON.
- Critical alarms use ElevenLabs automatically even when Voice replies is OFF.
- If ElevenLabs fails, Web Speech speaks the same text in the same selected locale.
- ElevenLabs API keys remain only on the backend.
- The Digital Twin critical-stop logic from the previous update is preserved.

IMPORTANT
=========

Your current index.html already has the language selector, Speak button and
Voice replies button, so this patch does not replace the frontend layout.

The code expects:
- #voiceLanguage
- #microphoneButton
- #voiceReplyButton

If your current frontend already shows those controls, no HTML change is needed.

INSTALL
=======

source .venv/bin/activate
pip install -r requirements.txt

Then restart:

uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

Browser hard reload:

Ctrl + Shift + R

ELEVENLABS VOICE
================

At minimum configure:

ELEVENLABS_API_KEY=...
ELEVENLABS_VOICE_ID=...

Optional language-specific voice IDs improve accent quality.