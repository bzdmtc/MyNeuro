"""登录、登出、个人中心、会话管理接口。"""
from __future__ import annotations

from datetime import timedelta
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session as OrmSession

from auth import (
    check_login_rate,
    clear_login_failures,
    client_ip,
    get_current_user,
    optional_user,
    permissions_of,
    record_login_failure,
    require_csrf,
    user_public,
)
from cache import CACHE
from db import AuthSession, DesktopHandoff, Role, User, audit, get_db, utcnow
from security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    SESSION_SECONDS,
    cookie_secure,
    hash_password,
    new_csrf,
    new_token,
    token_hash,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str


class HandoffIn(BaseModel):
    token: str


class RegisterIn(BaseModel):
    username: str
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=64)


class PasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ProfileIn(BaseModel):
    display_name: str = Field(default="", max_length=64)


def _set_auth_cookies(response: JSONResponse, token: str, csrf: str, request: Request) -> None:
    secure = cookie_secure(request)
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
        samesite="lax", secure=secure, path="/",
    )
    response.set_cookie(
        CSRF_COOKIE, csrf, max_age=SESSION_SECONDS, httponly=False,
        samesite="lax", secure=secure, path="/",
    )


def _clear_auth_cookies(response: JSONResponse) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")


@router.get("/csrf")
def csrf(request: Request):
    token = request.cookies.get(CSRF_COOKIE) or new_csrf()
    response = JSONResponse({"csrf": token})
    response.set_cookie(
        CSRF_COOKIE, token, max_age=SESSION_SECONDS, httponly=False,
        samesite="lax", secure=cookie_secure(request), path="/",
    )
    return response


@router.post("/login")
def login(body: LoginIn, request: Request, db: OrmSession = Depends(get_db)):
    ip = client_ip(request)
    check_login_rate(ip)
    username = body.username.strip()
    user = db.scalar(select(User).where(User.username == username))
    if not user or not verify_password(body.password, user.password_hash):
        record_login_failure(ip)
        audit(db, user.id if user else None, "login_failed", username, ip)
        raise HTTPException(status_code=401, detail="invalid username or password")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="account disabled")

    clear_login_failures(ip)
    now = utcnow()
    # 单 Web 会话：新登录撤销该用户的旧 Web 会话，但保留桌面 HUD 的
    # handoff 会话，否则在网页里登录一次就会让 HUD 心跳/生成变成 401。
    db.execute(
        update(AuthSession)
        .where(
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
            or_(AuthSession.user_agent.is_(None), AuthSession.user_agent != "desktop-handoff"),
        )
        .values(revoked_at=now)
    )
    token = new_token()
    session = AuthSession(
        user_id=user.id,
        token_hash=token_hash(token),
        ip=ip,
        user_agent=(request.headers.get("User-Agent") or "")[:255],
        expires_at=now + timedelta(seconds=SESSION_SECONDS),
    )
    db.add(session)
    user.last_login_at = now
    db.commit()
    audit(db, user.id, "login", user.username, ip)

    payload = {"ok": True, "user": user_public(user), "csrf": new_csrf()}
    response = JSONResponse(payload)
    _set_auth_cookies(response, token, payload["csrf"], request)
    return response


@router.post("/register")
def register(body: RegisterIn, request: Request, db: OrmSession = Depends(get_db)):
    import os
    if os.environ.get("ZLR_ALLOW_REGISTRATION", "1") != "1":
        raise HTTPException(status_code=403, detail="registration is closed")
    ip = client_ip(request)
    if int(CACHE.get(f"rl:register:{ip}", 0) or 0) >= 8:
        raise HTTPException(status_code=429, detail="too many registration attempts")
    CACHE.incr(f"rl:register:{ip}", 3600)

    username = body.username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
        raise HTTPException(status_code=400, detail="用户名需为 3–32 位字母/数字/_.-")
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(status_code=409, detail="用户名已被占用")
    role = db.scalar(select(Role).where(Role.code == "user"))
    if not role:
        raise HTTPException(status_code=500, detail="user role missing")

    now = utcnow()
    user = User(
        username=username,
        password_hash=hash_password(body.password),
        display_name=(body.display_name or "").strip()[:64] or username,
        role_id=role.id,
        status="active",
        must_change_password=False,
    )
    db.add(user)
    db.flush()
    token = new_token()
    csrf = new_csrf()
    db.add(AuthSession(
        user_id=user.id,
        token_hash=token_hash(token),
        ip=ip,
        user_agent=(request.headers.get("User-Agent") or "registration")[:255],
        expires_at=now + timedelta(seconds=SESSION_SECONDS),
    ))
    user.last_login_at = now
    db.commit()
    audit(db, user.id, "register", user.username, ip)
    response = JSONResponse({"ok": True, "user": user_public(user), "csrf": csrf})
    _set_auth_cookies(response, token, csrf, request)
    return response


