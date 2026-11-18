"""小零 Web 对话页：文字/按住说话 → 情感/意图 → DeepSeek → TTS。

Run:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe -m uvicorn app:app --host 0.0.0.0 --port 11040 --app-dir D:\\AI_Pri_Ass\\web
"""
from __future__ import annotations

import json
import asyncio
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
from fastapi import BackgroundTasks, FastAPI, File, Form, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel

import qq_adapter
from context_store import store as CONTEXT
from coach import coach
from ocr_engine import ocr_lines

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


class QQMockIn(BaseModel):
    text: str
    user: str = "手机用户"


CONNECTIONS: list[WebSocket] = []


async def broadcast(event: dict) -> None:
    dead = []
    for ws in list(CONNECTIONS):
        try:
            await ws.send_json(event)
        except Exception:
            dead.append(ws)
    for ws in dead:
        if ws in CONNECTIONS:
            CONNECTIONS.remove(ws)


async def handle_qq(msg: dict) -> dict:
    """Run the same agent pipeline and push the result to the Web display."""
    cid = f"qq:{msg.get('platform')}:{msg.get('user')}:{msg.get('group')}"
    group_key = f"qq:{msg.get('platform')}:{msg.get('group') or msg.get('user')}"
    prior_raw = CONTEXT.get(group_key, 12)
    prior = [
        {
            "role": m.get("role") if m.get("role") in ("user", "assistant") else "user",
            "content": ((m.get("user") + ": ") if m.get("user") else "") + str(m.get("text", "")),
        }
        for m in prior_raw
    ]
    result = await asyncio.to_thread(pipeline, msg["text"], cid, prior)
    CONTEXT.add(group_key, {"role": "user", "user": msg.get("user", ""), "text": msg["text"]})
    CONTEXT.add(group_key, {"role": "assistant", "user": "小零", "text": result["reply"]})
    event = {
        "type": "qq_message",
        "platform": msg.get("platform"),
        "group": msg.get("group", ""),
        "user": msg.get("user", ""),
        "text": msg["text"],
        "reply": result["reply"],
        "user_emotion": result["user"],
        "assistant": result["assistant"],
        "audio_url": result["audio_url"],
        "latency_ms": result["latency_ms"],
        "llm_backend": result.get("llm_backend", ""),
    }
    await broadcast(event)
    sentiment = (event.get("assistant") or {}).get("sentiment", "平静")
    push_pet_event(sentiment, PET_ACTIONS.get(sentiment, "nod"), event.get("audio_url"), event["reply"])
    if qq_adapter.configured():
        event["qq_sent"] = await asyncio.to_thread(qq_adapter.reply, msg, result["reply"])
    else:
        event["qq_sent"] = False
    return event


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


def pipeline(text: str, client_id: str, extra_context: list[dict] | None = None) -> dict:
    t0 = time.time()
    user_emo = emotion(text)
    with LOCK:
        history = list(HISTORIES[client_id])
    if extra_context:
        history = list(extra_context)[-12:] + history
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


# ---------------- scene analysis: image/video -> OCR -> advice (军师) ----------------

MEDIA_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
SENTIMENTS = ("开心", "平静", "生气", "惊讶", "难过")
ACTIONS = ("nod", "smile", "surprise", "serious", "sad")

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


PET_LOCK = threading.Lock()
PET_EVENTS: list[dict] = []
PET_SEQ = 0
PET_LAST = 0.0
PET_ACTIONS = {"开心": "smile", "惊讶": "surprise", "生气": "serious", "难过": "sad", "平静": "nod"}


def push_pet_event(sentiment: str, action: str, audio_url: str | None, text: str) -> int:
    global PET_SEQ
    with PET_LOCK:
        PET_SEQ += 1
        PET_EVENTS.append({
            "id": PET_SEQ, "sentiment": sentiment, "action": action,
            "audio_url": audio_url, "text": text,
        })
        del PET_EVENTS[:-50]
    return PET_SEQ


class PetSay(BaseModel):
    sentiment: str = "平静"
    action: str = "nod"
    audio_url: str | None = None
    text: str = ""


@app.post("/api/pet/say")
def pet_say(body: PetSay):
    """浏览器把「要念的话 + 表情 + 动作」推给桌宠，桌宠轮询取走。"""
    seq = push_pet_event(body.sentiment, body.action, body.audio_url, body.text)
    return {"ok": True, "id": seq}


@app.get("/api/pet/events")
def pet_events(after: int = 0):
    global PET_LAST
    with PET_LOCK:
        PET_LAST = time.time()
        return {"events": [e for e in PET_EVENTS if e["id"] > after], "last": PET_SEQ}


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


def coach_analyze_text(text: str) -> dict:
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
    coach.configure(asyncio.get_running_loop(), broadcast_coach, coach_analyze_text, push_pet_event)
    coach.start()


class CoachSettings(BaseModel):
    enabled: bool | None = None
    auto_speak: bool | None = None


@app.post("/api/coach/capture")
async def coach_capture():
    # [面试考点] OCR/截屏是同步阻塞调用，放进线程池，避免卡住 FastAPI 事件循环。
    return await asyncio.to_thread(coach.capture_once, True)


@app.post("/api/coach/clear")
def coach_clear():
    coach.clear()
    return coach.status()


@app.get("/api/coach/status")
def coach_status():
    return coach.status()


@app.post("/api/coach/settings")
def coach_settings(body: CoachSettings):
    if body.enabled is not None:
        coach.enabled = body.enabled
    if body.auto_speak is not None:
        coach.auto_speak = body.auto_speak
    return coach.status()


