"""小零 Web 对话页：文字/按住说话 → 情感/意图 → DeepSeek → TTS。

Run:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe -m uvicorn app:app --host 0.0.0.0 --port 11040 --app-dir D:\\AI_Pri_Ass\\web
"""
from __future__ import annotations

import json
import asyncio
import hashlib
import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from collections import defaultdict
from pathlib import Path

import requests
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel
from sqlalchemy import func, select, text

from api_config import load_api_config, mask_key, save_api_config
from auth import get_current_user, issue_handoff, optional_user, require_csrf, require_perm
from cache import CACHE
from coach import coach
from monitor import snapshot as monitor_snapshot
from stack_manager import get_job as get_stack_job, start_stack
from desktop_launcher import start_desktop
from event_detector import decision_prompt, rule_mode
from db import AuthSession, Conversation, Feedback, ImportantEvent, Message, PetSetting, ReplyCorrection, ReplyEvent, SessionLocal, User, get_db, init_db, utcnow
from routes_admin import router as admin_router
from security import SESSION_COOKIE, token_hash
from routes_auth import router as auth_router
from ocr_engine import ocr_lines
from importance import importance_of as rule_importance

ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent
AUDIO = WEB / "audio"
AUDIO.mkdir(parents=True, exist_ok=True)
FFMPEG = ROOT / "tools" / "ffmpeg.exe"
PROMPTS = ROOT / "course" / "assets" / "tts_prompts"
ASR_URL = "http://127.0.0.1:11001/asr/predict"
EMO_URL = "http://127.0.0.1:11020/emotion/predict"
TTS_URL = "http://127.0.0.1:11004/tts/predict"
TTS_LAST_BACKEND = "none"
QWEN_TTS_MODEL = os.environ.get("QWEN_TTS_MODEL", "qwen-audio-3.0-tts-flash")
QWEN_TTS_VOICE = os.environ.get("QWEN_TTS_VOICE", "longanxiaoxin")
def _tts_voice_from_config() -> str:
    """Voice can be changed without code by editing config/tts_voice.txt."""
    try:
        p = ROOT / "config" / "tts_voice.txt"
        return p.read_text(encoding="utf-8").strip().splitlines()[0].strip()
    except Exception:
        return ""


EDGE_TTS_VOICE = (
    os.environ.get("EDGE_TTS_VOICE", "").strip()
    or _tts_voice_from_config()
    or "zh-CN-XiaoxiaoNeural"
)
try:
    import qwen_tts
except Exception:  # optional provider; edge remains available
    qwen_tts = None
# 默认使用免费的 edge-tts；Qwen 仅在显式设置 ZLR_TTS_PROVIDER=qwen 时启用。
TTS_PROVIDER = os.environ.get("ZLR_TTS_PROVIDER", "edge").strip().lower()
MODEL = "deepseek-chat"

SYSTEM = (
    "你是“小零”，一个聊天回复助手，正在帮用户理解对方消息。"
    "说话自然、简短，控制在 40 字以内；不要自称 AI 助手。"
    "根据对方情绪调整语气，但不要过度夸张。"
)

KEY_FILE = ROOT / ".secrets" / "deepseek.key"
API_KEY = KEY_FILE.read_text(encoding="utf-8").strip() if KEY_FILE.is_file() else ""
client = OpenAI(api_key=API_KEY, base_url="https://api.deepseek.com") if API_KEY else None


def refresh_llm() -> dict:
    """从 DB/环境变量重载 API 配置；保存设置或启动时调用。"""
    global client, MODEL
    try:
        cfg = load_api_config()
    except Exception:
        cfg = {"base_url": "https://api.deepseek.com", "model": MODEL, "api_key": API_KEY}
    MODEL = cfg.get("model") or "deepseek-chat"
    key = cfg.get("api_key") or ""
    base = cfg.get("base_url") or "https://api.deepseek.com"
    client = OpenAI(api_key=key, base_url=base, timeout=30, max_retries=1) if key else None
    return cfg

# Local fallback (Ollama). Qwen2.5-7B-Instruct Q4 fits comfortably in 16 GB.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
LOCAL_LLM_URL = os.environ.get("LOCAL_LLM_URL", "http://127.0.0.1:11435").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")
LLM_FORCE_OLLAMA = os.environ.get("LLM_FORCE_OLLAMA", "0") == "1"

HISTORIES: dict[str, list[dict]] = defaultdict(list)
LOCK = threading.Lock()

app = FastAPI(title="小零 Web", version="1.0")
app.include_router(auth_router)
app.include_router(admin_router)

CSRF_EXEMPT = {"/api/auth/login", "/api/auth/register", "/api/auth/handoff", "/api/auth/csrf"}


@app.middleware("http")
async def csrf_guard(request: Request, call_next):
    """所有 /api 写操作默认校验双提交 CSRF；登录/取 token/桌宠本地推送除外。"""
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/") and request.url.path not in CSRF_EXEMPT:
        from security import CSRF_COOKIE
        cookie = request.cookies.get(CSRF_COOKIE, "")
        header = request.headers.get("X-CSRF-Token", "")
        if not cookie or cookie != header:
            return JSONResponse({"detail": "csrf token invalid"}, status_code=403)
    return await call_next(request)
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
    conversation_id: int | None = None


class ConversationPatch(BaseModel):
    title: str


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


def llm(history: list[dict], text: str, system: str = SYSTEM) -> tuple[str, str]:
    """Return (reply, backend). DeepSeek first, then local Ollama / HF service."""
    messages = [{"role": "system", "content": system}]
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


def tts(text: str, sentiment: str, backend: str | None = None, voice: str | None = None) -> str | None:
    """Synthesize to /audio and return its URL.

    Provider order: configured Qwen-Audio-TTS, then local edge-tts. A missing
    DashScope key (401) must never leave the assistant silent.
    """
    tag = sentiment if sentiment in ("开心", "平静", "生气", "惊讶", "难过") else "平静"
    ref = PROMPTS / f"[zh][{tag}]测试参考音频.wav"
    provider = (backend or TTS_PROVIDER or "edge").lower()
    global TTS_LAST_BACKEND
    TTS_LAST_BACKEND = provider
    if provider == "qwen" and qwen_tts is not None:
        try:
            audio = qwen_tts.synthesize(
                text,
                voice=voice or QWEN_TTS_VOICE,
                model=QWEN_TTS_MODEL,
            )
            if audio and len(audio) > 100:
                name = f"{uuid.uuid4().hex}.wav"
                (AUDIO / name).write_bytes(audio)
                TTS_LAST_BACKEND = "qwen"
                return f"/audio/{name}"
        except Exception as exc:  # noqa: BLE001
            print(f"qwen tts failed, falling back to edge: {str(exc)[:160]}", flush=True)
    # Edge fallback (also the explicit edge path).
    TTS_LAST_BACKEND = "edge"
    try:
        payload = {
            "text": text,
            "text_language": "zh",
            "refer_wav_path": str(ref),
            "prompt_text": "测试参考音频",
            "prompt_language": "zh",
            "audio_type": "wav",
            "backend": "edge",
            "voice": voice if provider == "edge" and voice else EDGE_TTS_VOICE,
        }
        r = requests.post(
            TTS_URL,
            json=payload,
            timeout=25,
        )
        if not r.ok or len(r.content) < 1000:
            print(f"edge tts failed: status={r.status_code} bytes={len(r.content)}", flush=True)
            return None
        name = f"{uuid.uuid4().hex}.wav"
        (AUDIO / name).write_bytes(r.content)
        return f"/audio/{name}"
    except Exception as exc:  # noqa: BLE001
        print(f"edge tts exception: {str(exc)[:160]}", flush=True)
        return None


