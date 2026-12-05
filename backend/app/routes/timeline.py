"""Forensic Timeline routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import Case, TimelineEvent
from app.schemas.schemas import TimelineCreate
from app.security.auth_security import get_current_user
from app.services.audit_service import record_timeline

router = APIRouter(prefix="/timeline", tags=["Forensic Timeline"])


@router.get("")
def list_timeline(case_id: Optional[str] = None, event_type: Optional[str] = None, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    q = db.query(TimelineEvent)
    if case_id:
        q = q.filter(TimelineEvent.case_id == case_id)
    if event_type and event_type != "all":
        q = q.filter(TimelineEvent.event_type == event_type)
    rows = q.order_by(TimelineEvent.timestamp.desc()).limit(300).all()
    return [
        {
            "event_id": t.event_id,
            "case_id": t.case_id,
            "evidence_id": t.evidence_id,
            "timestamp": t.timestamp.isoformat() if t.timestamp else None,
            "timezone_label": t.timezone_label,
            "timestamp_source": t.timestamp_source,
            "event_type": t.event_type,
            "actor": t.actor,
            "description": t.description,
        }
        for t in rows
    ]


@router.post("", status_code=201)
def add_timeline_milestone(payload: TimelineCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    if not db.query(Case).filter(Case.case_id == payload.case_id).first():
        raise HTTPException(status_code=404, detail="Case not found.")
    row = record_timeline(
        db=db,
        case_id=payload.case_id,
        evidence_id=payload.evidence_id,
        event_type=payload.event_type,
        actor=user["username"],
        description=payload.description,
        timestamp=payload.timestamp,
        timestamp_source="investigator_added",
        timezone_label=payload.timezone_label,
    )
    db.commit()
    return {"event_id": row.event_id, "timestamp": row.timestamp.isoformat()}


@router.get("/export")
def export_timeline(case_id: Optional[str] = None, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    events = list_timeline(case_id=case_id, db=db, user=user)
    return JSONResponse(content={"case_id": case_id, "events": events}, headers={"Content-Disposition": f'attachment; filename="{case_id or "all"}_timeline.json"'})
