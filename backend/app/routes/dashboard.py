"""Dashboard telemetry & system health routes (real DB metrics only)."""

from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.orm import (
    AnalysisJob,
    ApkAnalysis,
    AudioAnalysis,
    Case,
    Evidence,
    ForensicReport,
    ImageAnalysis,
    ModelRegistry,
    TimelineEvent,
)
from app.security.auth_security import get_current_user
from app.services.tool_health import probe_environment, sync_model_registry

router = APIRouter(tags=["Dashboard & System"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.query(Case).limit(1).all()
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "application": settings.APP_NAME,
        "subtitle": settings.APP_SUBTITLE,
        "tagline": settings.APP_TAGLINE,
        "version": settings.APP_VERSION,
        "database_connected": db_ok,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    cases = db.query(Case).order_by(Case.updated_at.desc()).all()
    evidences = db.query(Evidence).order_by(Evidence.uploaded_at.desc()).all()
    audios = db.query(AudioAnalysis).all()
    apks = db.query(ApkAnalysis).all()
    images = db.query(ImageAnalysis).all()
    jobs = db.query(AnalysisJob).order_by(AnalysisJob.created_at.desc()).limit(15).all()
    reports = db.query(ForensicReport).all()
    timeline = db.query(TimelineEvent).order_by(TimelineEvent.timestamp.desc()).limit(12).all()
    models = db.query(ModelRegistry).all()
    if not models:
        sync_model_registry(db)
        models = db.query(ModelRegistry).all()

    integrity_counts = {"VERIFIED": 0, "MODIFIED": 0, "MISSING": 0, "ERROR": 0}
    type_counts = {"audio": 0, "apk": 0, "image": 0, "exe": 0}
    for e in evidences:
        integrity_counts[e.integrity_status] = integrity_counts.get(e.integrity_status, 0) + 1
        type_counts[e.file_type] = type_counts.get(e.file_type, 0) + 1

    severity_counts = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
    for ap in apks:
        severity_counts[ap.risk_category] = severity_counts.get(ap.risk_category, 0) + 1

    pending_jobs = sum(1 for j in jobs if j.status in {"QUEUED", "RUNNING"})

    return {
        "metrics": {
            "total_cases": len(cases),
            "active_investigations": sum(1 for c in cases if c.status in {"open", "active", "review"}),
            "total_evidence": len(evidences),
            "audio_analyzed": len({a.evidence_id for a in audios}),
            "apk_analyzed": len({a.evidence_id for a in apks}),
            "images_analyzed": len({i.evidence_id for i in images}),
            "pending_jobs": pending_jobs,
            "completed_reports": len(reports),
        },
        "integrity_status": integrity_counts,
        "evidence_distribution": [{"name": k.upper(), "count": v} for k, v in type_counts.items()],
        "severity_distribution": [{"name": k, "count": v} for k, v in severity_counts.items()],
        "recent_activities": [
            {
                "event_id": t.event_id,
                "case_id": t.case_id,
                "evidence_id": t.evidence_id,
                "event_type": t.event_type,
                "actor": t.actor,
                "description": t.description,
                "timestamp": t.timestamp.isoformat() if t.timestamp else None,
            }
            for t in timeline
        ],
        "recent_analyses": [
            {
                "job_id": j.job_id,
                "evidence_id": j.evidence_id,
                "case_id": j.case_id,
                "job_type": j.job_type,
                "status": j.status,
                "progress": j.progress,
                "created_at": j.created_at.isoformat() if j.created_at else None,
            }
            for j in jobs
        ],
        "model_indicators": [
            {
                "model_id": m.model_id,
                "model_name": m.model_name,
                "status": m.status,
                "version": m.model_version,
                "metrics": m.evaluation_metrics,
            }
            for m in models
        ],
    }


@router.get("/search")
def global_search(q: str = Query(..., min_length=1), db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    like = f"%{q.strip()}%"
    cases = db.query(Case).filter(or_(Case.case_id.ilike(like), Case.title.ilike(like))).limit(10).all()
    evidences = db.query(Evidence).filter(or_(Evidence.evidence_id.ilike(like), Evidence.original_filename.ilike(like), Evidence.sha256.ilike(like))).limit(15).all()
    reports = db.query(ForensicReport).filter(or_(ForensicReport.report_id.ilike(like), ForensicReport.title.ilike(like))).limit(10).all()
    return {
        "cases": [{"case_id": c.case_id, "title": c.title, "status": c.status} for c in cases],
        "evidence": [{"evidence_id": e.evidence_id, "filename": e.original_filename, "sha256": e.sha256, "file_type": e.file_type} for e in evidences],
        "reports": [{"report_id": r.report_id, "title": r.title, "case_id": r.case_id} for r in reports],
    }


@router.get("/tools/health")
def tool_health(user: dict = Depends(get_current_user)):
    return {"tools": probe_environment()}
