"""Reply-mode neural classifier sidecar.

Loads the ONNX TextCNN exported by course/train/train_reply_mode_nn.py.
It is deliberately optional: the production assistant still uses the LLM +
safety rules, and this service exists to show the deployment path.

    uvicorn app:app --host 127.0.0.1 --port 11021 --app-dir course/services/reply_mode_service
    GET  /health
    POST /predict  {"text": "明天能陪我去青城山吗？"}
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = Path(os.environ.get("REPLY_MODE_MODEL_DIR", ROOT / "course" / "train" / "results" / "reply_mode_nn"))
MODEL_PATH = MODEL_DIR / "model.onnx"
VOCAB_PATH = MODEL_DIR / "vocab.json"
CONFIG_PATH = MODEL_DIR / "config.json"
LABELS = ["chat", "decision", "special"]
MAX_LEN = 64

app = FastAPI(title="reply-mode neural service", version="1.0")
session: ort.InferenceSession | None = None
vocab: dict[str, int] = {}
load_error = ""


def _load() -> None:
    global session, vocab, load_error
    try:
        vocab = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.is_file() else {}
        global MAX_LEN
        MAX_LEN = int(cfg.get("max_len") or 64)
        session = ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])  # ONNX Runtime 加载模型；部署不需要 PyTorch
        load_error = ""
    except Exception as exc:  # noqa: BLE001
        session = None
        load_error = str(exc)[:240]


_load()


class PredictIn(BaseModel):
    text: str


@app.get("/health")
def health():  # 健康检查：只报服务/模型是否加载，不做推理
    return {
        "status": "ok" if session is not None else "down",
        "model": str(MODEL_PATH),
        "error": load_error,
        "backend": "onnxruntime",
    }


@app.post("/predict")
def predict(body: PredictIn):  # 真正的推理接口：text → 字符 id → ONNX → softmax → 三类概率
    if session is None:
        raise HTTPException(status_code=503, detail=f"model not loaded: {load_error}")
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="empty text")
    ids = np.zeros((1, MAX_LEN), dtype=np.int64)  # 字符级 tokenize：和训练时同一套 vocab，越界用 <unk>=1
    for i, ch in enumerate(text[:MAX_LEN]):
        ids[0, i] = vocab.get(ch, 1)
    logits = session.run(None, {"input_ids": ids})[0][0]  # 只做前向；部署时没有反向/梯度
    exp = np.exp(logits - logits.max())
    probs = exp / exp.sum()
    idx = int(probs.argmax())
    return {
        "mode": LABELS[idx],
        "confidence": round(float(probs[idx]), 4),
        "probs": {LABELS[i]: round(float(probs[i]), 4) for i in range(len(LABELS))},
    }
