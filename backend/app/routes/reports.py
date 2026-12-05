"""Forensic Report Studio routes."""

from __future__ import annotations

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.forensic.reporting.generator import generate_report
from app.models.orm import Case, ForensicReport
from app.schemas.schemas import ReportCreate
from app.security.auth_security import get_current_user

router = APIRouter(prefix="/reports", tags=["Forensic Report Studio"])


@router.get("")
def list_reports(case_id: Optional[str] = None, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    q = db.query(ForensicReport)
    if case_id:
        q = q.filter(ForensicReport.case_id == case_id)
    rows = q.order_by(ForensicReport.created_at.desc()).all()
    return [
        {
            "report_id": r.report_id,
            "case_id": r.case_id,
            "evidence_id": r.evidence_id,
            "report_type": r.report_type,
            "format": r.format,
            "title": r.title,
            "generated_by": r.generated_by,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("", status_code=201)
def create_report(payload: ReportCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    case = db.query(Case).filter(Case.case_id == payload.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    rec = generate_report(
        db=db,
        case=case,
        report_type=payload.report_type,
        fmt=payload.format,
        generated_by=user["username"],
        investigator_conclusion=payload.investigator_conclusion,
        evidence_id=payload.evidence_id,
    )
    return {
        "report_id": rec.report_id,
        "case_id": rec.case_id,
        "report_type": rec.report_type,
        "format": rec.format,
        "title": rec.title,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }


@router.get("/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    rec = db.query(ForensicReport).filter(ForensicReport.report_id == report_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(rec.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing.")
    mt = {"pdf": "application/pdf", "json": "application/json", "csv": "text/csv"}.get(rec.format, "application/octet-stream")
    return FileResponse(path, media_type=mt, filename=path.name)
