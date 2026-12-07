"""小零 · 窗口源回复助手（PoC）

流程：
    选择窗口源 → 每隔 2s 捕获（窗口可被其他程序覆盖，但不能最小化）
    → 帧差异/OCR 变化 → 只处理新文字
    → POST /api/assistant/suggest → 1 条回复
    → 默认复制 + 播放语音 + HUD 显示
    → Ctrl+Alt+Enter 确认发送；Ctrl+Alt+Space 重播

这是桌面 HUD，不是 OBS 插件；捕获使用 WGC，后续可切换窗口源。
"""
from __future__ import annotations

import os
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import json
from pathlib import Path
from tkinter import ttk

import pyperclip
import requests
import winsound
from PIL import Image, ImageChops, ImageStat
from pynput import keyboard

from wgc_capture import WindowGrabber
from roi_picker import RoiPicker

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
sys.path.insert(0, str(WEB_DIR))
try:
    import window_capture
    from chat_parser import parse_chat
except Exception as exc:  # noqa: BLE001
    raise SystemExit(f"无法加载 web 模块：{exc}")

WEB = os.environ.get("ZLR_WEB", "http://127.0.0.1:11040")
USER = os.environ.get("ZLR_USER", "admin")
PASSWORD = os.environ.get("ZLR_PASSWORD", "admin123")
AUTO_COPY = os.environ.get("ZLR_AUTO_COPY", "1") == "1"
CONFIRM_SEND = os.environ.get("ZLR_CONFIRM_SEND", "1") == "1"
CONFIRM_HOTKEY = os.environ.get("ZLR_CONFIRM_HOTKEY", "Ctrl+Alt+Enter")
CONTACT = os.environ.get("ZLR_CONTACT_NAME", "对方")
VOICE = os.environ.get("ZLR_TTS_VOICE", "zh-CN-YunxiNeural")
ROI_ENV = os.environ.get("ZLR_ROI", "").strip()
CAPTURE_INTERVAL = float(os.environ.get("ZLR_CAPTURE_INTERVAL", "2.0"))
DIFF_THRESHOLD = float(os.environ.get("ZLR_DIFF_THRESHOLD", "2.0"))
BG = "#0b0c0e"
PANEL = "#17181c"
TEXT = "#f3f0e9"
MUTED = "#96938c"
DIM = "#6d6b67"
ACCENT = "#ff5a4d"
GOLD = "#ffb07c"
GREEN = "#71d9a1"


class WindowReplyApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("小零 · 窗口回复助手")
        self.root.geometry("620x600")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.session = requests.Session()
        self.logged_in = False
        self.csrf = ""
        self.sources = []
        self.selected = None
        self.stop_event = threading.Event()
        self.capture_thread = None
        self.grabber = None
        self.use_wgc = False
        self.roi = None
        self.roi_path = ROOT / "desktop_app" / "roi.json"
        self.analysis_busy = False
        self.last_image = None
        self.last_lines: list[str] = []
        self.baseline_done = False
        self.suggestions: list[dict] = []
        self.audio_url = ""
        self.say = ""
        self.sentiment = "平静"
        self.latest_text = ""
        self.latest_incoming = ""
        self.contact_var = tk.StringVar(value=CONTACT)
        self.ui_queue: queue.Queue = queue.Queue()
        self.hotkey_listener = None

        self._build_ui()
        self.root.after(100, self._pump)
        self.root.after(300, self.login)
        self.root.deiconify()
        self.root.lift()
        self._start_hotkeys()
        self.root.bind("<Control-Alt-Return>", lambda _e: self.send_current())
        self.root.bind("<Control-Alt-space>", lambda _e: self.audio_url and self.play_audio(self.audio_url))

    # ---------- UI ----------
    def _build_ui(self) -> None:
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(top, text="小零 · 窗口回复助手", bg=BG, fg=TEXT,
                 font=("Microsoft YaHei", 17, "bold")).pack(side="left")
        self.login_label = tk.Label(top, text="未登录", bg=BG, fg=MUTED, font=("Microsoft YaHei", 9))
        self.login_label.pack(side="right")

        src = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground="#2d2e35")
        src.pack(fill="x", padx=18, pady=6)
        tk.Label(src, text="窗口源", bg=PANEL, fg=GOLD, font=("Microsoft YaHei", 9, "bold")).pack(side="left", padx=(12, 6))
        self.source_var = tk.StringVar()
        self.source_box = ttk.Combobox(src, textvariable=self.source_var, state="readonly", width=42)
        self.source_box.pack(side="left", fill="x", expand=True, padx=4, pady=8)
        self.source_box.bind("<<ComboboxSelected>>", self.on_source)
        tk.Button(src, text="刷新", command=self.load_sources, bg="#24252a", fg=TEXT,
                  relief="flat", bd=0, padx=9, pady=4).pack(side="left", padx=3)
        self.follow_btn = tk.Button(src, text="开始跟随", command=self.toggle_follow, bg=ACCENT, fg="#fff",
                                    relief="flat", bd=0, padx=9, pady=4)
        self.follow_btn.pack(side="left", padx=(3, 10))
        tk.Button(src, text="框选聊天区", command=self.pick_roi, bg="#24252a", fg=TEXT,
                  relief="flat", bd=0, padx=9, pady=4).pack(side="left", padx=(0, 10))

        status = tk.Frame(self.root, bg=BG)
        status.pack(fill="x", padx=18)
        self.status = tk.Label(status, text="选择窗口后开始跟随（窗口不能最小化）", bg=BG, fg=MUTED,
                               anchor="w", font=("Microsoft YaHei", 9))
        self.status.pack(fill="x")
        self.latest = tk.Label(status, text="", bg=BG, fg=TEXT, anchor="w", justify="left",
                               wraplength=570, font=("Microsoft YaHei", 11))
        self.latest.pack(fill="x", pady=(4, 0))

        contact_row = tk.Frame(self.root, bg=BG)
        contact_row.pack(fill="x", padx=18, pady=(2, 0))
        tk.Label(contact_row, text="对方称呼", bg=BG, fg=MUTED,
                 font=("Microsoft YaHei", 9)).pack(side="left")
        tk.Entry(contact_row, textvariable=self.contact_var, bg=PANEL, fg=TEXT,
                 insertbackground=TEXT, relief="flat", bd=0, width=18).pack(side="left", padx=8)
        tk.Label(contact_row, text="（用于语音播报，可改成微信备注名）", bg=BG, fg=DIM,
                 font=("Microsoft YaHei", 8)).pack(side="left")

        self.cards = tk.Frame(self.root, bg=BG)
        self.cards.pack(fill="both", expand=True, padx=18, pady=10)
        self.suggestion_widgets = []
        card = tk.Frame(self.cards, bg=PANEL, highlightthickness=1, highlightbackground="#2d2e35")
        card.pack(fill="x", pady=4)
        head = tk.Frame(card, bg=PANEL)
        head.pack(fill="x", padx=12, pady=(9, 2))
        tk.Label(head, text=f"{CONFIRM_HOTKEY} 确认发送", bg=PANEL, fg=GOLD,
                 font=("Microsoft YaHei", 9, "bold")).pack(side="left")
        self.style_label = tk.Label(head, text="", bg=PANEL, fg=MUTED, font=("Microsoft YaHei", 8))
        self.style_label.pack(side="right")
        self.reply_label = tk.Label(card, text="等待新消息…", bg=PANEL, fg=TEXT, anchor="w", justify="left",
                                    wraplength=540, font=("Microsoft YaHei", 13))
        self.reply_label.pack(fill="x", padx=12, pady=(0, 12))
        self.suggestion_widgets.append((card, head, self.reply_label))
        for widget in (card, head, self.reply_label):
            widget.bind("<Button-1>", lambda _e: self.copy_index(0))

        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", padx=18, pady=(0, 14))
        tk.Label(foot, text=f"{CONFIRM_HOTKEY} 确认发送 · Ctrl+Alt+Space 重播",
                 bg=BG, fg=MUTED, font=("Microsoft YaHei", 8)).pack(side="left")
        tk.Button(foot, text="保存样本", command=self.save_sample, bg="#24252a", fg=MUTED,
                  relief="flat", bd=0, padx=9, pady=5).pack(side="right", padx=6)
        self.send_btn = tk.Button(foot, text=f"发送（{CONFIRM_HOTKEY}）", command=self.send_current,
                                  bg="#24252a", fg=TEXT if CONFIRM_SEND else MUTED,
                                  relief="flat", bd=0, padx=10, pady=5,
                                  state="normal" if CONFIRM_SEND else "disabled")
        self.send_btn.pack(side="right")

    # ---------- API ----------
    def login(self) -> None:
        try:
            r = self.session.post(WEB + "/api/auth/login",
                                  json={"username": USER, "password": PASSWORD}, timeout=10)
            if r.status_code != 200:
                self.status.config(text=f"登录失败：{r.status_code}（先启动 web）", fg=ACCENT)
                self.login_label.config(text="登录失败", fg=ACCENT)
                return
            self.logged_in = True
            self.csrf = self.session.cookies.get("zlr_csrf", "")
            me = self.session.get(WEB + "/api/auth/me", timeout=10).json().get("user", {})
            self.login_label.config(text=f"已登录 · {me.get('display_name') or me.get('username', '')}", fg=GREEN)
            self.load_sources()
        except Exception as exc:  # noqa: BLE001
            self.status.config(text=f"连接 web 失败：{exc}", fg=ACCENT)

    def load_sources(self) -> None:
        if not self.logged_in:
            return
        try:
            data = self.session.get(WEB + "/api/coach/sources", timeout=10).json().get("windows", [])
        except Exception as exc:  # noqa: BLE001
            self.status.config(text=f"读取窗口失败：{exc}", fg=ACCENT)
            return
        self.sources = [w for w in data if "小零 · 窗口回复" not in (w.get("title") or "")]
        self.source_box["values"] = [f"{w['title']}  ·  {w.get('process','')}" for w in self.sources]
        want = os.environ.get("ZLR_SOURCE_TITLE", "").strip().lower()
        if want:
            for i, w in enumerate(self.sources):
                if want in (w.get("title") or "").lower():
                    self.source_box.current(i)
                    self.selected = w
                    break
        if self.sources and not self.selected and not self.source_var.get():
            self.source_box.current(0)
            self.selected = self.sources[0]
        if self.selected:
            self.roi = self.load_roi()
            if ROI_ENV:
                try:
                    vals = [float(x) for x in ROI_ENV.split(",")]
                    if len(vals) == 4:
                        self.roi = tuple(vals)
                except Exception:
                    pass

    def on_source(self, _event=None) -> None:
        idx = self.source_box.current()
        if 0 <= idx < len(self.sources):
            self.stop_grabber()
            self.selected = self.sources[idx]
            self.roi = self.load_roi()
            if ROI_ENV:
                try:
                    vals = [float(x) for x in ROI_ENV.split(",")]
                    if len(vals) == 4:
                        self.roi = tuple(vals)
                except Exception:
                    pass
            self.baseline_done = False
            self.last_image = None
            self.last_lines = []
            self.status.config(text=f"已选择：{self.selected['title']}；点「开始跟随」", fg=MUTED)

    def _roi_key(self) -> str:
        if not self.selected:
            return ""
        return str(self.selected.get("process") or self.selected.get("title") or "")

    def load_roi(self):
        key = self._roi_key()
        if not key or not self.roi_path.is_file():
            return None
        try:
            data = json.loads(self.roi_path.read_text(encoding="utf-8"))
            r = data.get(key)
            if r and len(r) == 4:
                return tuple(float(x) for x in r)
        except Exception:
            pass
        return None

    def save_roi(self, roi) -> None:
        key = self._roi_key()
        if not key:
            return
        data = {}
        if self.roi_path.is_file():
            try:
                data = json.loads(self.roi_path.read_text(encoding="utf-8"))
            except Exception:
                data = {}
        data[key] = list(roi)
        self.roi_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def apply_roi(self, img):
        if not self.roi:
            return img
        w, h = img.size
        x1, y1, x2, y2 = self.roi
        box = (max(0, int(w * x1)), max(0, int(h * y1)),
               min(w, int(w * x2)), min(h, int(h * y2)))
        if box[2] - box[0] < 10 or box[3] - box[1] < 10:
            return img
        return img.crop(box)

    def pick_roi(self) -> None:
        if not self.selected:
            self.status.config(text="先选窗口源", fg=ACCENT)
            return
        img = self.grabber.grab() if self.grabber else None
        if img is None and self.last_image is not None:
            img = self.last_image
        if img is None:
            got = window_capture.capture_window(int(self.selected["id"]))
            img = got[0] if got else None
        if img is None:
            self.status.config(text="无法读取窗口画面，先开始跟随", fg=ACCENT)
            return
        def done(roi):
            if roi:
                self.roi = roi
                self.save_roi(roi)
                self.baseline_done = False
                self.last_image = None
                self.status.config(text=f"聊天区已框选：{int((roi[2]-roi[0])*100)}% × {int((roi[3]-roi[1])*100)}%", fg=GREEN)
            else:
                self.status.config(text="已取消框选", fg=MUTED)
        RoiPicker(self.root, img, done)

    def stop_grabber(self) -> None:
        if self.grabber:
            self.grabber.stop()
            self.grabber = None
        self.use_wgc = False

    # ---------- capture loop ----------
    def toggle_follow(self) -> None:
        if self.capture_thread and self.capture_thread.is_alive():
            self.stop_event.set()
            self.stop_grabber()
            self.follow_btn.config(text="开始跟随", bg=ACCENT)
            self.status.config(text="已停止跟随", fg=MUTED)
            return
        if not self.selected:
            self.status.config(text="先选一个窗口源", fg=ACCENT)
            return
        try:
            self.grabber = WindowGrabber(int(self.selected["id"]))
            self.grabber.start()
            self.use_wgc = True
        except Exception as exc:  # noqa: BLE001
            self.grabber = None
            self.use_wgc = False
            self.status.config(text=f"WGC 启动失败，回退窗口抓取：{exc}", fg=GOLD)
        self.stop_event.clear()
        self.capture_thread = threading.Thread(target=self.capture_loop, daemon=True, name="window-follow")
        self.capture_thread.start()
        self.follow_btn.config(text="停止跟随", bg="#3a2b2b")
        self.status.config(text=f"跟随中：{self.selected['title']}（WGC/{'on' if self.use_wgc else 'fallback'}）", fg=GREEN)

    def capture_loop(self) -> None:
        while not self.stop_event.is_set():
            started = time.time()
            try:
                img = self.grabber.grab() if self.grabber else None
                if img is None:
                    got = window_capture.capture_window(int(self.selected["id"]))
                    if not got:
                        raise RuntimeError("窗口不可读（最小化/已关闭）")
                    img, _info = got
                img = self.apply_roi(img)
                if self.last_image is not None and not self.image_changed(self.last_image, img):
                    self.stop_event.wait(CAPTURE_INTERVAL)
                    continue
                self.last_image = img
                parsed = parse_chat(img)
                lines = parsed["pending_lines"] or parsed["other_lines"]
                if not self.baseline_done:
                    self.last_lines = lines
                    self.baseline_done = True
                    self.post(f"已建立基线（对方 {len(lines)} 条；自己的消息已忽略）", "muted")
                    self.stop_event.wait(CAPTURE_INTERVAL)
                    continue
                new_lines = [ln for ln in lines if ln not in self.last_lines]
                self.last_lines = lines[-120:]
                if new_lines:
                    text = "\n".join(self.last_lines[-40:])
                    self.latest_text = text
                    self.latest_incoming = " ".join(new_lines[-2:])[:300]
                    self.post(f"新增对方消息：{' / '.join(new_lines[-3:])[:100]}", "muted")
                    self.analyze_async(text)
            except Exception as exc:  # noqa: BLE001
                self.post(f"捕获失败：{exc}", "error")
                self.stop_event.wait(2)
            time.sleep(max(0.1, CAPTURE_INTERVAL - (time.time() - started)))

    @staticmethod
    def image_changed(a: Image.Image, b: Image.Image) -> bool:
        try:
            aa = a.convert("L").resize((96, 96))
            bb = b.convert("L").resize((96, 96))
            diff = ImageChops.difference(aa, bb)
            return ImageStat.Stat(diff).mean[0] >= DIFF_THRESHOLD
        except Exception:
            return True

    # ---------- analysis ----------
    def analyze_async(self, text: str) -> None:
        if self.analysis_busy:
            return
        self.analysis_busy = True
        threading.Thread(target=self.analyze, args=(text,), daemon=True, name="window-analyze").start()

    def analyze(self, text: str) -> None:
        try:
            r = self.session.post(
                WEB + "/api/assistant/suggest",
                json={
                    "text": text,
                    "incoming": self.latest_incoming,
                    "contact": self.contact_var.get().strip() or "对方",
                    "hotkey": CONFIRM_HOTKEY,
                    "persona": os.environ.get("ZLR_PERSONA", ""),
                },
                headers={"X-CSRF-Token": self.csrf},
                timeout=90,
            )
            if r.status_code != 200:
                self.post(f"建议生成失败：{r.status_code}", "error")
                return
            data = r.json()
            self.suggestions = data.get("suggestions", [])[:1]
            if not self.suggestions and data.get("reply"):
                self.suggestions = [{"style": "建议", "text": data["reply"]}]
            self.say = data.get("say") or ""
            self.sentiment = data.get("sentiment") or "平静"
            self.audio_url = data.get("audio_url") or ""
            self.post(f"{self.sentiment} · 建议已复制，按 {CONFIRM_HOTKEY} 确认发送", "ok")
            self.ui_queue.put(("suggestions", self.suggestions))
            if AUTO_COPY and self.suggestions:
                self.copy_index(0, speak=False)
            if self.say:
                self.speak_async()
        except Exception as exc:  # noqa: BLE001
            self.post(f"请求失败：{exc}", "error")
        finally:
            self.analysis_busy = False

    def copy_index(self, i: int, speak: bool = True) -> None:
        if i >= len(self.suggestions):
            return
        value = (self.suggestions[i].get("text") or "").strip()
        if not value:
            return
        pyperclip.copy(value)
        self.post(f"已复制第 {i+1} 条：{value[:60]}", "ok")
        if speak:
            if self.audio_url:
                self.play_audio(self.audio_url)
            elif self.say:
                self.speak_async()

    def speak_async(self) -> None:
        if not self.say:
            return
        threading.Thread(target=self.speak, daemon=True, name="window-speak").start()

    def speak(self) -> None:
        try:
            r = self.session.post(
                WEB + "/api/assistant/speak",
                json={"text": self.say, "sentiment": self.sentiment, "voice": VOICE},
                headers={"X-CSRF-Token": self.csrf},
                timeout=45,
            )
            if r.status_code == 200:
                url = (r.json() or {}).get("audio_url")
                if url:
                    self.audio_url = url
                    self.play_audio(url)
        except Exception:
            pass

    def play_audio(self, url: str) -> None:
        def worker():
            try:
                r = requests.get(url if url.startswith("http") else WEB + url, timeout=20)
                if r.status_code == 200:
                    f = Path(tempfile.gettempdir()) / "zlr_window_reply.wav"
                    f.write_bytes(r.content)
                    winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def save_sample(self) -> None:
        if not self.latest_text.strip():
            self.post("还没有可保存的聊天文本", "error")
            return
        try:
            import csv
            import datetime
            path = ROOT / "course" / "data" / "window_samples.csv"
            path.parent.mkdir(parents=True, exist_ok=True)
            new = not path.exists()
            with path.open("a", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["text", "label", "source", "created_at"])
                w.writerow([self.latest_text, "", self.selected.get("title", "") if self.selected else "",
                            datetime.datetime.now().isoformat(timespec="seconds")])
            self.post(f"样本已保存：{path.name}（label 留空，稍后标注）", "ok")
        except Exception as exc:  # noqa: BLE001
            self.post(f"保存失败：{exc}", "error")

    def send_current(self) -> None:
        if not CONFIRM_SEND:
            self.post("确认发送已关闭（设置 ZLR_CONFIRM_SEND=1 开启）", "error")
            return
        if not self.suggestions:
            return
        # send the currently selected suggestion, never a screen coordinate.
        try:
            value = (self.suggestions[0].get("text") or "").strip()
            if not value:
                return
            pyperclip.copy(value)
            hwnd = int(self.selected["id"])
            u = __import__("ctypes").windll.user32
            prev = u.GetForegroundWindow()
            zoomed = bool(u.IsZoomed(hwnd))
            iconic = bool(u.IsIconic(hwnd))
            # Do not use SW_RESTORE on a maximized window: it un-maximizes it.
            if iconic:
                u.ShowWindow(hwnd, 9)       # SW_RESTORE only when minimized
            if zoomed:
                u.ShowWindow(hwnd, 3)       # SW_MAXIMIZE: keep the user's state
            u.SetForegroundWindow(hwnd)
            time.sleep(0.25)
            kb = keyboard.Controller()
            with kb.pressed(keyboard.Key.ctrl):
                kb.press("v"); kb.release("v")
            time.sleep(0.15)
            kb.press(keyboard.Key.enter); kb.release(keyboard.Key.enter)
            time.sleep(0.25)
            # Give the user's game/window focus back after the send. The brief
            # foreground switch is unavoidable for keyboard paste; restoring is
            # our choice, not a Windows bug.
            if prev:
                try:
                    u.SetForegroundWindow(prev)
                except Exception:
                    pass
            self.post("已发送；已尝试恢复原窗口（如未恢复请 Alt+Tab）", "ok")
        except Exception as exc:  # noqa: BLE001
            self.post(f"发送失败：{exc}", "error")

    # ---------- hotkeys / UI queue ----------
    def _start_hotkeys(self) -> None:
        # RegisterHotKey + a Win32 message pump is more reliable than a low-level
        # keyboard hook inside games / elevated windows. Each id maps to an action.
        import ctypes
        import ctypes.wintypes as wt

        user32 = ctypes.windll.user32
        mods = 0x0002 | 0x0001 | 0x4000  # MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
        bindings = {
            0x5104: (0x20, ("replay", 0)),
            0x5105: (0x0D, ("send", 0)),
        }
        thread_id = wt.DWORD()

        def run():
            registered = []
            try:
                thread_id.value = ctypes.windll.kernel32.GetCurrentThreadId()
                for hid, (vk, _action) in bindings.items():
                    if user32.RegisterHotKey(None, hid, mods, vk):
                        registered.append(hid)
                if not registered:
                    self.ui_queue.put(("error", "全局热键注册失败（可能被其他程序占用）"))
                    return
                msg = wt.MSG()
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                    if msg.message == 0x0312 and msg.wParam in bindings:
                        self.ui_queue.put(bindings[msg.wParam][1])
            finally:
                for hid in registered:
                    user32.UnregisterHotKey(None, hid)

        self._hotkey_thread_id = thread_id
        threading.Thread(target=run, daemon=True, name="window-hotkeys").start()

    def post(self, message: str, kind: str = "muted") -> None:
        self.ui_queue.put(("status", message, kind))

    def _pump(self) -> None:
        try:
            while True:
                item = self.ui_queue.get_nowait()
                kind = item[0]
                if kind == "status":
                    self.status.config(text=item[1], fg={"error": ACCENT, "ok": "#71d9a1", "muted": MUTED}.get(item[2], MUTED))
                elif kind == "suggestions":
                    if self.suggestions:
                        self.reply_label.config(text=self.suggestions[0].get("text", "（空）"))
                        self.style_label.config(text=self.suggestions[0].get("style", "建议"))
                    else:
                        self.reply_label.config(text="—")
                    self.send_btn.config(state="normal" if CONFIRM_SEND else "disabled")
                elif kind == "copy":
                    self.copy_index(item[1], speak=True)
                elif kind == "replay":
                    if self.audio_url:
                        self.play_audio(self.audio_url)
                elif kind == "send":
                    self.send_current()
                elif kind == "error":
                    self.status.config(text=item[1], fg=ACCENT)
        except queue.Empty:
            pass
        self.root.after(100, self._pump)

    def close(self) -> None:
        self.stop_event.set()
        self.stop_grabber()
        try:
            if self.hotkey_listener:
                self.hotkey_listener.stop()
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    WindowReplyApp().root.mainloop()
