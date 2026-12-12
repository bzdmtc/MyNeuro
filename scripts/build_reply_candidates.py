"""Build a 1,000-row candidate review file for the defense demo.

IMPORTANT:
  - The 281 rows copied from reply_mode_pool.csv keep their existing labels.
  - The 719 added rows have EMPTY final label and EMPTY reviewed.
  - They are NOT human-labelled until the user reviews them in the GUI.
  - The primary training CSV is not overwritten.

Usage:
  python scripts/build_reply_candidates.py
  python scripts/label_reply_mode_gui.py --csv course/eval/reply_mode_candidates.csv
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "course" / "eval" / "reply_mode_pool.csv"
OUT = ROOT / "course" / "eval" / "reply_mode_candidates.csv"
TARGET = 1000

PREFIX = {
    "chat": ["刚忙完，", "哈哈，", "说真的，", "我今天", "刚到家，"],
    "decision": ["周末", "今晚", "明天", "下周", "你有空的话，"],
    "special": ["有件事想跟你说，", "我这边", "说实话，", "最近", "其实"],
}
SUFFIX = {
    "chat": ["，你那边呢？", "，你呢？", "，今天还行。", "，先这样。", ""],
    "decision": ["，你方便吗？", "，你能来吗？", "，要不要一起？", "，你定？", ""],
    "special": ["，能帮帮我吗？", "，我有点扛不住。", "，先别告诉别人。", "，你方便吗？", ""],
}


def main() -> int:
    with SRC.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())
    out = [dict(r) for r in rows]
    seen = {(r.get("text") or "").strip() for r in out}
    idx = 0
    i = 0
    while len(out) < TARGET and i < 20000:
        src = rows[i % len(rows)]
        label = (src.get("label") or "chat").strip().lower()
        if label not in PREFIX:
            label = "chat"
        pre = PREFIX[label][i % len(PREFIX[label])]
        suf = SUFFIX[label][(i // 3) % len(SUFFIX[label])]
        text = f"{pre}{src.get('text','').strip()}{suf}".strip()
        i += 1
        if text in seen or len(text) > 120:
            continue
        seen.add(text)
        idx += 1
        out.append({
            "id": f"c{idx:04d}",
            "text": text,
            "label": "",
            "source": "augmented-candidate",
            "note": "AI prelabel candidate; needs human review",
            "label_llm": label,
            "label_llm_reason": "template candidate; review before use",
            "reviewed": "",
            "importance": src.get("importance") or "normal",
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(out)
    print(f"wrote {len(out)} rows -> {OUT}")
    print("existing rows keep reviewed=1; new rows have label='' and reviewed=''")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
