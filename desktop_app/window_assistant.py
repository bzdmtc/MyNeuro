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
import re
import sys
import tempfile
import threading
import time
import tkinter as tk
import json
import webbrowser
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
    from chat_layout import detect_app, prepare_chat_image
    from event_detector import rule_mode
except Exception as exc:  # noqa: BLE001
    raise SystemExit(f"无法加载 web 模块：{exc}")

WEB = os.environ.get("ZLR_WEB", "http://127.0.0.1:11040")
USER = os.environ.get("ZLR_USER", "admin")
PASSWORD = os.environ.get("ZLR_PASSWORD", "admin123")
AUTO_LOGIN = os.environ.get("ZLR_AUTO_LOGIN", "0") == "1"
AUTO_COPY = os.environ.get("ZLR_AUTO_COPY", "1") == "1"
CONFIRM_SEND = os.environ.get("ZLR_CONFIRM_SEND", "1") == "1"
CONFIRM_HOTKEY = os.environ.get("ZLR_CONFIRM_HOTKEY", "Ctrl+Alt+Enter")
CONTACT = os.environ.get("ZLR_CONTACT_NAME", "对方")
VOICE = os.environ.get("ZLR_TTS_VOICE", "").strip()
ROI_ENV = os.environ.get("ZLR_ROI", "").strip()
HANDOFF_FILE = Path(os.environ.get("ZLR_HANDOFF_FILE", str(ROOT / ".cache" / "desktop_handoff.json")))
HANDOFF_TOKEN = os.environ.get("ZLR_HANDOFF_TOKEN", "").strip()
CAPTURE_INTERVAL = float(os.environ.get("ZLR_CAPTURE_INTERVAL", "2.0"))
DIFF_THRESHOLD = float(os.environ.get("ZLR_DIFF_THRESHOLD", "2.0"))
ALWAYS_OCR = os.environ.get("ZLR_ALWAYS_OCR", "0") == "1"
OCR_MAX_INTERVAL = float(os.environ.get("ZLR_OCR_MAX_INTERVAL", "4.0"))
BG = "#f4f4f1"
PANEL = "#ffffff"
PANEL_2 = "#f7f7f4"
TEXT = "#1c1c1a"
MUTED = "#62625e"
DIM = "#85857f"
ACCENT = "#2563eb"
GOLD = "#a86428"
GREEN = "#17803d"
LINE = "#e4e4df"


class WindowReplyApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("小零 · 回复台")
        self.root.geometry("780x740")
        self.root.minsize(700, 660)
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(1500, self._reassert_topmost)

        self.session = requests.Session()
        self.logged_in = False
        self.csrf = ""
        self.sources = []
        self.selected = None
        self.app = "unknown"
        self.app_mode = "unknown"
        self.layout_meta = {}
        self.layout_warned = False
        self.stop_event = threading.Event()
        self.capture_thread = None
        self.grabber = None
        self.use_wgc = False
        self.roi = None
        self.roi_path = ROOT / "desktop_app" / "roi.json"
        self.source_state_path = ROOT / "desktop_app" / "source.json"
        self.analysis_busy = False
        self.analysis_seq = 0
        self.pending_analysis: tuple[str, int] | None = None
        self.last_image = None
        self.last_fallback = 0.0
        self.last_ocr = 0.0
        self.last_change = 0.0
        self.last_window_scan = 0.0
        self.last_missing_notice = 0.0
        self.last_lines: list[str] = []
        self.baseline_done = False
        self.suggestions: list[dict] = []
        self.audio_url = ""
        self.say = ""
        self.sentiment = "平静"
        self.latest_text = ""
        self.latest_incoming = ""
        self.mode = "chat"
        self.prompt = ""
        self.last_action = ""
        self.awaiting_user = False
        self.seen_self_y = -1.0
        self.last_turn_key = ""
        self.last_analyzed_key = ""
        self.last_uncertain_key = ""
        self.last_lines_display = ""
        self.turn_lines: list[str] = []
        self.known_self: set[str] = set()
        self.seen_other_keys: set[str] = set()
        self.auto_follow_scheduled = False
        self.contact_var = tk.StringVar(value=CONTACT)
        self.voice_var = tk.BooleanVar(value=True)
        self.user_name = ""
        self.login_frame = None
        self.heartbeat_stop = threading.Event()
        self.heartbeat_thread = None
        self.ui_queue: queue.Queue = queue.Queue()
        self.hotkey_listener = None
        self.hotkey_label = CONFIRM_HOTKEY

        self._build_ui()
        self.root.after(100, self._pump)
        self.root.after(300, self.startup_login)
        self.root.deiconify()
        self.root.lift()
        self._start_hotkeys()
        self.root.bind("<Control-Alt-Return>", lambda _e: self.send_current())
        self.root.bind("<Control-Alt-space>", lambda _e: self.audio_url and self.play_audio(self.audio_url))

    # ---------- UI ----------
    def _build_ui(self) -> None:
        self.root.configure(bg=BG)
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=24, pady=(18, 12))
        mark = tk.Label(header, text="零", bg=ACCENT, fg="#ffffff", width=2, height=1,
                        font=("Microsoft YaHei", 18, "bold"))
        mark.pack(side="left")
        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left", padx=(10, 0))
        tk.Label(brand, text="回复台", bg=BG, fg=TEXT,
                 font=("Microsoft YaHei", 16, "bold")).pack(anchor="w")
        tk.Label(brand, text="WINDOW ASSISTANT", bg=BG, fg=DIM,
                 font=("Consolas", 8)).pack(anchor="w")
        tk.Button(header, text="退出", command=self.logout, bg=BG, fg=DIM,
                  activebackground=BG, activeforeground=TEXT, relief="flat", bd=0,
                  font=("Microsoft YaHei", 8)).pack(side="right", padx=(8, 0))
        self.login_label = tk.Label(header, text="未登录", bg=BG, fg=MUTED,
                                    font=("Microsoft YaHei", 9))
        self.login_label.pack(side="right")

        src = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        src.pack(fill="x", padx=24, pady=(0, 8))
        tk.Label(src, text="窗口", bg=PANEL, fg=MUTED,
                 font=("Microsoft YaHei", 9)).pack(side="left", padx=(14, 8))
        self.source_var = tk.StringVar()
        self.source_box = ttk.Combobox(src, textvariable=self.source_var, state="readonly", width=38)
        self.source_box.pack(side="left", fill="x", expand=True, padx=4, pady=9)
        self.source_box.bind("<<ComboboxSelected>>", self.on_source)
        tk.Button(src, text="刷新", command=self.load_sources, bg=PANEL_2, fg=TEXT,
                  activebackground="#ecece7", relief="flat", bd=0, padx=10, pady=5).pack(side="left", padx=3)
        self.follow_btn = tk.Button(src, text="开始跟随", command=self.toggle_follow, bg=ACCENT, fg="#fff",
                                    activebackground="#1d4ed8", relief="flat", bd=0, padx=12, pady=5)
        self.follow_btn.pack(side="left", padx=(3, 8))
        tk.Button(src, text="框选聊天区", command=self.pick_roi, bg=PANEL_2, fg=TEXT,
                  activebackground="#ecece7", relief="flat", bd=0, padx=10, pady=5).pack(side="left", padx=(0, 10))

        self.status = tk.Label(self.root, text="选择一个窗口源，然后开始跟随（窗口不能最小化）",
                               bg=BG, fg=MUTED, anchor="w", font=("Microsoft YaHei", 9))
        self.status.pack(fill="x", padx=24, pady=(0, 8))

        context = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        context.pack(fill="x", padx=24, pady=(0, 10))
        tk.Label(context, text="对方说", bg=PANEL, fg=ACCENT,
                 font=("Microsoft YaHei", 9, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        self.latest = tk.Label(context, text="等待识别到新的对方消息…", bg=PANEL, fg=TEXT,
                               anchor="w", justify="left", wraplength=660,
                               font=("Microsoft YaHei", 17, "bold"))
        self.latest.pack(fill="x", padx=16, pady=(0, 14))

        card = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        card.pack(fill="both", expand=True, padx=24, pady=(0, 10))
        head = tk.Frame(card, bg=PANEL)
        head.pack(fill="x", padx=16, pady=(12, 4))
        self.reply_title = tk.Label(head, text="建议回复", bg=PANEL, fg=TEXT,
                                    font=("Microsoft YaHei", 10, "bold"))
        self.reply_title.pack(side="left")
        self.hotkey_head_label = tk.Label(head, text=f"{CONFIRM_HOTKEY} 发送", bg=PANEL_2, fg=MUTED,
                                          font=("Consolas", 8))
        self.hotkey_head_label.pack(side="right")
        self.style_label = tk.Label(head, text="", bg=PANEL, fg=MUTED, font=("Microsoft YaHei", 8))
        self.style_label.pack(side="right", padx=8)
        self.reply_label = tk.Label(card, text="等待新消息…", bg=PANEL, fg=TEXT, anchor="nw", justify="left",
                                    wraplength=660, font=("Microsoft YaHei", 19, "bold"))
        self.reply_label.pack(fill="both", expand=True, padx=16, pady=(4, 16))
        for widget in (card, head, self.reply_label):
            widget.bind("<Button-1>", lambda _e: self.copy_index(0))

        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", padx=24, pady=(0, 16))
        tk.Label(foot, text="对方称呼", bg=BG, fg=MUTED,
                 font=("Microsoft YaHei", 9)).pack(side="left")
        tk.Entry(foot, textvariable=self.contact_var, bg=PANEL, fg=TEXT,
                 insertbackground=TEXT, relief="flat", bd=4, width=14,
                 font=("Microsoft YaHei", 9)).pack(side="left", padx=(6, 12))
        tk.Checkbutton(foot, text="语音", variable=self.voice_var, bg=BG, fg=MUTED,
                       activebackground=BG, activeforeground=TEXT, selectcolor=PANEL,
                       font=("Microsoft YaHei", 8), bd=0, highlightthickness=0).pack(side="left")
        tk.Button(foot, text="保存样本", command=self.save_sample, bg=PANEL_2, fg=MUTED,
                  relief="flat", bd=0, padx=9, pady=5).pack(side="right", padx=6)
        self.send_btn = tk.Button(foot, text=f"确认发送（{CONFIRM_HOTKEY}）", command=self.send_current,
                                  bg=ACCENT, fg="#fff" if CONFIRM_SEND else MUTED,
                                  activebackground="#1d4ed8", relief="flat", bd=0, padx=14, pady=7,
                                  state="normal" if CONFIRM_SEND else "disabled")
        self.send_btn.pack(side="right")
        self._set_hotkey_ui(self.hotkey_label)

        self._build_login()

    def startup_login(self) -> None:
        if HANDOFF_TOKEN:
            self.do_handoff(HANDOFF_TOKEN, WEB)
            return
        if self.consume_handoff_file():
            return
        if AUTO_LOGIN:
            self.do_login(WEB, USER, PASSWORD)
        else:
            self.show_login()
        self.root.after(1500, self.watch_handoff)

    def consume_handoff_file(self) -> bool:
        """Pick up a one-time token written by the Web launcher."""
        try:
            if not HANDOFF_FILE.is_file():
                return False
            data = json.loads(HANDOFF_FILE.read_text(encoding="utf-8"))
            HANDOFF_FILE.unlink(missing_ok=True)
            if float(data.get("expires") or 0) < time.time():
                return False
            token = (data.get("token") or "").strip()
            web = (data.get("web") or WEB).rstrip("/")
            if token:
                self.do_handoff(token, web)
                return True
        except Exception as exc:  # noqa: BLE001
            self.post(f"读取网页登录状态失败：{exc}", "error")
        return False

    def watch_handoff(self) -> None:
        if self.logged_in:
            return
        if self.consume_handoff_file():
            return
        self.root.after(1500, self.watch_handoff)

    def do_handoff(self, token: str, web: str) -> None:
        global WEB
        WEB = (web or WEB).rstrip("/")
        try:
            s = requests.Session()
            r = s.post(WEB + "/api/auth/handoff", json={"token": token}, timeout=10)
            if r.status_code != 200:
                self.login_error.config(text="网页登录已过期，请从网页重新点击「启动小零」。")
                self.show_login()
                self.root.after(1500, self.watch_handoff)
                return
            data = r.json() or {}
            self.session = s
            self.logged_in = True
            self.csrf = s.cookies.get("zlr_csrf", "")
            user = data.get("user") or {}
            self.user_name = user.get("display_name") or user.get("username") or "用户"
            self.login_label.config(text=f"已登录 · {self.user_name}", fg=GREEN)
            if self.login_frame:
                self.login_frame.place_forget()
            self.root.deiconify()
            self.root.lift()
            self.status.config(text="已从网页登录，正在读取窗口…", fg=GREEN)
            HANDOFF_FILE.unlink(missing_ok=True)
            self.load_sources()
            self.start_heartbeat()
        except Exception as exc:  # noqa: BLE001
            self.login_error.config(text=f"连接网页失败：{exc}")
            self.show_login()
            self.root.after(1500, self.watch_handoff)

    def _build_login(self) -> None:
        self.login_frame = tk.Frame(self.root, bg=BG)
        self.login_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        card = tk.Frame(self.login_frame, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        card.place(relx=0.5, rely=0.5, anchor="center", width=440, height=400)
        tk.Label(card, text="零", bg=ACCENT, fg="#ffffff", width=2, height=1,
                 font=("Microsoft YaHei", 24, "bold")).pack(anchor="w", padx=30, pady=(28, 10))
        tk.Label(card, text="请先登录", bg=PANEL, fg=TEXT,
                 font=("Microsoft YaHei", 21, "bold")).pack(anchor="w", padx=30)
        tk.Label(card, text="回复台不再单独登录。\n请在网页登录后，从网页点击「启动小零」。", bg=PANEL, fg=MUTED,
                 font=("Microsoft YaHei", 10), justify="left").pack(anchor="w", padx=30, pady=(6, 18))
        tk.Button(card, text="打开网页登录", command=self.open_web_login, bg=ACCENT, fg="#fff",
                  activebackground="#1d4ed8", relief="flat", bd=0, padx=14, pady=10,
                  font=("Microsoft YaHei", 11, "bold")).pack(fill="x", padx=30, pady=(0, 8))
        tk.Button(card, text="我已登录，检测连接", command=self.consume_handoff_file, bg=PANEL_2, fg=TEXT,
                  activebackground="#ecece7", relief="flat", bd=0, padx=14, pady=8,
                  font=("Microsoft YaHei", 9)).pack(fill="x", padx=30, pady=(0, 12))
        self.login_error = tk.Label(card, text="", bg=PANEL, fg=ACCENT,
                                    font=("Microsoft YaHei", 9), wraplength=360, justify="left")
        self.login_error.pack(anchor="w", padx=30, pady=(0, 6))
        tk.Label(card, text="登录一次即可；这个窗口会自动等待网页登录状态。", bg=PANEL, fg=DIM,
                 font=("Microsoft YaHei", 8)).pack(anchor="w", padx=30)

    def open_web_login(self) -> None:
        try:
            webbrowser.open(WEB + "/login?desktop=1")
            self.login_error.config(text="已打开网页登录；登录后回到网页点击「启动小零」。")
        except Exception as exc:  # noqa: BLE001
            self.login_error.config(text=f"打开浏览器失败：{exc}")

    def show_login(self) -> None:
        if self.login_frame:
            self.login_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.login_frame.lift()

    def submit_login(self) -> None:
        # Manual credentials are intentionally gone: Web login is the only entry.
        self.consume_handoff_file()

    def do_login(self, server: str, username: str, password: str) -> None:
        global WEB, USER
        server = server.rstrip("/")
        if not server.startswith(("http://", "https://")):
            self.login_error.config(text="服务地址必须以 http:// 或 https:// 开头")
            return
        self.login_error.config(text="正在登录…")
        try:
            s = requests.Session()
            r = s.post(server + "/api/auth/login", json={"username": username, "password": password}, timeout=10)
            if r.status_code != 200:
                self.login_error.config(text="账号或密码错误，或账号被禁用。")
                return
            WEB = server
            USER = username
            self.session = s
            self.logged_in = True
            self.csrf = s.cookies.get("zlr_csrf", "")
            me = s.get(server + "/api/auth/me", timeout=10).json().get("user", {})
            self.user_name = me.get("display_name") or me.get("username") or username
            self.login_label.config(text=f"已登录 · {self.user_name}", fg=GREEN)
            if self.login_frame:
                self.login_frame.place_forget()
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.status.config(text="登录成功，正在读取窗口…", fg=GREEN)
            self.load_sources()
            self.start_heartbeat()
        except Exception as exc:  # noqa: BLE001
            self.login_error.config(text=f"连接失败：{exc}")

    def start_heartbeat(self) -> None:
        self.stop_heartbeat()
        self.heartbeat_stop.clear()
        self.heartbeat_thread = threading.Thread(target=self.heartbeat_loop, daemon=True, name="window-heartbeat")
        self.heartbeat_thread.start()

    def stop_heartbeat(self) -> None:
        self.heartbeat_stop.set()
        self.heartbeat_thread = None

    def heartbeat_loop(self) -> None:
        while not self.heartbeat_stop.is_set():
            if self.logged_in:
                try:
                    state = "following" if self.capture_thread and self.capture_thread.is_alive() else "idle"
                    source = (self.selected or {}).get("title", "")
                    reply = (self.suggestions[0].get("text", "") if self.suggestions else "")
                    self.session.post(
                        WEB + "/api/assistant/heartbeat",
                        json={"source": source, "state": state, "version": "desktop-1",
                              "voice": VOICE, "hotkey": self.hotkey_label,
                              "incoming": self.latest_incoming, "reply": reply,
                              "action": self.last_action, "mode": self.mode,
                              "prompt": self.prompt},
                        headers={"X-CSRF-Token": self.csrf},
                        timeout=4,
                    )
                    # Pick up a shortcut saved in Web settings and re-register it
                    # in the dedicated Win32 hotkey thread.
                    hk = self.session.get(WEB + "/api/hotkey", timeout=4)
                    if hk.status_code == 200:
                        label = (hk.json() or {}).get("confirm_hotkey") or CONFIRM_HOTKEY
                        self.apply_hotkey(label)
                except Exception:
                    pass
            self.heartbeat_stop.wait(5)

    def logout(self) -> None:
        try:
            self.session.post(WEB + "/api/auth/logout", headers={"X-CSRF-Token": self.csrf}, timeout=5)
        except Exception:
            pass
        self.stop_heartbeat()
        self.logged_in = False
        self.stop_event.set()
        self.stop_grabber()
        self.source_box["values"] = []
        self.source_var.set("")
        self.selected = None
        self.suggestions = []
        self.mode = "chat"
        self.importance = "normal"
        self.prompt = ""
        self.awaiting_user = False
        self.turn_lines = []
        self.reply_title.config(text="建议回复")
        self.reply_label.config(text="等待新消息…", fg=TEXT)
        self.style_label.config(text="")
        self.send_btn.config(state="normal" if CONFIRM_SEND else "disabled")
        self.login_label.config(text="未登录", fg=MUTED)
        self.show_login()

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
        target = [w for w in self.sources
                  if any(x in (w.get("process") or "").lower()
                         for x in ("qq.exe", "weixin.exe", "wechat.exe"))
                  and (w.get("title") or "").strip().lower() not in
                  ("qq", "wechat", "weixin", "微信", "qq.exe")]
        choice = None
        want = os.environ.get("ZLR_SOURCE_TITLE", "").strip().lower()
        if want:
            choice = next((w for w in self.sources if want in (w.get("title") or "").lower()), None)
        if not choice:
            try:
                saved = json.loads(self.source_state_path.read_text(encoding="utf-8"))
                # Never restore a non-target window (e.g. the HUD's own DSH
                # desktop) and then persist it as the user's QQ choice.
                if any(x in (saved.get("process") or "").lower()
                       for x in ("qq.exe", "weixin.exe", "wechat.exe")):
                    choice = next((w for w in target
                                   if w.get("title") == saved.get("title")
                                   and w.get("process") == saved.get("process")), None)
            except Exception:
                choice = None
        if not choice and target:
            choice = target[0]
        self.selected = None
        if not choice:
            self.status.config(
                text="未找到 QQ/微信窗口：请恢复聊天窗口（不能最小化），正在自动重试…",
                fg=ACCENT,
            )
            # QQ may be minimized/restored after login; retry without making
            # the user press 刷新.
            self.root.after(3000, self.load_sources)
            return
        idx = self.sources.index(choice)
        self.source_box.current(idx)
        self.selected = choice
        self.roi = self.load_roi()
        if ROI_ENV:
            try:
                vals = [float(x) for x in ROI_ENV.split(",")]
                if len(vals) == 4:
                    self.roi = tuple(vals)
            except Exception:
                pass
        self.refresh_app_profile()
        if (os.environ.get("ZLR_AUTO_FOLLOW", "1") == "1"
                and not self.capture_thread and not self.auto_follow_scheduled):
            self.auto_follow_scheduled = True
            self.status.config(text="已选中聊天窗口，2 秒后自动开始跟随…", fg=GREEN)
            self.root.after(1800, self.toggle_follow)

    def save_source_choice(self) -> None:
        if not self.selected:
            return
        try:
            self.source_state_path.write_text(json.dumps({
                "title": self.selected.get("title", ""),
                "process": self.selected.get("process", ""),
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def refresh_app_profile(self) -> None:
        if not self.selected:
            self.app, self.app_mode = "unknown", "unknown"
            return
        self.app, self.app_mode = detect_app(
            self.selected.get("process", ""), self.selected.get("title", "")
        )

    def on_source(self, _event=None) -> None:
        idx = self.source_box.current()
        if 0 <= idx < len(self.sources):
            self.stop_grabber()
            self.selected = self.sources[idx]
            self.roi = self.load_roi()
            self.save_source_choice()
            if ROI_ENV:
                try:
                    vals = [float(x) for x in ROI_ENV.split(",")]
                    if len(vals) == 4:
                        self.roi = tuple(vals)
                except Exception:
                    pass
            self.refresh_app_profile()
            self.baseline_done = False
            self.last_image = None
            self.last_lines = []
            self.awaiting_user = False
            self.seen_self_y = -1.0
            self.last_turn_key = ""
            self.last_uncertain_key = ""
            self.last_lines_display = ""
            self.turn_lines = []
            self.layout_warned = False
            app_label = {"qq": "QQ", "wechat": "微信"}.get(self.app, "未知应用")
            mode_label = {"standalone": "独立窗口", "main": "主窗口"}.get(self.app_mode, "未知布局")
            self.status.config(text=f"已选择：{self.selected['title']}（{app_label} · {mode_label}）；点「开始跟随」", fg=MUTED)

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
        # A previous analysis thread can be stuck in a network timeout. Starting
        # or stopping follow must invalidate it, otherwise analysis_busy stays
        # true forever and every later message only lands in pending_analysis.
        self.analysis_busy = False
        self.pending_analysis = None
        self.analysis_seq += 1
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
        self.baseline_done = False
        self.last_image = None
        self.last_lines = []
        self.awaiting_user = False
        self.seen_self_y = -1.0
        self.last_turn_key = ""
        self.last_analyzed_key = ""
        self.last_uncertain_key = ""
        self.last_lines_display = ""
        self.turn_lines = []
        self.layout_warned = False
        self.capture_thread = threading.Thread(target=self.capture_loop, daemon=True, name="window-follow")
        self.capture_thread.start()
        self.follow_btn.config(text="停止跟随", bg="#b42318")
        self.status.config(text=f"跟随中：{self.selected['title']}（WGC/{'on' if self.use_wgc else 'fallback'}）", fg=GREEN)

    def capture_loop(self) -> None:  # 每 2 秒抓一帧；窗口被覆盖也能抓，最小化抓不到
        while not self.stop_event.is_set():
            started = time.time()
            try:
                # Re-resolve the selected window every few seconds. QQ may
                # recreate/move its top-level window; keeping the old HWND
                # yields a frozen WGC frame until the user clicks 刷新.
                if self.selected and time.time() - self.last_window_scan > 5:
                    self.last_window_scan = time.time()
                    try:
                        windows = window_capture.list_windows()
                        match = next(
                            (w for w in windows
                             if w.title == self.selected.get("title")
                             and w.process == self.selected.get("process")),
                            None,
                        )
                        if match and int(match.hwnd) != int(self.selected.get("id", 0)):
                            self.selected = {
                                **self.selected,
                                "id": int(match.hwnd),
                                "title": match.title,
                                "process": match.process,
                            }
                            self.stop_grabber()
                            self.grabber = WindowGrabber(int(match.hwnd))
                            self.grabber.start()
                            self.use_wgc = True
                            self.last_image = None
                            self.post(f"窗口已重新绑定：{match.title}", "muted")
                        elif not match and time.time() - self.last_missing_notice > 10:
                            self.last_missing_notice = time.time()
                            self.post("未找到已选窗口：请确认 QQ/微信未最小化，或点刷新重选", "error")
                    except Exception:
                        pass
                img = self.grabber.grab() if self.grabber else None
                frames_now = int(getattr(self.grabber, "frames", 0)) if self.grabber else -1
                quiet = self.grabber is not None and frames_now == getattr(self, "_last_frames", -1)
                self._last_frames = frames_now
                if img is not None:
                    self._canon_size = img.size
                    self._last_source = "wgc"
                # WGC is the primary path and captures an occluded window well,
                # but a covered AND unfocused chat (QQ/WeChat) can stop producing
                # frames entirely. In that case force a synchronous PrintWindow
                # render (every ~3 s) and rescale it to the WGC frame size so the
                # parser's coordinates stay comparable.
                if self.grabber is None or quiet or img is None:
                    if time.time() - getattr(self, "_last_pw", 0.0) > 3.0:
                        self._last_pw = time.time()
                        got = window_capture.capture_window(int(self.selected["id"]))
                        if got and got[0] is not None:
                            pw_img = got[0]
                            canon = getattr(self, "_canon_size", None)
                            if canon and pw_img.size != canon:
                                pw_img = pw_img.resize(canon, Image.LANCZOS)
                            img = pw_img
                            self._last_source = "printwindow"
                if img is None:
                    got = window_capture.capture_window(int(self.selected["id"]))
                    if not got:
                        raise RuntimeError("窗口不可读（最小化/已关闭）")
                    img, _info = got
                img = self.apply_roi(img)
                if self.roi:
                    self.layout_meta = {"source": "roi", "app": self.app, "mode": self.app_mode}
                else:
                    if self.app_mode == "main":
                        if not self.layout_warned:
                            self.layout_warned = True
                            self.post("检测到主窗口：建议双击聊天开独立窗口，或先「框选聊天区」", "error")
                        self.stop_event.wait(CAPTURE_INTERVAL)
                        continue
                    img, self.layout_meta = prepare_chat_image(img, self.app, self.app_mode)
                    if self.app in ("qq", "wechat") and self.layout_meta.get("source") != "anchors":
                        if not self.layout_warned:
                            self.layout_warned = True
                            self.post("无法稳定定位输入框：请先「框选聊天区」，避免把工具栏识别进来", "error")
                        self.stop_event.wait(CAPTURE_INTERVAL)
                        continue
                changed = self.last_image is None or self.image_changed(self.last_image, img)
                if time.time() - getattr(self, "_health_at", 0.0) > 2.0:
                    self._health_at = time.time()
                    self.write_capture_health(img)
                if not changed and not ALWAYS_OCR and time.time() - self.last_ocr < OCR_MAX_INTERVAL:
                    self.stop_event.wait(CAPTURE_INTERVAL)
                    continue
                if changed:
                    self.last_change = time.time()
                self.last_ocr = time.time()
                self.last_image = img
                parsed = self.parse_with_retry(img)
                cur_self_y = float(parsed.get("last_self_y", -1))
                new_self_lines = [x for x in parsed.get("self_lines", [])
                                  if self._canon(x) not in self.known_self]
                if self.baseline_done and (self.awaiting_user or self.turn_lines) and (
                        cur_self_y > self.seen_self_y + 2 or new_self_lines):
                    self.awaiting_user = False
                    self.last_turn_key = ""
                    self.last_analyzed_key = ""
                    self.seen_other_keys.clear()
                    self.turn_lines = []
                    self.known_self.update(self._canon(x) for x in parsed.get("self_lines", []))
                    self.pending_analysis = None
                    self.analysis_seq += 1
                    # The turn is answered: clear the panel so the previous
                    # message/advice is not mistaken for the current turn.
                    self.latest_incoming = ""
                    self.latest_text = ""
                    self.last_lines_display = ""
                    self.suggestions = []
                    self.prompt = ""
                    self.mode = "chat"
                    self.importance = "normal"
                    self.audio_url = ""
                    self.ui_queue.put(("latest", ""))
                    self.ui_queue.put(("reset_turn", None))
                    self.post("检测到你已经回复，等待对方的新消息", "muted")
                self.seen_self_y = max(self.seen_self_y, cur_self_y)
                # pending_lines is already cut at the last self bubble. Do not
                # fall back to all other lines, or old messages return forever.
                lines = parsed["pending_lines"]
                if not self.baseline_done:
                    wgc_lines = lines
                    # The WGC surface may omit the user's right-side bubbles;
                    # take one foreground sample before choosing the baseline.
                    sampled = self.screen_sample()
                    if sampled:
                        self.known_self.update(self._canon(x) for x in sampled.get("self_lines", []))
                        self.seen_self_y = max(self.seen_self_y, float(sampled.get("last_self_y", -1)))
                        if sampled.get("self_lines"):
                            lines = sampled.get("pending_lines") or []
                    self.baseline_done = True
                    # Remember the full WGC line set, otherwise the next frame
                    # re-adds all old lines as "new".
                    self.last_lines = wgc_lines[-120:]
                    if not lines:
                        self.post("已建立基线（暂未发现对方的新消息；自己的消息已忽略）", "muted")
                        self.stop_event.wait(CAPTURE_INTERVAL)
                        continue
                    self.post(f"发现当前待回复的对方消息 {len(lines)} 条，开始合成回复", "muted")
                    self.turn_lines = lines[-40:]
                    self.latest_text = "\n".join(self.turn_lines)
                    self.latest_incoming = " ".join(self.turn_lines[-3:])[:300]
                    self.last_lines_display = self.latest_incoming
                    self.last_turn_key = self._canon("".join(self.turn_lines[-6:]))
                    self.seen_other_keys.update(self._canon(x) for x in lines)
                    # The baseline turn is a real turn too: without this the
                    # "user replied -> reset" check never runs for the first
                    # conversation and old lines keep leaking into later turns.
                    self.awaiting_user = True
                    # Baseline lines were just added to seen_other_keys, so the
                    # normal new_lines path below cannot see them. Analyze the
                    # first turn explicitly, otherwise HUD says "开始合成回复"
                    # and then waits forever.
                    self.debug_ocr(parsed, lines)
                    self.ui_queue.put(("latest", self.latest_incoming))
                    self.analyze_async(self.latest_text)
                # OCR that looks like toolbar fragments is never sent to the LLM.
                if parsed.get("garbled_lines") and not lines:
                    key = "|".join(parsed["garbled_lines"][-3:])
                    if key != self.last_uncertain_key:
                        self.last_uncertain_key = key
                        self.post("识别到可疑字符，已忽略；建议先框选聊天区", "error")
                    self.stop_event.wait(CAPTURE_INTERVAL)
                    continue
                if lines and float(parsed.get("pending_confidence") or 0) < 0.55:
                    self.post("识别置信度偏低，已暂停生成；请框选聊天区或重试", "error")
                    self.stop_event.wait(CAPTURE_INTERVAL)
                    continue
                # A new incoming message is a new turn signal, even while the
                # previous advice is still unconfirmed. Keep an accumulated
                # turn buffer so messages that scroll out of the screenshot are
                # not lost; regenerate one reply for the whole turn.
                if self.awaiting_user:
                    wgc_lines = lines
                    known = {self._canon(x) for x in self.turn_lines}
                    new_pending = [ln for ln in lines
                                   if self._canon(ln) not in known
                                   and self._canon(ln) not in self.seen_other_keys]
                    # Chromium/QQ can render the user's own right-side bubbles
                    # outside the WGC/PrintWindow surface. Take one screen
                    # sample when a new message arrives so the self-reply
                    # boundary is not lost; otherwise old sentences accumulate.
                    if new_pending and os.environ.get("ZLR_SCREEN_SAMPLE", "0") == "1":
                        sampled = self.screen_sample()
                        if sampled:
                            new_self = [x for x in sampled.get("self_lines", [])
                                        if self._canon(x) not in self.known_self]
                            new_y = float(sampled.get("last_self_y", -1)) > self.seen_self_y + 2
                            if new_self or new_y:
                                self.known_self.update(self._canon(x) for x in sampled.get("self_lines", []))
                                prior = {self._canon(x) for x in self.turn_lines}
                                sampled_pending = sampled.get("pending_lines") or []
                                # The screen sample contains the whole visible
                                # turn. Drop lines already analyzed before the
                                # self boundary, otherwise "好的" would drag
                                # the previous decision/special back in.
                                lines = [x for x in sampled_pending
                                         if self._canon(x) not in prior]
                                self.turn_lines = []
                                self.last_turn_key = ""
                                self.last_analyzed_key = ""
                                self.last_lines_display = ""
                                self.awaiting_user = False
                                self.seen_self_y = max(self.seen_self_y, float(sampled.get("last_self_y", -1)))
                                self.post("检测到你的回复，开始新的一轮", "muted")
                                known = set()
                                new_pending = [ln for ln in lines if self._canon(ln) not in known]
                    self.last_lines = wgc_lines[-120:]
                    self.seen_other_keys.update(self._canon(x) for x in wgc_lines)
                    if new_pending:
                        if self.mode in ("decision", "special"):
                            # The previous decision/special was already shown to
                            # the user. Do not feed the old sentence into the
                            # next analysis as if it were new evidence.
                            self.turn_lines = new_pending[-40:]
                        else:
                            self.turn_lines = (self.turn_lines + new_pending)[-40:]
                        text = "\n".join(self.turn_lines)
                        if rule_mode(text) in ("decision", "special"):
                            # Do not let a previous chat/decision turn leak into
                            # this safety turn before the async response arrives.
                            self.turn_lines = new_pending[-40:]
                            text = "\n".join(self.turn_lines)
                        turn_key = self._canon("".join(self.turn_lines[-6:]))
                        self.latest_text = text
                        self.latest_incoming = " ".join(self.turn_lines[-3:])[:300]
                        self.last_lines_display = self.latest_incoming
                        self.last_turn_key = turn_key
                        self.awaiting_user = True
                        self.debug_ocr(parsed, new_pending)
                        self.ui_queue.put(("latest", self.latest_incoming))
                        self.post("对方又发来新消息，合并后重新生成建议…", "muted")
                        self.analyze_async(text)
                    elif lines and " ".join(lines[-3:]) != self.last_lines_display:
                        # OCR punctuation/noise only: show it, but do not call
                        # the LLM or speak again.
                        self.latest_incoming = " ".join(lines[-3:])[:300]
                        self.last_lines_display = self.latest_incoming
                        self.ui_queue.put(("latest", self.latest_incoming))
                    self.stop_event.wait(CAPTURE_INTERVAL)
                    continue
                known = {self._canon(x) for x in self.turn_lines}
                new_lines = [ln for ln in lines if self._canon(ln) not in known
                             and self._canon(ln) not in self.seen_other_keys]
                self.last_lines = lines[-120:]
                self.seen_other_keys.update(self._canon(x) for x in lines)
                if not self.turn_lines:
                    self.turn_lines = lines[-40:]
                else:
                    for ln in new_lines:
                        if self._canon(ln) not in {self._canon(x) for x in self.turn_lines}:
                            self.turn_lines.append(ln)
                    self.turn_lines = self.turn_lines[-40:]
                turn_key = self._canon("".join(self.turn_lines[-6:]))
                if new_lines and turn_key and turn_key != self.last_turn_key:
                    text = "\n".join(self.turn_lines)
                    if rule_mode(text) in ("decision", "special"):
                        self.turn_lines = new_lines[-40:]
                        text = "\n".join(self.turn_lines)
                    self.latest_text = text
                    self.latest_incoming = " ".join(self.turn_lines[-3:])[:300]
                    self.last_lines_display = self.latest_incoming
                    self.debug_ocr(parsed, new_lines)
                    self.ui_queue.put(("latest", self.latest_incoming))
                    self.post(f"新增对方消息：{' / '.join(new_lines[-3:])[:100]}", "muted")
                    self.last_turn_key = turn_key
                    self.awaiting_user = True
                    self.analyze_async(text)
            except Exception as exc:  # noqa: BLE001
                self.post(f"捕获失败：{exc}", "error")
                self.stop_event.wait(2)
            time.sleep(max(0.1, CAPTURE_INTERVAL - (time.time() - started)))

    def screen_sample(self):
        """Foreground screen grab including Chromium overlay bubbles.

        This briefly brings the selected chat to the foreground and restores
        focus. It is used only when a new incoming message arrives while the
        prior advice is unconfirmed, so the self-reply cut is reliable.
        """
        if not self.selected or os.environ.get("ZLR_SCREEN_SAMPLE", "0") != "1":
            return None
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = int(self.selected["id"])
            hud_hwnd = 0
            try:
                frame = self.root.wm_frame()
                hud_hwnd = int(frame, 16) if isinstance(frame, str) else int(frame)
            except Exception:
                hud_hwnd = 0
            prev = u.GetForegroundWindow()
            fg_thread = u.GetWindowThreadProcessId(prev, None) if prev else 0
            cur_thread = ctypes.windll.kernel32.GetCurrentThreadId()
            attached = False
            if hud_hwnd:
                u.ShowWindow(hud_hwnd, 0)  # hide HUD so its prompt is not OCR'd
            try:
                if fg_thread and fg_thread != cur_thread:
                    attached = bool(u.AttachThreadInput(cur_thread, fg_thread, True))
                u.ShowWindow(hwnd, 9)
                u.SetWindowPos(hwnd, 0, 0, 0, 0, 0,
                               0x0001 | 0x0002 | 0x0004 | 0x0040)  # NOSIZE|NOMOVE|NOZORDER? SHOW
                u.SetForegroundWindow(hwnd)
            finally:
                if attached:
                    u.AttachThreadInput(cur_thread, fg_thread, False)
            time.sleep(0.18)
            got = window_capture.capture_window_screen(hwnd)
            if prev:
                try:
                    u.SetForegroundWindow(prev)
                except Exception:
                    pass
            if hud_hwnd:
                u.ShowWindow(hud_hwnd, 5)  # SW_SHOW
            if not got:
                return None
            img = got[0]
            if self.roi:
                img = self.apply_roi(img)
            else:
                img, _meta = prepare_chat_image(img, self.app, self.app_mode)
            return self.parse_with_retry(img)
        except Exception:
            return None

    def parse_with_retry(self, img: Image.Image) -> dict:
        parsed = parse_chat(img)
        # Small chat text is the main failure mode. If OCR is uncertain or it
        # produced toolbar-like glyphs, try one 2x pass before giving up.
        uncertain = parsed.get("garbled_lines") or (
            parsed.get("pending_lines") and float(parsed.get("pending_confidence") or 0) < 0.72
        )
        if uncertain:
            try:
                big = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
                retry = parse_chat(big)
                old_conf = float(parsed.get("pending_confidence") or 0)
                new_conf = float(retry.get("pending_confidence") or 0)
                if retry.get("pending_lines") and (new_conf > old_conf or not parsed.get("pending_lines")):
                    parsed = retry
            except Exception:
                pass
        return parsed

    def debug_ocr(self, parsed: dict, new_lines: list[str]) -> None:
        """Keep a local trace so OCR/UI bleed can be diagnosed without guessing."""
        try:
            path = ROOT / "course" / "logs" / "desktop-ocr.log"
            path.parent.mkdir(parents=True, exist_ok=True)
            row = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "source": (self.selected or {}).get("title", ""),
                "other": parsed.get("other_lines", [])[-8:],
                "self": parsed.get("self_lines", [])[-8:],
                "pending": parsed.get("pending_lines", [])[-8:],
                "unknown": parsed.get("unknown_lines", [])[-8:],
                "new": new_lines[-8:],
            }
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def write_capture_health(self, img) -> None:
        """Dump capture state every ~2 s so occlusion problems can be diagnosed."""
        try:
            import ctypes

            path = ROOT / "course" / "logs" / "capture_health.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            fg = 0
            try:
                fg = int(ctypes.windll.user32.GetForegroundWindow())
            except Exception:
                fg = 0
            data = {
                "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "wgc": bool(self.use_wgc),
                "source": getattr(self, "_last_source", ""),
                "frames": getattr(self.grabber, "frames", None),
                "grabber_error": getattr(self.grabber, "error", ""),
                "grabber_closed": getattr(self.grabber, "closed", None),
                "hwnd": (self.selected or {}).get("id"),
                "title": (self.selected or {}).get("title"),
                "frame_size": list(img.size) if img is not None else None,
                "seconds_since_change": round(time.time() - self.last_change, 1) if self.last_change else None,
                "awaiting_user": bool(self.awaiting_user),
                "turn_lines": len(self.turn_lines),
                "last_lines": (self.last_lines or [])[-3:],
                "foreground_is_target": bool(self.selected and fg == int(self.selected.get("id", 0))),
            }
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def image_changed(a: Image.Image, b: Image.Image) -> bool:
        try:
            aa = a.convert("L").resize((96, 96))
            bb = b.convert("L").resize((96, 96))
            diff = ImageChops.difference(aa, bb)
            stat = ImageStat.Stat(diff)
            # A short new message can be diluted by the whole-window mean.
            # Also detect a small cluster of strong pixels, but ignore a
            # blinking text cursor (1-2 pixels).
            strong = sum(diff.histogram()[32:])
            return stat.mean[0] >= DIFF_THRESHOLD or strong >= 4
        except Exception:
            return True

    @staticmethod
    def _canon(text: str) -> str:
        return re.sub(r"[\s\W_]+", "", (text or "").lower(), flags=re.UNICODE)

    # ---------- analysis ----------
    def analyze_async(self, text: str, force: bool = False) -> None:  # 文本指纹锁：同一段文字不重复分析/播报
        text_key = self._canon(text)  # 去掉空白/符号后的文本指纹
        if not force and text_key and text_key == self.last_analyzed_key:
            self.post("同一段消息，不重复生成/播报", "muted")  # 画面没变就不重复调用模型
            return
        self.last_analyzed_key = text_key
        self.analysis_seq += 1
        seq = self.analysis_seq
        if self.analysis_busy:
            # Rapid multi-message bursts must not lose the later message.
            # Keep the newest text and invalidate the in-flight response.
            self.pending_analysis = (text, seq)
            return
        self.analysis_busy = True
        threading.Thread(target=self.analyze, args=(text, seq), daemon=True, name="window-analyze").start()

    def analyze(self, text: str, seq: int | None = None) -> None:
        try:
            if seq is not None and seq != self.analysis_seq:
                return
            r = self.session.post(
                WEB + "/api/assistant/suggest",
                json={
                    "text": text,
                    "incoming": self.latest_incoming,
                    "contact": self.contact_var.get().strip() or "对方",
                    "hotkey": self.hotkey_label,
                    "persona": os.environ.get("ZLR_PERSONA", ""),
                },
                headers={"X-CSRF-Token": self.csrf},
                timeout=90,
            )
            if r.status_code != 200:
                self.post(f"建议生成失败：{r.status_code}", "error")
                return
            if seq is not None and seq != self.analysis_seq:
                return
            data = r.json()
            self.mode = data.get("mode", "chat")
            self.importance = data.get("importance") or "normal"
            self.say = data.get("say") or ""
            self.sentiment = data.get("sentiment") or "平静"
            self.audio_url = data.get("audio_url") or ""
            self.awaiting_user = True
            if self.mode in ("decision", "special"):
                # Do not generate or copy a reply here. The user has to decide
                # or handle this message themselves; we only speak a prompt.
                self.suggestions = []
                self.prompt = data.get("prompt") or "这条消息需要你自己处理。"
                self.last_action = "needs_user"
                self.ui_queue.put(("prompt", (self.prompt, self.mode)))
                self.post("需要你决定：已暂停自动建议，听语音提示", "ok")
                if self.say:
                    self.speak_async()
                return
            self.prompt = ""
            self.last_action = "已生成"
            self.suggestions = data.get("suggestions", [])[:1]
            if not self.suggestions and data.get("reply"):
                self.suggestions = [{"style": "建议", "text": data["reply"]}]
            self.post(f"{self.sentiment} · 建议已复制，按 {self.hotkey_label} 确认发送", "ok")
            if self.importance == "high":
                self.post("重要情感信息：建议本人看一眼，已记录到「重要消息」", "muted")
            self.ui_queue.put(("suggestions", self.suggestions))
            if AUTO_COPY and self.suggestions:
                self.copy_index(0, speak=False)
            if self.say and self.voice_var.get():
                self.speak_async()
        except Exception as exc:  # noqa: BLE001
            self.post(f"请求失败：{exc}", "error")
        finally:
            self.analysis_busy = False
            pending = self.pending_analysis
            self.pending_analysis = None
            if pending:
                self.analyze_async(pending[0], force=True)

    def copy_index(self, i: int, speak: bool = True) -> None:
        if i >= len(self.suggestions):
            return
        value = (self.suggestions[i].get("text") or "").strip()
        if not value:
            return
        pyperclip.copy(value)
        self.last_action = "已复制"
        self.post(f"已复制第 {i+1} 条：{value[:60]}", "ok")
        if speak:
            if self.audio_url:
                self.play_audio(self.audio_url)
            elif self.say and self.voice_var.get():
                self.speak_async()

    def speak_async(self) -> None:
        if not self.say:
            return
        threading.Thread(target=self.speak, daemon=True, name="window-speak").start()

    def speak(self) -> None:
        for attempt in range(2):
            try:
                r = self.session.post(
                    WEB + "/api/assistant/speak",
                    json={"text": self.say, "sentiment": self.sentiment, "voice": VOICE},
                    headers={"X-CSRF-Token": self.csrf},
                    timeout=60,
                )
                if r.status_code == 200:
                    url = (r.json() or {}).get("audio_url")
                    if url:
                        self.audio_url = url
                        self.play_audio(url)
                        return
                if attempt == 0:
                    time.sleep(0.8)
            except Exception:
                if attempt == 0:
                    time.sleep(0.8)
        self.post("语音生成失败；文字建议仍可用，可稍后重试", "error")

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

    def send_current(self) -> None:  # 只有 chat + 用户确认才发送；decision/special 直接拒绝
        if not CONFIRM_SEND:
            self.post("确认发送已关闭（设置 ZLR_CONFIRM_SEND=1 开启）", "error")
            return
        if self.mode != "chat":
            self.post("这条消息需要你自己决定，已暂停自动发送", "error")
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
            # Give the user's game/window focus back after the send. A background
            # process cannot take the foreground directly (Windows foreground
            # lock), so the classic ALT nudge is used; if that still fails,
            # attach to the foreground thread for the switch.
            if prev:
                try:
                    u.keybd_event(0x12, 0, 0, 0)      # ALT down
                    u.SetForegroundWindow(prev)
                    u.keybd_event(0x12, 0, 2, 0)      # ALT up
                except Exception:
                    pass
                if int(u.GetForegroundWindow() or 0) != int(prev):
                    try:
                        fg = u.GetForegroundWindow()
                        tid_fg = u.GetWindowThreadProcessId(fg, None)
                        tid_me = __import__("ctypes").windll.kernel32.GetCurrentThreadId()
                        u.AttachThreadInput(tid_me, tid_fg, True)
                        u.BringWindowToTop(prev)
                        u.SetForegroundWindow(prev)
                        u.AttachThreadInput(tid_me, tid_fg, False)
                    except Exception:
                        pass
            self.post("已发送；已尝试恢复原窗口（如未恢复请 Alt+Tab）", "ok")
            self.last_action = "已发送"
            self.awaiting_user = False
            self.last_turn_key = ""
            # Keep last_analyzed_key: the WGC frame may still contain the just
            # sent bubble; clearing it would make the HUD analyze/TTS it again.
            self.known_self.add(self._canon(value))
            self.seen_other_keys.clear()
            self.turn_lines = []
            self.pending_analysis = None
            self.analysis_seq += 1
        except Exception as exc:  # noqa: BLE001
            self.post(f"发送失败：{exc}", "error")

    # ---------- hotkeys / UI queue ----------
    @staticmethod
    def _parse_hotkey(label: str):
        """Parse a UI label such as Ctrl+Alt+Enter into Win32 modifiers/VK."""
        parts = [p.strip().lower() for p in (label or "").replace(" ", "").split("+") if p.strip()]
        mods = 0
        key = ""
        mod_map = {
            "ctrl": 0x0002, "control": 0x0002,
            "alt": 0x0001, "shift": 0x0004,
            "win": 0x0008, "windows": 0x0008, "meta": 0x0008,
        }
        key_map = {
            "enter": 0x0D, "return": 0x0D, "space": 0x20, "tab": 0x09,
            "esc": 0x1B, "escape": 0x1B, "backspace": 0x08, "delete": 0x2E,
            "up": 0x26, "arrowup": 0x26, "down": 0x28, "arrowdown": 0x28,
            "left": 0x25, "arrowleft": 0x25, "right": 0x27, "arrowright": 0x27,
            "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
        }
        for i in range(1, 13):
            key_map[f"f{i}"] = 0x70 + i - 1
        for part in parts:
            if part in mod_map:
                mods |= mod_map[part]
            else:
                key = part
        if not mods or not key:
            return None
        vk = key_map.get(key)
        if vk is None and len(key) == 1 and (key.isalnum()):
            vk = ord(key.upper())
        return (mods | 0x4000, vk) if vk else None  # MOD_NOREPEAT

    def _set_hotkey_ui(self, label: str) -> None:
        self.hotkey_label = label
        try:
            self.hotkey_head_label.config(text=f"{label} 发送")
            self.send_btn.config(text=f"确认发送（{label}）")
        except Exception:
            pass

    def apply_hotkey(self, label: str) -> None:
        label = (label or "").strip()[:40]
        if not label or label == self.hotkey_label:
            return
        self.hotkey_label = label
        self.ui_queue.put(("hotkey", label))

    def _start_hotkeys(self) -> None:
        # RegisterHotKey + a Win32 message pump is more reliable than a low-level
        # keyboard hook inside games / elevated windows. The send key is
        # configurable from Web settings; replay stays on a safe fixed combo.
        import ctypes
        import ctypes.wintypes as wt

        user32 = ctypes.windll.user32
        send_id = 0x5105
        replay_id = 0x5104
        replay_mods, replay_vk = (0x0002 | 0x0001 | 0x4000), 0x20

        def run():
            current = None
            registered = []
            hotkey_file = ROOT / "desktop_app" / "hotkey.json"
            last_file_mtime = 0
            while True:
                try:
                    # Web settings writes a tiny local file; this path works even
                    # when the heartbeat/API request is temporarily unavailable.
                    try:
                        if hotkey_file.exists():
                            mtime = hotkey_file.stat().st_mtime_ns
                            if mtime != last_file_mtime:
                                last_file_mtime = mtime
                                data = json.loads(hotkey_file.read_text(encoding="utf-8"))
                                label = (data.get("confirm_hotkey") or "").strip()
                                if label:
                                    self.apply_hotkey(label)
                    except Exception:
                        pass
                    label = self.hotkey_label
                    if label != current:
                        for hid in registered:
                            user32.UnregisterHotKey(None, hid)
                        registered = []
                        parsed = self._parse_hotkey(label)
                        if parsed:
                            mods, vk = parsed
                            if user32.RegisterHotKey(None, send_id, mods, vk):
                                registered.append(send_id)
                            else:
                                self.ui_queue.put(("status", f"快捷键 {label} 注册失败（可能被占用），请换一个", "error"))
                            if user32.RegisterHotKey(None, replay_id, replay_mods, replay_vk):
                                registered.append(replay_id)
                        else:
                            self.ui_queue.put(("status", f"快捷键格式无效：{label}，请至少包含一个修饰键", "error"))
                        current = label
                    msg = wt.MSG()
                    while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                        if msg.message == 0x0312:
                            if msg.wParam == send_id:
                                self.ui_queue.put(("send",))
                            elif msg.wParam == replay_id:
                                self.ui_queue.put(("replay", 0))
                    time.sleep(0.08)
                except Exception as exc:  # noqa: BLE001
                    self.ui_queue.put(("status", f"快捷键监听异常：{exc}", "error"))
                    time.sleep(0.5)

        threading.Thread(target=run, daemon=True, name="window-hotkeys").start()

    def _reassert_topmost(self) -> None:
        """Keep the HUD above borderless-fullscreen players."""
        try:
            # A minimized HUD is the user's explicit "background mode".
            # Do not let the topmost timer restore it over the game.
            if self.root.state() == "iconic":
                raise RuntimeError("iconic")
            import ctypes
            frame = self.root.wm_frame()
            hwnd = int(frame, 16) if isinstance(frame, str) else int(frame)
            ctypes.windll.user32.SetWindowPos(
                hwnd, -1, 0, 0, 0, 0,
                0x0001 | 0x0002 | 0x0010 | 0x0040,  # NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW
            )
        except Exception:
            pass
        try:
            self.root.after(2500, self._reassert_topmost)
        except Exception:
            pass

    def _surface(self) -> None:
        """Make the HUD visible without stealing keyboard focus from the game."""
        try:
            # If the user minimized HUD, respect that: voice and global hotkeys
            # still work, but do not pop the full panel over the game.
            if self.root.state() == "iconic":
                return
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
        except Exception:
            pass

    def post(self, message: str, kind: str = "muted") -> None:
        self.ui_queue.put(("status", message, kind))

    def _pump(self) -> None:
        try:
            while True:
                item = self.ui_queue.get_nowait()
                kind = item[0]
                if kind == "status":
                    self.status.config(text=item[1], fg={"error": ACCENT, "ok": GREEN, "muted": MUTED}.get(item[2], MUTED))
                elif kind == "latest":
                    self.latest.config(text=item[1] or "等待识别到新的对方消息…")
                elif kind == "hotkey":
                    self._set_hotkey_ui(item[1])
                elif kind == "prompt":
                    prompt, mode = item[1]
                    self.reply_title.config(text="需要你决定" if mode == "decision" else "特殊消息")
                    self.reply_label.config(text=prompt, fg=GOLD)
                    self.style_label.config(text="不自动回复")
                    self.send_btn.config(state="disabled")
                    self._surface()
                elif kind == "suggestions":
                    self.reply_title.config(text="重要情感 · 建议本人确认" if self.importance == "high" else "建议回复")
                    if self.suggestions:
                        self.reply_label.config(text=self.suggestions[0].get("text", "（空）"), fg=TEXT)
                        self.style_label.config(text=self.suggestions[0].get("style", "建议"))
                    else:
                        self.reply_label.config(text="—", fg=TEXT)
                    self.send_btn.config(state="normal" if CONFIRM_SEND else "disabled")
                    self._surface()
                elif kind == "reset_turn":
                    self.reply_title.config(text="建议回复")
                    self.reply_label.config(text="等待新消息…", fg=TEXT)
                    self.style_label.config(text="")
                    self.send_btn.config(state="disabled")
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
        self.stop_heartbeat()
        self.stop_grabber()
        try:
            if self.hotkey_listener:
                self.hotkey_listener.stop()
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    WindowReplyApp().root.mainloop()


