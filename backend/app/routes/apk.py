"""Android APK Static Malware Analysis routes."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import ApkAnalysis, Evidence
from app.schemas.schemas import AnalyzeRequest
from app.security.auth_security import get_current_user
from app.workers.pipeline import create_job, execute_job

router = APIRouter(prefix="/apk", tags=["Android APK Static Analysis"])


@router.post("/analyze")
def run_apk(req: AnalyzeRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == req.evidence_id).first()
    if not ev or ev.file_type != "apk":
        raise HTTPException(status_code=400, detail="Valid APK evidence required.")
    job = create_job(db, ev, "apk", actor=user["username"])
    if req.run_sync:
        execute_job(job.job_id, actor=user["username"])
        db.refresh(job)
    else:
        background_tasks.add_task(execute_job, job.job_id, user["username"])
    return {"job_id": job.job_id, "status": job.status}


@router.get("/{evidence_id}")
def get_apk(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    row = db.query(ApkAnalysis).filter(ApkAnalysis.evidence_id == evidence_id).order_by(ApkAnalysis.created_at.desc()).first()
    if not row:
        return {"evidence_id": evidence_id, "analysis": None}
    return {
        "evidence_id": evidence_id,
        "analysis": {
            "analysis_id": row.analysis_id,
            "package_name": row.package_name,
            "app_name": row.app_name,
            "version_name": row.version_name,
            "min_sdk": row.min_sdk,
            "target_sdk": row.target_sdk,
            "risk_score": row.risk_score,
            "risk_category": row.risk_category,
            "classification": row.classification,
            "manifest": row.manifest_json,
            "permissions": row.permissions_json,
            "indicators": row.indicators_json,
            "yara_matches": row.yara_matches_json,
            "risk_breakdown": row.risk_breakdown_json,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        },
    }
