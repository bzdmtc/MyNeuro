"""TTS sidecar for ZerolanLiveRobot.

Backends:
- cosyvoice2 via 11005 (primary, local)
- edge (fallback, online)

The config points at this gateway (11004); if Cosy is down it falls back to edge.
Contract: POST /tts/predict  JSON -> audio/wav
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import time

import requests
from pathlib import Path

import edge_tts
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tts")

ROOT = Path(__file__).resolve().parents[3]
CACHE = Path(os.environ.get("TTS_CACHE", ROOT / "course" / "cache" / "tts"))
CACHE.mkdir(parents=True, exist_ok=True)
FFMPEG = Path(os.environ.get("FFMPEG", ROOT / "tools" / "ffmpeg.exe"))
if not FFMPEG.is_file():
    # Laptop install can use a system ffmpeg instead of the bundled tools/.
    found = shutil.which("ffmpeg")
    if found:
        FFMPEG = Path(found)
COSY_URL = os.environ.get("COSY_URL", "http://127.0.0.1:11005/tts/predict")
VOICE = os.environ.get("TTS_VOICE", "zh-CN-XiaoxiaoNeural")

# sentiment -> (rate, pitch, volume)
STYLE = {
    "开心": ("+8%", "+2Hz", "+0%"),
    "平静": ("+0%", "+0Hz", "+0%"),
    "难过": ("-8%", "-2Hz", "+0%"),
    "生气": ("+12%", "+1Hz", "+10%"),
    "惊讶": ("+15%", "+5Hz", "+0%"),
}
started_at = time.time()
app = FastAPI(title="TTS sidecar", version="1.0")


def _sentiment_from_path(path: str) -> str:
    tags = re.findall(r"\[([^\]]+)\]", path or "")
    for tag in tags:
        if tag in STYLE:
            return tag
    for tag in tags:
        if tag.lower() in ("default", "normal", "默认", "正常"):
            return "平静"
    return "平静"


def _cache_path(key: str) -> Path:
    return CACHE / f"{key}.wav"


async def _edge_to_wav(text: str, sentiment: str, voice: str | None = None) -> bytes:
    rate, pitch, volume = STYLE.get(sentiment, STYLE["平静"])
    voice = voice or VOICE
    key = hashlib.sha1(f"{voice}|{rate}|{pitch}|{volume}|{text}".encode("utf-8")).hexdigest()
    wav_path = _cache_path(key)
    if wav_path.is_file() and wav_path.stat().st_size > 1000:
        return wav_path.read_bytes()

    mp3_path = CACHE / f"{key}.{os.getpid()}.{time.time_ns()}.mp3"
    wav_tmp = CACHE / f"{key}.{os.getpid()}.{time.time_ns()}.tmp.wav"
    last_exc = None
    for attempt in range(2):
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume)
            await communicate.save(str(mp3_path))
            if mp3_path.is_file() and mp3_path.stat().st_size > 1000:
                break
            raise RuntimeError("empty edge-tts output")
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            # Leave the unique temp mp3 alone: Windows may still hold the
            # edge-tts file handle; unlinking here caused WinError 32 races.
            if attempt == 0:
                await asyncio.sleep(0.6)
    else:
        raise RuntimeError(f"edge-tts failed twice: {str(last_exc)[:200]}")
    if not FFMPEG.is_file():
        raise RuntimeError(f"ffmpeg not found: {FFMPEG}")
    proc = subprocess.run(
        [str(FFMPEG), "-y", "-loglevel", "error", "-i", str(mp3_path), "-ar", "24000", "-ac", "1", str(wav_tmp)],
        capture_output=True,
    )
    # Unique temp mp3 is intentionally left for the OS/cache cleaner.
    if proc.returncode != 0 or not wav_tmp.is_file() or wav_tmp.stat().st_size <= 1000:
        wav_tmp.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg failed: {proc.stderr.decode('utf-8', 'ignore')[:300]}")
    os.replace(wav_tmp, wav_path)
    return wav_path.read_bytes()


@app.post("/tts/predict")
async def tts_predict(request: Request):
    try:
        query = await request.json()
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": {"code": "BAD_JSON", "message": str(exc)}}, status_code=422)

    text = (query.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": {"code": "EMPTY_TEXT", "message": "text is empty"}}, status_code=400)

    sentiment = _sentiment_from_path(query.get("refer_wav_path", ""))
    t0 = time.perf_counter()
    force_edge = str(query.get("backend") or "").lower() in ("edge", "fast")
    if COSY_URL and not force_edge:
        try:
            r = requests.post(COSY_URL, json=query, timeout=90)
            if r.ok and len(r.content) > 1000:
                log.info("tts cosy chars=%d ms=%.1f bytes=%d", len(text), (time.perf_counter() - t0) * 1000, len(r.content))
                return Response(content=r.content, media_type="audio/wav", headers={"X-Backend": "cosyvoice2"})
            log.warning("cosy returned %s, falling back to edge: %s", r.status_code, r.text[:120])
        except Exception as exc:  # noqa: BLE001
            log.warning("cosy unavailable, falling back to edge: %s", exc)
    try:
        wav = await _edge_to_wav(text, sentiment, query.get("voice"))
    except Exception as exc:  # noqa: BLE001
        log.exception("tts failed")
        return JSONResponse({"error": {"code": "TTS_FAILED", "message": str(exc)}}, status_code=500)
    log.info("tts edge chars=%d sentiment=%s ms=%.1f bytes=%d", len(text), sentiment, (time.perf_counter() - t0) * 1000, len(wav))
    return Response(content=wav, media_type="audio/wav", headers={"X-Backend": "edge"})


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "backend": "edge",
        "voice": VOICE,
        "version": "1.0",
        "ffmpeg": str(FFMPEG),
        "uptime_s": round(time.time() - started_at, 1),
    }