@router.post("/handoff")
def handoff(body: HandoffIn, request: Request, db: OrmSession = Depends(get_db)):
    """Consume a one-time token minted by an already-authenticated Web session.

    The desktop HUD uses this instead of asking for a password again. We create
    a separate desktop session and deliberately do not revoke the Web session.
    """
    token = body.token.strip()
    now = utcnow()
    handoff = db.scalar(select(DesktopHandoff).where(DesktopHandoff.token_hash == token_hash(token))) if token else None
    if not handoff or handoff.used_at is not None or handoff.expires_at <= now:
        raise HTTPException(status_code=401, detail="handoff expired or invalid")
    user = db.get(User, handoff.user_id)
    if not user or user.status != "active":
        raise HTTPException(status_code=401, detail="account unavailable")
    handoff.used_at = now
    session_token = new_token()
    csrf = new_csrf()
    db.add(AuthSession(
        user_id=user.id,
        token_hash=token_hash(session_token),
        ip=client_ip(request),
        user_agent="desktop-handoff",
        expires_at=now + timedelta(seconds=SESSION_SECONDS),
    ))
    db.commit()
    audit(db, user.id, "desktop_handoff", user.username, client_ip(request))
    response = JSONResponse({"ok": True, "user": user_public(user), "csrf": csrf})
    _set_auth_cookies(response, session_token, csrf, request)
    return response


@router.post("/logout")
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    sess = getattr(request.state, "auth_session", None)
    if sess:
        sess.revoked_at = utcnow()
        db.commit()
    audit(db, user.id, "logout", user.username, client_ip(request))
    response = JSONResponse({"ok": True})
    _clear_auth_cookies(response)
    return response


@router.get("/me")
def me(request: Request, user: User = Depends(get_current_user)):
    payload = {"user": user_public(user), "csrf": request.cookies.get(CSRF_COOKIE, "")}
    return payload


@router.put("/profile")
def update_profile(
    body: ProfileIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    user.display_name = body.display_name.strip()[:64]
    db.commit()
    audit(db, user.id, "profile_update", user.username, client_ip(request))
    return {"ok": True, "user": user_public(user)}


@router.post("/change-password")
def change_password(
    body: PasswordIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="old password incorrect")
    if body.old_password == body.new_password:
        raise HTTPException(status_code=400, detail="new password must differ")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    # 改密后保留当前会话，撤销其他设备
    current = getattr(request.state, "auth_session", None)
    db.execute(
        update(AuthSession)
        .where(
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.id != (current.id if current else -1),
        )
        .values(revoked_at=utcnow())
    )
    db.commit()
    audit(db, user.id, "password_change", user.username, client_ip(request))
    return {"ok": True}


@router.get("/sessions")
def sessions(
    request: Request,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(get_db),
):
    current = getattr(request.state, "auth_session", None)
    rows = db.scalars(
        select(AuthSession)
        .where(AuthSession.user_id == user.id)
        .order_by(AuthSession.id.desc())
    ).all()
    return {
        "sessions": [
            {
                "id": s.id,
                "ip": s.ip,
                "user_agent": s.user_agent,
                "created_at": s.created_at.isoformat(timespec="seconds"),
                "expires_at": s.expires_at.isoformat(timespec="seconds"),
                "revoked": s.revoked_at is not None,
                "current": bool(current and s.id == current.id),
            }
            for s in rows
        ]
    }


@router.delete("/sessions/{sid}")
def revoke_session(
    sid: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    sess = db.get(AuthSession, sid)
    if not sess or sess.user_id != user.id:
        raise HTTPException(status_code=404, detail="session not found")
    if sess.revoked_at is None:
        sess.revoked_at = utcnow()
        db.commit()
    audit(db, user.id, "session_revoke", str(sid), client_ip(request))
    return {"ok": True}


@router.post("/logout-all")
def logout_all(
    request: Request,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()
    audit(db, user.id, "logout_all", user.username, client_ip(request))
    response = JSONResponse({"ok": True})
    _clear_auth_cookies(response)
    return response
