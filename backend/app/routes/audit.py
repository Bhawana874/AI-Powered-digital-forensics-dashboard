"""Audit Logs & Job Queue routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import AnalysisJob, AuditLog
from app.security.auth_security import get_current_user

router = APIRouter(prefix="/audit", tags=["Audit Logs & Jobs"])


@router.get("")
def list_audit_logs(limit: int = Query(default=150, le=500), db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    rows = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return [
        {
            "audit_id": a.audit_id,
            "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            "actor": a.actor,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "details": a.details,
            "status": a.status,
        }
        for a in rows
    ]


@router.get("/jobs")
def list_jobs(case_id: Optional[str] = None, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    q = db.query(AnalysisJob)
    if case_id:
        q = q.filter(AnalysisJob.case_id == case_id)
    rows = q.order_by(AnalysisJob.created_at.desc()).limit(100).all()
    return [
        {
            "job_id": j.job_id,
            "evidence_id": j.evidence_id,
            "case_id": j.case_id,
            "job_type": j.job_type,
            "status": j.status,
            "progress": j.progress,
            "error_message": j.error_message,
            "logs": j.logs,
            "created_at": j.created_at.isoformat() if j.created_at else None,
        }
        for j in rows
    ]
