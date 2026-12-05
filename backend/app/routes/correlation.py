"""Multimodal Evidence Correlation Engine routes."""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.forensic.correlation.engine import compute_case_correlation
from app.models.orm import Case, EvidenceRelationship
from app.schemas.schemas import RelationshipCreate
from app.security.auth_security import get_current_user
from app.services.audit_service import record_audit, record_timeline

router = APIRouter(prefix="/correlation", tags=["Evidence Correlation"])


@router.get("")
def get_correlation(case_id: str = Query(...), db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    if not db.query(Case).filter(Case.case_id == case_id).first():
        raise HTTPException(status_code=404, detail="Case not found.")
    return compute_case_correlation(db, case_id)


@router.post("/relationships", status_code=201)
def add_relationship(payload: RelationshipCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    if not db.query(Case).filter(Case.case_id == payload.case_id).first():
        raise HTTPException(status_code=404, detail="Case not found.")
    rel = EvidenceRelationship(
        rel_id=f"REL-{uuid.uuid4().hex[:10].upper()}",
        case_id=payload.case_id,
        source_evidence_id=payload.source_evidence_id,
        target_evidence_id=payload.target_evidence_id,
        matching_indicator=payload.matching_indicator,
        match_type=payload.match_type,
        source_info=user["username"],
        verification_status=payload.verification_status,
        explanation=payload.explanation,
    )
    db.add(rel)
    record_timeline(db, payload.case_id, "relationship_added", f"Linked {payload.source_evidence_id} <-> {payload.target_evidence_id} ({payload.match_type})", actor=user["username"], timestamp_source="investigator_added")
    record_audit(db, "add_relationship", "relationship", rel.rel_id, actor=user["username"])
    db.commit()
    return {"rel_id": rel.rel_id, "match_type": rel.match_type}
