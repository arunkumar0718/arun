## JARVIS v0.8

A local-first Windows assistant with Ollama-powered chat, SQLite conversation history, browser voice support, and optional XTTS custom voice output.

### Features
- Local AI chat through Ollama (default: qwen3:1.7b)
- SQLite conversation history
- Existing SSM School Portal shortcut
- Browser voice input and speech output fallback
- Optional custom XTTS voice engine
- Clear server/model status and error messages

### Quick setup
1. Install Python 3.11 (64-bit).
2. Install Ollama for Windows: https://ollama.com/download/windows
3. Run `setup.bat`.
4. Run `setup_model.bat`.
5. Run `start.bat` and open http://127.0.0.1:8000.

See README.txt for full setup and troubleshooting.

### Privacy and local assets
The server binds to 127.0.0.1. Chat history is stored locally in `data/jarvis.sqlite3`. Private voice recordings and audio assets are intentionally excluded from this public repository. Keep your own permitted `voice_reference.wav` in the project root and the optional `dramatic_announcement.mp3` in `web/`.

### Model notes
The default Qwen3 model runs through Ollama. XTTS custom voice is optional and has separate model licensing terms; review the model card before use. This is a personal development project, not a security-audited product.