def pipeline(text: str, client_id: str, extra_context: list[dict] | None = None) -> dict:
    t0 = time.time()
    user_emo = emotion(text)
    with LOCK:
        history = list(HISTORIES[client_id])
    if extra_context is not None:
        history = list(extra_context)[-12:]
    system = SYSTEM
    persona = read_pet_config().get("persona_prompt") or ""
    if persona:
        system = f"{SYSTEM}\n\n用户补充的人格设定：{persona[:1200]}"
    reply, backend = llm(history, text, system)
    reply_emo = emotion(reply)
    audio = tts(reply, reply_emo["sentiment"])
    if extra_context is None:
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


def get_conversation(db, user_id: int, conversation_id: int | None) -> Conversation:
    if conversation_id:
        conv = db.scalar(select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id))
        if not conv:
            raise HTTPException(status_code=404, detail="conversation not found")
        return conv
    conv = Conversation(user_id=user_id, title="新对话")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def conversation_history(db, conv: Conversation, limit: int = 12) -> list[dict]:
    rows = db.scalars(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.id.desc()).limit(limit)
    ).all()
    return [{"role": m.role, "content": m.content} for m in reversed(rows)]


def run_chat_turn(db, user, text: str, conversation_id: int | None) -> dict:
    conv = get_conversation(db, user.id, conversation_id)
    history = conversation_history(db, conv)
    db.add(Message(conversation_id=conv.id, user_id=user.id, role="user", content=text))
    if conv.title == "新对话":
        conv.title = text.replace("\n", " ").strip()[:18] or "新对话"
    conv.updated_at = utcnow()
    db.commit()

    result = pipeline(text, f"user:{user.id}", history)
    db.add(Message(
        conversation_id=conv.id, user_id=user.id, role="assistant", content=result["reply"],
        emotion=result["assistant"].get("sentiment", ""), latency_ms=result.get("latency_ms", 0),
    ))
    conv.updated_at = utcnow()
    db.commit()
    result["conversation_id"] = conv.id
    result["title"] = conv.title
    return result


@app.post("/api/chat")
def chat(body: ChatIn, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    text = body.text.strip()
    if not text:
        return JSONResponse({"error": "empty text"}, status_code=400)
    return run_chat_turn(db, user, text, body.conversation_id)


@app.post("/api/voice_chat")
async def voice_chat(
    audio: UploadFile = File(...),
    client_id: str = Form("default"),
    conversation_id: int | None = Form(None),
    user=Depends(require_perm("chat.use")),
    db=Depends(get_db),
):
    try:
        transcript = transcribe(await audio.read())
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": f"ASR failed: {exc}"}, status_code=500)
    if not transcript.strip():
        return JSONResponse({"error": "没有听清，再说一次？"}, status_code=400)
    result = run_chat_turn(db, user, transcript, conversation_id)
    result["transcript"] = transcript
    return result


@app.get("/api/conversations")
def list_conversations(user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    rows = db.scalars(
        select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc())
    ).all()
    out = []
    for c in rows:
        count = db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == c.id))
        out.append({
            "id": c.id, "title": c.title, "message_count": count or 0,
            "created_at": c.created_at.isoformat(timespec="seconds"),
            "updated_at": c.updated_at.isoformat(timespec="seconds"),
        })
    return {"conversations": out}


@app.post("/api/conversations")
def create_conversation(user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    conv = Conversation(user_id=user.id, title="新对话")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"id": conv.id, "title": conv.title}


