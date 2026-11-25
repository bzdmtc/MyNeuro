"""实时截图教练：框选 → 预览 → 用户确认 → OCR/建议。

流程：
    全局热键 / 页面按钮
      → 打开独立 Tk 框选层（capture_overlay.py）
      → 确认后只保存一张预览图，不 OCR
      → /ws/coach 推送 coach_preview
      → 用户点“开始分析” → /api/coach/analyze-pending
      → RapidOCR + DeepSeek + TTS

设计上刻意保持“可替换”：
    - 热键、自动播报、冷却时间在 Coach 里集中配置；
    - 分析函数由 app 注入（复用现有 DeepSeek client / TTS）；
    - 广播函数由 app 注入（复用 WebSocket 连接管理）。
"""
from __future__ import annotations

import asyncio
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
from PIL import Image

from ocr_engine import ocr_lines
import window_capture

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
DWMWA_EXTENDED_FRAME_BOUNDS = 9

HOTKEY_ID = 0x4D59
DEFAULT_HOTKEY = os.environ.get("COACH_HOTKEY", "ctrl+alt+q")
COOLDOWN = float(os.environ.get("COACH_COOLDOWN", "1.2"))
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
OVERLAY = Path(__file__).resolve().with_name("capture_overlay.py")
BORDER = Path(__file__).resolve().with_name("watch_border.py")
DATA = Path(__file__).resolve().parent / "data" / "coach"
DATA.mkdir(parents=True, exist_ok=True)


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
        self.stats = {"selections": 0, "captures": 0, "advices": 0, "skipped": 0, "errors": 0}
        self.loop = None
        self.broadcast = None
        self.analyze = None
        self.pet_push = None
        self.state = "idle"          # idle / selecting / pending / analyzing / result
        self.selecting = False
        self.pending: dict | None = None
        self.last_target: tuple[int, str] | None = None
        self.target_lock = threading.Lock()
        self.watch = {
            "active": False, "hwnd": 0, "title": "", "interval": 3,
            "last_ts": 0.0, "frames": 0, "errors": 0,
        }
        self.border_proc: subprocess.Popen | None = None
        # 启动时清理上一次异常退出遗留的预览图，不保留历史截图。
        try:
            for old in DATA.glob("pending-*"):
                old.unlink(missing_ok=True)
        except Exception:
            pass

    # ---------- 依赖注入 ----------
    def configure(self, loop, broadcast, analyze, pet_push) -> None:
        self.loop = loop
        self.broadcast = broadcast
        self.analyze = analyze
        self.pet_push = pet_push

    def _emit(self, event: dict) -> None:
        if self.loop and self.broadcast:
            try:
                asyncio.run_coroutine_threadsafe(self.broadcast(event), self.loop)
            except Exception:
                pass

    # ---------- 热键 ----------
    def start(self) -> None:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        threading.Thread(target=self._track_foreground, daemon=True, name="coach-foreground").start()
        # [面试考点] 全局热键依赖 Win32 消息泵：RegisterHotKey 把 WM_HOTKEY 投递到线程消息队列，
        # 所以必须单独起一个线程跑 GetMessage 循环，不能只注册不消费。
        threading.Thread(target=self._hotkey_loop, daemon=True, name="coach-hotkey").start()

    @staticmethod
    def _window_title(hwnd: int) -> str:
        try:
            buf = ctypes.create_unicode_buffer(512)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, 512)
            return (buf.value or "").strip()
        except Exception:
            return ""

    @staticmethod
    def _is_own_window(title: str) -> bool:
        low = title.lower()
        return (
            any(s in title for s in ("小零", "MyNeuro", "AI COMPANION"))
            or "localhost" in low
            or "127.0.0.1" in low
            or ":11040" in low
        )

    def _track_foreground(self) -> None:
        """Remember the last real (non-web) foreground window.

        If the user starts a screenshot from the web button, the browser owns the
        foreground at request time. We briefly restore the previously focused
        chat app before opening the selection overlay.
        """
        u = ctypes.windll.user32
        while True:
            try:
                hwnd = u.GetForegroundWindow()
                title = self._window_title(hwnd) if hwnd else ""
                if hwnd and title and not self._is_own_window(title):
                    with self.target_lock:
                        self.last_target = (int(hwnd), title)
            except Exception:
                pass
            time.sleep(0.35)

    def _restore_last_target(self) -> None:
        with self.target_lock:
            target = self.last_target
        if not target:
            return
        hwnd, _title = target
        u = ctypes.windll.user32
        try:
            if not u.IsWindow(hwnd):
                return
            u.ShowWindow(hwnd, 9)  # SW_RESTORE
            # Bring it to the top even if Windows refuses foreground activation
            # from a background web request.
            u.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                0x0001 | 0x0002 | 0x0040,  # NOSIZE | NOMOVE | SHOWWINDOW
            )
            u.SetForegroundWindow(hwnd)
            time.sleep(0.25)
        except Exception:
            pass

    def _hotkey_loop(self) -> None:
        user32 = ctypes.windll.user32
        mods, vk = _parse_hotkey(self.hotkey)
        self.hotkey_ok = bool(user32.RegisterHotKey(None, HOTKEY_ID, mods, vk))
        if not self.hotkey_ok:
            print(f"[coach] 热键注册失败（可能被占用）：{self.hotkey}；可手动点“框选截图”", flush=True)
            return
        print(f"[coach] 热键已注册：{self.hotkey}", flush=True)
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.start_selection(manual=False)
        user32.UnregisterHotKey(None, HOTKEY_ID)

    def _progress(self, stage: str, message: str) -> None:
        self._emit({"type": "coach_progress", "stage": stage, "message": message})

    # ---------- 框选 / 预览 ----------
    def start_selection(self, manual: bool = True) -> dict:
        with self.lock:
            if not self.enabled and not manual:
                return {"ok": False, "skipped": "disabled"}
            if self.selecting:
                self.stats["skipped"] += 1
                return {"ok": False, "state": "selecting", "message": "正在框选，请先完成当前截图"}
            now = time.time()
            if now - self.last_capture_ts < COOLDOWN:
                self.stats["skipped"] += 1
                return {"ok": False, "skipped": "cooldown"}
            self.last_capture_ts = now
            self.selecting = True
            self.state = "selecting"
            self.pending = None
            self.stats["selections"] += 1

        self._emit({"type": "coach_selecting", "state": "selecting", "manual": manual})
        if manual:
            # Web button starts with the browser focused; bring back the last
            # real chat window so the overlay does not default to the web page.
            self._restore_last_target()
        threading.Thread(target=self._select_worker, args=(manual,), daemon=True, name="coach-select").start()
        return {"ok": True, "state": "selecting", "message": "请拖拽选择聊天区域"}

    def list_sources(self) -> list[dict]:
        return [
            {
                "id": w.hwnd, "title": w.title, "process": w.process,
                "width": w.client_width, "height": w.client_height,
            }
            for w in window_capture.list_windows()
        ]

    def capture_window_source(self, hwnd: int) -> dict:
        with self.lock:
            if self.selecting:
                return {"ok": False, "state": "selecting", "message": "正在处理上一个截图"}
            self.selecting = True
            self.state = "capturing"
            self.pending = None
            self.stats["selections"] += 1
        self._emit({"type": "coach_selecting", "state": "capturing", "message": "正在读取窗口…"})
        threading.Thread(target=self._window_worker, args=(int(hwnd),), daemon=True, name="coach-window").start()
        return {"ok": True, "state": "capturing", "message": "正在读取窗口…"}

    def _window_worker(self, hwnd: int) -> None:
        try:
            got = window_capture.capture_window(hwnd)
            if not got:
                raise RuntimeError("窗口不可读（可能已最小化或没有权限）")
            img, info = got
            image_path = DATA / f"pending-{uuid.uuid4().hex}.png"
            img.save(image_path, "PNG")
            pending = {
                "id": image_path.stem, "image": str(image_path),
                "title": info.title or "应用窗口",
                "width": img.width, "height": img.height,
                "left": info.left, "top": info.top,
                "source": "window", "created": time.time(),
            }
            with self.lock:
                self.pending = pending
                self.selecting = False
                self.state = "pending"
            public = {k: v for k, v in pending.items() if k != "image"}
            public["url"] = f"/api/coach/preview?ts={int(time.time() * 1000)}"
            self._emit({"type": "coach_preview", "preview": public})
        except Exception as exc:  # noqa: BLE001
            with self.lock:
                self.selecting = False
                self.state = "idle"
                self.stats["errors"] += 1
            self._emit({"type": "coach_error", "message": f"窗口截图失败：{exc}"[:220]})

    # ---------- 窗口监视（自动间隔截图） ----------
    def start_watch(self, hwnd: int, interval: int = 3) -> dict:
        self.stop_watch(silent=True)
        info = window_capture.get_window(int(hwnd))
        if not info:
            return {"ok": False, "error": "窗口已经关闭"}
        interval = max(2, min(30, int(interval or 3)))
        with self.lock:
            self.watch.update({
                "active": True, "hwnd": int(hwnd), "title": info.title,
                "interval": interval, "last_ts": 0, "frames": 0, "errors": 0,
            })
            self.state = "watching"
        self._start_border(info)
        self._emit({"type": "coach_watch", "watch": self.watch_info()})
        threading.Thread(target=self._watch_loop, args=(int(hwnd), interval), daemon=True, name="coach-watch").start()
        return {"ok": True, "watch": self.watch_info()}

    def _start_border(self, info) -> None:
        self._stop_border()
        try:
            self.border_proc = subprocess.Popen(
                [sys.executable, str(BORDER), "--x", str(info.left), "--y", str(info.top),
                 "--w", str(info.width), "--h", str(info.height)],
                creationflags=CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception:
            self.border_proc = None

    def _stop_border(self) -> None:
        proc, self.border_proc = self.border_proc, None
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def stop_watch(self, silent: bool = False) -> dict:
        with self.lock:
            was = self.watch.get("active")
            self.watch["active"] = False
            if self.state == "watching":
                self.state = "idle"
        self._stop_border()
        if was and not silent:
            self._emit({"type": "coach_watch", "watch": self.watch_info()})
        return {"ok": True, "watch": self.watch_info()}

    def watch_info(self) -> dict:
        with self.lock:
            return dict(self.watch)

    def _watch_loop(self, hwnd: int, interval: int) -> None:
        self.last_lines = []
        while True:
            with self.lock:
                if not self.watch.get("active") or self.watch.get("hwnd") != hwnd:
                    return
            try:
                got = window_capture.capture_window(hwnd)
                if not got:
                    raise RuntimeError("窗口不可读")
                img, info = got
                bgr = np.array(img)[:, :, ::-1]
                lines = ocr_lines(bgr, limit=80)
                with self.lock:
                    self.watch["frames"] += 1
                    self.watch["last_ts"] = time.time()
                self._analyze_lines(lines, manual=False)
            except Exception:
                with self.lock:
                    self.watch["errors"] += 1
            time.sleep(interval)

    def _select_worker(self, manual: bool) -> None:
        image_path = DATA / f"pending-{uuid.uuid4().hex}.png"
        meta_path = DATA / f"pending-{uuid.uuid4().hex}.json"
        try:
            proc = subprocess.run(
                [sys.executable, str(OVERLAY), "--image", str(image_path), "--meta", str(meta_path)],
                capture_output=True,
                text=True,
                timeout=180,
                creationflags=CREATE_NO_WINDOW,
            )
            data: dict = {}
            if meta_path.exists():
                try:
                    data = json.loads(meta_path.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            if data.get("cancelled"):
                self._finish_selection()
                self._emit({"type": "coach_cancelled", "message": data.get("message") or "已取消截图"})
                return
            if not data.get("ok") or not image_path.exists():
                detail = data.get("error") or (proc.stderr or "").strip()[-200:] or "框选没有生成截图"
                self._finish_selection()
                with self.lock:
                    self.stats["errors"] += 1
                self._emit({"type": "coach_error", "message": f"截图失败：{detail}"})
                return
            pending = {
                "id": image_path.stem,
                "image": str(image_path),
                "title": data.get("title") or "桌面区域",
                "width": int(data.get("width") or 0),
                "height": int(data.get("height") or 0),
                "left": int(data.get("left") or 0),
                "top": int(data.get("top") or 0),
                "created": time.time(),
            }
            with self.lock:
                self.selecting = False
                self.state = "pending"
                self.pending = pending
            public = {k: v for k, v in pending.items() if k != "image"}
            public["url"] = f"/api/coach/preview?ts={int(time.time() * 1000)}"
            self._emit({"type": "coach_preview", "preview": public})
        except subprocess.TimeoutExpired:
            self._finish_selection()
            with self.lock:
                self.stats["errors"] += 1
            self._emit({"type": "coach_error", "message": "框选超时，请重试"})
        except Exception as exc:  # noqa: BLE001
            self._finish_selection()
            with self.lock:
                self.stats["errors"] += 1
            self._emit({"type": "coach_error", "message": f"截图失败：{type(exc).__name__}"})
        finally:
            try:
                meta_path.unlink(missing_ok=True)
            except Exception:
                pass
            # If we errored/cancelled, remove an orphan image.
            with self.lock:
                keep = self.pending is not None and self.pending.get("image") == str(image_path)
            if not keep:
                try:
                    image_path.unlink(missing_ok=True)
                except Exception:
                    pass

    def _finish_selection(self) -> None:
        with self.lock:
            self.selecting = False
            if self.state == "selecting":
                self.state = "idle"

    def analyze_pending(self) -> dict:
        with self.lock:
            pending = dict(self.pending) if self.pending else None
            if not pending:
                return {"ok": False, "error": "没有待分析的截图，请先框选"}
            self.state = "analyzing"
        try:
            img = Image.open(pending["image"]).convert("RGB")
            bgr = np.array(img)[:, :, ::-1]
            lines = ocr_lines(bgr, limit=80)
        except Exception as exc:  # noqa: BLE001
            with self.lock:
                self.state = "pending"
                self.stats["errors"] += 1
            return {"ok": False, "error": f"OCR failed: {exc}"[:200]}

        self._progress("llm", "已识别文字，正在理解对话…")
        result = self._analyze_lines(lines, manual=True)
        with self.lock:
            if self.pending and self.pending.get("id") == pending.get("id"):
                self.pending = None
            self.state = "result" if result.get("ok") else "pending"
        try:
            Path(pending["image"]).unlink(missing_ok=True)
        except Exception:
            pass
        return result

    def cancel_pending(self) -> dict:
        with self.lock:
            pending = self.pending
            self.pending = None
            self.selecting = False
            self.state = "idle"
        if pending:
            try:
                Path(pending["image"]).unlink(missing_ok=True)
            except Exception:
                pass
        self._emit({"type": "coach_cancelled", "message": "已取消本次截图"})
        return self.status()

    # ---------- OCR / 分析 ----------
    def _analyze_lines(self, lines: list[str], manual: bool = True) -> dict:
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
            source = self.transcript[-40:] if self.transcript else lines[-40:]
            text = "\n".join(source)
            if not text.strip():
                return {"ok": True, "skipped": "empty", "stats": dict(self.stats)}

        t0 = time.perf_counter()
        try:
            self._progress("llm", "正在理解对话…")
            advice = self.analyze(text, progress=self._progress) if self.analyze else {}
        except Exception as exc:  # noqa: BLE001
            with self.lock:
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

        self._emit(event)
        if self.auto_speak and self.pet_push and event["audio_url"]:
            self.pet_push(event["sentiment"], event["action"], event["audio_url"], event["say"] or event["reply"])
        return {"ok": True, **{k: event[k] for k in ("sentiment", "advice", "reply", "say", "action", "audio_url", "latency_ms")}}

    # 兼容旧调用：现在不是“直接抓活动窗口”，而是打开框选层。
    def capture_once(self, manual: bool = False) -> dict:
        return self.start_selection(manual=manual)

    def clear(self) -> None:
        with self.lock:
            self.last_lines = []
            self.transcript = []
            self.last_event = None
            self.state = "idle"

    def status(self) -> dict:
        with self.lock:
            pending = None
            if self.pending:
                pending = {k: v for k, v in self.pending.items() if k != "image"}
                pending["url"] = f"/api/coach/preview?ts={int(time.time() * 1000)}"
            return {
                "enabled": self.enabled,
                "auto_speak": self.auto_speak,
                "hotkey": self.hotkey,
                "hotkey_ok": self.hotkey_ok,
                "state": self.state,
                "selecting": self.selecting,
                "pending": pending,
                "watch": dict(self.watch),
                "lines": len(self.transcript),
                "stats": dict(self.stats),
                "last_event": self.last_event,
            }


coach = Coach()
