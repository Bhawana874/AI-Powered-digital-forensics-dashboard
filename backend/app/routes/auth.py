"""Authentication & RBAC routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import User
from app.schemas.schemas import LoginRequest, RegisterRequest
from app.security.auth_security import create_access_token, get_current_user, hash_password, verify_password
from app.services.audit_service import record_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = create_access_token(user.username, user.role)
    record_audit(db, "user_login", "user", user.username, actor=user.username)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
    }


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == payload.username.strip()).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    user = User(
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    record_audit(db, "user_registered", "user", user.username, actor=user.username)
    db.commit()
    return {"username": user.username, "full_name": user.full_name, "role": user.role}


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    return current_user
