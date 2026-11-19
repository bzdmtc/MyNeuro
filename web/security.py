"""密码哈希、令牌、Cookie 常量等安全基础。"""
from __future__ import annotations

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

SESSION_COOKIE = "zlr_session"
CSRF_COOKIE = "zlr_csrf"
SESSION_DAYS = 30
SESSION_SECONDS = SESSION_DAYS * 24 * 3600
RENEW_BEFORE_SECONDS = 7 * 24 * 3600

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, Exception):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_csrf() -> str:
    return secrets.token_urlsafe(24)


def cookie_secure(request) -> bool:
    import os

    if os.environ.get("ZLR_COOKIE_SECURE") == "1":
        return True
    return request.url.scheme == "https"
