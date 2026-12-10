"""QQ / WeChat desktop chat layout helpers.

Do not hard-code viewport percentages. Windows change size, DPI and theme; we
instead detect strong horizontal separators (title bar / input box) and derive
the chat viewport from those anchors. If detection fails the caller can still
use the user's ROI or a visual-model fallback.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

APP_PROFILES = {
    "qq": {
        "label": "QQ",
        "processes": ("qq.exe",),
        "main_titles": ("qq", "腾讯qq"),
    },
    "wechat": {
        "label": "微信",
        "processes": ("weixin.exe", "wechat.exe"),
        "main_titles": ("微信", "wechat"),
    },
}


@dataclass
class ChatViewport:
    left: int
    top: int
    right: int
    bottom: int
    confidence: float

    def crop(self, image: Image.Image) -> Image.Image:
        return image.crop((self.left, self.top, self.right, self.bottom))


def detect_app(process: str = "", title: str = "") -> tuple[str, str]:
    """Return (app, mode). mode is standalone/main/unknown."""
    p = (process or "").lower()
    t = (title or "").strip().lower()
    for app, profile in APP_PROFILES.items():
        if any(name in p for name in profile["processes"]):
            main = t in {x.lower() for x in profile["main_titles"]}
            return app, "main" if main else "standalone"
    return "unknown", "unknown"


def _row_lines(image: Image.Image) -> tuple[np.ndarray, int, int]:
    arr = np.array(image.convert("L")).astype(np.int16)
    h, w = arr.shape
    diff = np.abs(np.diff(arr, axis=0))
    score = (diff > 10).sum(axis=1)
    return score, w, h


def detect_viewport(image: Image.Image) -> ChatViewport | None:
    """Find title-bar bottom and input-box top from horizontal edges.

    This is intentionally conservative: return None instead of inventing a
    crop when the two anchors are not clear.
    """
    score, w, h = _row_lines(image)
    strong = max(60, int(w * 0.45))
    candidates = [i for i, value in enumerate(score) if value >= strong]
    if not candidates:
        return None
    top_candidates = [i for i in candidates if i <= h * 0.35]
    bottom_candidates = [i for i in candidates if i >= h * 0.55]
    if not top_candidates or not bottom_candidates:
        return None
    top = max(top_candidates)
    bottom = max(bottom_candidates)
    # Quality gate: in a chat window the input box is near the bottom. If the
    # detected bottom line is in the middle, we found a message separator, not
    # the input box. Refuse instead of returning a plausible-looking bad crop.
    if bottom < h * 0.78 or top > h * 0.32:
        return None
    if bottom - top < h * 0.25:
        return None
    return ChatViewport(0, top + 1, w, bottom - 1, confidence=0.8)


def prepare_chat_image(image: Image.Image, app: str, mode: str, roi=None) -> tuple[Image.Image, dict]:
    if roi:
        w, h = image.size
        x1, y1, x2, y2 = roi
        box = (max(0, int(w * x1)), max(0, int(h * y1)),
               min(w, int(w * x2)), min(h, int(h * y2)))
        return image.crop(box), {"source": "roi", "app": app, "mode": mode}
    if mode == "main":
        # A main window also contains the conversation list. Do not guess a
        # horizontal pane split; require the user's ROI until the app adapter
        # can locate the active chat pane via UIA/vision.
        return image, {"source": "main-window", "app": app, "mode": mode}
    viewport = detect_viewport(image)
    if viewport:
        return viewport.crop(image), {
            "source": "anchors", "app": app, "mode": mode,
            "viewport": [viewport.left, viewport.top, viewport.right, viewport.bottom],
            "confidence": viewport.confidence,
        }
    return image, {"source": "full-window", "app": app, "mode": mode}
