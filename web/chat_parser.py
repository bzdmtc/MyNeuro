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
    r"\d{1,2}[:：]\d{2}|"
    r"(?:今天|昨天|前天|星期[一二三四五六日天]|周[一二三四五六日天])\s*\d{1,2}[:：]\d{2}|"
    r"\d{1,2}月\d{1,2}日\s+\d{1,2}[:：]\d{2}|"
    r"\d{4}年\d{1,2}月\d{1,2}日\s*\d{1,2}[:：]\d{2})$"
)
EXACT_IGNORE = {"QQ", "微信", "搜索", "发送", "聊天信息", "关闭", "窗口抖动", "抖动", "表情", "更多"}
IGNORE = (
    "撤回了一条消息", "加入了群聊", "移出了群聊", "以下为新消息", "查看更多消息",
    "已登录", "停止跟随", "框选聊天区", "对方说", "建议回复",
    "等待识别到新的对方消息", "确认发送", "保存样本", "重要情感",
    "状态和你的边界", "再自己处理", "这件事需要你自己决定",
    "按下快捷键", "激活 Windows", "转到“设置”",
)


def _is_date(text: str) -> bool:
    return bool(DATE_RE.match(text.strip()))


def _looks_garbled(text: str) -> bool:
    """Catch OCR fragments such as "安 Q" or "□~" that are not messages.

    Pure English messages (OK, hi) are still allowed; we only reject a single
    Latin letter glued to Chinese text, or obvious toolbar glyphs.
    """
    t = (text or "").strip()
    if not t:
        return True
    if "□" in t or ("口" in t and ("~" in t or "～" in t)):
        return True
    if re.search(r"[\u4e00-\u9fff]\s*[A-Za-z](?:\s|$)", t):
        return True
    if re.search(r"[A-Za-z]\s*[\u4e00-\u9fff]", t) and len(t) <= 6:
        return True
    return False