@app.websocket("/ws/coach")
async def ws_coach(ws: WebSocket):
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
    }
    out = {}
    for name, url in targets.items():
        try:
            out[name] = requests.get(url, timeout=1.5).json()
        except Exception as exc:  # noqa: BLE001
            out[name] = {"status": "down", "error": str(exc)[:80]}
    out["web"] = {"status": "ok"}
    out["pet"] = {"status": "ok" if time.time() - PET_LAST < 12 else "down"}
    out["qq"] = {"configured": bool(qq_adapter.configured())}
    out["coach"] = {"enabled": coach.enabled, "hotkey": coach.hotkey, "hotkey_ok": coach.hotkey_ok}
    return out


class ContextItem(BaseModel):
    role: str = "user"
    user: str = ""
    text: str


class ContextAnalyzeIn(BaseModel):
    question: str = ""


@app.get("/api/context")
def context_keys():
    return {"keys": CONTEXT.keys()}


@app.post("/api/context/{key}")
def context_add(key: str, body: ContextItem):
    text = body.text.strip()
    if not text:
        return JSONResponse({"error": "empty text"}, status_code=400)
    CONTEXT.add(key, {"role": body.role, "user": body.user, "text": text, "ts": time.time()})
    return {"ok": True, "key": key, "count": len(CONTEXT.get(key, 10000))}


@app.get("/api/context/{key}")
def context_get(key: str, limit: int = 20):
    return {"key": key, "messages": CONTEXT.get(key, limit)}


@app.delete("/api/context/{key}")
def context_clear(key: str):
    CONTEXT.clear(key)
    return {"ok": True}


@app.post("/api/context/{key}/analyze")
def context_analyze(key: str, body: ContextAnalyzeIn):
    msgs = CONTEXT.get(key, 40)
    if not msgs:
        return JSONResponse({"error": "context is empty"}, status_code=400)
    if client is None:
        return JSONResponse({"error": "DeepSeek key missing"}, status_code=503)
    lines = [f"{m.get('user') or m.get('role')}: {m.get('text', '')}" for m in msgs]
    prompt = "以下是群聊记录（按时间顺序）：\n" + "\n".join(lines)
    if body.question:
        prompt += f"\n\n用户想了解：{body.question}"
    system = (
        "你是群聊分析助手。基于给定的群聊记录，总结氛围、主要话题，并给出用户可执行的参与建议。"
        "只输出 JSON：{\"summary\":\"不超过80字\",\"sentiment\":\"开心|平静|生气|惊讶|难过\","
        "\"topics\":[\"最多3个\"],\"suggestions\":[\"最多3条\"]}"
    )
    t0 = time.perf_counter()
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=600,
            timeout=40,
            response_format={"type": "json_object"},
        )
        data = json.loads((resp.choices[0].message.content or "{}").strip())
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": f"analyze failed: {str(exc)[:200]}"}, status_code=502)
    return {
        "key": key,
        "count": len(msgs),
        "summary": data.get("summary", ""),
        "sentiment": data.get("sentiment", "平静"),
        "topics": data.get("topics", []),
        "suggestions": data.get("suggestions", []),
        "latency_ms": round((time.perf_counter() - t0) * 1000),
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "llm": bool(client),
        "llm_fallback": {"ollama": OLLAMA_URL, "local": LOCAL_LLM_URL, "model": OLLAMA_MODEL, "force": LLM_FORCE_OLLAMA},
        "asr": ASR_URL,
        "tts": TTS_URL,
    }


@app.post("/qq/mock")
async def qq_mock(body: QQMockIn):
    """Phone simulator: acts like an @ message and pushes to the Web display."""
    msg = {
        "platform": "qq_mock",
        "group": "demo-group",
        "user": body.user,
        "text": body.text.strip(),
        "msg_id": "",
        "kind": "group",
    }
    if not msg["text"]:
        return JSONResponse({"error": "empty text"}, status_code=400)
    return await handle_qq(msg)


@app.post("/qq/webhook")
async def qq_webhook(request: Request, background: BackgroundTasks):
    """QQ official bot webhook (Ed25519 validation included)."""
    raw = await request.body()
    try:
        body = json.loads(raw)
    except Exception:
        return JSONResponse({"error": "bad json"}, status_code=400)
    if body.get("op") == 13:
        d = body.get("d") or {}
        if not qq_adapter.configured():
            return JSONResponse({"error": "QQ_APP_ID/QQ_CLIENT_SECRET not configured"}, status_code=500)
        return qq_adapter.validation_response(d.get("event_ts", ""), d.get("plain_token", ""))

    # Verify production callbacks when secret is configured.
    sig = request.headers.get("X-Signature-Ed25519", "")
    ts = request.headers.get("X-Signature-Timestamp", "")
    if qq_adapter.configured() and sig and not qq_adapter.verify_webhook(ts, raw, sig):
        return JSONResponse({"error": "bad signature"}, status_code=401)

    msg = qq_adapter.parse_event(body)
    if not msg:
        return {"code": 0}
    background.add_task(handle_qq, msg)
    return {"code": 0}


@app.websocket("/ws/display")
async def ws_display(ws: WebSocket):
    await ws.accept()
    CONNECTIONS.append(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if ws in CONNECTIONS:
            CONNECTIONS.remove(ws)


@app.get("/qq/mock")
def qq_mock_page():
    return FileResponse(WEB / "static" / "qq_mock.html")


@app.get("/display.html")
def display_page():
    return FileResponse(WEB / "static" / "display.html")


@app.get("/")
def index():
    return FileResponse(WEB / "static" / "index.html", headers={"Cache-Control": "no-store"})


app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")
app.mount("/audio", StaticFiles(directory=AUDIO), name="audio")
app.mount("/assistant", StaticFiles(directory=ASSISTANT, html=True), name="assistant")
