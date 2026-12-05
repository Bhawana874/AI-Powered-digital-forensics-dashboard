"""Synthetic Speech / Audio Deepfake Detection routes."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import Evidence, SyntheticSpeechAnalysis
from app.schemas.schemas import AnalyzeRequest
from app.security.auth_security import get_current_user
from app.workers.pipeline import create_job, execute_job

router = APIRouter(prefix="/synthetic-speech", tags=["Audio Deepfake Detection"])


@router.post("/analyze")
def run_synthetic_speech(req: AnalyzeRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == req.evidence_id).first()
    if not ev or ev.file_type != "audio":
        raise HTTPException(status_code=400, detail="Valid audio evidence required.")
    job = create_job(db, ev, "synthetic_speech", actor=user["username"])
    if req.run_sync:
        execute_job(job.job_id, actor=user["username"])
        db.refresh(job)
    else:
        background_tasks.add_task(execute_job, job.job_id, user["username"])
    return {"job_id": job.job_id, "status": job.status}


@router.get("/{evidence_id}")
def get_synthetic_speech(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    row = db.query(SyntheticSpeechAnalysis).filter(SyntheticSpeechAnalysis.evidence_id == evidence_id).order_by(SyntheticSpeechAnalysis.created_at.desc()).first()
    if not row:
        return {"evidence_id": evidence_id, "analysis": None}
    return {
        "evidence_id": evidence_id,
        "analysis": {
            "analysis_id": row.analysis_id,
            "prediction": row.prediction,
            "confidence": row.confidence,
            "class_probabilities": row.class_probabilities,
            "model_comparisons": row.model_comparisons,
            "explainability": row.explainability_json,
            "model_status": row.model_status,
            "limitations": row.limitations,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        },
    }
