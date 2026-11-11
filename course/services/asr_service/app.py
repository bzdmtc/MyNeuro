"""SenseVoice ASR sidecar (sherpa-onnx, CPU) for ZerolanLiveRobot.

Contract: docs/01_接口契约.md
- POST /asr/predict        multipart: json + audio
- POST /asr/stream-predict same; final-only
- GET  /health

Why the ORT preload below: Windows ships C:\\Windows\\System32\\onnxruntime.dll
(1.17.1) which shadows the newer onnxruntime wheel. sherpa-onnx needs the
newer C API, so we load it explicitly before importing sherpa_onnx.
"""
from __future__ import annotations

import ctypes
import io
import json
import logging
import os
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("asr")

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = Path(os.environ.get("SENSEVOICE_MODEL_DIR", ROOT / "course" / "models" / "sensevoice"))
MODEL = MODEL_DIR / "model.int8.onnx"
TOKENS = MODEL_DIR / "tokens.txt"
NUM_THREADS = int(os.environ.get("ASR_THREADS", "2"))


def _preload_onnxruntime() -> None:
    if sys.platform != "win32":
        return
    try:
        import onnxruntime

        capi = Path(onnxruntime.__file__).parent / "capi"
        os.add_dll_directory(str(capi))
        ctypes.WinDLL(str(capi / "onnxruntime.dll"))
        log.info("preloaded onnxruntime %s from %s", onnxruntime.__version__, capi)
    except Exception as exc:  # noqa: BLE001
        log.warning("could not preload onnxruntime: %s", exc)


_preload_onnxruntime()
import sherpa_onnx  # noqa: E402  (must come after the DLL preload)

if not MODEL.is_file() or not TOKENS.is_file():
    raise SystemExit(f"model not found under {MODEL_DIR}; run download_model.py")

log.info("loading SenseVoice: %s", MODEL)
recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
    model=str(MODEL),
    tokens=str(TOKENS),
    use_itn=True,
    num_threads=NUM_THREADS,
    debug=False,
)
_lock = threading.Lock()
started_at = time.time()

app = FastAPI(title="SenseVoice ASR", version="1.0")


def _decode(audio_bytes: bytes) -> tuple[str, float]:
    audio, sample_rate = sf.read(io.BytesIO(audio_bytes), dtype="float32", always_2d=True)
    if audio.shape[1] > 1:
        audio = audio.mean(axis=1)
    else:
        audio = audio[:, 0]
    t0 = time.perf_counter()
    with _lock:
        stream = recognizer.create_stream()
        stream.accept_waveform(sample_rate, audio)
        recognizer.decode_stream(stream)
        text = stream.result.text.strip()
    return text, (time.perf_counter() - t0) * 1000


async def _handle(request: Request, final_only: bool) -> JSONResponse:
    form = await request.form()
    raw_json = form.get("json")
    if raw_json is None:
        return JSONResponse({"error": {"code": "BAD_REQUEST", "message": "missing form field: json"}}, status_code=400)
    try:
        meta = json.loads(raw_json) if isinstance(raw_json, str) else json.loads(raw_json.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": {"code": "BAD_JSON", "message": str(exc)}}, status_code=422)

    if final_only and meta.get("is_final") is False:
        return JSONResponse({"id": str(uuid.uuid4()), "transcript": ""})

    audio = form.get("audio")
    if audio is None:
        return JSONResponse({"error": {"code": "BAD_REQUEST", "message": "missing form field: audio"}}, status_code=400)
    data = await audio.read() if hasattr(audio, "read") else bytes(audio)

    req_id = str(uuid.uuid4())
    t0 = time.perf_counter()
    try:
        text, decode_ms = _decode(data)
    except Exception as exc:  # noqa: BLE001
        log.exception("decode failed req=%s", req_id)
        return JSONResponse({"error": {"code": "ASR_FAILED", "message": str(exc)}}, status_code=500)

    total_ms = (time.perf_counter() - t0) * 1000
    log.info(
        "req=%s bytes=%d decode_ms=%.1f total_ms=%.1f text=%r",
        req_id, len(data), decode_ms, total_ms, text[:80],
    )
    return JSONResponse({"id": req_id, "transcript": text})


@app.post("/asr/predict")
async def asr_predict(request: Request):
    return await _handle(request, final_only=False)


@app.post("/asr/stream-predict")
async def asr_stream_predict(request: Request):
    return await _handle(request, final_only=True)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "model": "sensevoice-small-int8",
        "backend": "sherpa-onnx",
        "version": "1.0",
        "device": "cpu",
        "threads": NUM_THREADS,
        "uptime_s": round(time.time() - started_at, 1),
    }
