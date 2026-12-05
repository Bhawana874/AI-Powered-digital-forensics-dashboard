"""Digital Evidence Vault: immutable original storage, working copies, and SHA-256 verification."""

from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

from sqlalchemy.orm import Session

from app.config import settings
from app.models.orm import Case, Evidence, EvidenceHash
from app.security.auth_security import (
    compute_file_hashes,
    detect_file_signature,
    safe_resolve_within,
    sanitize_filename,
    set_file_readonly,
)
from app.services.audit_service import (
    next_evidence_id,
    record_audit,
    record_custody,
    record_timeline,
)


def validate_extension(filename: str) -> Tuple[str, str]:
    ext = Path(filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(settings.ALLOWED_EXTENSIONS.keys()))
        raise ValueError(f"Unsupported file extension '{ext or '(none)'}'. Supported: {allowed}")
    return ext, settings.ALLOWED_EXTENSIONS[ext]


def ingest_evidence(
    db: Session,
    case: Case,
    original_filename: str,
    content_bytes: bytes,
    mime_type: str,
    evidence_source: str = "",
    uploaded_by: str = "investigator",
) -> Evidence:
    if len(content_bytes) == 0:
        raise ValueError("Uploaded file is empty (0 bytes).")
    if len(content_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")

    safe_name = sanitize_filename(original_filename)
    ext, file_type = validate_extension(safe_name)
    evidence_id = next_evidence_id(db)

    case_dir = safe_resolve_within(settings.ORIGINALS_DIR, case.case_id)
    case_dir.mkdir(parents=True, exist_ok=True)
    dest_path = safe_resolve_within(settings.ORIGINALS_DIR, f"{case.case_id}/{evidence_id}__{safe_name}")

    with open(dest_path, "wb") as f:
        f.write(content_bytes)

    hashes = compute_file_hashes(dest_path)
    detected_sig, detected_mime, sig_valid = detect_file_signature(dest_path, ext)
    set_file_readonly(dest_path)

    ev = Evidence(
        evidence_id=evidence_id,
        case_id=case.case_id,
        original_filename=Path(original_filename).name,
        file_extension=ext,
        file_type=file_type,
        mime_type=mime_type or detected_mime,
        detected_signature=detected_sig,
        signature_valid=sig_valid,
        file_size=len(content_bytes),
        sha256=hashes["sha256"],
        sha512=hashes["sha512"],
        storage_path=dest_path.as_posix(),
        evidence_source=evidence_source,
        uploaded_by=uploaded_by,
        status="pending",
        integrity_status="VERIFIED",
        last_verified_at=datetime.now(timezone.utc),
    )
    db.add(ev)

    db.add(
        EvidenceHash(
            evidence_id=evidence_id,
            artifact_role="original",
            artifact_path=dest_path.as_posix(),
            sha256=hashes["sha256"],
            transformation="immutable_original_preservation",
        )
    )

    record_custody(
        db=db,
        evidence_id=evidence_id,
        action="EVIDENCE_UPLOAD",
        description=(
            f"Ingested '{ev.original_filename}' ({len(content_bytes)} bytes). "
            f"Detected signature: {detected_sig} (extension match={sig_valid}). "
            "Note: SHA-256 hash verifies integrity relative to upload, not source authenticity."
        ),
        actor=uploaded_by,
        previous_hash=None,
        current_hash=hashes["sha256"],
        verification_status="VERIFIED",
    )

    record_timeline(
        db=db,
        case_id=case.case_id,
        evidence_id=evidence_id,
        event_type="evidence_upload",
        actor=uploaded_by,
        description=f"Evidence {evidence_id} ({ev.original_filename}) sealed in vault (SHA-256: {hashes['sha256'][:16]}...).",
    )

    record_audit(
        db=db,
        action="evidence_upload",
        resource_type="evidence",
        resource_id=evidence_id,
        actor=uploaded_by,
        details={"case_id": case.case_id, "sha256": hashes["sha256"], "signature_valid": sig_valid},
    )

    db.commit()
    db.refresh(ev)
    return ev


def create_working_copy(db: Session, ev: Evidence, purpose: str) -> Path:
    src = Path(ev.storage_path)
    if not src.exists():
        raise FileNotFoundError(f"Preserved original missing: {src}")
    work_dir = settings.WORKING_DIR / ev.evidence_id
    work_dir.mkdir(parents=True, exist_ok=True)
    dst = work_dir / f"{uuid.uuid4().hex[:8]}_{sanitize_filename(ev.original_filename)}"
    shutil.copy2(src, dst)
    try:
        os.chmod(dst, 0o644)
    except Exception:
        pass
    hashes = compute_file_hashes(dst)
    db.add(
        EvidenceHash(
            evidence_id=ev.evidence_id,
            artifact_role="working_copy",
            artifact_path=dst.as_posix(),
            sha256=hashes["sha256"],
            transformation=f"working_copy_{purpose}",
        )
    )
    db.flush()
    return dst


def record_derived_hash(db: Session, evidence_id: str, role: str, path: Path, transformation: str) -> None:
    hashes = compute_file_hashes(path)
    db.add(
        EvidenceHash(
            evidence_id=evidence_id,
            artifact_role=role,
            artifact_path=path.as_posix(),
            sha256=hashes["sha256"],
            transformation=transformation,
        )
    )


def verify_evidence_integrity(db: Session, ev: Evidence, actor: str = "investigator") -> Dict[str, Any]:
    path = Path(ev.storage_path)
    now = datetime.now(timezone.utc)
    if not path.exists():
        status = "MISSING"
        computed = None
        detail = f"Original evidence file missing from {path}."
    else:
        try:
            computed = compute_file_hashes(path)["sha256"]
            if computed == ev.sha256:
                status = "VERIFIED"
                detail = "SHA-256 digest matches recorded vault ingestion hash (establishes integrity since upload, not original source authenticity)."
            else:
                status = "MODIFIED"
                detail = f"TAMPERING ALERT: Expected SHA-256 {ev.sha256}, computed {computed}."
        except Exception as exc:
            status = "ERROR"
            computed = None
            detail = f"Verification error: {exc}"

    ev.integrity_status = status
    ev.last_verified_at = now

    record_custody(
        db=db,
        evidence_id=ev.evidence_id,
        action="INTEGRITY_VERIFICATION",
        description=detail,
        actor=actor,
        previous_hash=ev.sha256,
        current_hash=computed,
        verification_status=status,
    )
    record_timeline(
        db=db,
        case_id=ev.case_id,
        evidence_id=ev.evidence_id,
        event_type="integrity_verification",
        actor=actor,
        description=f"Integrity verification for {ev.evidence_id}: {status}.",
    )
    record_audit(
        db=db,
        action="verify_integrity",
        resource_type="evidence",
        resource_id=ev.evidence_id,
        actor=actor,
        details={"status": status, "computed_sha256": computed},
        status="success" if status == "VERIFIED" else "warning",
    )
    db.commit()
    db.refresh(ev)
    return {
        "evidence_id": ev.evidence_id,
        "status": status,
        "expected_sha256": ev.sha256,
        "computed_sha256": computed,
        "verified_at": now.isoformat(),
        "detail": detail,
    }
