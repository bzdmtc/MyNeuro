"""Emotion/intent sidecar.

Contract: docs/01_接口契约.md
Loads course/models/danmaku_affect.onnx when present; otherwise falls back to
the rule-based backend so the robot can still run.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "course" / "models" / "danmaku_affect.onnx"
VOCAB = ROOT / "course" / "models" / "vocab.json"
MAX_LEN = 48

SENT = ["开心", "平静", "难过", "生气", "惊讶"]
INTENT = ["打招呼", "提问", "求互动", "指挥", "吐槽"]
TOXIC = ["正常", "攻击"]

POS = ["哈哈", "好", "喜欢", "厉害", "牛", "漂亮", "可爱", "谢谢", "爱", "棒", "笑", "支持", "加油", "优秀", "绝了", "舒服", "帅"]
NEG = ["菜", "烂", "差", "垃圾", "恶心", "滚", "丑", "无语", "失望", "难受", "哭", "崩", "拉胯", "退钱", "举报", "气"]
SURPRISE = ["没想到", "竟然", "居然", "卧槽", "啊这", "震惊", "天哪"]
QUESTION = ["?", "？", "吗", "呢", "怎么", "什么", "为什么", "多少", "哪", "谁", "几点", "能不能"]
CMD = ["打开", "关闭", "调", "音量", "搜索", "查一下", "播放", "暂停", "截图", "关机", "静音"]
INTERACT = ["唱", "跳", "讲", "来一个", "整活", "表演", "推荐", "点歌", "模仿"]
GREET = ["你好", "早安", "晚安", "哈喽", "hello", "hi", "来了", "拜拜", "再见"]
TOXIC_WORDS = ["傻", "脑残", "废物", "垃圾", "滚", "死", "妈", "操", "举报", "引战", "有病"]


def hit(text: str, words: list[str]) -> int:
    return sum(1 for w in words if w in text)


def rules(text: str) -> dict:
    p, n = hit(text, POS), hit(text, NEG)
    if hit(text, SURPRISE):
        sentiment = "惊讶"
    elif p > n:
        sentiment = "开心"
    elif n > p:
        sentiment = "生气"
    else:
        sentiment = "平静"
    if hit(text, CMD):
        intent = "指挥"
    elif hit(text, QUESTION):
        intent = "提问"
    elif hit(text, INTERACT):
        intent = "求互动"
    elif hit(text, GREET):
        intent = "打招呼"
    else:
        intent = "吐槽"
    toxic = "攻击" if hit(text, TOXIC_WORDS) else "正常"
    return {
        "sentiment": {"label": sentiment, "score": 0.55},
        "intent": {"label": intent, "score": 0.55},
        "toxic": {"label": toxic, "score": 0.80 if toxic == "攻击" else 0.55},
    }


def load_onnx():
    if not (MODEL.is_file() and VOCAB.is_file()):
        return None, None
    try:
        import onnxruntime as ort

        sess = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
        vocab = json.loads(VOCAB.read_text(encoding="utf-8"))
        return sess, vocab
    except Exception as exc:  # noqa: BLE001
        print(f"onnx load failed: {exc}")
        return None, None


SESS, VOCAB_MAP = load_onnx()
ROBERTA = ROOT / "course" / "models" / "roberta_affect.onnx"
ROBERTA_DIR = ROOT / "course" / "models" / "roberta_aug"
ROBERTA4 = ROOT / "course" / "models" / "roberta4_affect.onnx"
ROBERTA4_DIR = ROOT / "course" / "models" / "roberta4"


def load_roberta(model_path: Path = ROBERTA, model_dir: Path = ROBERTA_DIR):
    if not model_path.is_file() or not (model_dir / "vocab.txt").is_file():
        return None, None
    try:
        import onnxruntime as ort
        from transformers import AutoTokenizer

        sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        tok = AutoTokenizer.from_pretrained(str(model_dir), use_fast=False)
        return sess, tok
    except Exception as exc:  # noqa: BLE001
        print(f"roberta load failed: {exc}")
        return None, None


R_SESS, R_TOK = load_roberta()
R4_SESS, R4_TOK = load_roberta(ROBERTA4, ROBERTA4_DIR)
MODE = os.environ.get("EMOTION_BACKEND", "rules")
backend = MODE if (MODE in ("onnx", "hybrid", "roberta", "roberta4", "hybrid4") and (SESS is not None or R_SESS is not None or R4_SESS is not None)) else "rules"


def onnx_predict(text: str) -> dict:
    unk = VOCAB_MAP.get("<unk>", 1)
    ids = [VOCAB_MAP.get(ch, unk) for ch in text[:MAX_LEN]]
    ids += [0] * (MAX_LEN - len(ids))
    x = np.array([ids], dtype=np.int64)
    s, i, t = SESS.run(None, {"input_ids": x})

    def pick(logits, labels):
        p = np.exp(logits[0] - logits[0].max())
        p = p / p.sum()
        k = int(p.argmax())
        return {"label": labels[k], "score": float(p[k])}

    return {
        "sentiment": pick(s, SENT),
        "intent": pick(i, INTENT),
        "toxic": pick(t, TOXIC),
    }


def roberta_predict(text: str) -> dict:
    enc = R_TOK(text, truncation=True, max_length=64, padding="max_length", return_tensors="np")
    s, i, t = R_SESS.run(
        None,
        {
            "input_ids": enc["input_ids"].astype(np.int64),
            "attention_mask": enc["attention_mask"].astype(np.int64),
        },
    )

    def pick(logits, labels):
        p = np.exp(logits[0] - logits[0].max())
        p = p / p.sum()
        k = int(p.argmax())
        return {"label": labels[k], "score": float(p[k])}

    return {
        "sentiment": pick(s, SENT),
        "intent": pick(i, INTENT),
        "toxic": pick(t, TOXIC),
    }


def roberta4_predict(text: str) -> dict:
    enc = R4_TOK(text, truncation=True, max_length=64, padding="max_length", return_tensors="np")
    s, i, t = R4_SESS.run(
        None,
        {
            "input_ids": enc["input_ids"].astype(np.int64),
            "attention_mask": enc["attention_mask"].astype(np.int64),
        },
    )

    def pick(logits, labels):
        p = np.exp(logits[0] - logits[0].max())
        p = p / p.sum()
        k = int(p.argmax())
        return {"label": labels[k], "score": float(p[k])}

    return {
        "sentiment": pick(s, ["开心", "平静", "生气", "惊讶"]),
        "intent": pick(i, ["提问", "求互动", "指挥", "吐槽"]),
        "toxic": pick(t, TOXIC),
    }


def hybrid4_predict(text: str) -> dict:
    """Model first; fall back to rules per task when confidence is low."""
    model = roberta4_predict(text)
    base = rules(text)
    for task in ("sentiment", "intent", "toxic"):
        if model[task]["score"] < 0.6:
            model[task] = base[task]
    return model


app = FastAPI(title="DanmakuAffect", version="1.0")
started = time.time()


@app.post("/emotion/predict")
async def predict(request: Request):
    q = await request.json()
    text = (q.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": {"code": "EMPTY_TEXT", "message": "text is empty"}}, status_code=400)
    t0 = time.perf_counter()
    try:
        if MODE == "hybrid4" and R4_SESS is not None:
            labels = hybrid4_predict(text)
        elif MODE == "roberta4" and R4_SESS is not None:
            labels = roberta4_predict(text)
        elif MODE == "roberta" and R_SESS is not None:
            labels = roberta_predict(text)
        elif SESS is not None and MODE == "onnx":
            labels = onnx_predict(text)
        elif SESS is not None and MODE == "hybrid":
            labels = rules(text)
            labels["sentiment"] = onnx_predict(text)["sentiment"]
        else:
            labels = rules(text)
    except Exception as exc:  # noqa: BLE001
        print(f"onnx predict failed, rules fallback: {exc}")
        labels = rules(text)
    tasks = q.get("tasks") or ["sentiment", "intent", "toxic"]
    out = {k: labels[k] for k in tasks if k in labels}
    versions = {
        "hybrid4": "hybrid4-roberta+rules",
        "roberta4": "roberta4-0.1",
        "roberta": "roberta-aug-0.1",
        "onnx": "textcnn-weak-0.1",
        "hybrid": "hybrid-rules+textcnn",
        "rules": "rules-0.1",
    }
    out["model_version"] = versions.get(backend, "rules-0.1")
    out["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return JSONResponse(out)


@app.get("/emotion/config")
async def config():
    versions = {
        "hybrid4": "hybrid4-roberta+rules",
        "roberta4": "roberta4-0.1",
        "roberta": "roberta-aug-0.1",
        "onnx": "textcnn-weak-0.1",
        "hybrid": "hybrid-rules+textcnn",
        "rules": "rules-0.1",
    }
    return {"confidence_threshold": 0.6, "fallback_to_llm": True, "model_version": versions.get(backend, "rules-0.1")}


@app.get("/health")
async def health():
    if backend in ("roberta4", "hybrid4"):
        model = str(ROBERTA4)
    elif backend == "roberta":
        model = str(ROBERTA)
    elif backend == "onnx":
        model = str(MODEL)
    else:
        model = "rules"
    return {"status": "ok", "backend": backend, "model": model, "uptime_s": round(time.time() - started, 1)}
