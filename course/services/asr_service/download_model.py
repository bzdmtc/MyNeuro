"""Download and extract the SenseVoice int8 model used by the ASR sidecar.

Usage (run from the project root, e.g. C:\AI_Pri_Ass or D:\AI_Pri_Ass):
    .\.venv\Scripts\python.exe course\services\asr_service\download_model.py

It downloads ~228 MB from the sherpa-onnx GitHub release and extracts
model.int8.onnx + tokens.txt to course/models/sensevoice/.
"""
from __future__ import annotations

import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEST = ROOT / "course" / "models" / "sensevoice"
ARCHIVE = ROOT / "_downloads" / "sensevoice-int8.tar.bz2"
URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
    "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2"
)


def report(blocks: int, block_size: int, total: int) -> None:
    done = blocks * block_size
    if total > 0:
        pct = min(100, done * 100 // total)
        sys.stdout.write(f"\r{done / 1e6:7.1f} / {total / 1e6:7.1f} MB  {pct:3d}%")
    else:
        sys.stdout.write(f"\r{done / 1e6:7.1f} MB")
    sys.stdout.flush()


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.is_file():
        print(f"downloading {URL}")
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, open(ARCHIVE, "wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 1024)
        print()
    print(f"archive: {ARCHIVE} ({ARCHIVE.stat().st_size / 1e6:.1f} MB)")

    with tarfile.open(ARCHIVE, "r:bz2") as tar:
        members = [m for m in tar.getmembers() if m.name.endswith(("model.int8.onnx", "tokens.txt"))]
        if not members:
            raise SystemExit("model.int8.onnx / tokens.txt not found in archive")
        for member in members:
            member.name = Path(member.name).name
            tar.extract(member, path=DEST)
            print(f"extracted {member.name}")

    for name in ("model.int8.onnx", "tokens.txt"):
        p = DEST / name
        if not p.is_file():
            raise SystemExit(f"missing {p}")
        print(f"{p}  {p.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
