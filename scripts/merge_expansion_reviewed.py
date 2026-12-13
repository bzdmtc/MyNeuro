"""Merge only HUMAN-reviewed expansion rows into the primary pool.

Safety:
  - expansion rows are NOT touched unless reviewed is truthy
  - only label in chat/decision/special
  - dedupe against the primary pool
  - backup before writing
  - never copies label_llm into label
"""
from __future__ import annotations

import csv
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "course" / "eval" / "reply_mode_pool.csv"
EXP = ROOT / "course" / "eval" / "reply_mode_expansion_candidates.csv"
BACKUP = ROOT / "course" / "eval" / f"reply_mode_pool.before_expansion_{datetime.now():%Y%m%d_%H%M%S}.csv"
LABELS = {"chat", "decision", "special"}


def canon(text: str) -> str:
    return "".join((text or "").split()).strip().lower()


def main() -> int:
    if not POOL.is_file() or not EXP.is_file():
        print("missing pool or expansion file")
        return 1
    with POOL.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())
    seen = {canon(r.get("text", "")) for r in rows}
    added = 0
    with EXP.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            reviewed = str(r.get("reviewed") or "").strip()
            if reviewed not in ("1", "true", "yes"):
                continue
            label = (r.get("label") or "").strip().lower()
            text = (r.get("text") or "").strip()
            if not text or label not in LABELS or canon(text) in seen:
                continue
            new = {k: r.get(k, "") for k in fields}
            new["label"] = label
            new["source"] = "reviewed-expansion"
            new["reviewed"] = "1"
            new["note"] = (new.get("note") or "")[:180]
            rows.append(new)
            seen.add(canon(text))
            added += 1
    if not added:
        print("nothing merged; review the expansion CSV first")
        return 0
    shutil.copy2(POOL, BACKUP)
    with POOL.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"backup -> {BACKUP}")
    print(f"merged {added}; total={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
