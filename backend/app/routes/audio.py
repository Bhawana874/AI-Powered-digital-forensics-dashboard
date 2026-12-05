"""Audio & WhatsApp Voice Evidence Forensics routes."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import AudioAnalysis, Evidence
from app.schemas.schemas import AnalyzeRequest, TranscriptUpdate
from app.security.auth_security import get_current_user
from app.services.audit_service import record_audit
from app.workers.pipeline import create_job, execute_job

router = APIRouter(prefix="/audio", tags=["Audio Forensics"])


@router.post("/analyze")
def run_audio_analysis(req: AnalyzeRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == req.evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    if ev.file_type != "audio":
        raise HTTPException(status_code=400, detail=f"Expected audio evidence, got '{ev.file_type}'.")
    job = create_job(db, ev, "audio", actor=user["username"])
    if req.run_sync:
        execute_job(job.job_id, actor=user["username"])
        db.refresh(job)
    else:
        background_tasks.add_task(execute_job, job.job_id, user["username"])
    return {"job_id": job.job_id, "evidence_id": ev.evidence_id, "status": job.status, "progress": job.progress}


@router.get("/{evidence_id}")
def get_audio_analysis(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    row = db.query(AudioAnalysis).filter(AudioAnalysis.evidence_id == evidence_id).order_by(AudioAnalysis.created_at.desc()).first()
    if not row:
        return {"evidence_id": evidence_id, "analysis": None}
    return {
        "evidence_id": evidence_id,
        "analysis": {
            "analysis_id": row.analysis_id,
            "duration_sec": row.duration_sec,
            "sample_rate": row.sample_rate,
            "channels": row.channels,
            "codec": row.codec,
            "bitrate_bps": row.bitrate_bps,
            "snr_db": row.snr_db,
            "metadata": row.metadata_json,
            "features": row.features_json,
            "transcription": row.transcription_json,
            "manipulation": row.manipulation_json,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        },
    }


@router.patch("/{evidence_id}/transcript")
def update_transcript(evidence_id: str, payload: TranscriptUpdate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    row = db.query(AudioAnalysis).filter(AudioAnalysis.evidence_id == evidence_id).order_by(AudioAnalysis.created_at.desc()).first()
    if not row:
        raise HTTPException(status_code=404, detail="Audio analysis not found.")
    tr = dict(row.transcription_json or {})
    tr["verified_human_transcript"] = payload.corrected_text
    tr["verified_by"] = user["username"]
    tr["verified_at"] = datetime.now(timezone.utc).isoformat()
    row.transcription_json = tr
    record_audit(db, "verify_transcript", "audio_analysis", row.analysis_id, actor=user["username"])
    db.commit()
    return {"evidence_id": evidence_id, "transcription": tr}


@router.get("/{evidence_id}/export")
def export_audio_features(evidence_id: str, fmt: str = Query(default="json", pattern="^(json|csv)$"), db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    row = db.query(AudioAnalysis).filter(AudioAnalysis.evidence_id == evidence_id).order_by(AudioAnalysis.created_at.desc()).first()
    if not row:
        raise HTTPException(status_code=404, detail="Audio analysis not found.")
    if fmt == "json":
        return JSONResponse(content={"evidence_id": evidence_id, "features": row.features_json, "metadata": row.metadata_json})
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["feature", "value"])
    for k, v in (row.features_json or {}).items():
        if k != "waveform_envelope":
            w.writerow([k, json.dumps(v) if isinstance(v, (list, dict)) else v])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{evidence_id}_features.csv"'})
