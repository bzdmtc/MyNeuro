"""API 配置：数据库加密存储，环境变量/密钥文件兜底。"""
from __future__ import annotations

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session as OrmSession

from db import ApiSetting, SessionLocal

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(parents=True, exist_ok=True)
KEY_FILE = DATA / "secret.key"


def _fernet() -> Fernet:
    env_key = os.environ.get("ZLR_SECRET_KEY", "").strip()
    if env_key:
        return Fernet(env_key.encode())
    if KEY_FILE.is_file():
        return Fernet(KEY_FILE.read_bytes().strip())
    key = Fernet.generate_key()
    KEY_FILE.write_bytes(key)
    try:
        os.chmod(KEY_FILE, 0o600)
    except Exception:
        pass
    return Fernet(key)


def encrypt_secret(value: str) -> str:
    if not value:
        return ""
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    if not value:
        return ""
    try:
        return _fernet().decrypt(value.encode()).decode()
    except (InvalidToken, Exception):
        return ""


def mask_key(key: str) -> str:
    if not key:
        return ""
    return "••••" + key[-4:] if len(key) > 4 else "••••"


def _file_key() -> str:
    path = ROOT / ".secrets" / "deepseek.key"
    try:
        return path.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def load_api_config(db: OrmSession | None = None) -> dict:
    own = db is None
    db = db or SessionLocal()
    try:
        row = db.get(ApiSetting, 1)
        base = (row.base_url if row and row.base_url else os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")).rstrip("/")
        model = row.model if row and row.model else os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
        key = decrypt_secret(row.key_ciphertext) if row else ""
        if not key:
            key = os.environ.get("DEEPSEEK_API_KEY", "").strip() or _file_key()
        return {"base_url": base, "model": model, "api_key": key, "has_key": bool(key), "key_hint": mask_key(key)}
    finally:
        if own:
            db.close()


def save_api_config(base_url: str, model: str, api_key: str | None = None) -> dict:
    db = SessionLocal()
    try:
        row = db.get(ApiSetting, 1)
        if not row:
            row = ApiSetting(id=1)
            db.add(row)
        row.base_url = base_url.rstrip("/")
        row.model = model
        if api_key is not None:
            row.key_ciphertext = encrypt_secret(api_key.strip())
        db.commit()
        return load_api_config(db)
    finally:
        db.close()
