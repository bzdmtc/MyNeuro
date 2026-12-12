"""Windows window enumeration + client-area capture for the screenshot coach.

Uses PrintWindow first (works for many occluded windows), then falls back to a
fresh screen grab of the client rectangle. No images are persisted here; the
caller owns the returned PIL image.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from dataclasses import dataclass
from typing import Iterable

import numpy as np
from PIL import Image, ImageGrab

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
dwmapi = ctypes.windll.dwmapi
kernel32 = ctypes.windll.kernel32

DWMWA_EXTENDED_FRAME_BOUNDS = 9
GA_ROOT = 2
PW_RENDERFULLCONTENT = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

# 64-bit-safe signatures.
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.GetForegroundWindow.argtypes = []
user32.GetWindowDC.restype = ctypes.c_void_p
user32.GetWindowDC.argtypes = [ctypes.c_void_p]
user32.GetClientRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.RECT)]
user32.ClientToScreen.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.POINT)]
user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.RECT)]
user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
user32.IsWindow.argtypes = [ctypes.c_void_p]
user32.GetWindowTextW.argtypes = [ctypes.c_void_p, wt.LPWSTR, ctypes.c_int]
user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
user32.PrintWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
user32.PrintWindow.restype = ctypes.c_bool
user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
gdi32.SelectObject.restype = ctypes.c_void_p
gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
gdi32.GetDIBits.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
]
gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
kernel32.OpenProcess.restype = ctypes.c_void_p
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [
    ctypes.c_void_p, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD),
]
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    process: str
    left: int
    top: int
    width: int
    height: int
    client_width: int
    client_height: int


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


def _title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    return (buf.value or "").strip()


def _process_name(hwnd: int) -> str:
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        n = wt.DWORD(512)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return buf.value.rsplit("\\", 1)[-1]
    finally:
        kernel32.CloseHandle(h)
    return ""


def _rects(hwnd: int):
    wr = wt.RECT()
    hr = dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(wr), ctypes.sizeof(wr)
    )
    if hr != 0 or wr.right <= wr.left or wr.bottom <= wr.top:
        if not user32.GetWindowRect(hwnd, ctypes.byref(wr)):
            return None
    cr = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(cr)):
        return None
    pt = wt.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    return wr, cr, pt


def list_windows(limit: int = 40) -> list[WindowInfo]:
    """Visible top-level application windows, filtered for the picker."""
    out: list[WindowInfo] = []
    seen: set[int] = set()

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            ex = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
            if ex & 0x00000080:  # WS_EX_TOOLWINDOW
                return True
            root = user32.GetAncestor(hwnd, GA_ROOT) or hwnd
            if root in seen:
                return True
            title = _title(root)
            if not title:
                return True
            low = title.lower()
            if any(s in title for s in ("小零", "MyNeuro", "AI COMPANION")) or "127.0.0.1" in low or ":11040" in low:
                return True
            rs = _rects(root)
            if not rs:
                return True
            wr, cr, _pt = rs
            w, h = wr.right - wr.left, wr.bottom - wr.top
            if w < 80 or h < 80:
                return True
            seen.add(root)
            out.append(WindowInfo(
                hwnd=int(root), title=title, process=_process_name(root),
                left=wr.left, top=wr.top, width=w, height=h,
                client_width=cr.right - cr.left, client_height=cr.bottom - cr.top,
            ))
        except Exception:
            pass
        return True

    user32.EnumWindows(cb, 0)
    out.sort(key=lambda x: (x.process.lower() != "wechat.exe", x.title.lower()))
    return out[:limit]


def get_window(hwnd: int) -> WindowInfo | None:
    if not user32.IsWindow(hwnd):
        return None
    rs = _rects(hwnd)
    if not rs:
        return None
    wr, cr, _pt = rs
    return WindowInfo(
        hwnd=int(hwnd), title=_title(hwnd), process=_process_name(hwnd),
        left=wr.left, top=wr.top, width=wr.right - wr.left, height=wr.bottom - wr.top,
        client_width=cr.right - cr.left, client_height=cr.bottom - cr.top,
    )


def _grab_printwindow(hwnd: int, w: int, h: int) -> Image.Image | None:
    hdc_win = user32.GetWindowDC(hwnd)
    if not hdc_win:
        return None
    hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
    bmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
    old = gdi32.SelectObject(hdc_mem, bmp)
    try:
        ok = user32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT)
        if not ok:
            return None
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0
        buf = ctypes.create_string_buffer(w * h * 4)
        got = gdi32.GetDIBits(hdc_mem, bmp, 0, h, buf, ctypes.byref(bmi), 0)
        if not got:
            return None
        arr = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 4)
        rgb = arr[:, :, [2, 1, 0, 3]].copy()
        img = Image.fromarray(rgb, "RGBA").convert("RGB")
        # Some GPU apps return an all-black frame from PrintWindow.
        if np.asarray(img).max() < 8:
            return None
        return img
    finally:
        try:
            gdi32.SelectObject(hdc_mem, old)
        except Exception:
            pass
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(hwnd, hdc_win)


def capture_window_screen(hwnd: int) -> tuple[Image.Image, WindowInfo] | None:
    """Capture client pixels from the screen, including Chromium overlays.

    WGC/PrintWindow may omit QQ's own right-aligned message bubbles (they are
    composited outside the window surface). This path is only for a foreground
    compatibility sample; it does not work while the window is covered.
    """
    info = get_window(hwnd)
    if not info:
        return None
    cr = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(cr)):
        return None
    pt = wt.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    cw, ch = max(1, cr.right - cr.left), max(1, cr.bottom - cr.top)
    img = ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + cw, pt.y + ch), all_screens=True)
    if img.width < 40 or img.height < 40:
        return None
    info.client_width, info.client_height = img.width, img.height
    return img.convert("RGB"), info


def capture_window(hwnd: int) -> tuple[Image.Image, WindowInfo] | None:
    """Capture only the client area of a window.

    Returns (image, info). Tries PrintWindow then a screen grab fallback.
    """
    info = get_window(hwnd)
    if not info or info.width < 80 or info.height < 80:
        return None
    wr = wt.RECT(info.left, info.top, info.left + info.width, info.top + info.height)
    cr = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(cr))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    cw, ch = max(1, cr.right - cr.left), max(1, cr.bottom - cr.top)

    img = _grab_printwindow(hwnd, info.width, info.height)
    if img is not None:
        # PrintWindow includes the frame; crop client origin relative to frame.
        cx = max(0, min(img.width - cw, pt.x - info.left))
        cy = max(0, min(img.height - ch, pt.y - info.top))
        img = img.crop((cx, cy, min(img.width, cx + cw), min(img.height, cy + ch)))
    else:
        # Last resort: visible desktop pixels. Works only when not occluded.
        img = ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + cw, pt.y + ch), all_screens=True)
    if img.width < 40 or img.height < 40:
        return None
    info.client_width, info.client_height = img.width, img.height
    return img.convert("RGB"), info
