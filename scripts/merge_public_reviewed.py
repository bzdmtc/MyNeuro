"""Merge only HUMAN-reviewed public rows into the primary training pool.

Safety:
  - rows are ignored unless reviewed is truthy (1/true/yes/✓)
  - label is limited to chat/decision/special
  - public source is preserved, never relabeled as manual
  - dedupe against the pool
  - backup before writing
"""
from __future__ import annotations

import csv
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "course" / "eval" / "reply_mode_pool.csv"
CAND = ROOT / "course" / "eval" / "reply_mode_public_candidates.csv"
LABELS = {"chat", "decision", "special"}


def canon(text: str) -> str:
    return "".join((text or "").split()).strip().lower()


def main() -> int:
    if not POOL.is_file() or not CAND.is_file():
        print("missing pool or public candidates")
        return 1
    with POOL.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())
    seen = {canon(r.get("text", "")) for r in rows}
    added = 0
    with CAND.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            reviewed = str(r.get("reviewed") or "").strip().lower()
            if reviewed not in ("1", "true", "yes", "✓"):
                continue
            label = (r.get("label") or "").strip().lower()
            text = (r.get("text") or "").strip()
            source = (r.get("source") or "").strip()
            if not text or label not in LABELS or not source.startswith("public-"):
                continue
            if canon(text) in seen:
                continue
            new = {k: r.get(k, "") for k in fields}
            new["label"] = label
            new["source"] = source
            new["reviewed"] = "1"
            new["note"] = (new.get("note") or "")[:180]
            rows.append(new)
            seen.add(canon(text))
            added += 1
    if not added:
        print("nothing merged; review the public candidates first")
        return 0
    backup = ROOT / "course" / "eval" / f"reply_mode_pool.before_public_{datetime.now():%Y%m%d_%H%M%S}.csv"
    shutil.copy2(POOL, backup)
    with POOL.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"backup -> {backup}")
    print(f"merged {added}; total={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
