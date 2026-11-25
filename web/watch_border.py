"""A lightweight always-on-top red frame around a monitored window.

Run as a separate process so the coach/watch loop is not tied to Tk. Four thin
Toplevel windows make a border without needing a click-through transparent
layered window. The process is terminated when monitoring stops.
"""
from __future__ import annotations

import argparse
import tkinter as tk


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--x", type=int, required=True)
    ap.add_argument("--y", type=int, required=True)
    ap.add_argument("--w", type=int, required=True)
    ap.add_argument("--h", type=int, required=True)
    args = ap.parse_args()
    t = 3
    root = tk.Tk()
    root.withdraw()
    wins = []
    for geo in (
        f"{args.w + t * 2}x{t}+{args.x - t}+{args.y - t}",          # top
        f"{args.w + t * 2}x{t}+{args.x - t}+{args.y + args.h}",     # bottom
        f"{t}x{args.h}+{args.x - t}+{args.y}",                      # left
        f"{t}x{args.h}+{args.x + args.w}+{args.y}",                 # right
    ):
        w = tk.Toplevel(root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#ff4d4d")
        w.geometry(geo)
        wins.append(w)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
