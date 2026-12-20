"""数据库模型与会话工厂（SQLite 开发 / PostgreSQL 生产）。"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    create_engine,
    event,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from security import hash_password

WEB_DIR = Path(__file__).resolve().parent
DATA_DIR = WEB_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_URL = os.environ.get("ZLR_DB_URL", f"sqlite:///{(DATA_DIR / 'app.db').as_posix()}")
_connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}
engine = create_engine(DB_URL, future=True, pool_pre_ping=True, connect_args=_connect_args)
if DB_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _connection_record):
        # WAL avoids a global write lock during Web/HUD heartbeat traffic;
        # NORMAL is durable enough for this local app and avoids an fsync per
        # tiny write.
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=30000")
        finally:
            cursor.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64), default="")


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64), default="")
    permissions: Mapped[list[Permission]] = relationship(secondary=role_permissions, lazy="selectin")
    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(64), default="")
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    status: Mapped[str] = mapped_column(String(16), default="active")  # active / disabled
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    role: Mapped[Role] = relationship(back_populates="users", lazy="joined")
    sessions: Mapped[list["AuthSession"]] = relationship(back_populates="user")


class AuthSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    ip: Mapped[str] = mapped_column(String(64), default="")
    user_agent: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    replaced_by: Mapped[int | None] = mapped_column(Integer, nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions", lazy="joined")




class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80), default="新对话")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user / assistant
    content: Mapped[str] = mapped_column(Text)
    emotion: Mapped[str] = mapped_column(String(16), default="")
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")




class PetSetting(Base):
    __tablename__ = "pet_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    data: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)




class ApiSetting(Base):
    __tablename__ = "api_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    base_url: Mapped[str] = mapped_column(String(255), default="https://api.deepseek.com")
    model: Mapped[str] = mapped_column(String(64), default="deepseek-chat")
    key_ciphertext: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    target: Mapped[str] = mapped_column(String(128), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    username: Mapped[str] = mapped_column(String(32), default="")
    category: Mapped[str] = mapped_column(String(24), default="体验建议")
    content: Mapped[str] = mapped_column(Text)
    page: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="open")  # open / resolved
    admin_reply: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class ReplyEvent(Base):
    __tablename__ = "reply_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(120), default="")
    incoming: Mapped[str] = mapped_column(Text, default="")
    reply: Mapped[str] = mapped_column(Text, default="")
    action: Mapped[str] = mapped_column(String(24), default="generated")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class ReplyCorrection(Base):
    __tablename__ = "reply_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    reply_event_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    incoming: Mapped[str] = mapped_column(Text, default="")
    original_reply: Mapped[str] = mapped_column(Text, default="")
    corrected_reply: Mapped[str] = mapped_column(Text, default="")
    corrected_mode: Mapped[str] = mapped_column(String(16), default="")
    source: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class DesktopHandoff(Base):
    __tablename__ = "desktop_handoffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ImportantEvent(Base):
    __tablename__ = "important_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(120), default="")
    incoming: Mapped[str] = mapped_column(Text, default="")
    reply: Mapped[str] = mapped_column(Text, default="")
    mode: Mapped[str] = mapped_column(String(16), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


DEFAULT_PERMISSIONS = {
    "chat.use": "使用聊天",
    "coach.use": "使用实时教练",
    "pet.use": "使用桌宠",
    "profile.edit": "编辑个人资料",
    "admin.users": "用户管理",
    "admin.sessions": "会话管理",
    "admin.audit": "审计日志",
    "admin.settings": "系统设置",
    "admin.feedback": "反馈管理",
}

ROLE_PERMISSIONS = {
    "user": ["chat.use", "coach.use", "pet.use", "profile.edit"],
    "support": ["chat.use", "coach.use", "pet.use", "profile.edit", "admin.feedback", "admin.audit", "admin.settings"],
    "admin": list(DEFAULT_PERMISSIONS.keys()),
}
ROLE_NAMES = {"admin": "管理员", "support": "运营/客服", "user": "普通用户"}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def audit(db, user_id: int | None, action: str, target: str = "", ip: str = "") -> None:
    db.add(AuditLog(user_id=user_id, action=action, target=target[:128], ip=ip[:64]))
    db.commit()


def init_db() -> None:
    """开发环境自动建表；生产环境请用 Alembic 迁移（ZLR_DB_AUTO_CREATE=0）。"""
    if os.environ.get("ZLR_DB_AUTO_CREATE", "1") == "1":
        Base.metadata.create_all(engine)

    # Lightweight SQLite migration for existing installs: important_events.mode
    # is new, so old databases need one ALTER TABLE. It is safe to run every boot.
    if DB_URL.startswith("sqlite"):
        with engine.begin() as conn:
            cols = [row[1] for row in conn.exec_driver_sql("PRAGMA table_info(important_events)")]
            if "mode" not in cols:
                conn.exec_driver_sql("ALTER TABLE important_events ADD COLUMN mode VARCHAR(16) DEFAULT ''")

    db = SessionLocal()
    try:
        perms = {}
        for code, name in DEFAULT_PERMISSIONS.items():
            p = db.scalar(select(Permission).where(Permission.code == code))
            if not p:
                p = Permission(code=code, name=name)
                db.add(p)
                db.flush()
            perms[code] = p
        for role_code, codes in ROLE_PERMISSIONS.items():
            role = db.scalar(select(Role).where(Role.code == role_code))
            if not role:
                role = Role(code=role_code, name=ROLE_NAMES.get(role_code, role_code))
                db.add(role)
                db.flush()
            role.permissions = [perms[c] for c in codes]
        db.commit()

        admin = db.scalar(select(User).where(User.username == os.environ.get("ZLR_ADMIN_USER", "admin")))
        if not admin:
            username = os.environ.get("ZLR_ADMIN_USER", "admin")
            password = os.environ.get("ZLR_ADMIN_PASSWORD", "admin123")
            role = db.scalar(select(Role).where(Role.code == "admin"))
            db.add(
                User(
                    username=username,
                    password_hash=hash_password(password),
                    display_name="管理员",
                    role_id=role.id,
                    must_change_password=False,
                )
            )
            db.commit()
            print(f"[auth] bootstrap admin created: {username} (change password after first login)")
    finally:
        db.close()
