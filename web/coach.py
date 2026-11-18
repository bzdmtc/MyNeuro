"""实时截图教练（Phase 1）

流程：
    全局热键 Ctrl+Alt+Q
      → 抓当前活动窗口（屏幕区域，内存中，不落盘）
      → RapidOCR 识别
      → 与上一帧比对，只有出现新行才请求 DeepSeek
      → 广播到网页 /ws/coach + 推给桌宠播报

设计上刻意保持“可替换”：
    - 热键、自动播报、冷却时间在 Coach 里集中配置；
    - 分析函数由 app 注入（复用现有 DeepSeek client / TTS）；
    - 广播函数由 app 注入（复用 WebSocket 连接管理）。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import threading
import time
from pathlib import Path

import numpy as np
from PIL import ImageGrab

from ocr_engine import ocr_lines

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
DWMWA_EXTENDED_FRAME_BOUNDS = 9

HOTKEY_ID = 0x4D59
DEFAULT_HOTKEY = os.environ.get("COACH_HOTKEY", "ctrl+alt+q")
COOLDOWN = float(os.environ.get("COACH_COOLDOWN", "1.2"))


def _parse_hotkey(spec: str) -> tuple[int, int]:
    """支持 ctrl/alt/shift + 单个字母，例如 ctrl+alt+q。"""
    mods = 0
    key = "Q"
    for part in spec.lower().split("+"):
        part = part.strip()
        if part in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif part == "alt":
            mods |= MOD_ALT
        elif part == "shift":
            mods |= MOD_SHIFT
        elif len(part) == 1:
            key = part.upper()
    return mods | MOD_NOREPEAT, ord(key)


class Coach:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.hotkey = DEFAULT_HOTKEY
        self.hotkey_ok = False
        self.enabled = True
        self.auto_speak = True
        self.last_lines: list[str] = []
        self.transcript: list[str] = []
        self.last_capture_ts = 0.0
        self.last_event: dict | None = None
        self.stats = {"captures": 0, "advices": 0, "skipped": 0, "errors": 0}
        self.loop = None
        self.broadcast = None
        self.analyze = None
        self.pet_push = None

    # ---------- 依赖注入 ----------
    def configure(self, loop, broadcast, analyze, pet_push) -> None:
        self.loop = loop
        self.broadcast = broadcast
        self.analyze = analyze
        self.pet_push = pet_push

    # ---------- 热键 ----------
    def start(self) -> None:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        # [面试考点] 全局热键依赖 Win32 消息泵：RegisterHotKey 把 WM_HOTKEY 投递到线程消息队列，
        # 所以必须单独起一个线程跑 GetMessage 循环，不能只注册不消费。
        threading.Thread(target=self._hotkey_loop, daemon=True, name="coach-hotkey").start()

    def _hotkey_loop(self) -> None:
        user32 = ctypes.windll.user32
        mods, vk = _parse_hotkey(self.hotkey)
        self.hotkey_ok = bool(user32.RegisterHotKey(None, HOTKEY_ID, mods, vk))
        if not self.hotkey_ok:
            print(f"[coach] 热键注册失败（可能被占用）：{self.hotkey}；可手动点“立即截图”", flush=True)
            return
        print(f"[coach] 热键已注册：{self.hotkey}", flush=True)
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.capture_once(manual=False)
        user32.UnregisterHotKey(None, HOTKEY_ID)

    # ---------- 截屏 ----------
    def _grab_active_window(self):
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        rect = wt.RECT()
        dwm = ctypes.windll.dwmapi
        hr = dwm.DwmGetWindowAttribute(
            hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)
        )
        if hr != 0 or rect.right <= rect.left or rect.bottom <= rect.top:
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return None
        left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
        if right - left < 80 or bottom - top < 80:
            return None
        return ImageGrab.grab(bbox=(left, top, right, bottom), all_screens=True)

    # ---------- 主流程 ----------
    def capture_once(self, manual: bool = False) -> dict:
        with self.lock:
            if not self.enabled and not manual:
                return {"ok": False, "skipped": "disabled"}
            # [面试考点] 防抖/节流：热键可能连按，冷却时间 + 增量判断避免重复调用 LLM。
            now = time.time()
            if now - self.last_capture_ts < COOLDOWN:
                self.stats["skipped"] += 1
                return {"ok": False, "skipped": "cooldown"}
            self.last_capture_ts = now

        try:
            img = self._grab_active_window()
            if img is None:
                return {"ok": False, "skipped": "no-window"}
            bgr = np.array(img)[:, :, ::-1]
            lines = ocr_lines(bgr, limit=80)
        except Exception as exc:  # noqa: BLE001
            self.stats["errors"] += 1
            return {"ok": False, "error": f"capture/ocr failed: {exc}"[:200]}

        with self.lock:
            self.stats["captures"] += 1
            # [面试考点] 增量 diff：只把“新出现的行”当作新消息，避免每帧都请求大模型（成本/延迟）。
            new_lines = [ln for ln in lines if ln not in self.last_lines]
            self.last_lines = lines[-120:]
            if new_lines:
                self.transcript.extend(new_lines)
                self.transcript = self.transcript[-200:]
            elif not manual:
                self.stats["skipped"] += 1
                return {
                    "ok": True,
                    "skipped": "no-new-text",
                    "lines": len(lines),
                    "stats": dict(self.stats),
                }
            # 手动截图即使没有新增文字也分析一次；自动热键则按增量触发
            source = self.transcript[-40:] if self.transcript else lines[-40:]
            text = "\n".join(source)
            if not text.strip():
                return {"ok": True, "skipped": "empty", "stats": dict(self.stats)}

        t0 = time.perf_counter()
        try:
            advice = self.analyze(text) if self.analyze else {}
        except Exception as exc:  # noqa: BLE001
            self.stats["errors"] += 1
            return {"ok": False, "error": f"analyze failed: {exc}"[:200]}

        event = {
            "type": "coach_result",
            "ts": time.time(),
            "new_lines": new_lines[-20:],
            "transcript": self.transcript[-30:],
            "sentiment": advice.get("sentiment", "平静"),
            "summary": advice.get("summary", ""),
            "advice": advice.get("advice", ""),
            "reply": advice.get("reply", ""),
            "say": advice.get("say", ""),
            "action": advice.get("action", "nod"),
            "audio_url": advice.get("audio_url"),
            "latency_ms": round((time.perf_counter() - t0) * 1000),
            "hotkey": self.hotkey,
        }
        with self.lock:
            self.stats["advices"] += 1
            self.last_event = event

        if self.loop and self.broadcast:
            import asyncio

            asyncio.run_coroutine_threadsafe(self.broadcast(event), self.loop)
        if self.auto_speak and self.pet_push and event["audio_url"]:
            self.pet_push(event["sentiment"], event["action"], event["audio_url"], event["say"] or event["reply"])
        return {"ok": True, **{k: event[k] for k in ("sentiment", "advice", "reply", "latency_ms")}}

    def clear(self) -> None:
        with self.lock:
            self.last_lines = []
            self.transcript = []
            self.last_event = None

    def status(self) -> dict:
        with self.lock:
            return {
                "enabled": self.enabled,
                "auto_speak": self.auto_speak,
                "hotkey": self.hotkey,
                "hotkey_ok": self.hotkey_ok,
                "lines": len(self.transcript),
                "stats": dict(self.stats),
                "last_event": self.last_event,
            }


coach = Coach()
