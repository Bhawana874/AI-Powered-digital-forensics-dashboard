"""Audit log, Chain-of-Custody, Timeline, and ID helpers."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.orm import AuditLog, Case, ChainOfCustody, Evidence, TimelineEvent


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def next_case_id(db: Session) -> str:
    year = utcnow().year
    prefix = f"CT-CASE-{year}-"
    existing = db.query(Case.case_id).filter(Case.case_id.like(f"{prefix}%")).all()
    max_n = 0
    for (cid,) in existing:
        try:
            max_n = max(max_n, int(cid.split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}{max_n + 1:04d}"


def next_evidence_id(db: Session) -> str:
    year = utcnow().year
    prefix = f"CT-EVD-{year}-"
    existing = db.query(Evidence.evidence_id).filter(Evidence.evidence_id.like(f"{prefix}%")).all()
    max_n = 0
    for (eid,) in existing:
        try:
            max_n = max(max_n, int(eid.split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}{max_n + 1:04d}"


def record_audit(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: str,
    actor: str = "investigator",
    details: Optional[Dict[str, Any]] = None,
    status: str = "success",
) -> AuditLog:
    row = AuditLog(
        audit_id=f"AUD-{uuid.uuid4().hex[:12].upper()}",
        timestamp=utcnow(),
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        status=status,
    )
    db.add(row)
    return row


def record_custody(
    db: Session,
    evidence_id: str,
    action: str,
    description: str,
    actor: str = "investigator",
    previous_hash: Optional[str] = None,
    current_hash: Optional[str] = None,
    verification_status: str = "VERIFIED",
) -> ChainOfCustody:
    row = ChainOfCustody(
        event_id=f"COC-{uuid.uuid4().hex[:12].upper()}",
        evidence_id=evidence_id,
        action=action,
        timestamp=utcnow(),
        actor=actor,
        previous_hash=previous_hash,
        current_hash=current_hash,
        description=description,
        verification_status=verification_status,
    )
    db.add(row)
    return row


def record_timeline(
    db: Session,
    case_id: str,
    event_type: str,
    description: str,
    evidence_id: Optional[str] = None,
    actor: str = "system",
    timestamp: Optional[datetime] = None,
    timestamp_source: str = "system_utc",
    timezone_label: str = "UTC",
) -> TimelineEvent:
    row = TimelineEvent(
        event_id=f"TL-{uuid.uuid4().hex[:12].upper()}",
        case_id=case_id,
        evidence_id=evidence_id,
        timestamp=timestamp or utcnow(),
        timezone_label=timezone_label,
        timestamp_source=timestamp_source,
        event_type=event_type,
        actor=actor,
        description=description,
    )
    db.add(row)
    return row
