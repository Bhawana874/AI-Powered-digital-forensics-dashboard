"""Location Intelligence routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.forensic.location.intelligence import create_location_record
from app.models.orm import Case, LocationRecord
from app.schemas.schemas import LocationCreate
from app.security.auth_security import get_current_user

router = APIRouter(prefix="/location", tags=["Location Intelligence"])


@router.get("")
def list_locations(case_id: Optional[str] = None, evidence_id: Optional[str] = None, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    q = db.query(LocationRecord)
    if case_id:
        q = q.filter(LocationRecord.case_id == case_id)
    if evidence_id:
        q = q.filter(LocationRecord.evidence_id == evidence_id)
    rows = q.order_by(LocationRecord.created_at.desc()).all()
    return [
        {
            "record_id": r.record_id,
            "case_id": r.case_id,
            "evidence_id": r.evidence_id,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "location_source": r.location_source,
            "metadata_field": r.metadata_field,
            "description": r.description,
            "confidence_note": r.confidence_note,
            "recorded_timestamp": r.recorded_timestamp.isoformat() if r.recorded_timestamp else None,
        }
        for r in rows
    ]


@router.post("", status_code=201)
def add_location(payload: LocationCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    case = db.query(Case).filter(Case.case_id == payload.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    rec = create_location_record(
        db=db,
        case_id=payload.case_id,
        evidence_id=payload.evidence_id,
        location_source=payload.location_source,
        latitude=payload.latitude,
        longitude=payload.longitude,
        metadata_field=payload.metadata_field,
        description=payload.description,
        confidence_note=payload.confidence_note,
        actor=user["username"],
    )
    return {"record_id": rec.record_id, "latitude": rec.latitude, "longitude": rec.longitude, "location_source": rec.location_source}
