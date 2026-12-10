"""管理员：用户、角色、审计。注册关闭，由管理员开号。"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from auth import client_ip, get_current_user, require_csrf, require_perm, user_public
from db import AuditLog, Role, User, audit, get_db
from security import hash_password

router = APIRouter(prefix="/api/admin", tags=["admin"])

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")


class UserCreate(BaseModel):
    username: str
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=64)
    role: str = "user"


class UserPatch(BaseModel):
    display_name: str | None = Field(default=None, max_length=64)
    status: str | None = None
    role: str | None = None


class ResetIn(BaseModel):
    password: str = Field(min_length=8, max_length=128)


@router.get("/users")
def list_users(
    q: str = "",
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: User = Depends(require_perm("admin.users")),
    db: OrmSession = Depends(get_db),
):
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where((User.username.like(like)) | (User.display_name.like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.id.desc()).offset((page - 1) * size).limit(size)).all()
    return {"total": total, "page": page, "size": size, "users": [user_public(u) for u in rows]}


@router.post("/users")
def create_user(
    body: UserCreate,
    request: Request,
    admin: User = Depends(require_perm("admin.users")),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    username = body.username.strip()
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="username must be 3-32 chars: letters/numbers/_.-")
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(status_code=409, detail="username already exists")
    role = db.scalar(select(Role).where(Role.code == body.role))
    if not role:
        raise HTTPException(status_code=400, detail="unknown role")
    user = User(
        username=username,
        password_hash=hash_password(body.password),
        display_name=body.display_name.strip() or username,
        role_id=role.id,
        must_change_password=False,
    )
    db.add(user)
    db.commit()
    audit(db, admin.id, "admin_create_user", username, client_ip(request))
    return {"ok": True, "user": user_public(user)}


@router.patch("/users/{uid}")
def patch_user(
    uid: int,
    body: UserPatch,
    request: Request,
    admin: User = Depends(require_perm("admin.users")),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    user = db.get(User, uid)
    if not user:
        raise HTTPException(status_code=404, detail="user not found")
    if user.id == admin.id and body.status == "disabled":
        raise HTTPException(status_code=400, detail="cannot disable yourself")
    if body.display_name is not None:
        user.display_name = body.display_name.strip()[:64]
    if body.status is not None:
        if body.status not in ("active", "disabled"):
            raise HTTPException(status_code=400, detail="status must be active/disabled")
        user.status = body.status
    if body.role is not None:
        role = db.scalar(select(Role).where(Role.code == body.role))
        if not role:
            raise HTTPException(status_code=400, detail="unknown role")
        user.role_id = role.id
    db.commit()
    audit(db, admin.id, "admin_update_user", user.username, client_ip(request))
    return {"ok": True, "user": user_public(user)}


@router.post("/users/{uid}/reset-password")
def reset_password(
    uid: int,
    body: ResetIn,
    request: Request,
    admin: User = Depends(require_perm("admin.users")),
    db: OrmSession = Depends(get_db),
    _: None = Depends(require_csrf),
):
    user = db.get(User, uid)
    if not user:
        raise HTTPException(status_code=404, detail="user not found")
    user.password_hash = hash_password(body.password)
    user.must_change_password = False
    from db import AuthSession, utcnow

    for s in user.sessions:
        if s.revoked_at is None:
            s.revoked_at = utcnow()
    db.commit()
    audit(db, admin.id, "admin_reset_password", user.username, client_ip(request))
    return {"ok": True}


@router.get("/roles")
def roles(
    user: User = Depends(require_perm("admin.users")),
    db: OrmSession = Depends(get_db),
):
    rows = db.scalars(select(Role).order_by(Role.id)).all()
    return {
        "roles": [
            {"code": r.code, "name": r.name, "permissions": sorted(p.code for p in r.permissions)}
            for r in rows
        ]
    }


@router.get("/audit")
def audit_logs(
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(require_perm("admin.audit")),
    db: OrmSession = Depends(get_db),
):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return {
        "logs": [
            {
                "id": r.id,
                "user_id": r.user_id,
                "action": r.action,
                "target": r.target,
                "ip": r.ip,
                "created_at": r.created_at.isoformat(timespec="seconds"),
            }
            for r in rows
        ]
    }
