from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "jarvis.sqlite3"

OLLAMA_URL = os.getenv("JARVIS_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL_NAME = os.getenv("JARVIS_MODEL", "qwen3:1.7b")
VOICE_REFERENCE = ROOT / "voice_reference.wav"
VOICE_ENABLED = os.getenv("JARVIS_ENABLE_XTTS", "0").strip().lower() in {"1", "true", "yes"}
MAX_HISTORY = 16

app = FastAPI(title="JARVIS v0.8", version="0.8.0")
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")

_tts = None
_tts_error: Optional[str] = None
_tts_lock = threading.Lock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id, id)")


@app.on_event("startup")
def startup() -> None:
    init_db()


class NewChatRequest(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=80)


class ChatRequest(BaseModel):
    chat_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=700)


def make_chat(title: str = "New conversation") -> dict:
    chat_id = str(uuid.uuid4())
    stamp = now_iso()
    with db() as conn:
        conn.execute(
            "INSERT INTO chats(id, title, created_at, updated_at) VALUES(?,?,?,?)",
            (chat_id, title.strip()[:80] or "New conversation", stamp, stamp),
        )
    return {"id": chat_id, "title": title, "created_at": stamp, "updated_at": stamp}


async def ollama_status() -> dict:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(f"{OLLAMA_URL}/api/tags")
            response.raise_for_status()
            payload = response.json()
        models = [item.get("name", "") for item in payload.get("models", [])]
        available = any(name == MODEL_NAME or name.startswith(MODEL_NAME + ":") for name in models)
        return {
            "online": True,
            "model": MODEL_NAME,
            "model_available": available,
            "models": models,
            "message": "AI model ready." if available else f"Ollama is running, but {MODEL_NAME} is not installed.",
        }
    except Exception:
        return {
            "online": False,
            "model": MODEL_NAME,
            "model_available": False,
            "models": [],
            "message": "Ollama is not running. Install/open Ollama, then download the selected model.",
        }


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
async def health():
    ai = await ollama_status()
    return {
        "version": "0.8.0",
        "ready": ai["online"] and ai["model_available"],
        "ai": ai,
        "custom_voice_enabled": VOICE_ENABLED,
        "custom_voice_reference_found": VOICE_REFERENCE.exists(),
    }


@app.get("/api/status")
async def api_status():
    ai = await ollama_status()
    return {
        "version": "0.8.0",
        "ai": ai,
        "custom_voice_enabled": VOICE_ENABLED,
        "custom_voice_reference_found": VOICE_REFERENCE.exists(),
        "database": "ready" if DB_PATH.exists() else "initializing",
    }


@app.get("/api/chats")
def list_chats():
    with db() as conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM chats ORDER BY updated_at DESC"
        ).fetchall()
    return {"chats": [dict(row) for row in rows]}


@app.post("/api/chats")
def create_chat(request: NewChatRequest):
    chat = make_chat(request.title)
    return {"chat": chat}


