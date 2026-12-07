"""Rule-based chat layout parser for WeChat/QQ screenshots.

The OCR engine gives boxes. In both WeChat and QQ:
  - the other person's messages are left-aligned;
  - the user's own messages are right-aligned;
  - date/time separators are centered / short lines.

This is deliberately conservative: if a line cannot be assigned, it is ignored
instead of being fed to the LLM as an incoming message.
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np

from ocr_engine import ocr_items

DATE_RE = re.compile(
    r"^(今天|昨天|前天|星期[一二三四五六日天]|周[一二三四五六日天]|"
    r"\d{1,2}月\d{1,2}日|\d{4}年\d{1,2}月\d{1,2}日|"
    r"\d{1,2}[:：]\d{2}|\d{1,2}月\d{1,2}日\s+\d{1,2}[:：]\d{2})$"
)
IGNORE = (
    "撤回了一条消息", "加入了群聊", "移出了群聊", "以下为新消息", "查看更多消息",
    "搜索", "发送", "聊天信息", "微信", "QQ",
)


def _is_date(text: str) -> bool:
    return bool(DATE_RE.match(text.strip()))


def parse_chat(image: Any) -> dict:
    """image: PIL image; returns other/self lines and metadata."""
    arr = np.array(image)
    bgr = arr[:, :, ::-1] if arr.ndim == 3 else arr
    h, w = arr.shape[:2]
    items = ocr_items(bgr, limit=160)
    # Page header/input are outside the chat ROI if the user cropped correctly,
    # but filter obvious UI text as a second line of defence.
    cleaned = []
    for it in items:
        t = it["text"].strip()
        if not t or any(x in t for x in IGNORE):
            continue
        if t.startswith("搜索"):
            continue
        cy = (it["y1"] + it["y2"]) / 2
        if cy < h * 0.045 or cy > h * 0.96:
            continue
        cleaned.append(it)

    dates = [it for it in cleaned if _is_date(it["text"])]
    last_date_y = max((it["y2"] for it in dates), default=-1.0)
    # Only messages below the latest date separator are "current" messages.
    current = [it for it in cleaned if not _is_date(it["text"]) and it["y1"] >= last_date_y]
    if not current:
        current = [it for it in cleaned if not _is_date(it["text"])]

    other, self_lines, unknown = [], [], []
    for it in sorted(current, key=lambda x: (x["y1"], x["x1"])):
        cx = (it["x1"] + it["x2"]) / 2 / max(1, w)
        text = it["text"].strip()
        if cx <= 0.46:
            other.append(text)
        elif cx >= 0.58:
            self_lines.append(text)
        else:
            unknown.append(text)

    def dedupe(xs):
        out = []
        for x in xs:
            if x and x not in out:
                out.append(x)
        return out

    return {
        "other_lines": dedupe(other),
        "self_lines": dedupe(self_lines),
        "unknown_lines": dedupe(unknown),
        "latest_date": dates[-1]["text"] if dates else "",
        "last_date_y": last_date_y,
        "image_size": (w, h),
    }
