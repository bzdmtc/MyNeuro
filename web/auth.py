"""会话、鉴权依赖、RBAC、CSRF、登录限流。"""
from __future__ import annotations

import time
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from cache import CACHE
from db import AuthSession, DesktopHandoff, SessionLocal, User, get_db, utcnow
from security import (
    CSRF_COOKIE,
    RENEW_BEFORE_SECONDS,
    SESSION_COOKIE,
    SESSION_SECONDS,
    new_token,
    token_hash,
)

LOGIN_LIMIT = 5
LOGIN_WINDOW = 60


def check_login_rate(ip: str) -> None:
    used = int(CACHE.get(f"rl:login:{ip}", 0) or 0)
    if used >= LOGIN_LIMIT:
        raise HTTPException(status_code=429, detail="too many login attempts, retry in 1 minute")


def record_login_failure(ip: str) -> None:
    CACHE.incr(f"rl:login:{ip}", LOGIN_WINDOW)


def clear_login_failures(ip: str) -> None:
    CACHE.delete(f"rl:login:{ip}")


def client_ip(request: Request) -> str:
    return (request.client.host if request.client else "")[:64]


def issue_handoff(user_id: int, ttl: int = 120) -> str:
    """One-time token for the local desktop HUD, persisted so a Web restart
    between launch and HUD login does not strand the user."""
    token = new_token()
    db = SessionLocal()
    try:
        db.add(DesktopHandoff(
            token_hash=token_hash(token),
            user_id=user_id,
            expires_at=utcnow() + timedelta(seconds=ttl),
        ))
        db.commit()
    finally:
        db.close()
    return token


def permissions_of(user: User) -> list[str]:
    return sorted({p.code for p in (user.role.permissions if user.role else [])})


def user_public(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name or user.username,
        "role": user.role.code if user.role else "",
        "status": user.status,
        "permissions": permissions_of(user),
        "must_change_password": bool(user.must_change_password),
        "created_at": user.created_at.isoformat(timespec="seconds") if user.created_at else "",
        "last_login_at": user.last_login_at.isoformat(timespec="seconds") if user.last_login_at else "",
    }


def optional_user(request: Request, db: OrmSession) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    sess = db.scalar(
        select(AuthSession).where(AuthSession.token_hash == token_hash(token))
    )
    if not sess or sess.revoked_at is not None:
        return None
    if sess.expires_at <= utcnow():
        return None
    if not sess.user or sess.user.status != "active":
        return None
    # 滑动续期：剩余不足 7 天时再续 30 天
    if (sess.expires_at - utcnow()).total_seconds() < RENEW_BEFORE_SECONDS:
        sess.expires_at = utcnow() + timedelta(seconds=SESSION_SECONDS)
        db.commit()
    request.state.user = sess.user
    request.state.auth_session = sess
    request.state.perms = permissions_of(sess.user)
    return sess.user


def get_current_user(request: Request, db: OrmSession = Depends(get_db)) -> User:
    user = optional_user(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="login required")
    return user


def require_perm(code: str):
    def checker(request: Request, user: User = Depends(get_current_user)) -> User:
        if user.must_change_password:
            raise HTTPException(status_code=403, detail="must change password first")
        perms = getattr(request.state, "perms", None) or permissions_of(user)
        if code not in perms:
            raise HTTPException(status_code=403, detail=f"permission denied: {code}")
        return user

    return checker


def csrf_token(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE, "")


def require_csrf(request: Request) -> None:
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get("X-CSRF-Token", "")
    if not cookie or not header or cookie != header:
        raise HTTPException(status_code=403, detail="csrf token invalid")
