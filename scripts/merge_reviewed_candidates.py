"""Merge reviewed candidate rows into the primary reply-mode pool.

Safe:
  - backs up the primary CSV first
  - only merges rows with reviewed=1 and a valid final label
  - deduplicates by normalized text
  - leaves unreviewed rows out
"""
from __future__ import annotations

import csv
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "course" / "eval" / "reply_mode_pool.csv"
CAND = ROOT / "course" / "eval" / "reply_mode_candidates.csv"
BACKUP = ROOT / "course" / "eval" / "reply_mode_pool.before_1000.csv"
LABELS = {"chat", "decision", "special"}


def canon(text: str) -> str:
    return "".join((text or "").split()).strip().lower()


def main() -> int:
    if not POOL.is_file() or not CAND.is_file():
        print("missing pool or candidates")
        return 1
    if not BACKUP.is_file():
        shutil.copy2(POOL, BACKUP)
        print("backup ->", BACKUP)
    with POOL.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())
    seen = {canon(r.get("text", "")) for r in rows}
    added = 0
    with CAND.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if str(r.get("reviewed") or "").strip() not in ("1", "true", "yes"):
                continue
            label = (r.get("label") or "").strip().lower()
            text = (r.get("text") or "").strip()
            if not text or label not in LABELS or canon(text) in seen:
                continue
            new = {k: r.get(k, "") for k in fields}
            new["label"] = label
            new["source"] = "reviewed-candidate"
            new["reviewed"] = "1"
            new["note"] = (new.get("note") or "")[:180]
            rows.append(new)
            seen.add(canon(text))
            added += 1
    with POOL.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"merged {added}; total={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
