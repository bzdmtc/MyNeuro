"""Windows Graphics Capture wrapper for the desktop reply assistant.

WGC can capture a window while it is covered by another window, as long as it
is not minimized. The latest frame is copied into a PIL image on the capture
thread; callers poll `grab()` at their own OCR cadence.
"""
from __future__ import annotations

import threading
from typing import Any

from PIL import Image
from windows_capture import WindowsCapture


class WindowGrabber:
    def __init__(self, hwnd: int) -> None:
        self.hwnd = int(hwnd)
        self._latest: Image.Image | None = None
        self._lock = threading.Lock()
        self._control: Any = None
        self._closed = False
        self._error: str = ""
        self.frames: int = 0
        self._capture = WindowsCapture(
            window_hwnd=self.hwnd,
            cursor_capture=False,
            draw_border=False,
            minimum_update_interval=400,
        )

        @self._capture.event
        def on_frame_arrived(frame, control) -> None:  # noqa: ANN001
            # Frame is BGRA; convert only the latest frame, never queue them.
            try:
                rgb = frame.frame_buffer[:, :, [2, 1, 0]]
                img = Image.fromarray(rgb)
                with self._lock:
                    self._latest = img
                    self.frames += 1
            except Exception as exc:  # noqa: BLE001
                self._error = str(exc)

        @self._capture.event
        def on_closed() -> None:
            self._closed = True

    def start(self) -> None:
        self._control = self._capture.start_free_threaded()

    def grab(self) -> Image.Image | None:
        with self._lock:
            return self._latest.copy() if self._latest is not None else None

    @property
    def error(self) -> str:
        return self._error

    @property
    def closed(self) -> bool:
        return self._closed

    def stop(self) -> None:
        try:
            if self._control:
                self._control.stop()
                self._control.wait()
        except Exception:
            pass
        self._control = None
