"""CosyVoice2 TTS sidecar (port 11005).

Loads CosyVoice2-0.5B once, warms up, then serves /tts/predict with emotion
instructions. Keeps the same JSON contract as tts_service.
"""
from __future__ import annotations

import io
import os
import sys
import time
import wave
from pathlib import Path

import soundfile as sf
import torch
import torchaudio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

ROOT = Path(__file__).resolve().parents[3]
COSY = ROOT / "course" / "third_party" / "CosyVoice"
sys.path.insert(0, str(ROOT / "course" / "third_party" / "cosy_stubs"))
sys.path.insert(0, str(COSY))
sys.path.insert(0, str(COSY / "third_party" / "Matcha-TTS"))


def _sf_load(path, **kwargs):
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return torch.from_numpy(data.T), sr


def _sf_save(path, tensor, sr, **kwargs):
    sf.write(str(path), tensor.squeeze(0).cpu().numpy(), sr)


torchaudio.load = _sf_load
torchaudio.save = _sf_save

from cosyvoice.cli.cosyvoice import AutoModel  # noqa: E402

MODEL_DIR = COSY / "pretrained_models" / "CosyVoice2-0.5B"
PROMPT_WAV = COSY / "asset" / "zero_shot_prompt.wav"
PROMPT_TEXT = "希望你以后能够做的比我还好呦。"
STYLE = {
    "开心": "用开心、活泼的语气说<|endofprompt|>",
    "平静": "用平静、温柔的语气说<|endofprompt|>",
    "难过": "用低沉、难过的语气说<|endofprompt|>",
    "生气": "用生气、责备的语气说<|endofprompt|>",
    "惊讶": "用惊讶的语气说<|endofprompt|>",
}

print("loading CosyVoice2...", flush=True)
t0 = time.time()
model = AutoModel(model_dir=str(MODEL_DIR))
print(f"loaded in {time.time() - t0:.1f}s", flush=True)
# Warm up CUDA kernels so the first real request is not 17 s.
print("warming up...", flush=True)
for _ in model.inference_instruct2("你好。", STYLE["平静"], str(PROMPT_WAV), stream=False):
    pass
print("ready", flush=True)

app = FastAPI(title="CosyVoice2 TTS", version="1.0")
started = time.time()


def _sentiment(path: str) -> str:
    for tag in STYLE:
        if f"[{tag}]" in (path or ""):
            return tag
    return "平静"


def _wav_bytes(tensor, sr: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((tensor.squeeze(0).cpu().numpy() * 32767).astype("int16").tobytes())
    return buf.getvalue()


@app.post("/tts/predict")
async def tts_predict(request: Request):
    q = await request.json()
    text = (q.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": {"code": "EMPTY_TEXT", "message": "text is empty"}}, status_code=400)
    sentiment = _sentiment(q.get("refer_wav_path", ""))
    instruct = STYLE.get(sentiment, STYLE["平静"])
    t0 = time.perf_counter()
    try:
        chunks = []
        for j in model.inference_instruct2(text, instruct, str(PROMPT_WAV), stream=False):
            chunks.append(j["tts_speech"])
        wav = torch.cat(chunks, dim=1)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": {"code": "TTS_FAILED", "message": str(exc)}}, status_code=500)
    ms = (time.perf_counter() - t0) * 1000
    print(f"tts chars={len(text)} sentiment={sentiment} ms={ms:.0f} audio={wav.shape[-1] / model.sample_rate:.2f}s", flush=True)
    return Response(content=_wav_bytes(wav, model.sample_rate), media_type="audio/wav", headers={"X-Backend": "cosyvoice2"})


@app.get("/health")
async def health():
    return {"status": "ok", "backend": "cosyvoice2", "model": str(MODEL_DIR), "sample_rate": model.sample_rate, "uptime_s": round(time.time() - started, 1)}
