"""Tiny Tkinter labeler for reply-mode data.

Labels:
  1 chat     日常聊天，可以自动给建议
  2 decision 需要本人决定：邀约、时间、地点、承诺、钱、计划
  3 special  特殊/敏感：表白、冲突、隐私、借钱、危险、违法

Run:
  D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe scripts\\label_reply_mode_gui.py
"""
from __future__ import annotations

import argparse
import csv
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"
LABELS = {"1": "chat", "2": "decision", "3": "special"}
NICE = {"chat": "日常聊天", "decision": "需要本人决定", "special": "特殊/敏感"}


def load(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path: Path, rows: list[dict]) -> None:
    fields = list(rows[0].keys()) if rows else ["id", "text", "label", "source", "note"]
    for required in ("id", "text", "label", "source", "note"):
        if required not in fields:
            fields.append(required)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    args = ap.parse_args()
    path = Path(args.csv)
    if not path.is_file():
        print(f"找不到 {path}；先运行 scripts/collect_reply_pool.py")
        return 1
    rows = load(path)
    if not rows:
        print("CSV 没有数据")
        return 1
    idx = next((i for i, r in enumerate(rows) if not (r.get("label") or "").strip()), 0)
    root = tk.Tk()
    root.title("小零 · 回复模式标注")
    root.geometry("760x360")
    root.configure(bg="#f6f6f2")

    head = tk.Label(root, text="", font=("Segoe UI", 12), bg="#f6f6f2", fg="#555")
    head.pack(anchor="w", padx=24, pady=(18, 4))
    text = tk.Label(root, text="", wraplength=700, justify="left",
                    font=("Microsoft YaHei", 16), bg="#ffffff", fg="#111",
                    padx=18, pady=18, relief="solid", bd=1)
    text.pack(fill="both", expand=True, padx=24, pady=8)
    hint = tk.Label(root, text="1 日常聊天    2 需要本人决定    3 特殊/敏感    Enter 接受 AI 建议    s 跳过    q 保存退出",
                    bg="#f6f6f2", fg="#777")
    hint.pack(pady=(0, 12))

    def render() -> None:
        r = rows[idx]
        head.config(text=f"{idx + 1}/{len(rows)}   id={r.get('id','')}   source={r.get('source','')}")
        text.config(text=r.get("text", ""))
        suggestion = (r.get("label_llm") or "").strip()
        if suggestion:
            hint.config(
                text=f"AI 建议：{suggestion}（{r.get('label_llm_reason','')}）    Enter 接受；1/2/3 改正；s 跳过；q 退出",
                fg="#2456a6",
            )
        else:
            hint.config(
                text="1 日常聊天    2 需要本人决定    3 特殊/敏感    s 跳过    q 保存退出",
                fg="#777",
            )
        root.title(f"小零 · 回复模式标注 - {idx + 1}/{len(rows)}")

    def choose(label: str) -> None:
        nonlocal idx
        rows[idx]["label"] = label
        save(path, rows)
        idx = min(len(rows) - 1, idx + 1)
        while idx < len(rows) and (rows[idx].get("label") or "").strip():
            idx += 1
            if idx >= len(rows):
                idx = len(rows) - 1
                break
        render()

    def skip() -> None:
        nonlocal idx
        idx = min(len(rows) - 1, idx + 1)
        render()

    def quit_save() -> None:
        save(path, rows)
        root.destroy()

    for key, label in LABELS.items():
        root.bind(key, lambda _e, lab=label: choose(lab))
    root.bind("s", lambda _e: skip())
    root.bind("q", lambda _e: quit_save())

    def accept_suggestion(_event=None) -> None:
        suggestion = (rows[idx].get("label_llm") or "").strip()
        if suggestion in LABELS.values():
            choose(suggestion)

    root.bind("<Return>", accept_suggestion)
    root.bind("<KP_Enter>", accept_suggestion)
    root.protocol("WM_DELETE_WINDOW", quit_save)
    render()
    root.mainloop()
    print(f"已标注 {sum(1 for r in rows if (r.get('label') or '').strip())}/{len(rows)} -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