def parse_chat(image: Any) -> dict:  # 输入窗口截图，输出 other/self/pending；老师看“只读对方”从这里开始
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
        if not t or t in EXACT_IGNORE or _looks_noise(t) or any(x in t for x in IGNORE):
            continue
        if t.startswith("搜索"):
            continue
        # Low-confidence OCR is a common source of hallucinated context.
        if float(it.get("score") or 0) < 0.28:
            continue
        # The old 5%–92% band was a temporary patch. Viewport detection now
        # happens before OCR; keep only the window-border guard here.
        if it["y1"] < 1 or it["y2"] > (h - 1):
            continue
        # QQ's bottom toolbar produces things like "□~" / "Q"; do not feed
        # those glyphs into the conversation. A line must contain at least one
        # real CJK/Latin/digit character.
        if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", t):
            continue
        if len(t) <= 1 and not re.search(r"[\u4e00-\u9fff]", t):
            continue
        cleaned.append(it)

    dates = [it for it in cleaned if _is_date(it["text"])]
    last_date_y = max((it["y2"] for it in dates), default=-1.0)
    # Only messages below the latest date separator are "current" messages.
    current = [it for it in cleaned if not _is_date(it["text"]) and it["y1"] >= last_date_y]
    if not current:
        current = [it for it in cleaned if not _is_date(it["text"])]

    other, self_lines, unknown, noise, ordered = [], [], [], [], []
    for it in sorted(current, key=lambda x: (x["y1"], x["x1"])):
        cx = (it["x1"] + it["x2"]) / 2 / max(1, w)
        text = it["text"].strip()
        # WeChat 4.x: own bubbles are green, the other side's bubbles are not.
        # Sample a small area around the OCR box; fall back to x geometry.
        pad = 6
        x1 = max(0, int(it["x1"]) - pad)
        x2 = min(w, int(it["x2"]) + pad)
        y1 = max(0, int(it["y1"]) - pad)
        y2 = min(h, int(it["y2"]) + pad)
        patch = arr[y1:y2, x1:x2]
        green = 0
        blue = 0
        if patch.size:
            pr, pg, pb = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
            green = int(((pg > pr + 18) & (pg > pb + 18) & (pg > 45)).sum())
            # QQ/WeChat skins sometimes use a light blue own-bubble instead of green.
            blue = int(((pb > pr + 20) & (pb > pg + 6) & (pb > 65)).sum())
        if (green >= 15 or blue >= 28) and cx >= 0.42:
            side = "self"  # 绿色/蓝色气泡且偏右：自己的消息，不能当对方消息处理
        elif cx <= 0.44:
            side = "other"
        elif cx >= 0.56:
            side = "self"
        elif (it["x2"] / max(1, w)) >= 0.68 and (it["x1"] / max(1, w)) >= 0.28:
            # QQ's own bubbles are often gray, not green/blue. A long bubble
            # can pull the center left; the right edge is the stable signal.
            side = "self"
        elif (it["x2"] / max(1, w)) <= 0.55:
            side = "other"
        else:
            side = "unknown"
        if _looks_garbled(text):
            noise.append(text)
            continue
        if side == "other":
            other.append(text)
        elif side == "self":
            self_lines.append(text)
        else:
            unknown.append(text)
        ordered.append({"text": text, "side": side, "y": it["y1"], "score": float(it.get("score") or 0)})

    # Only messages after the last self bubble are pending replies. This avoids
    # replying to a whole old conversation just because it is visible.
    last_self_y = max((m["y"] for m in ordered if m["side"] == "self"), default=-1.0)  # 最后一条自己消息的纵坐标
    if last_self_y >= 0:
        pending_items = [m for m in ordered if m["side"] == "other" and m["y"] > last_self_y]  # 只取自己最后发言之后的对方消息，旧消息不带入
    else:
        pending_items = [m for m in ordered if m["side"] == "other"]
    pending = [m["text"] for m in pending_items]
    pending_confidence = min((m["score"] for m in pending_items), default=0.0)

    def dedupe(xs):
        out = []
        for x in xs:
            if x and x not in out:
                out.append(x)
        return out

    return {
        "other_lines": dedupe(other),
        "self_lines": dedupe(self_lines),
        "pending_lines": dedupe(pending),
        "unknown_lines": dedupe(unknown),
        "noise_lines": dedupe(noise),
        "garbled_lines": dedupe(unknown),
        "pending_confidence": round(pending_confidence, 3),
        "latest_date": dates[-1]["text"] if dates else "",
        "last_date_y": last_date_y,
        "last_self_y": last_self_y,
        "self_count": len(self_lines),
        "other_count": len(other),
        "unknown_count": len(unknown),
        "image_size": (w, h),
    }

# Single-character OCR fragments are often toolbar/status glyphs, not messages.
# Keep the common conversational single-word replies, drop the rest. This is
# deliberately conservative: "安" alone is a frequent OCR artifact in this UI,
# while "嗯/哦/好/在/对/是/不/没" are plausible real replies.
_SHORT_OK = set("嗯哦好行在是对不没啊呀吧呢哈0123456789")
_NOISE_LINES = {
    "小号", "QQ", "微信", "发送", "关闭", "最小化", "最大化",
    "消息免打扰", "设为置顶", "删除聊天记录", "文件传输列表",
}
# OCR often glues a symbol onto a button label ("发送 |", "关闭 ×"); compare
# the bare CJK/Latin characters so those still count as UI noise.
_CANON_NOISE = {re.sub(r"[\s\W_]+", "", x) for x in _NOISE_LINES}


def _looks_noise(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return True
    if t in _NOISE_LINES:
        return True
    canon = re.sub(r"[\s\W_]+", "", t)
    if canon and canon in _CANON_NOISE:
        return True
    if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", t):
        return True
    if len(t) == 1 and t not in _SHORT_OK:
        return True
    return False
