"""小零截图框选层。

由 coach.py 以独立进程启动，避免 Tk 主循环和 uvicorn 事件循环互相影响。

用法：
    python capture_overlay.py --image out.png --meta out.json

行为：
- 先抓取整个虚拟桌面的静态帧，再显示全屏半透明框选层；
- 鼠标拖拽选区，Enter 确认，Esc 取消；
- 确认后只把裁剪图写到 image，把窗口标题/尺寸写到 meta；
- 不在这里 OCR，也不调用大模型。
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import sys
import time
import traceback
from pathlib import Path

try:
    ctypes.windll.shcore.SetProcessDpiAwarenessContext(-4)  # PER_MONITOR_AWARE_V2
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

from PIL import Image, ImageEnhance, ImageGrab, ImageTk
import tkinter as tk

GA_ROOT = 2
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79


def _virtual_screen() -> tuple[int, int, int, int]:
    u = ctypes.windll.user32
    x = u.GetSystemMetrics(SM_XVIRTUALSCREEN)
    y = u.GetSystemMetrics(SM_YVIRTUALSCREEN)
    w = u.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    h = u.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    if w <= 0 or h <= 0:
        return 0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    return x, y, w, h


def _window_title_at(x: int, y: int, fallback: str = "") -> str:
    """Hide the overlay before calling this, otherwise it returns our own window."""
    try:
        u = ctypes.windll.user32
        hwnd = u.WindowFromPoint(wt.POINT(int(x), int(y)))
        hwnd = u.GetAncestor(hwnd, GA_ROOT) or hwnd
        buf = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, buf, 512)
        title = (buf.value or "").strip()
        return title or fallback
    except Exception:
        return fallback


def _foreground_title() -> str:
    try:
        u = ctypes.windll.user32
        hwnd = u.GetForegroundWindow()
        buf = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, buf, 512)
        return (buf.value or "").strip()
    except Exception:
        return ""


def _write_meta(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--meta", required=True)
    args = ap.parse_args()
    image_path = Path(args.image)
    meta_path = Path(args.meta)
    image_path.parent.mkdir(parents=True, exist_ok=True)

    fallback_title = _foreground_title()
    try:
        vx, vy, vw, vh = _virtual_screen()
        full = ImageGrab.grab(all_screens=True)
        if full.size != (vw, vh):
            full = full.crop((vx - full.getbbox()[0], vy - full.getbbox()[1],
                              vx - full.getbbox()[0] + vw, vy - full.getbbox()[1] + vh))
        dim = ImageEnhance.Brightness(full.convert("RGB")).enhance(0.42)

        root = tk.Tk()
        root.title("小零截图")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.geometry(f"{vw}x{vh}{vx:+d}{vy:+d}")
        root.configure(bg="#08090b", cursor="crosshair")
        root.lift()
        root.focus_force()

        canvas = tk.Canvas(root, width=vw, height=vh, highlightthickness=0, bd=0, bg="#08090b")
        canvas.pack(fill="both", expand=True)
        photo = ImageTk.PhotoImage(dim)
        canvas.create_image(0, 0, image=photo, anchor="nw")

        title = tk.Label(
            root,
            text="拖拽选择聊天区域   ·   Enter 确认   ·   Esc 取消",
            bg="#15161a", fg="#f3f0e9", bd=0,
            font=("Microsoft YaHei", 11),
            padx=16, pady=8,
        )
        title.place(relx=0.5, y=18, anchor="n")

        # Visible buttons matter: global hotkey/Tk focus can be unreliable on
        # some multi-monitor setups, so never rely only on Enter/Esc.
        bar = tk.Frame(root, bg="#15161a", padx=8, pady=7)
        bar.place(relx=0.5, rely=1.0, y=-22, anchor="s")
        cancel_btn = tk.Button(
            bar, text="取消", command=lambda: cancel(), bd=0,
            bg="#24252a", fg="#d8d4cc", activebackground="#303138",
            activeforeground="#fff", padx=18, pady=6, font=("Microsoft YaHei", 10),
        )
        cancel_btn.pack(side="left", padx=(0, 7))
        confirm_btn = tk.Button(
            bar, text="确认选区", command=lambda: confirm(), bd=0,
            bg="#ff5a4d", fg="#fff", activebackground="#ff6b5f",
            activeforeground="#fff", padx=18, pady=6,
            font=("Microsoft YaHei", 10), state="disabled",
        )
        confirm_btn.pack(side="left")

        start = {"x": 0, "y": 0}
        rect_id = None
        size_label = None
        selected = {"x1": 0, "y1": 0, "x2": 0, "y2": 0, "ok": False}
        finished = {"cancel": False}

        def draw_rect(x1, y1, x2, y2):
            nonlocal rect_id, size_label
            if rect_id:
                canvas.delete(rect_id)
            if size_label:
                canvas.delete(size_label)
            x1, x2 = sorted((x1, x2))
            y1, y2 = sorted((y1, y2))
            rect_id = canvas.create_rectangle(
                x1, y1, x2, y2,
                outline="#ff5a4d", width=2,
                fill="#ff5a4d", stipple="gray12",
            )
            w, h = int(x2 - x1), int(y2 - y1)
            size_label = canvas.create_text(
                min(max(x1, 8), vw - 130), max(36, y1 - 14),
                text=f"{w} × {h}", anchor="sw",
                fill="#ffffff", font=("Consolas", 11),
            )

        def on_press(event):
            start["x"], start["y"] = event.x, event.y
            selected["ok"] = False
            confirm_btn.config(state="disabled")
            draw_rect(event.x, event.y, event.x, event.y)

        def on_drag(event):
            if event.x == start["x"] and event.y == start["y"]:
                return
            draw_rect(start["x"], start["y"], event.x, event.y)
            selected.update({
                "x1": min(start["x"], event.x), "y1": min(start["y"], event.y),
                "x2": max(start["x"], event.x), "y2": max(start["y"], event.y),
                "ok": True,
            })
            if abs(event.x - start["x"]) > 12 and abs(event.y - start["y"]) > 12:
                confirm_btn.config(state="normal")

        def confirm(event=None):
            if not selected["ok"]:
                return
            x1, y1 = int(selected["x1"]), int(selected["y1"])
            x2, y2 = int(selected["x2"]), int(selected["y2"])
            if x2 - x1 < 12 or y2 - y1 < 12:
                return
            # Hide ourselves before asking which real window is under the box.
            root.withdraw()
            root.update()
            cx, cy = vx + (x1 + x2) // 2, vy + (y1 + y2) // 2
            win_title = _window_title_at(cx, cy, fallback_title)
            crop = full.crop((x1, y1, x2, y2))
            crop.save(image_path, "PNG")
            _write_meta(meta_path, {
                "ok": True, "cancelled": False,
                "image": str(image_path),
                "title": win_title or "桌面区域",
                "width": x2 - x1, "height": y2 - y1,
                "left": vx + x1, "top": vy + y1,
                "source": "region",
                "ts": time.time(),
            })
            selected["ok"] = False
            root.destroy()

        def cancel(event=None):
            finished["cancel"] = True
            try:
                _write_meta(meta_path, {
                    "ok": False, "cancelled": True,
                    "ts": time.time(), "message": "已取消截图",
                })
            finally:
                root.destroy()

        canvas.bind("<Button-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", lambda e: on_drag(e) if selected["ok"] else None)
        root.bind("<Return>", confirm)
        root.bind("<KP_Enter>", confirm)
        root.bind("<Escape>", cancel)
        root.protocol("WM_DELETE_WINDOW", cancel)
        root.after(100, lambda: root.focus_force())
        root.mainloop()
        if not finished["cancel"] and not selected["ok"] and not image_path.exists():
            _write_meta(meta_path, {"ok": False, "cancelled": True, "message": "未选择区域"})
            return 2
        return 0 if image_path.exists() else 2
    except Exception as exc:  # noqa: BLE001
        _write_meta(meta_path, {
            "ok": False, "cancelled": False,
            "error": f"{type(exc).__name__}: {exc}"[:300],
            "traceback": traceback.format_exc()[-1200:],
        })
        print(f"[overlay] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
