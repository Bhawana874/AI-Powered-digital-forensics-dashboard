"""Database initialization script for CyberTrace AI."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.database import SessionLocal, init_db
from app.models.orm import User
from app.security.auth_security import hash_password
from app.services.tool_health import sync_model_registry


def main():
    settings.ensure_directories()
    init_db()
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "investigator").first():
            db.add(User(
                username="investigator",
                full_name="Lead Forensic Investigator",
                role="admin",
                password_hash=hash_password("CyberTrace2026!"),
            ))
            db.commit()
        sync_model_registry(db)
        print("CyberTrace AI database initialized at:", settings.DATABASE_URL)
    finally:
        db.close()


if __name__ == "__main__":
    main()
