"""Interactive manual labeling for the 4-class emotion gold set.

Run:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe scripts\\label_emotion.py

Keys:
    1 开心   2 平静   3 生气   4 惊讶
    s 跳过   b 上一条  q 保存退出
    Enter 保留已有标签（review mode）

The CSV columns are text,label,source. Labels are written back immediately,
so closing the terminal does not lose completed work.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

LABELS = {"1": "开心", "2": "平静", "3": "生气", "4": "惊讶"}
ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "course" / "eval" / "emotion_gold.csv"


def load(path: Path) -> list[dict]:
    rows = []
    if path.is_file():
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = [dict(r) for r in csv.DictReader(f)]
    return rows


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
    ap.add_argument("--pool", default="", help="可选：待标注候选 CSV（text 列），标完写回 --csv")
    ap.add_argument("--start", type=int, default=0)
    args = ap.parse_args()
    path = Path(args.csv)
    rows = load(path)
    if args.pool:
        pool = load(Path(args.pool))
        known = {r.get("text", "").strip() for r in rows}
        for r in pool:
            text = (r.get("text") or "").strip()
            if text and text not in known:
                rows.append({"text": text, "label": "", "source": "manual"})
                known.add(text)
    if not rows:
        print("没有可标注的样本。")
        return 1

    i = max(0, min(args.start, len(rows) - 1))
    print("1 开心 | 2 平静 | 3 生气 | 4 惊讶 | s 跳过 | b 上一条 | q 保存退出")
    print("Enter = 保留当前标签；已有标签可以直接修改。\n")
    while 0 <= i < len(rows):
        r = rows[i]
        label = (r.get("label") or "").strip()
        print(f"[{i + 1}/{len(rows)}] {r.get('text', '')}")
        if label:
            print(f"    当前标签：{label}（Enter 保留）")
        try:
            raw = input("    > ").strip()
        except (EOFError, KeyboardInterrupt):
            raw = "q"
        if raw.lower() == "q":
            break
        if raw.lower() == "s":
            i += 1
            continue
        if raw.lower() == "b":
            i = max(0, i - 1)
            continue
        if raw == "" and label:
            i += 1
            continue
        if raw in LABELS:
            r["label"] = LABELS[raw]
            save(path, rows)
            i += 1
            continue
        print("    输入无效：1/2/3/4/s/b/q")

    save(path, rows)
    done = sum(1 for x in rows if x.get("label") in LABELS.values())
    print(f"\n已保存：{path}\n已标注 {done}/{len(rows)} 条。")
    print("下一步：.\\.envs\\zlr\\python.exe course\\eval\\eval_emotion.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