@app.get("/api/chats/{chat_id}/messages")
def get_messages(chat_id: str):
    with db() as conn:
        exists = conn.execute("SELECT id FROM chats WHERE id=?", (chat_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        rows = conn.execute(
            "SELECT id, role, content, created_at FROM messages WHERE chat_id=? ORDER BY id",
            (chat_id,),
        ).fetchall()
    return {"messages": [dict(row) for row in rows]}


@app.delete("/api/chats/{chat_id}")
def delete_chat(chat_id: str):
    with db() as conn:
        conn.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
        result = conn.execute("DELETE FROM chats WHERE id=?", (chat_id,))
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True}


def local_command(message: str) -> Optional[str]:
    command = message.strip().lower()
    if command in {"/help", "jarvis help"}:
        return (
            "I can chat using your local AI model. Try /time or /date for local system information. "
            "Your chats are stored in the JARVIS data folder on this PC."
        )
    if command in {"/time", "what time is it", "tell me the time"}:
        return "Your PC's local time is " + datetime.now().astimezone().strftime("%I:%M:%S %p.")
    if command in {"/date", "what is today's date", "what's today's date"}:
        return "Your PC's local date is " + datetime.now().astimezone().strftime("%A, %d %B %Y.")
    return None


@app.post("/api/chat")
async def chat(request: ChatRequest):
    user_text = request.message.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Please enter a message.")

    with db() as conn:
        chat_row = conn.execute("SELECT id, title FROM chats WHERE id=?", (request.chat_id,)).fetchone()
        if not chat_row:
            raise HTTPException(status_code=404, detail="Conversation not found. Create a new chat and retry.")
        stamp = now_iso()
        conn.execute(
            "INSERT INTO messages(chat_id, role, content, created_at) VALUES(?,?,?,?)",
            (request.chat_id, "user", user_text, stamp),
        )
        if chat_row["title"] == "New conversation":
            title = user_text[:48] + ("…" if len(user_text) > 48 else "")
            conn.execute("UPDATE chats SET title=?, updated_at=? WHERE id=?", (title, stamp, request.chat_id))
        else:
            conn.execute("UPDATE chats SET updated_at=? WHERE id=?", (stamp, request.chat_id))

        rows = conn.execute(
            "SELECT role, content FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT ?",
            (request.chat_id, MAX_HISTORY),
        ).fetchall()
        history = [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]

    reply = local_command(user_text)
    if reply is None:
        system_prompt = (
            "You are JARVIS, a helpful, calm, capable personal AI assistant. "
            "Be accurate, explain uncertainty, and keep answers clear. "
            "The user is a student, so keep explanations age-appropriate. "
            "Never claim to have performed a computer action unless an enabled feature actually did it. "
            "Do not invent live facts or pretend to browse the internet."
        )
        ai = await ollama_status()
        if not ai["online"]:
            raise HTTPException(
                status_code=503,
                detail="The JARVIS AI brain is offline. Open Ollama, then try again. Your message has been saved.",
            )
        if not ai["model_available"]:
            raise HTTPException(
                status_code=503,
                detail=f"The model {MODEL_NAME} is not installed. Open Command Prompt and run: ollama pull {MODEL_NAME}",
            )
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=5.0)) as client:
                response = await client.post(
                    f"{OLLAMA_URL}/api/chat",
                    json={
                        "model": MODEL_NAME,
                        "messages": [{"role": "system", "content": system_prompt}, *history],
                        "stream": False,
                        "keep_alive": "5m",
                        "options": {"temperature": 0.65, "num_ctx": 4096},
                    },
                )
                response.raise_for_status()
                payload = response.json()
                reply = payload.get("message", {}).get("content", "").strip()
                if not reply:
                    raise ValueError("The local model returned an empty response.")
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="The local AI model took too long to respond. Try a shorter message.")
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:500]
            raise HTTPException(status_code=502, detail=f"Ollama returned an error: {detail}")
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Could not get a reply from the local AI model: {exc}")

    with db() as conn:
        conn.execute(
            "INSERT INTO messages(chat_id, role, content, created_at) VALUES(?,?,?,?)",
            (request.chat_id, "assistant", reply, now_iso()),
        )
        conn.execute("UPDATE chats SET updated_at=? WHERE id=?", (now_iso(), request.chat_id))
    return {"reply": reply, "chat_id": request.chat_id}


def load_tts():
    global _tts, _tts_error
    if _tts is not None:
        return _tts
    with _tts_lock:
        if _tts is not None:
            return _tts
        if not VOICE_ENABLED:
            raise RuntimeError("Custom XTTS voice is disabled. Set JARVIS_ENABLE_XTTS=1 after installing the optional voice package.")
        if not VOICE_REFERENCE.exists():
            raise FileNotFoundError("voice_reference.wav is missing. Keep your approved recording in the JARVIS folder.")
        try:
            from TTS.api import TTS
            _tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")
            _tts_error = None
            return _tts
        except Exception as exc:
            _tts_error = str(exc)
            raise


@app.post("/speak")
def speak(request: SpeakRequest):
    try:
        engine = load_tts()
        import numpy as np
        import soundfile as sf
        with _tts_lock:
            audio = engine.tts(
                text=request.text.strip(),
                speaker_wav=str(VOICE_REFERENCE),
                language="en",
            )
        audio_array = np.asarray(audio, dtype=np.float32)
        output = BytesIO()
        sf.write(output, audio_array, 24000, format="WAV", subtype="PCM_16")
        return Response(content=output.getvalue(), media_type="audio/wav")
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Custom voice is unavailable: {exc}")


if __name__ == "__main__":
    import uvicorn
    print("JARVIS v0.8 is starting at http://127.0.0.1:8000")
    print(f"Local AI model: {MODEL_NAME}")
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
