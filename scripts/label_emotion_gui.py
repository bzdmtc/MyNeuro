"""Simple Tkinter GUI for manual 4-class emotion labeling.

Run:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe scripts\\label_emotion_gui.py

It edits course/eval/emotion_gold.csv in place and saves after every click.
"""
from __future__ import annotations

import argparse
import csv
import tkinter as tk
from pathlib import Path

LABELS = ["开心", "平静", "生气", "惊讶"]
COLORS = {"开心": "#ffb27a", "平静": "#9b9b9b", "生气": "#ff6b6b", "惊讶": "#7ec8ff"}
ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "course" / "eval" / "emotion_gold.csv"


def load(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [dict(r) for r in csv.DictReader(f)]


def save(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["text", "label", "source"])
        w.writeheader()
        for r in rows:
            w.writerow({"text": r.get("text", ""), "label": r.get("label", ""), "source": r.get("source", "manual")})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT))
    ap.add_argument("--pool", default="")
    args = ap.parse_args()
    path = Path(args.csv)
    rows = load(path)
    if args.pool:
        known = {r.get("text", "").strip() for r in rows}
        for r in load(Path(args.pool)):
            text = (r.get("text") or "").strip()
            if text and text not in known:
                rows.append({"text": text, "label": "", "source": "manual"})
                known.add(text)
    if not rows:
        print("没有可标注样本")
        return 1

    i = next((n for n, r in enumerate(rows) if not (r.get("label") or "").strip()), 0)
    root = tk.Tk()
    root.title("小零 · 情绪标注")
    root.geometry("720x520")
    root.configure(bg="#111216")
    root.attributes("-topmost", True)

    header = tk.Frame(root, bg="#111216")
    header.pack(fill="x", padx=28, pady=(24, 8))
    title = tk.Label(header, text="小零 · 情绪人工标注", bg="#111216", fg="#f3f0e9",
                     font=("Microsoft YaHei", 17, "bold"))
    title.pack(side="left")
    progress = tk.Label(header, text="", bg="#111216", fg="#8f8b84", font=("Microsoft YaHei", 10))
    progress.pack(side="right")

    card = tk.Frame(root, bg="#1a1b20", padx=26, pady=22, highlightthickness=1,
                    highlightbackground="#2c2d33")
    card.pack(fill="both", expand=True, padx=28, pady=8)
    sentence = tk.Label(card, text="", bg="#1a1b20", fg="#f3f0e9", wraplength=610,
                        justify="left", anchor="w", font=("Microsoft YaHei", 16))
    sentence.pack(fill="both", expand=True, pady=(0, 18))
    current = tk.Label(card, text="", bg="#1a1b20", fg="#8f8b84", font=("Microsoft YaHei", 10))
    current.pack(anchor="w")

    btnbar = tk.Frame(root, bg="#111216")
    btnbar.pack(fill="x", padx=28, pady=(8, 10))
    for n, label in enumerate(LABELS, 1):
        b = tk.Button(btnbar, text=f"{n}  {label}", bg=COLORS[label], fg="#111216",
                      activebackground=COLORS[label], relief="flat", bd=0,
                      font=("Microsoft YaHei", 11, "bold"), padx=12, pady=9,
                      command=lambda x=label: choose(x))
        b.pack(side="left", expand=True, fill="x", padx=(0 if n == 1 else 7, 0))

    nav = tk.Frame(root, bg="#111216")
    nav.pack(fill="x", padx=28, pady=(0, 18))
    tk.Button(nav, text="← 上一条", command=lambda: prev(), bg="#222329", fg="#cfcbc3",
              relief="flat", bd=0, padx=12, pady=6).pack(side="left")
    tk.Button(nav, text="跳过 →", command=lambda: next_one(), bg="#222329", fg="#cfcbc3",
              relief="flat", bd=0, padx=12, pady=6).pack(side="left", padx=7)
    tk.Label(nav, text="快捷键 1/2/3/4；关闭窗口自动保存", bg="#111216",
             fg="#6d6b67", font=("Microsoft YaHei", 9)).pack(side="right")

    def refresh():
        r = rows[i]
        sentence.config(text=r.get("text", ""))
        old = (r.get("label") or "").strip()
        current.config(text=("当前：" + old) if old else "尚未标注")
        done = sum(1 for x in rows if x.get("label") in LABELS)
        progress.config(text=f"{i + 1} / {len(rows)}   ·   已标注 {done}")

    def choose(label: str):
        nonlocal i
        rows[i]["label"] = label
        save(path, rows)
        if i < len(rows) - 1:
            i += 1
        refresh()

    def prev():
        nonlocal i
        i = max(0, i - 1)
        refresh()

    def next_one():
        nonlocal i
        i = min(len(rows) - 1, i + 1)
        refresh()

    root.bind("<Key-1>", lambda e: choose("开心"))
    root.bind("<Key-2>", lambda e: choose("平静"))
    root.bind("<Key-3>", lambda e: choose("生气"))
    root.bind("<Key-4>", lambda e: choose("惊讶"))
    root.bind("<Left>", lambda e: prev())
    root.bind("<Right>", lambda e: next_one())
    root.protocol("WM_DELETE_WINDOW", lambda: (save(path, rows), root.destroy()))
    refresh()
    root.mainloop()
    save(path, rows)
    print("saved", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
