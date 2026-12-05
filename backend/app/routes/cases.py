"""Case Management routes."""

from __future__ import annotations

import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import Case, Evidence, ForensicReport, InvestigatorNote
from app.schemas.schemas import CaseCreate, CaseUpdate, NoteCreate
from app.security.auth_security import get_current_user
from app.services.audit_service import next_case_id, record_audit, record_timeline

router = APIRouter(prefix="/cases", tags=["Case Management"])


def _ser_case(c: Case, db: Session):
    return {
        "case_id": c.case_id,
        "title": c.title,
        "description": c.description,
        "category": c.category,
        "investigator": c.investigator,
        "status": c.status,
        "priority": c.priority,
        "evidence_count": db.query(Evidence).filter(Evidence.case_id == c.case_id).count(),
        "report_count": db.query(ForensicReport).filter(ForensicReport.case_id == c.case_id).count(),
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


@router.get("")
def list_cases(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    q = db.query(Case)
    if status and status != "all":
        q = q.filter(Case.status == status)
    if priority and priority != "all":
        q = q.filter(Case.priority == priority)
    if category and category != "all":
        q = q.filter(Case.category == category)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Case.case_id.ilike(like), Case.title.ilike(like), Case.description.ilike(like)))
    return [_ser_case(c, db) for c in q.order_by(Case.updated_at.desc()).all()]


@router.post("", status_code=201)
def create_case(payload: CaseCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    cid = next_case_id(db)
    case = Case(
        case_id=cid,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        investigator=payload.investigator.strip() or user["username"],
        status="open",
        priority=payload.priority,
    )
    db.add(case)
    record_timeline(db, cid, "case_created", f"Created investigation case {cid}: {case.title}", actor=user["username"])
    record_audit(db, "create_case", "case", cid, actor=user["username"], details={"category": case.category, "priority": case.priority})
    db.commit()
    db.refresh(case)
    return _ser_case(case, db)


@router.get("/{case_id}")
def get_case(case_id: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    case = db.query(Case).filter(Case.case_id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    evs = db.query(Evidence).filter(Evidence.case_id == case_id).order_by(Evidence.uploaded_at.desc()).all()
    notes = db.query(InvestigatorNote).filter(InvestigatorNote.case_id == case_id).order_by(InvestigatorNote.created_at.desc()).all()
    rpts = db.query(ForensicReport).filter(ForensicReport.case_id == case_id).order_by(ForensicReport.created_at.desc()).all()
    out = _ser_case(case, db)
    out["evidence"] = [
        {
            "evidence_id": e.evidence_id,
            "original_filename": e.original_filename,
            "file_type": e.file_type,
            "file_size": e.file_size,
            "sha256": e.sha256,
            "status": e.status,
            "integrity_status": e.integrity_status,
            "uploaded_at": e.uploaded_at.isoformat() if e.uploaded_at else None,
        }
        for e in evs
    ]
    out["notes"] = [
        {"note_id": n.note_id, "evidence_id": n.evidence_id, "author": n.author, "category": n.category, "content": n.content, "created_at": n.created_at.isoformat() if n.created_at else None}
        for n in notes
    ]
    out["reports"] = [
        {"report_id": r.report_id, "report_type": r.report_type, "format": r.format, "title": r.title, "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in rpts
    ]
    return out


@router.patch("/{case_id}")
def update_case(case_id: str, payload: CaseUpdate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    case = db.query(Case).filter(Case.case_id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(case, k, v)
    record_audit(db, "update_case", "case", case_id, actor=user["username"], details=updates)
    db.commit()
    db.refresh(case)
    return _ser_case(case, db)


@router.post("/{case_id}/notes", status_code=201)
def add_note(case_id: str, payload: NoteCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    case = db.query(Case).filter(Case.case_id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    note = InvestigatorNote(
        note_id=f"NOTE-{uuid.uuid4().hex[:10].upper()}",
        case_id=case_id,
        evidence_id=payload.evidence_id,
        author=user["username"],
        category=payload.category,
        content=payload.content,
    )
    db.add(note)
    record_timeline(db, case_id, "investigator_note", f"Note ({payload.category}): {payload.content[:140]}", evidence_id=payload.evidence_id, actor=user["username"], timestamp_source="investigator_added")
    db.commit()
    return {"note_id": note.note_id, "case_id": case_id, "content": note.content, "author": note.author}
