"""Export user correction-memory mode labels as a review queue.

The Web UI stores free-form reply edits in `reply_corrections`. Wording edits
immediately act as retrieval/few-shot memory for chat generation. Only rows
where the user explicitly supplied a corrected mode are exported here as
candidate labels for the 3-class TextCNN; they stay reviewed=0 until a human
confirms them.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))

from db import ReplyCorrection, SessionLocal  # noqa: E402


def main() -> int:
    out = ROOT / "course" / "eval" / "reply_mode_correction_candidates.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        rows = db.query(ReplyCorrection).filter(
            ReplyCorrection.corrected_mode.in_(["chat", "decision", "special"])
        ).order_by(ReplyCorrection.id.asc()).all()
    finally:
        db.close()
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label", "label_llm", "label_llm_reason", "source", "reviewed", "original_reply", "created_at"])
        for r in rows:
            w.writerow([
                r.id, r.incoming, r.corrected_mode, "", "用户明确修正了处理模式",
                "user-correction", 0, r.original_reply,
                r.created_at.isoformat(timespec="seconds") if r.created_at else "",
            ])
    print(f"exported {len(rows)} candidate mode corrections -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
