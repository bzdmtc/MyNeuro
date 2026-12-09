"""Shared OCR engine (thread-safe).

RapidOCR is the zero-download default. For stronger Chinese recognition set
ZLR_OCR_ENGINE=paddle after installing paddleocr/paddlepaddle; both paths return
the same box format so chat_parser stays unchanged.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

_lock = threading.RLock()
_engine = None
_engine_name = "rapid"


def _rapid_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _paddle_engine():
    # Optional stronger OCR path. Keep RapidOCR as the default so a fresh
    # checkout still works without PaddlePaddle.
    from paddleocr import PaddleOCR

    return PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)


def get_engine():
    global _engine, _engine_name
    with _lock:
        if _engine is None:
            _engine_name = os.environ.get("ZLR_OCR_ENGINE", "rapid").strip().lower()
            _engine = _paddle_engine() if _engine_name == "paddle" else _rapid_engine()
        return _engine


def _normalise_box(box, text: str, score: float) -> dict | None:
    text = (text or "").strip()
    if not text or not box:
        return None
    xs = [float(p[0]) for p in box]
    ys = [float(p[1]) for p in box]
    return {"text": text, "score": score, "x1": min(xs), "x2": max(xs),
            "y1": min(ys), "y2": max(ys)}


def _paddle_items(engine, source: Any, limit: int) -> list[dict]:
    raw = engine.ocr(source if isinstance(source, (str, Path)) else source, cls=True)
    out: list[dict] = []
    for page in raw or []:
        for line in page or []:
            try:
                box = line[0]
                text, score = line[1][0], float(line[1][1])
            except Exception:
                continue
            item = _normalise_box(box, text, score)
            if item:
                out.append(item)
    return out[:limit]


def _rapid_items(engine, source: Any, limit: int) -> list[dict]:
    result, _ = engine(source if isinstance(source, (str, Path)) else source)
    out: list[dict] = []
    for item in result or []:
        try:
            box = item[0]
            text = item[1]
            score = float(item[2]) if len(item) > 2 else 0.0
        except Exception:
            continue
        row = _normalise_box(box, text, score)
        if row:
            out.append(row)
    return out[:limit]


# [面试考点] onnxruntime 会话不是线程安全的：这里用 RLock 把推理串行化，
# 并让 /api/analyze 与实时教练共用同一个引擎，避免重复加载。
def ocr_lines(source: Any, limit: int = 60) -> list[str]:
    """source: 图片路径 / numpy BGR 数组；返回去重后的文本行。"""
    with _lock:
        engine = get_engine()
        items = _paddle_items(engine, source, limit) if _engine_name == "paddle" else _rapid_items(engine, source, limit)
    lines: list[str] = []
    for item in items:
        text = item["text"]
        if text and text not in lines:
            lines.append(text)
    return lines[:limit]


def ocr_items(source: Any, limit: int = 120) -> list[dict]:
    """Return text with its OCR box; needed to tell left (other) from right (self)."""
    with _lock:
        engine = get_engine()
        if _engine_name == "paddle":
            return _paddle_items(engine, source, limit)
        return _rapid_items(engine, source, limit)
