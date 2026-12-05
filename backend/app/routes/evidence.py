"""Digital Evidence Vault & Chain of Custody routes."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.forensic.evidence.vault import ingest_evidence, verify_evidence_integrity
from app.models.orm import Case, ChainOfCustody, Evidence, EvidenceHash
from app.security.auth_security import get_current_user
from app.services.audit_service import record_audit

router = APIRouter(prefix="/evidence", tags=["Digital Evidence Vault"])


def _ser_ev(e: Evidence):
    return {
        "evidence_id": e.evidence_id,
        "case_id": e.case_id,
        "original_filename": e.original_filename,
        "file_extension": e.file_extension,
        "file_type": e.file_type,
        "mime_type": e.mime_type,
        "detected_signature": e.detected_signature,
        "signature_valid": e.signature_valid,
        "file_size": e.file_size,
        "sha256": e.sha256,
        "sha512": e.sha512,
        "storage_path": e.storage_path,
        "evidence_source": e.evidence_source,
        "uploaded_by": e.uploaded_by,
        "status": e.status,
        "integrity_status": e.integrity_status,
        "last_verified_at": e.last_verified_at.isoformat() if e.last_verified_at else None,
        "uploaded_at": e.uploaded_at.isoformat() if e.uploaded_at else None,
    }


@router.get("")
def list_evidence(
    case_id: Optional[str] = None,
    file_type: Optional[str] = None,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    q = db.query(Evidence)
    if case_id:
        q = q.filter(Evidence.case_id == case_id)
    if file_type and file_type != "all":
        q = q.filter(Evidence.file_type == file_type)
    return [_ser_ev(e) for e in q.order_by(Evidence.uploaded_at.desc()).all()]


@router.post("/upload", status_code=201)
async def upload_evidence(
    case_id: str = Form(...),
    evidence_source: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    case = db.query(Case).filter(Case.case_id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    raw = await file.read()
    try:
        ev = ingest_evidence(
            db=db,
            case=case,
            original_filename=file.filename or "evidence.bin",
            content_bytes=raw,
            mime_type=file.content_type or "application/octet-stream",
            evidence_source=evidence_source,
            uploaded_by=user["username"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _ser_ev(ev)


@router.get("/{evidence_id}")
def get_evidence(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail=f"Evidence '{evidence_id}' not found.")
    custody = db.query(ChainOfCustody).filter(ChainOfCustody.evidence_id == evidence_id).order_by(ChainOfCustody.timestamp.desc()).all()
    hashes = db.query(EvidenceHash).filter(EvidenceHash.evidence_id == evidence_id).order_by(EvidenceHash.recorded_at.desc()).all()
    record_audit(db, "access_evidence_record", "evidence", evidence_id, actor=user["username"])
    db.commit()
    data = _ser_ev(ev)
    data["chain_of_custody"] = [
        {
            "event_id": c.event_id,
            "action": c.action,
            "timestamp": c.timestamp.isoformat() if c.timestamp else None,
            "actor": c.actor,
            "previous_hash": c.previous_hash,
            "current_hash": c.current_hash,
            "description": c.description,
            "verification_status": c.verification_status,
        }
        for c in custody
    ]
    data["hash_records"] = [
        {
            "artifact_role": h.artifact_role,
            "sha256": h.sha256,
            "transformation": h.transformation,
            "recorded_at": h.recorded_at.isoformat() if h.recorded_at else None,
        }
        for h in hashes
    ]
    return data


@router.post("/{evidence_id}/verify")
def verify_integrity(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    return verify_evidence_integrity(db, ev, actor=user["username"])


@router.get("/{evidence_id}/media")
def stream_media(evidence_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    ev = db.query(Evidence).filter(Evidence.evidence_id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    if ev.file_type not in {"audio", "image"}:
        raise HTTPException(status_code=403, detail="Binary files cannot be streamed directly.")
    path = Path(ev.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Original evidence file missing on disk.")
    return FileResponse(path, media_type=ev.mime_type)


@router.get("/{evidence_id}/artifact/{artifact_name}")
def get_artifact(evidence_id: str, artifact_name: str, user: dict = Depends(get_current_user)):
    mapping = {
        "waveform": f"{evidence_id}_waveform.png",
        "spectrogram": f"{evidence_id}_spectrogram.png",
        "ela": f"{evidence_id}_ela.png",
        "noise_map": f"{evidence_id}_noise_map.png",
        "fft": f"{evidence_id}_fft_spectrum.png",
        "saliency": f"{evidence_id}_saliency.png",
    }
    if artifact_name not in mapping:
        raise HTTPException(status_code=400, detail="Unknown visualization artifact.")
    target = (settings.EXPORTS_DIR / evidence_id / mapping[artifact_name]).resolve()
    if not target.exists():
        raise HTTPException(status_code=404, detail="Artifact not generated yet.")
    return FileResponse(target, media_type="image/png")
