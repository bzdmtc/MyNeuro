"""Small manual ROI picker for the window source.

The user drags over the chat message area; we store normalized coordinates so
the ROI survives window resizing.
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from PIL import Image, ImageTk


class RoiPicker:
    def __init__(self, parent: tk.Misc, image: Image.Image, on_done: Callable[[tuple[float, float, float, float] | None], None]):
        self.parent = parent
        self.image = image
        self.on_done = on_done
        self.top = tk.Toplevel(parent)
        self.top.title("框选聊天区域")
        self.top.attributes("-topmost", True)
        self.top.configure(bg="#111216")
        self.top.geometry("980x720")
        self.canvas = tk.Canvas(self.top, bg="#111216", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.scale = min(900 / image.width, 590 / image.height)
        self.show_w = max(1, int(image.width * self.scale))
        self.show_h = max(1, int(image.height * self.scale))
        self.tkimg = ImageTk.PhotoImage(image.resize((self.show_w, self.show_h)))
        self.canvas.create_image(20, 20, anchor="nw", image=self.tkimg)
        self.rect = None
        self.start = None
        self.canvas.bind("<ButtonPress-1>", self._down)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._up)
        self.top.bind("<Escape>", lambda _e: self._finish(None))
        self.top.bind("<Return>", lambda _e: self._finish(self._rect_norm()))
        tk.Label(self.top, text="拖拽框住聊天消息区域，只 OCR 这块；Esc 取消",
                 bg="#111216", fg="#ffb07c", font=("Microsoft YaHei", 10)).place(x=20, y=625)
        tk.Button(self.top, text="确认区域", command=lambda: self._finish(self._rect_norm()),
                  bg="#ff5a4d", fg="#fff", relief="flat", bd=0, padx=16, pady=7).place(x=820, y=640)
        tk.Button(self.top, text="取消", command=lambda: self._finish(None),
                  bg="#24252a", fg="#ddd", relief="flat", bd=0, padx=12, pady=7).place(x=740, y=640)
        self.top.transient(parent)
        self.top.grab_set()

    def _down(self, event):
        self.start = (max(20, event.x), max(20, event.y))
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(*self.start, *self.start, outline="#ff5a4d", width=3)

    def _drag(self, event):
        if self.rect and self.start:
            self.canvas.coords(self.rect, *self.start, event.x, event.y)

    def _up(self, event):
        self._drag(event)

    def _rect_norm(self):
        if not self.rect:
            return None
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        x1 = (x1 - 20) / self.show_w
        x2 = (x2 - 20) / self.show_w
        y1 = (y1 - 20) / self.show_h
        y2 = (y2 - 20) / self.show_h
        x1, x2 = max(0.0, min(1.0, x1)), max(0.0, min(1.0, x2))
        y1, y2 = max(0.0, min(1.0, y1)), max(0.0, min(1.0, y2))
        if x2 - x1 < 0.05 or y2 - y1 < 0.05:
            return None
        return (round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4))

    def _finish(self, value):
        try:
            self.top.grab_release()
        except Exception:
            pass
        self.top.destroy()
        self.on_done(value)
