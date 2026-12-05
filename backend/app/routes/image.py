"""Image Forensics & Deepfake Detection routes."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import Evidence, ImageAnalysis
from app.schemas.schemas import AnalyzeRequest
from app.security.auth_security import get_current_user
from app.workers.pipeline import create_job, execute_job

router = APIRouter(prefix="/image", tags=["Image Forensics"])


@router.post("/analyze")
def run_image(req: AnalyzeRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == req.evidence_id).first()
    if not ev or ev.file_type != "image":
        raise HTTPException(status_code=400, detail="Valid image evidence required.")
    job = create_job(db, ev, "image", actor=user["username"])
    if req.run_sync:
        execute_job(job.job_id, actor=user["username"])
        db.refresh(job)
    else:
        background_tasks.add_task(execute_job, job.job_id, user["username"])
    return {"job_id": job.job_id, "status": job.status}


@router.get("/{evidence_id}")
def get_image(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    row = db.query(ImageAnalysis).filter(ImageAnalysis.evidence_id == evidence_id).order_by(ImageAnalysis.created_at.desc()).first()
    if not row:
        return {"evidence_id": evidence_id, "analysis": None}
    return {
        "evidence_id": evidence_id,
        "analysis": {
            "analysis_id": row.analysis_id,
            "width": row.width,
            "height": row.height,
            "image_format": row.image_format,
            "prediction": row.prediction,
            "confidence": row.confidence,
            "metadata": row.metadata_json,
            "forensic_metrics": row.forensic_metrics_json,
            "explainability": row.explainability_json,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        },
    }
