"""Model pack manager for portable installs.

Manifest: config/modelset.json
- download with HTTP Range resume, mirror fallback and sha256 verification
- extract zip/tar.gz into target
- check existing target without downloading

Model packs are intentionally not stored in Git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "config" / "modelset.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_item(item: dict) -> tuple[bool, str]:
    target = ROOT / item["target"]
    if target.exists() and (target.is_file() or any(target.iterdir())):
        return True, str(target)
    return False, f"missing {item['target']}"


def download(url: str, part: Path, expected: int = 0, timeout: int = 60) -> None:
    existing = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={existing}-"} if existing else {}
    with requests.get(url, headers=headers, stream=True, timeout=timeout, allow_redirects=True) as r:
        if r.status_code not in (200, 206):
            raise RuntimeError(f"HTTP {r.status_code}")
        if r.status_code == 200:
            existing = 0
        total = expected or int(r.headers.get("Content-Length") or 0) + existing
        mode = "ab" if r.status_code == 206 else "wb"
        with part.open(mode) as f:
            for chunk in r.iter_content(1024 * 1024):
                if chunk:
                    f.write(chunk)
                    done = part.stat().st_size
                    if total:
                        pct = min(100, done * 100 // total)
                        print(f"\r  {pct:3d}%  {done / 1024 / 1024:7.1f} MB", end="")
        print()


def extract(archive: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    name = archive.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as zf:
            for member in zf.infolist():
                dest = (target / member.filename).resolve()
                if target.resolve() not in dest.parents and dest != target.resolve():
                    raise RuntimeError("unsafe zip path")
            zf.extractall(target)
        return
    if name.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(archive) as tf:
            tf.extractall(target, filter="data")
        return
    raise RuntimeError("only zip/tar.gz archives are supported by this helper")


def acquire(item: dict, force: bool = False) -> bool:
    ok, detail = check_item(item)
    if ok and not force:
        print(f"[skip] {item['name']}: already at {detail}")
        return True
    if force:
        target = ROOT / item["target"]
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    archive_name = item.get("archive") or ""
    cache = ROOT / "models" / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / archive_name
    part = archive.with_suffix(archive.suffix + ".part")
    urls = [u for u in item.get("urls", []) if u and "REPLACE_ME" not in u]
    if not urls:
        print(f"[config] {item['name']}: no real download URL in manifest yet")
        return False
    for url in urls:
        try:
            print(f"[download] {item['name']} <- {urlparse(url).netloc}")
            if not archive.exists() or force:
                download(url, part, int(item.get("size") or 0))
                os.replace(part, archive)
            expected = (item.get("sha256") or "").lower()
            if expected:
                actual = sha256(archive)
                if actual != expected:
                    print(f"[bad sha256] {actual} != {expected}")
                    archive.unlink(missing_ok=True)
                    continue
            extract(archive, ROOT / item["target"])
            print(f"[ok] {item['name']}")
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] {item['name']} source failed: {exc}")
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--download", nargs="?", const="core", default="")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    manifest = load_manifest(Path(args.manifest))
    items = manifest.get("items", [])
    if args.list or not (args.check or args.download):
        for item in items:
            ok, detail = check_item(item)
            print(f"[{'ok' if ok else '--'}] {item['id']:<12} {item['name']}  ({detail})")
        print(f"manifest: {manifest.get('version')}")
        return 0
    if args.check:
        failed = []
        for item in items:
            ok, detail = check_item(item)
            print(f"[{'PASS' if ok else 'MISS'}] {item['id']}: {detail}")
            if not ok and item.get("required"):
                failed.append(item["id"])
        return 1 if failed else 0
    wanted = "all" if args.download == "all" else args.download
    selected = [x for x in items if wanted == "all" or x["id"] == wanted or (wanted == "core" and x.get("required"))]
    if not selected:
        print(f"unknown pack: {wanted}")
        return 1
    ok = True
    for item in selected:
        ok = acquire(item, args.force) and ok
    print("done" if ok else "some packs failed; check mirror URLs/sha256")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
