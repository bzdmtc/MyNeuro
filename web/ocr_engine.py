"""共享 RapidOCR 引擎（线程安全）。

图片上传分析（/api/analyze）和实时截屏教练（coach）共用同一个引擎，
避免重复加载 100+ MB 的模型；推理串行化，避免 onnxruntime 并发问题。
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

_lock = threading.RLock()
_engine = None


def get_engine():
    global _engine
    with _lock:
        if _engine is None:
            from rapidocr_onnxruntime import RapidOCR

            _engine = RapidOCR()
        return _engine


# [面试考点] onnxruntime 会话不是线程安全的：这里用 RLock 把推理串行化，
# 并让 /api/analyze 与实时教练共用同一个引擎，避免重复加载模型。
def ocr_lines(source: Any, limit: int = 60) -> list[str]:
    """source: 图片路径 / numpy BGR 数组；返回去重后的文本行。"""
    with _lock:
        engine = get_engine()
        result, _ = engine(source if isinstance(source, (str, Path)) else source)
    lines: list[str] = []
    for item in result or []:
        text = (item[1] or "").strip()
        if text and text not in lines:
            lines.append(text)
    return lines[:limit]
