JARVIS v0.8
===========

Local-first Windows assistant.

FEATURES
- Local AI chat through Ollama (default model qwen3:1.7b)
- SQLite conversation history
- Browser speech output and browser speech recognition where supported
- SSM school portal shortcut
- Optional XTTS voice support in the full ZIP distribution

SETUP
1. Install Python 3.11 (64-bit).
2. Install Ollama for Windows from https://ollama.com/download/windows and open it.
3. Run setup.bat.
4. Run setup_model.bat to download qwen3:1.7b.
5. Run start.bat and open http://127.0.0.1:8000 in Chrome.

NOTES
- Chat data is stored locally in data/jarvis.sqlite3.
- Server binds only to 127.0.0.1. Do not expose it to the internet.
- Browser speech recognition support varies; some browser recognition services may process audio online.
- Private voice recordings and audio assets are intentionally excluded from this public GitHub repository.
- Optional XTTS custom voice support is included in the full ZIP but has separate model licensing terms; check the model card before use.
- This is a personal development build and has not been tested on the target Windows PC yet.

TROUBLESHOOTING
If AI is offline, make sure Ollama is running and `ollama list` shows qwen3:1.7b.
If the server is unavailable, keep the start.bat terminal open and refresh localhost:8000.