@app.get("/api/conversations/{cid}/messages")
def conversation_messages(cid: int, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    conv = db.scalar(select(Conversation).where(Conversation.id == cid, Conversation.user_id == user.id))
    if not conv:
        raise HTTPException(status_code=404, detail="conversation not found")
    rows = db.scalars(select(Message).where(Message.conversation_id == cid).order_by(Message.id)).all()
    return {
        "conversation": {"id": conv.id, "title": conv.title},
        "messages": [
            {
                "id": m.id, "role": m.role, "text": m.content,
                "meta": (f"{m.emotion} · {m.latency_ms} ms" if m.role == "assistant" and m.emotion else ""),
                "created_at": m.created_at.isoformat(timespec="seconds"),
            }
            for m in rows
        ],
    }


@app.patch("/api/conversations/{cid}")
def rename_conversation(cid: int, body: ConversationPatch, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    conv = db.scalar(select(Conversation).where(Conversation.id == cid, Conversation.user_id == user.id))
    if not conv:
        raise HTTPException(status_code=404, detail="conversation not found")
    title = body.title.strip()[:80]
    if not title:
        raise HTTPException(status_code=400, detail="empty title")
    conv.title = title
    conv.updated_at = utcnow()
    db.commit()
    return {"ok": True, "id": conv.id, "title": conv.title}


@app.delete("/api/conversations/{cid}")
def delete_conversation(cid: int, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    conv = db.scalar(select(Conversation).where(Conversation.id == cid, Conversation.user_id == user.id))
    if not conv:
        raise HTTPException(status_code=404, detail="conversation not found")
    db.delete(conv)
    db.commit()
    return {"ok": True}


# ---------------- scene analysis: image/video -> OCR -> advice (军师) ----------------

MEDIA_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
SENTIMENTS = ("开心", "平静", "生气", "惊讶", "难过")
ACTIONS = ("nod", "smile", "surprise", "serious", "sad")
IMPORTANT_WORDS = (
    "喜欢你", "爱你", "想你", "想和你在", "一直这样", "在一起", "依赖你", "吃醋",
    "牵手", "抱抱", "亲亲", "情侣", "情话", "约定", "变好", "遇见你", "幸运",
    "站你这边", "新鲜感", "真诚", "一夜", "晚安", "想见你", "第一次注意到",
)
SPECIAL_WORDS = (
    "借钱", "转账", "分手", "告诉我", "别告诉", "隐私", "自杀", "不想活", "威胁",
    "举报", "违法", "生病", "丧事", "家暴", "打我", "安全",
)


class AssistantSuggestIn(BaseModel):
    text: str
    incoming: str = ""
    contact: str = "对方"
    hotkey: str = "Ctrl+Alt+Enter"
    history: str = ""
    persona: str = ""


class ReplyCorrectionIn(BaseModel):
    reply_event_id: int | None = None
    incoming: str = ""
    original_reply: str = ""
    corrected_reply: str
    corrected_mode: str = ""


def _correction_dict(c: ReplyCorrection) -> dict:
    return {
        "id": c.id,
        "reply_event_id": c.reply_event_id,
        "incoming": c.incoming,
        "original_reply": c.original_reply,
        "corrected_reply": c.corrected_reply,
        "corrected_mode": c.corrected_mode,
        "source": c.source,
        "created_at": c.created_at.isoformat(timespec="seconds") if c.created_at else "",
    }


def importance_of(text: str, mode: str, llm_value: str = "") -> str:
    return rule_importance(text, mode, llm_value)


def remember_important(user_id: int, source: str, incoming: str, reply: str, prompt: str = "", mode: str = "") -> None:
    """Persist only high-importance moments; local DB, user can delete later."""
    if not incoming:
        return
    db = SessionLocal()
    try:
        text = reply or prompt
        latest = db.scalar(
            select(ImportantEvent).where(
                ImportantEvent.user_id == user_id,
                ImportantEvent.incoming == incoming[:1000],
                ImportantEvent.reply == text[:1000],
            ).order_by(ImportantEvent.id.desc()).limit(1)
        )
        if latest:
            return
        db.add(ImportantEvent(user_id=user_id, source=source[:120],
                              incoming=incoming[:1000], reply=text[:1000],
                              mode=(mode or "")[:16]))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


ASSISTANT_PROMPT = (
    "你是用户本人，不是客服、心理医生或聊天助手。先判断对方这条消息属于哪种流程，再决定是否写回复。\n"
    "流程：\n"
    "1) chat：日常闲聊、情绪表达、普通问题。写一条用户会亲手发出去的微信回复，"
    "对方可能连续发来几句，先合成一个意图，不要逐句回；"
    "短、口语、自然，1–2 句，不超过 45 字；先回应对方这句话的情感/关系，不写分析、总结、说教，"
    "不要每次都追问，不编造事实。\n"
    "2) decision：对方在邀请、约时间地点、让用户做选择、需要用户本人答应/拒绝/承诺。"
    "绝对不要替用户答应，reply 必须为空，只给 prompt（提醒用户确认时间/地点/自己的安排）和 say。\n"
    "3) special：疾病、丧事、冲突、借钱、转账、紧急、敏感事件。不要自动生成回复，reply 必须为空，"
    "只给 prompt 和 say，提醒用户自己处理。\n"
    "只依据聊天内容，不编造事实；不要 PUA、操控、贬低。\n"
    "只输出 JSON：{\"mode\":\"chat|decision|special\",\"importance\":\"normal|high\","
    "\"sentiment\":\"开心|平静|生气|惊讶|难过\","
    "\"summary\":\"不超过50字\",\"reply\":\"只有 chat 才填写\",\"prompt\":\"decision/special 时给用户看的一句话\","
    "\"say\":\"给用户听的提示，可选\"}\n"
    "importance=high 表示这条消息有明显情感指向/关系推进，建议用户亲自看一眼，但仍然可以是 chat；"
    "不要因为 high 就把 mode 改成 special。special 只用于借钱、分手、隐私、危险、违法等风险。"
)


def local_reply_mode(text: str) -> dict:  # 调 11021 本地 ONNX；超时/失败返回空，不阻塞主流程
    """Optional local ONNX classifier, used as a safety pre-check/fallback."""
    try:
        r = requests.post("http://127.0.0.1:11021/predict",  # 本地模型 sidecar；1.5 秒超时
                          json={"text": text}, timeout=1.5)
        if r.ok:
            data = r.json()
            return {
                "mode": data.get("mode", ""),
                "confidence": float(data.get("confidence") or 0),
            }
    except Exception:
        pass
    return {}


@app.post("/api/assistant/suggest")
def assistant_suggest(body: AssistantSuggestIn, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    text = body.text.strip()
    if not text:
        return JSONResponse({"error": "empty text"}, status_code=400)
    persona = (body.persona or "").strip()[:800]
    history = (body.history or "").strip()[-2500:]
    contact = (body.contact or "对方").strip()[:40] or "对方"
    hotkey = (body.hotkey or "Ctrl+Alt+Enter").strip()[:40] or "Ctrl+Alt+Enter"
    incoming = (body.text or body.incoming or "").strip()[-800:]
    # Human-in-the-loop memory: recent edits are retrieved as few-shot style
    # examples. They are not used as hard labels for the 3-class TextCNN; a
    # user-confirmed corrected_mode can separately become a review candidate.
    correction_rows = db.scalars(
        select(ReplyCorrection).where(ReplyCorrection.user_id == user.id)
        .order_by(ReplyCorrection.id.desc()).limit(5)
    ).all()
    correction_sig = "|".join(
        f"{c.id}:{c.corrected_reply[:80]}:{c.corrected_mode}" for c in correction_rows
    )
    cache_key = "suggest:" + hashlib.sha1(
        f"{user.id}|{text}|{incoming}|{contact}|{body.persona}|{history}|{correction_sig}".encode("utf-8")
    ).hexdigest()
    cached = CACHE.get_json(cache_key)
    if cached:
        cached["mode"] = cached.get("mode", "chat")
        cached["requires_user"] = bool(cached.get("requires_user", False))
        cached["importance"] = cached.get("importance") or importance_of(incoming, cached["mode"])
        cached["local_model"] = cached.get("local_model") or {}
        cached["cached"] = True
        if cached["importance"] == "high":
            remember_important(user.id, contact, incoming, cached.get("reply") or "", cached.get("prompt") or "", cached.get("mode") or "")
        return cached
    system = ASSISTANT_PROMPT + (f"\n用户人设：{persona}" if persona else "")
    if correction_rows:
        memories = []
        for c in correction_rows:
            item = (
                f"对方：{(c.incoming or '')[:120]}；"
                f"原建议：{(c.original_reply or '')[:160]}；"
                f"用户修正：{(c.corrected_reply or '')[:180]}"
            )
            if c.corrected_mode in ("chat", "decision", "special"):
                item += f"；修正模式：{c.corrected_mode}"
            memories.append(item)
        system += (
            "\n\n用户过去修正过这些建议，优先学习其语气、措辞和边界；"
            "只作风格/决策参考，不要脱离当前消息照抄：\n" + "\n".join(memories)
        )
    content = text[-2500:]
    if history:
        content = f"最近对话（只有对方说的话，不含用户自己的回复）：\n{history}\n\n最新消息：\n{content}"
    t0 = time.perf_counter()
    reply = ""
    sentiment = "平静"
    summary = ""
    prompt = ""
    importance = "normal"
    mode = rule_mode(incoming)
    local = local_reply_mode(incoming)  # 前置预检：本地模型高置信度 decision/special 会升级模式
    if mode == "chat" and local.get("mode") in ("decision", "special") and local.get("confidence", 0) >= 0.62:  # 0.62 阈值：低置信度不抢规则判断
        # The local ONNX model is a safety pre-check, not the final authority.
        mode = local["mode"]
    backend = "rules"
    # Clear decision/special paths do not need an LLM round-trip. The user
    # asked for low latency here: read the text and tell them to handle it.
    if mode in ("decision", "special"):
        reply = ""
        importance = "high"
        if mode == "decision":
            prompt = decision_prompt(incoming, contact)
            summary = "对方需要你本人决定，系统不替你答应。"
            say = (f"{contact}说：{incoming.strip().rstrip('。.!！?？')}，"
                   f"这件事需要你自己决定，我先不替你回复。")
        else:
            prompt = "这条消息涉及风险/敏感内容，先别自动回复；确认对方的状态和你的边界，再自己处理。"
            summary = "特殊/敏感消息，建议用户自己处理。"
            say = (f"{contact}说：{incoming.strip().rstrip('。.!！?？')}，"
                   f"这条消息比较特殊，我不自动回复，请你自己处理。")
        result = {
            "mode": mode,
            "importance": importance,
            "requires_user": True,
            "sentiment": sentiment,
            "summary": summary,
            "prompt": prompt,
            "reply": "",
            "suggestions": [],
            "say": say,
            "audio_url": None,
            "backend": "rules",
            "local_model": local,
            "latency_ms": round((time.perf_counter() - t0) * 1000),
            "cached": False,
        }
        CACHE.set_json(cache_key, result, 120)
        remember_important(user.id, contact, incoming, "", prompt, mode)
        return result
    if client is not None:
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
                temperature=0.35,
                max_tokens=360,
                timeout=45,
                response_format={"type": "json_object"},
            )
            data = json.loads((resp.choices[0].message.content or "{}").strip())
            llm_mode = data.get("mode")
            if llm_mode in ("chat", "decision", "special"):
                mode = llm_mode
            # The safety rule wins for clear invitations/sensitive events.
            rule = rule_mode(incoming)
            if rule == "special":
                mode = "special"
            elif rule == "decision" and mode == "chat":
                mode = "decision"
            sentiment = data.get("sentiment") if data.get("sentiment") in SENTIMENTS else "平静"
            summary = (data.get("summary") or "").strip()
            prompt = (data.get("prompt") or "").strip()[:220]
            reply = (data.get("reply") or "").strip()[:120]
            importance = importance_of(incoming, mode, str(data.get("importance") or ""))
            backend = "deepseek"
        except Exception as exc:  # noqa: BLE001
            print(f"assistant suggest fallback: {str(exc)[:160]}", flush=True)
    if mode == "chat" and not reply:
        reply = "我看到啦，先别急，我在听你说。"
        summary = summary or "先接住情绪，再问清楚对方最在意什么。"
    if mode == "decision":
        reply = ""
        summary = summary or "对方需要你本人做决定，不能替你答应。"
        prompt = prompt or decision_prompt(incoming, contact)
    elif mode == "special":
        reply = ""
        summary = summary or "特殊/敏感消息，建议用户自己处理。"
        prompt = prompt or "这条消息比较特殊，先别自动回复；确认对方的状态和你的边界，再自己说。"
    if mode == "chat":
        say = (f"{contact}说：{incoming.strip().rstrip('。.!！?？')}，"
               f"建议回复：{reply.strip().rstrip('。.!！?？')}，"
               f"确认回复，按下快捷键。")
    elif mode == "decision":
        say = (f"{contact}说：{incoming.strip().rstrip('。.!！?？')}，"
               f"这件事需要你自己决定，我先不替你回复。")
    else:
        say = (f"{contact}说：{incoming.strip().rstrip('。.!！?？')}，"
               f"这条消息比较特殊，我不自动回复，请你自己处理。")
    importance = importance_of(incoming, mode, importance)
    if mode in ("decision", "special"):
        importance = "high"
    result = {
        "mode": mode,
        "importance": importance,
        "requires_user": mode != "chat",
        "sentiment": sentiment,
        "summary": summary,
        "prompt": prompt,
        "reply": reply,
        "suggestions": [{"style": "建议", "text": reply}] if reply else [],
        "say": say,
        "audio_url": None,
        "backend": backend,
        "local_model": local,
        "latency_ms": round((time.perf_counter() - t0) * 1000),
        "cached": False,
    }
    CACHE.set_json(cache_key, result, 120)
    if importance == "high":
        remember_important(user.id, contact, incoming, reply, prompt, mode)
    return result


class AssistantSpeakIn(BaseModel):
    text: str
    sentiment: str = "平静"
    voice: str = ""


class AssistantHeartbeatIn(BaseModel):
    source: str = ""
    state: str = "idle"
    version: str = ""
    voice: str = ""
    hotkey: str = ""
    incoming: str = ""
    reply: str = ""
    action: str = ""
    mode: str = "chat"
    prompt: str = ""


ASSISTANT_LOCK = threading.Lock()
ASSISTANT_LAST = 0.0
ASSISTANT_INFO: dict = {}


@app.post("/api/assistant/speak")
def assistant_speak(body: AssistantSpeakIn, user=Depends(require_perm("chat.use"))):
    text = (body.text or "").strip()[:160]
    if not text:
        return {"audio_url": None, "backend": "none"}
    t0 = time.perf_counter()
    default_voice = QWEN_TTS_VOICE if TTS_PROVIDER == "qwen" else EDGE_TTS_VOICE
    voice = (body.voice or default_voice).strip()
    url = tts(text, body.sentiment, TTS_PROVIDER, voice)
    if not url:
        raise HTTPException(status_code=503, detail="tts_failed")
    return {"audio_url": url, "backend": TTS_LAST_BACKEND, "voice": voice,
            "latency_ms": round((time.perf_counter() - t0) * 1000)}


@app.post("/api/assistant/heartbeat")
def assistant_heartbeat(body: AssistantHeartbeatIn, user=Depends(require_perm("chat.use"))):
    global ASSISTANT_LAST, ASSISTANT_INFO
    source = (body.source or "")[:120]
    incoming = (body.incoming or "")[:500]
    reply = (body.reply or "")[:500]
    action = (body.action or "generated")[:24]
    with ASSISTANT_LOCK:
        ASSISTANT_LAST = time.time()
        ASSISTANT_INFO = {
            "source": source,
            "state": (body.state or "idle")[:24],
            "version": (body.version or "")[:32],
            "voice": (body.voice or "")[:40],
            "hotkey": (body.hotkey or "")[:40],
            "incoming": incoming,
            "reply": reply,
            "action": action,
            "mode": (body.mode or "chat")[:16],
            "prompt": (body.prompt or "")[:500],
            "user": user.username,
        }
    if incoming and reply:
        db = SessionLocal()
        try:
            latest = db.scalar(
                select(ReplyEvent).where(ReplyEvent.user_id == user.id).order_by(ReplyEvent.id.desc()).limit(1)
            )
            if latest and latest.incoming == incoming and latest.reply == reply:
                if latest.action != action or latest.source != source:
                    latest.action = action
                    latest.source = source
                    db.commit()
            else:
                db.add(ReplyEvent(user_id=user.id, source=source, incoming=incoming, reply=reply, action=action))
                db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
    return {"ok": True}


@app.get("/api/reply-events")
def reply_events(user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    rows = db.scalars(
        select(ReplyEvent).where(ReplyEvent.user_id == user.id).order_by(ReplyEvent.id.desc()).limit(80)
    ).all()
    corrections = db.scalars(
        select(ReplyCorrection).where(ReplyCorrection.user_id == user.id)
        .order_by(ReplyCorrection.id.desc()).limit(200)
    ).all()
    by_event = {}
    for c in corrections:
        if c.reply_event_id and c.reply_event_id not in by_event:
            by_event[c.reply_event_id] = c
    return {
        "events": [
            {
                "id": r.id, "source": r.source, "incoming": r.incoming,
                "reply": r.reply, "action": r.action,
                "created_at": r.created_at.isoformat(timespec="seconds") if r.created_at else "",
                "correction": _correction_dict(by_event[r.id]) if r.id in by_event else None,
            }
            for r in rows
        ]
    }


@app.get("/api/reply-corrections")
def reply_corrections(user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    rows = db.scalars(
        select(ReplyCorrection).where(ReplyCorrection.user_id == user.id)
        .order_by(ReplyCorrection.id.desc()).limit(100)
    ).all()
    return {"corrections": [_correction_dict(r) for r in rows]}


@app.post("/api/reply-corrections")
def reply_correction_create(body: ReplyCorrectionIn, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    corrected = (body.corrected_reply or "").strip()
    if not corrected:
        return JSONResponse({"error": "修改后的回复不能为空"}, status_code=400)
    event = None
    if body.reply_event_id:
        event = db.scalar(
            select(ReplyEvent).where(ReplyEvent.id == body.reply_event_id, ReplyEvent.user_id == user.id)
        )
        if not event:
            return JSONResponse({"error": "这条回复记录不属于当前用户"}, status_code=404)
    mode = (body.corrected_mode or "").strip().lower()
    if mode not in ("chat", "decision", "special"):
        mode = ""
    row = ReplyCorrection(
        user_id=user.id,
        reply_event_id=event.id if event else None,
        incoming=(body.incoming or (event.incoming if event else "")).strip()[:800],
        original_reply=(body.original_reply or (event.reply if event else "")).strip()[:800],
        corrected_reply=corrected[:800],
        corrected_mode=mode,
        source=(event.source if event else "")[:120],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "correction": _correction_dict(row)}


@app.get("/api/important-events")
def important_events(user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    rows = db.scalars(
        select(ImportantEvent).where(ImportantEvent.user_id == user.id)
        .order_by(ImportantEvent.favorite.desc(), ImportantEvent.id.desc()).limit(120)
    ).all()
    return {
        "events": [
            {
                "id": r.id, "source": r.source, "incoming": r.incoming,
                "reply": r.reply, "mode": r.mode or rule_mode(r.incoming), "note": r.note,
                "favorite": bool(r.favorite),
                "created_at": r.created_at.isoformat(timespec="seconds") if r.created_at else "",
            }
            for r in rows
        ]
    }


class ImportantPatch(BaseModel):
    note: str | None = None
    favorite: bool | None = None


@app.patch("/api/important-events/{eid}")
def important_patch(eid: int, body: ImportantPatch,
                    user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    row = db.scalar(select(ImportantEvent).where(ImportantEvent.id == eid,
                                                 ImportantEvent.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="event not found")
    if body.note is not None:
        row.note = body.note.strip()[:1000]
    if body.favorite is not None:
        row.favorite = bool(body.favorite)
    db.commit()
    return {"ok": True}


@app.delete("/api/important-events/{eid}")
def important_delete(eid: int, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    row = db.scalar(select(ImportantEvent).where(ImportantEvent.id == eid,
                                                 ImportantEvent.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="event not found")
    db.delete(row)
    db.commit()
    return {"ok": True}


@app.get("/api/health/services")
def health_services(user=Depends(require_perm("chat.use"))):
    return monitor_snapshot()


@app.get("/api/assistant/status")
def assistant_status(user=Depends(require_perm("chat.use"))):
    with ASSISTANT_LOCK:
        last = ASSISTANT_LAST
        info = dict(ASSISTANT_INFO)
    return {
        "online": bool(last and time.time() - last < 12),
        "last_seen": round(last, 3),
        "info": info,
    }


class FeedbackIn(BaseModel):
    category: str = "体验建议"
    content: str
    page: str = ""


class FeedbackPatch(BaseModel):
    status: str | None = None
    admin_reply: str | None = None


def _feedback_row(row: Feedback) -> dict:
    return {
        "id": row.id, "username": row.username, "category": row.category,
        "content": row.content, "page": row.page, "status": row.status,
        "admin_reply": row.admin_reply,
        "created_at": row.created_at.isoformat(timespec="seconds") if row.created_at else "",
    }


@app.get("/api/admin/monitor")
def admin_monitor(user=Depends(require_perm("admin.settings")), db=Depends(get_db)):
    snap = monitor_snapshot()
    with ASSISTANT_LOCK:
        assistant_last = ASSISTANT_LAST
        assistant_info = dict(ASSISTANT_INFO)
    assistant = {
        "online": bool(assistant_last and time.time() - assistant_last < 12),
        "last_seen": round(assistant_last, 3),
        "info": assistant_info,
    }
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass
    users = db.scalar(select(func.count()).select_from(User)) or 0
    feedback_open = db.scalar(select(func.count()).select_from(Feedback).where(Feedback.status == "open")) or 0
    conversations = db.scalar(select(func.count()).select_from(Conversation)) or 0
    model_paths = {
        "sensevoice": ROOT / "course" / "models" / "sensevoice" / "model.int8.onnx",
        "roberta4": ROOT / "course" / "models" / "roberta4_affect.onnx",
        "cosyvoice2": ROOT / "course" / "third_party" / "CosyVoice" / "pretrained_models" / "CosyVoice2-0.5B",
        "qwen": ROOT / "course" / "models" / "Qwen2.5-3B-Instruct",
    }
    models = []
    for name, path in model_paths.items():
        size = 0
        if path.is_file():
            size = path.stat().st_size
        elif path.is_dir():
            size = sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
        models.append({"name": name, "exists": path.exists(), "mb": round(size / 1024 / 1024, 1)})
    try:
        cfg = load_api_config()
        has_llm_key = bool(cfg.get("has_key"))
        llm_model = cfg.get("model") or MODEL
    except Exception:
        has_llm_key, llm_model = False, MODEL
    return {
        "services": snap["services"], "checked_at": snap["checked_at"],
        "db": "ok" if db_ok else "down",
        "cache": CACHE.__class__.__name__,
        "assistant": assistant,
        "counts": {"users": users, "feedback_open": feedback_open, "conversations": conversations},
        "models": models,
        "llm": {"has_key": has_llm_key, "model": llm_model, "minimal": os.environ.get("ZLR_MINIMAL") == "1"},
        "stack": {"command": str(ROOT / "launch.ps1"), "can_start": True},
    }


@app.post("/api/stack/start")
def stack_start(request: Request, user=Depends(require_perm("chat.use"))):
    local_only(request)
    return start_stack(issue_handoff(user.id, 300), str(request.base_url).rstrip("/"))


@app.get("/api/stack/jobs/{job_id}")
def stack_job(job_id: str, user=Depends(require_perm("chat.use"))):
    job = get_stack_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return job


@app.post("/api/desktop/start")
def desktop_start(request: Request, user=Depends(require_perm("chat.use"))):
    local_only(request)
    return start_desktop(issue_handoff(user.id), str(request.base_url).rstrip("/"))


@app.post("/api/admin/desktop/start")
def admin_desktop_start(request: Request, user=Depends(require_perm("admin.settings"))):
    local_only(request)
    return start_desktop(issue_handoff(user.id), str(request.base_url).rstrip("/"))


@app.post("/api/admin/stack/start")
def admin_stack_start(request: Request, user=Depends(require_perm("admin.settings"))):
    local_only(request)
    return start_stack(issue_handoff(user.id, 300), str(request.base_url).rstrip("/"))


@app.get("/api/admin/stack/jobs/{job_id}")
def admin_stack_job(job_id: str, user=Depends(require_perm("admin.settings"))):
    job = get_stack_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return job



@app.post("/api/feedback")
def feedback_create(body: FeedbackIn, user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    content = body.content.strip()
    if len(content) < 4:
        raise HTTPException(status_code=400, detail="反馈太短")
    if len(content) > 2000:
        raise HTTPException(status_code=400, detail="反馈太长")
    try:
        if int(CACHE.get(f"rl:feedback:{user.id}", 0) or 0) >= 5:
            raise HTTPException(status_code=429, detail="反馈太频繁，请稍后再试")
    except HTTPException:
        raise
    except Exception:
        pass
    row = Feedback(
        user_id=user.id, username=user.username,
        category=(body.category or "体验建议")[:24], content=content,
        page=(body.page or "")[:64],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    try:
        CACHE.incr(f"rl:feedback:{user.id}", 60)
    except Exception:
        pass
    return {"ok": True, "feedback": _feedback_row(row)}


@app.get("/api/feedback")
def feedback_list(user=Depends(require_perm("chat.use")), db=Depends(get_db)):
    from sqlalchemy import select as _select
    codes = {p.code for p in (user.role.permissions if user.role else [])}
    can_manage = "admin.feedback" in codes
    q = _select(Feedback).order_by(Feedback.created_at.desc())
    if not can_manage:
        q = q.where(Feedback.user_id == user.id)
    rows = db.scalars(q.limit(200)).all()
    return {"feedback": [_feedback_row(r) for r in rows], "is_admin": can_manage}


@app.patch("/api/feedback/{fid}")
def feedback_patch(fid: int, body: FeedbackPatch, user=Depends(require_perm("admin.feedback")), db=Depends(get_db)):
    row = db.get(Feedback, fid)
    if not row:
        raise HTTPException(status_code=404, detail="feedback not found")
    if body.status in ("open", "resolved"):
        row.status = body.status
    if body.admin_reply is not None:
        row.admin_reply = body.admin_reply.strip()[:1000]
    row.updated_at = utcnow()
    db.commit()
    return {"ok": True, "feedback": _feedback_row(row)}


ANALYST_SYSTEM = (
    "你是“小零”，用户身边的社交/恋爱军师。用户会给你聊天截图或视频中识别出的文字，"
    "以及场景信息（时间、关系、对话历史、补充说明）。你要判断对话中另一方此刻的情绪，"
    "并给出用户能直接说出口的回复建议。"
    "只依据给定信息推断，不要编造没出现的事实；信息不足时直说“信息有点少”。"
    "不要使用 PUA、操控或贬低对方的话术，建议要真诚、可执行。"
    "若文字里同时有生气和委屈/失落，优先判为“难过”（表面生气、底层委屈）。"
)



def extract_frames(video: Path, out_dir: Path, limit: int = 6) -> list[Path]:
    """Sample one frame every 2s (max `limit` frames) through ffmpeg."""
    pattern = out_dir / "frame_%02d.jpg"
    subprocess.run(
        [str(FFMPEG), "-y", "-loglevel", "error", "-i", str(video),
         "-vf", "fps=1/2,scale='min(1280,iw)':-2",
         "-frames:v", str(limit), str(pattern)],
        capture_output=True,
        timeout=120,
    )
    return sorted(out_dir.glob("frame_*.jpg"))


def media_text(path: Path, workdir: Path) -> tuple[str, int]:
    """Return (ocr_text, frames_used)."""
    if path.suffix.lower() in VIDEO_EXTS:
        frames = extract_frames(path, workdir)
        lines: list[str] = []
        for frame in frames:
            for line in ocr_lines(frame):
                if line not in lines:
                    lines.append(line)
        return "\n".join(lines), len(frames)
    return "\n".join(ocr_lines(path)), 1


def build_analyst_prompt(ocr_text: str, time_text: str, relation: str, history: str, note: str) -> str:
    return (
        "[场景信息]\n"
        f"时间：{time_text or '未提供'}\n"
        f"关系：{relation or '未提供'}\n"
        f"补充：{note or '无'}\n"
        f"对话历史：\n{history or '无'}\n\n"
        "[画面识别文字]\n"
        f"{ocr_text or '（未识别到文字，只能依据场景信息）'}\n\n"
        "请只输出 JSON，字段如下：\n"
        '{"scene":"一句话场景概括，≤30字","sentiment":"开心|平静|生气|惊讶|难过",'
        '"confidence":0到1的小数,"advice":"2-3句分析+具体策略，口语化","say":"小零要读出来的话，'
        '≤60字，包含一句可直接发的回复","reply":"可直接复制发送的一句话，≤40字",'
        '"action":"nod|smile|surprise|serious|sad"}'
    )


def sidecar_hint(data: dict) -> tuple[str, str, float]:
    sent = data.get("sentiment") if data.get("sentiment") in SENTIMENTS else "平静"
    try:
        conf = max(0.0, min(1.0, float(data.get("confidence", 0.6))))
    except Exception:  # noqa: BLE001
        conf = 0.6
    action = data.get("action") if data.get("action") in ACTIONS else {
        "开心": "smile", "生气": "serious", "惊讶": "surprise", "难过": "sad", "平静": "nod",
    }[sent]
    return sent, action, conf


@app.post("/api/analyze")
async def analyze_media(
    file: UploadFile = File(...),
    time_text: str = Form(""),
    relation: str = Form(""),
    history: str = Form(""),
    user=Depends(require_perm("chat.use")),
    note: str = Form(""),
    client_id: str = Form("default"),
):
    if client is None:
        return JSONResponse({"error": "DeepSeek key missing: .secrets/deepseek.key"}, status_code=503)
    t0 = time.perf_counter()
    raw = await file.read()
    if not raw:
        return JSONResponse({"error": "空文件"}, status_code=400)
    if len(raw) > 80 * 1024 * 1024:
        return JSONResponse({"error": "文件超过 80 MB，请压缩或截取片段"}, status_code=413)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in MEDIA_EXTS:
        return JSONResponse({"error": f"不支持的格式：{ext or '未知'}"}, status_code=415)

    work = Path(tempfile.mkdtemp(prefix="analyze_", dir=str(AUDIO)))
    src = work / f"input{ext}"
    src.write_bytes(raw)
    ocr_error = ""
    frames = 0
    try:
        try:
            ocr_text, frames = media_text(src, work)
        except Exception as exc:  # noqa: BLE001
            ocr_text, ocr_error = "", str(exc)[:200]
        ocr_ms = round((time.perf_counter() - t0) * 1000)

        prompt = build_analyst_prompt(ocr_text, time_text, relation, history, note)
        messages = [
            {"role": "system", "content": ANALYST_SYSTEM},
            {"role": "user", "content": prompt},
        ]
        llm_t0 = time.perf_counter()
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=0.4,
                max_tokens=600,
                timeout=40,
                response_format={"type": "json_object"},
            )
            content = (resp.choices[0].message.content or "{}").strip()
            if content.startswith("```"):
                content = content.strip("`")
                content = content.split("\n", 1)[1] if "\n" in content else content
            data = json.loads(content)
        except Exception as exc:  # noqa: BLE001
            return JSONResponse({"error": f"分析失败：{str(exc)[:200]}"}, status_code=502)
        llm_ms = round((time.perf_counter() - llm_t0) * 1000)

        sent, action, conf = sidecar_hint(data)
        say = (data.get("say") or data.get("reply") or "").strip()
        audio = tts(say, sent) if say else None
        total_ms = round((time.perf_counter() - t0) * 1000)
        return {
            "ok": True,
            "ocr_text": ocr_text,
            "ocr_error": ocr_error,
            "frames": frames,
            "scene": (data.get("scene") or "").strip(),
            "sentiment": sent,
            "confidence": round(conf, 2),
            "advice": (data.get("advice") or "").strip(),
            "say": say,
            "reply": (data.get("reply") or "").strip(),
            "action": action,
            "audio_url": audio,
            "ocr_ms": ocr_ms,
            "llm_ms": llm_ms,
            "latency_ms": total_ms,
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


PET_DEFAULTS = {
    "persona_name": "小零",
    "persona_prompt": "",
    "confirm_hotkey": "Ctrl+Alt+Enter",
}


def read_pet_config(db=None) -> dict:
    own = db is None
    db = db or SessionLocal()
    try:
        row = db.get(PetSetting, 1)
        data = json.loads(row.data) if row and row.data else {}
        return {**PET_DEFAULTS, **data}
    except Exception:
        return dict(PET_DEFAULTS)
    finally:
        if own:
            db.close()


def write_pet_config(data: dict) -> dict:
    db = SessionLocal()
    try:
        row = db.get(PetSetting, 1)
        if not row:
            row = PetSetting(id=1, data="{}")
            db.add(row)
        merged = {**PET_DEFAULTS, **data}
        row.data = json.dumps(merged, ensure_ascii=False)
        db.commit()
        return merged
    finally:
        db.close()


def local_only(request: Request) -> None:
    host = (request.client.host if request.client else "") or ""
    if host not in ("127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost"):
        raise HTTPException(status_code=403, detail="local access only")


class PersonaSettingsIn(BaseModel):
    persona_name: str | None = None
    persona_prompt: str | None = None


class HotkeySettingsIn(BaseModel):
    confirm_hotkey: str = "Ctrl+Alt+Enter"


class ApiSettingsIn(BaseModel):
    base_url: str
    model: str
    api_key: str | None = None


@app.get("/api/persona")
def persona_get(request: Request, db=Depends(get_db), user=Depends(require_perm("chat.use"))):
    local_only(request)
    return read_pet_config(db)


@app.put("/api/persona")
def persona_put(body: PersonaSettingsIn, request: Request, db=Depends(get_db),
                user=Depends(require_perm("chat.use")), _: None = Depends(require_csrf)):
    local_only(request)
    current = read_pet_config(db)
    updates = body.model_dump(exclude_none=True)
    if "persona_name" in updates:
        updates["persona_name"] = updates["persona_name"].strip()[:32]
    if "persona_prompt" in updates:
        updates["persona_prompt"] = updates["persona_prompt"].strip()[:2000]
    merged = write_pet_config({**current, **updates})
    return {"ok": True, "settings": merged}


@app.get("/api/hotkey")
def hotkey_get(request: Request, user=Depends(require_perm("chat.use"))):
    local_only(request)
    return {"confirm_hotkey": read_pet_config().get("confirm_hotkey") or "Ctrl+Alt+Enter"}


@app.put("/api/hotkey")
def hotkey_put(body: HotkeySettingsIn, request: Request,
               user=Depends(require_perm("chat.use")), _: None = Depends(require_csrf)):
    local_only(request)
    value = (body.confirm_hotkey or "").strip()[:40]
    if not value:
        return JSONResponse({"error": "快捷键不能为空"}, status_code=400)
    # The desktop HUD performs the final Win32 parsing; this only stores the
    # compact key label. Reject obvious junk early so the UI gets feedback.
    if not any(x in value for x in ("Ctrl", "Alt", "Shift", "Win")):
        return JSONResponse({"error": "全局热键至少需要一个修饰键（Ctrl/Alt/Shift/Win）"}, status_code=400)
    current = read_pet_config()
    merged = write_pet_config({**current, "confirm_hotkey": value})
    # Local desktop HUD watches this file, so the shortcut takes effect even
    # if the HUD's heartbeat request is temporarily unavailable.
    try:
        (ROOT / "desktop_app" / "hotkey.json").write_text(
            json.dumps({"confirm_hotkey": merged["confirm_hotkey"]}, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass
    return {"ok": True, "confirm_hotkey": merged["confirm_hotkey"]}


@app.get("/api/admin/llm")
def api_settings_get(request: Request, user=Depends(require_perm("admin.settings"))):
    local_only(request)
    cfg = load_api_config()
    return {
        "base_url": cfg["base_url"], "model": cfg["model"],
        "has_key": cfg["has_key"], "key_hint": cfg["key_hint"],
    }


@app.put("/api/admin/llm")
def api_settings_put(body: ApiSettingsIn, request: Request,
                     user=Depends(require_perm("admin.settings")), _: None = Depends(require_csrf)):
    local_only(request)
    from urllib.parse import urlparse

    base = body.base_url.strip().rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="base_url must be http(s) URL")
    model = body.model.strip()
    if not model:
        raise HTTPException(status_code=400, detail="model is required")
    key = body.api_key.strip() if body.api_key is not None else None
    cfg = save_api_config(base, model, key)
    refresh_llm()
    return {"ok": True, "base_url": cfg["base_url"], "model": cfg["model"], "has_key": cfg["has_key"], "key_hint": cfg["key_hint"]}


@app.post("/api/admin/llm/test")
def api_settings_test(request: Request,
                      user=Depends(require_perm("admin.settings")), _: None = Depends(require_csrf)):
    local_only(request)
    if client is None:
        raise HTTPException(status_code=503, detail="API key not configured")
    t0 = time.time()
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=1,
            timeout=15,
        )
        text = (resp.choices[0].message.content or "").strip()
        return {"ok": True, "model": MODEL, "latency_ms": round((time.time() - t0) * 1000), "sample": text[:20]}
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"ok": False, "error": str(exc)[:240]}, status_code=502)


COACH_CONNECTIONS: list[WebSocket] = []


async def broadcast_coach(event: dict) -> None:
    dead = []
    for ws in list(COACH_CONNECTIONS):
        try:
            await ws.send_json(event)
        except Exception:
            dead.append(ws)
    for ws in dead:
        if ws in COACH_CONNECTIONS:
            COACH_CONNECTIONS.remove(ws)


def coach_analyze_text(text: str, progress=None) -> dict:
    """屏幕 OCR 文本 -> 情绪 + 建议 + 可直接回复的话 + TTS。"""
    if client is None:
        raise RuntimeError("DeepSeek key missing: .secrets/deepseek.key")
    system = (
        "你是用户的聊天军师。下面是电脑屏幕上 OCR 到的聊天内容（可能有识别噪声、顺序错乱）。"
        "请判断当前对话气氛，给用户一条能直接执行的建议，以及一句可以直接发给对方的话。"
        "只依据文字，不要编造；信息不足就直说。不要用 PUA 或操控话术。"
        '只输出 JSON：{"sentiment":"开心|平静|生气|惊讶|难过","summary":"不超过60字",'
        '"advice":"2-3句，口语化","reply":"可直接发送，≤40字","say":"小零要念出来的话，≤60字",'
        '"action":"nod|smile|surprise|serious|sad"}'
    )
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": text[-2000:]}],
        temperature=0.4,
        max_tokens=500,
        timeout=40,
        response_format={"type": "json_object"},
    )
    data = json.loads((resp.choices[0].message.content or "{}").strip())
    sent = data.get("sentiment") if data.get("sentiment") in SENTIMENTS else "平静"
    say = (data.get("say") or data.get("reply") or "").strip()
    action = data.get("action") if data.get("action") in ACTIONS else {
        "开心": "smile", "生气": "serious", "惊讶": "surprise", "难过": "sad", "平静": "nod",
    }[sent]
    if say and progress:
        progress("tts", "正在合成语音…")
    return {
        "sentiment": sent,
        "summary": (data.get("summary") or "").strip(),
        "advice": (data.get("advice") or "").strip(),
        "reply": (data.get("reply") or "").strip(),
        "say": say,
        "action": action,
        "audio_url": tts(say, sent) if say else None,
    }


# [面试考点] FastAPI 生命周期：startup 里注册全局热键线程；生产环境要保证只注册一次（多 worker 会冲突）。
@app.on_event("startup")
async def _coach_startup() -> None:
    init_db()
    refresh_llm()
    coach.configure(asyncio.get_running_loop(), broadcast_coach, coach_analyze_text, None)
    coach.start()


class CoachSettings(BaseModel):
    enabled: bool | None = None
    auto_speak: bool | None = None


@app.post("/api/coach/capture")
async def coach_capture(user=Depends(require_perm("coach.use"))):
    # 打开框选层；真正的 OCR 在用户点击“开始分析”后才执行。
    return await asyncio.to_thread(coach.start_selection, True)


@app.get("/api/coach/sources")
def coach_sources(user=Depends(require_perm("coach.use"))):
    return {"windows": coach.list_sources()}


@app.post("/api/coach/capture-window")
async def coach_capture_window(body: dict, user=Depends(require_perm("coach.use"))):
    try:
        hwnd = int(body.get("hwnd") or 0)
    except Exception:
        raise HTTPException(status_code=400, detail="hwnd 无效")
    if not hwnd:
        raise HTTPException(status_code=400, detail="缺少窗口")
    return await asyncio.to_thread(coach.capture_window_source, hwnd)


@app.post("/api/coach/watch/start")
def coach_watch_start(body: dict, user=Depends(require_perm("coach.use"))):
    try:
        hwnd = int(body.get("hwnd") or 0)
        interval = int(body.get("interval") or 3)
    except Exception:
        raise HTTPException(status_code=400, detail="参数无效")
    if not hwnd:
        raise HTTPException(status_code=400, detail="缺少窗口")
    return coach.start_watch(hwnd, interval)


@app.post("/api/coach/watch/stop")
def coach_watch_stop(user=Depends(require_perm("coach.use"))):
    return coach.stop_watch()


@app.post("/api/coach/analyze-pending")
async def coach_analyze_pending(user=Depends(require_perm("coach.use"))):
    return await asyncio.to_thread(coach.analyze_pending)


@app.post("/api/coach/cancel-pending")
def coach_cancel_pending(user=Depends(require_perm("coach.use"))):
    return coach.cancel_pending()


@app.get("/api/coach/preview")
def coach_preview(user=Depends(require_perm("coach.use"))):
    pending = coach.pending
    if not pending or not pending.get("image"):
        raise HTTPException(status_code=404, detail="没有待分析截图")
    path = Path(pending["image"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="截图已失效")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})


@app.post("/api/coach/clear")
def coach_clear():
    coach.clear()
    return coach.status()


@app.get("/api/coach/status")
def coach_status():
    return coach.status()


@app.post("/api/coach/settings")
def coach_settings(body: CoachSettings, user=Depends(require_perm("coach.use"))):
    if body.enabled is not None:
        coach.enabled = body.enabled
    if body.auto_speak is not None:
        coach.auto_speak = body.auto_speak
    return coach.status()


@app.websocket("/ws/coach")
async def ws_coach(ws: WebSocket):
    token = ws.cookies.get(SESSION_COOKIE)
    db = SessionLocal()
    try:
        sess = db.query(AuthSession).filter(AuthSession.token_hash == token_hash(token or "")).first() if token else None
        if not sess or sess.revoked_at is not None or sess.expires_at <= utcnow() or not sess.user or sess.user.status != "active":
            await ws.close(code=4401)
            return
    finally:
        db.close()
    await ws.accept()
    COACH_CONNECTIONS.append(ws)
    try:
        await ws.send_json({"type": "coach_status", "status": coach.status()})
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if ws in COACH_CONNECTIONS:
            COACH_CONNECTIONS.remove(ws)


@app.get("/api/status")
def status():
    targets = {
        "asr": "http://127.0.0.1:11001/health",
        "tts": "http://127.0.0.1:11004/health",
        "emotion": "http://127.0.0.1:11020/health",
        "reply_mode": "http://127.0.0.1:11021/health",
    }
    out = {}
    for name, url in targets.items():
        try:
            out[name] = requests.get(url, timeout=1.5).json()
        except Exception as exc:  # noqa: BLE001
            out[name] = {"status": "down", "error": str(exc)[:80]}
    out["web"] = {"status": "ok"}
    out["cache"] = {"backend": CACHE.__class__.__name__, "status": "ok"}
    out["coach"] = {"enabled": coach.enabled, "hotkey": coach.hotkey, "hotkey_ok": coach.hotkey_ok}
    return out


@app.get("/health")
def health():
    db_ok = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok",
        "db": "ok" if db_ok else "down",
        "cache": CACHE.__class__.__name__,
        "llm": bool(client),
        "llm_fallback": {"ollama": OLLAMA_URL, "local": LOCAL_LLM_URL, "model": OLLAMA_MODEL, "force": LLM_FORCE_OLLAMA},
        "asr": ASR_URL,
        "tts": TTS_URL,
    }


@app.get("/login")
def login_page():
    return FileResponse(WEB / "static" / "login.html", headers={"Cache-Control": "no-store"})


@app.get("/register")
def register_page():
    return FileResponse(WEB / "static" / "register.html", headers={"Cache-Control": "no-store"})


@app.get("/")
def index(request: Request, db=Depends(get_db)):
    user = optional_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)
    if user.must_change_password:
        return RedirectResponse("/account?change=1", status_code=302)
    codes = {p.code for p in (user.role.permissions if user.role else [])}
    if any(code.startswith("admin.") for code in codes):
        return RedirectResponse("/admin", status_code=302)
    return FileResponse(WEB / "static" / "console.html", headers={"Cache-Control": "no-store"})


@app.get("/console")
def console_page(request: Request, db=Depends(get_db)):
    user = optional_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)
    if user.must_change_password:
        return RedirectResponse("/account?change=1", status_code=302)
    codes = {p.code for p in (user.role.permissions if user.role else [])}
    if any(code.startswith("admin.") for code in codes):
        return RedirectResponse("/admin", status_code=302)
    return FileResponse(WEB / "static" / "console.html", headers={"Cache-Control": "no-store"})


@app.get("/important")
def important_page(request: Request, db=Depends(get_db)):
    user = optional_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)
    if user.must_change_password:
        return RedirectResponse("/account?change=1", status_code=302)
    codes = {p.code for p in (user.role.permissions if user.role else [])}
    if any(code.startswith("admin.") for code in codes):
        return RedirectResponse("/admin", status_code=302)
    return RedirectResponse("/console#important", status_code=302)


@app.get("/chat")
def legacy_chat_page(request: Request, db=Depends(get_db)):
    user = optional_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)
    if user.must_change_password:
        return RedirectResponse("/account?change=1", status_code=302)
    return FileResponse(WEB / "static" / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/account")
def account_page(request: Request, db=Depends(get_db)):
    if not optional_user(request, db):
        return RedirectResponse("/login", status_code=302)
    return FileResponse(WEB / "static" / "account.html", headers={"Cache-Control": "no-store"})


@app.get("/admin")
def admin_page(request: Request, db=Depends(get_db)):
    user = optional_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)
    if user.must_change_password:
        return RedirectResponse("/account?change=1", status_code=302)
    codes = {p.code for p in (user.role.permissions if user.role else [])}
    if not any(code.startswith("admin.") for code in codes):
        return RedirectResponse("/console", status_code=302)
    return FileResponse(WEB / "static" / "admin_console.html", headers={"Cache-Control": "no-store"})


app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")
app.mount("/audio", StaticFiles(directory=AUDIO), name="audio")





