"""Create/update local demo accounts for role testing.

Example:
  .\\.envs\\zlr\\python.exe scripts\\seed_demo_users.py --username demo --role user --password 'demo12345'
  ... --username support --role support --password 'support12345'
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))

from db import Role, SessionLocal, User, init_db  # noqa: E402
from security import hash_password  # noqa: E402
from sqlalchemy import select  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--role", default="user", choices=["user", "support", "admin"])
    ap.add_argument("--display", default="")
    args = ap.parse_args()
    init_db()
    db = SessionLocal()
    try:
        role = db.scalar(select(Role).where(Role.code == args.role))
        if not role:
            print("role not found; restart web once so init_db creates support role")
            return 1
        user = db.scalar(select(User).where(User.username == args.username))
        if user:
            user.password_hash = hash_password(args.password)
            user.role_id = role.id
            user.status = "active"
            user.must_change_password = False
            action = "updated"
        else:
            user = User(
                username=args.username,
                password_hash=hash_password(args.password),
                display_name=args.display or args.username,
                role_id=role.id,
                status="active",
                must_change_password=False,
            )
            db.add(user)
            action = "created"
        db.commit()
        print(f"{action}: {args.username} ({args.role})")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
