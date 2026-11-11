"""小零 Web 对话页：文字/按住说话 → 情感/意图 → DeepSeek → TTS。

Run:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe -m uvicorn app:app --host 0.0.0.0 --port 11040 --app-dir D:\\AI_Pri_Ass\\web
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import uuid
from collections import defaultdict
from pathlib import Path

import requests
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent
AUDIO = WEB / "audio"
AUDIO.mkdir(parents=True, exist_ok=True)
FFMPEG = ROOT / "tools" / "ffmpeg.exe"
PROMPTS = ROOT / "ZerolanLiveRobot" / "resources" / "static" / "prompts" / "tts" / "zh"
ASSISTANT = ROOT / "assistant"
ASR_URL = "http://127.0.0.1:11001/asr/predict"
EMO_URL = "http://127.0.0.1:11020/emotion/predict"
TTS_URL = "http://127.0.0.1:11004/tts/predict"
MODEL = "deepseek-chat"

SYSTEM = (
    "你是“小零”，一名虚拟主播，正在和观众聊天。"
    "说话自然、简短，控制在 40 字以内；不要自称 AI 助手。"
    "根据对方情绪调整语气，但不要过度夸张。"
)

KEY_FILE = ROOT / ".secrets" / "deepseek.key"
API_KEY = KEY_FILE.read_text(encoding="utf-8").strip() if KEY_FILE.is_file() else ""
client = OpenAI(api_key=API_KEY, base_url="https://api.deepseek.com") if API_KEY else None

# Local fallback (Ollama). Qwen2.5-7B-Instruct Q4 fits comfortably in 16 GB.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
LOCAL_LLM_URL = os.environ.get("LOCAL_LLM_URL", "http://127.0.0.1:11435").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")
LLM_FORCE_OLLAMA = os.environ.get("LLM_FORCE_OLLAMA", "0") == "1"

HISTORIES: dict[str, list[dict]] = defaultdict(list)
LOCK = threading.Lock()

app = FastAPI(title="小零 Web", version="1.0")
# 允许把 assistant/ 目录嵌到其他本地项目；生产环境请收紧。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatIn(BaseModel):
    text: str
    client_id: str = "default"


def emotion(text: str) -> dict:
    try:
        r = requests.post(EMO_URL, json={"text": text}, timeout=2)
        r.raise_for_status()
        data = r.json()
        return {
            "sentiment": data["sentiment"]["label"],
            "intent": data["intent"]["label"],
            "toxic": data["toxic"]["label"],
        }
    except Exception:
        return {"sentiment": "平静", "intent": "吐槽", "toxic": "正常"}


def _deepseek(messages: list[dict]) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7,
        max_tokens=160,
        timeout=20,
    )
    return (resp.choices[0].message.content or "").strip()


def _local_chat(messages: list[dict]) -> tuple[str, str]:
    """Try Ollama 11434, then the bundled transformers service 11435."""
    last = None
    for url, backend in ((OLLAMA_URL, "ollama"), (LOCAL_LLM_URL, "local")):
        try:
            r = requests.post(
                f"{url}/api/chat",
                json={
                    "model": OLLAMA_MODEL,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": 0.7, "num_predict": 160, "num_ctx": 2048},
                },
                timeout=60,
            )
            r.raise_for_status()
            reply = (r.json().get("message", {}).get("content") or "").strip()
            if reply:
                return reply, backend
        except Exception as exc:  # noqa: BLE001
            last = exc
    raise RuntimeError(str(last) if last else "no local LLM")


def llm(history: list[dict], text: str) -> tuple[str, str]:
    """Return (reply, backend). DeepSeek first, then local Ollama / HF service."""
    messages = [{"role": "system", "content": SYSTEM}]
    messages += history[-10:]
    messages.append({"role": "user", "content": text})

    if not LLM_FORCE_OLLAMA and client is not None:
        try:
            reply = _deepseek(messages)
            if reply:
                return reply, "deepseek"
        except Exception as exc:  # noqa: BLE001
            print(f"deepseek failed, falling back to local: {str(exc)[:120]}", flush=True)

    try:
        return _local_chat(messages)
    except Exception as exc:  # noqa: BLE001
        print(f"local LLM failed: {str(exc)[:120]}", flush=True)

    return "我这会儿有点卡，稍后再和我说一次吧。", "none"


def tts(text: str, sentiment: str) -> str | None:
    tag = sentiment if sentiment in ("开心", "平静", "生气", "惊讶", "难过") else "平静"
    ref = PROMPTS / f"[zh][{tag}]测试参考音频.wav"
    try:
        r = requests.post(
            TTS_URL,
            json={
                "text": text,
                "text_language": "zh",
                "refer_wav_path": str(ref),
                "prompt_text": "测试参考音频",
                "prompt_language": "zh",
                "audio_type": "wav",
            },
            timeout=90,
        )
        if not r.ok or len(r.content) < 1000:
            return None
        name = f"{uuid.uuid4().hex}.wav"
        (AUDIO / name).write_bytes(r.content)
        return f"/audio/{name}"
    except Exception:
        return None


def pipeline(text: str, client_id: str) -> dict:
    t0 = time.time()
    user_emo = emotion(text)
    with LOCK:
        history = list(HISTORIES[client_id])
    reply, backend = llm(history, text)
    reply_emo = emotion(reply)
    audio = tts(reply, reply_emo["sentiment"])
    with LOCK:
        HISTORIES[client_id] = (history + [
            {"role": "user", "content": text},
            {"role": "assistant", "content": reply},
        ])[-20:]
    return {
        "reply": reply,
        "user": user_emo,
        "assistant": reply_emo,
        "audio_url": audio,
        "latency_ms": round((time.time() - t0) * 1000),
        "llm_backend": backend,
    }


def transcribe(data: bytes) -> str:
    tmp_in = AUDIO / f"{uuid.uuid4().hex}.webm"
    tmp_wav = AUDIO / f"{uuid.uuid4().hex}.wav"
    tmp_in.write_bytes(data)
    try:
        proc = subprocess.run(
            [str(FFMPEG), "-y", "-loglevel", "error", "-i", str(tmp_in), "-ar", "16000", "-ac", "1", str(tmp_wav)],
            capture_output=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.decode("utf-8", "ignore")[:200])
        with open(tmp_wav, "rb") as f:
            r = requests.post(
                ASR_URL,
                files={"audio": f},
                data={"json": json.dumps({"audio_path": "", "channels": 1, "sample_rate": 16000})},
                timeout=30,
            )
        r.raise_for_status()
        return r.json().get("transcript", "")
    finally:
        tmp_in.unlink(missing_ok=True)
        tmp_wav.unlink(missing_ok=True)


@app.post("/api/chat")
def chat(body: ChatIn):
    text = body.text.strip()
    if not text:
        return JSONResponse({"error": "empty text"}, status_code=400)
    return pipeline(text, body.client_id)


@app.post("/api/voice_chat")
async def voice_chat(audio: UploadFile = File(...), client_id: str = Form("default")):
    try:
        transcript = transcribe(await audio.read())
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": f"ASR failed: {exc}"}, status_code=500)
    if not transcript.strip():
        return JSONResponse({"error": "没有听清，再说一次？"}, status_code=400)
    result = pipeline(transcript, client_id)
    result["transcript"] = transcript
    return result


@app.get("/health")
def health():
    return {
        "status": "ok",
        "llm": bool(client),
        "llm_fallback": {"ollama": OLLAMA_URL, "local": LOCAL_LLM_URL, "model": OLLAMA_MODEL, "force": LLM_FORCE_OLLAMA},
        "asr": ASR_URL,
        "tts": TTS_URL,
    }


@app.get("/")
def index():
    return FileResponse(WEB / "static" / "index.html")


app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")
app.mount("/audio", StaticFiles(directory=AUDIO), name="audio")
app.mount("/assistant", StaticFiles(directory=ASSISTANT, html=True), name="assistant")
