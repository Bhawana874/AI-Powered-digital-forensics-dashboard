"""FastAPI Application Entrypoint for CyberTrace AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import WORKSPACE_ROOT, settings
from app.database import SessionLocal, init_db
from app.models.orm import User
from app.routes import (
    accent,
    apk,
    audio,
    audit,
    auth,
    cases,
    correlation,
    dashboard,
    evidence,
    image,
    location,
    models,
    network_intelligence,
    reports,
    synthetic_speech,
    timeline,
)
from app.security.auth_security import hash_password
from app.services.tool_health import sync_model_registry


@asynccontextmanager
async def lifespan(_app: FastAPI):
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
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=f"{settings.APP_SUBTITLE} — {settings.APP_TAGLINE}",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


for r in (
    auth.router,
    dashboard.router,
    cases.router,
    evidence.router,
    audio.router,
    accent.router,
    synthetic_speech.router,
    apk.router,
    image.router,
    location.router,
    network_intelligence.router,
    correlation.router,
    timeline.router,
    reports.router,
    audit.router,
    models.router,
):
    app.include_router(r, prefix="/api")

_DIST = WORKSPACE_ROOT / "frontend" / "dist"
if _DIST.exists() and (_DIST / "index.html").exists():
    if (_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        cand = (_DIST / full_path).resolve()
        if full_path and cand.is_file() and _DIST.resolve() in cand.parents:
            return FileResponse(cand)
        return FileResponse(_DIST / "index.html")
