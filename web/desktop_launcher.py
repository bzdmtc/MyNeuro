"""Launch the desktop HUD from the local Web console.

The HUD is a Tkinter process, so it must be started in the interactive desktop
session by the same local user that runs the Web server. A service/session-0
deployment cannot show a window; in that case the caller gets a clear error.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "course" / "logs"
HANDOFF_FILE = ROOT / ".cache" / "desktop_handoff.json"
PROC: subprocess.Popen | None = None
LOCK = threading.Lock()


def write_handoff(token: str, web: str) -> None:
    """Hand a one-time token to an already-running HUD, or to a new one."""
    HANDOFF_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = HANDOFF_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps({
        "token": token, "web": web,
        "expires": time.time() + 300,
    }, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, HANDOFF_FILE)


def _already_running() -> bool:
    global PROC
    if PROC is not None and PROC.poll() is None:
        return True
    # Best-effort external process detection (HUD may have been started by .bat).
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' or Name='python.exe'\" | "
             "Where-Object { $_.CommandLine -like '*desktop_app*window_assistant.py*' } | "
             "Select-Object -First 1 -ExpandProperty ProcessId)"],
            capture_output=True, text=True, timeout=4, creationflags=0x08000000,
        ).stdout.strip()
        if out.isdigit():
            return True
    except Exception:
        pass
    return False


def start_desktop(handoff_token: str = "", web: str = "http://127.0.0.1:11040") -> dict:
    global PROC
    with LOCK:
        if handoff_token:
            write_handoff(handoff_token, web)
        if _already_running():
            return {"ok": True, "already_running": True, "pid": PROC.pid if PROC else None,
                    "message": "桌面窗口已就绪" if handoff_token else "桌面窗口已在运行"}
        # Portable: prefer the repo-local .venv (laptop), then the legacy
        # per-service env used on the original dev machine.
        candidates = (
            ROOT / ".venv" / "Scripts" / "pythonw.exe",
            ROOT / ".venv" / "Scripts" / "python.exe",
            ROOT / ".envs" / "zlr" / "pythonw.exe",
            ROOT / ".envs" / "zlr" / "python.exe",
        )
        py = next((p for p in candidates if p.is_file()), candidates[0])
        entry = ROOT / "desktop_app" / "window_assistant.py"
        if not py.is_file() or not entry.is_file():
            return {"ok": False, "already_running": False, "pid": None,
                    "message": "找不到桌面端运行环境：需要 .venv\\Scripts\\python.exe 或 .envs\\zlr\\python.exe"}
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        log = open(LOG_DIR / "desktop-hud.log", "ab")
        env = os.environ.copy()
        env.setdefault("ZLR_AUTO_LOGIN", "0")
        env["ZLR_WEB"] = web
        env["ZLR_WEB_URL"] = web
        if handoff_token:
            env["ZLR_HANDOFF_TOKEN"] = handoff_token
        env["ZLR_HANDOFF_FILE"] = str(HANDOFF_FILE)
        try:
            PROC = subprocess.Popen(
                [str(py), str(entry)],
                cwd=str(ROOT), env=env, stdout=log, stderr=log,
                creationflags=0x08000000,
            )
        except Exception as exc:  # noqa: BLE001
            log.close()
            return {"ok": False, "already_running": False, "pid": None,
                    "message": f"桌面端启动失败：{str(exc)[:120]}"}
        finally:
            try:
                log.close()
            except Exception:
                pass
        return {"ok": True, "already_running": False, "pid": PROC.pid,
                "message": "桌面窗口已启动"}


def stop_desktop() -> dict:
    global PROC
    with LOCK:
        if PROC is not None and PROC.poll() is None:
            PROC.terminate()
            return {"ok": True, "message": "桌面窗口已关闭"}
        return {"ok": False, "message": "没有由网页启动的桌面窗口"}
