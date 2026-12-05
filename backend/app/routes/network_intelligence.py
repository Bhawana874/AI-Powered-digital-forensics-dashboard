"""Network & Service-Provider / Threat Intelligence routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.forensic.location.intelligence import query_ip_or_threat_intel
from app.models.orm import NetworkIntelligence
from app.schemas.schemas import NetworkIntelRequest
from app.security.auth_security import get_current_user

router = APIRouter(prefix="/network-intelligence", tags=["Network & Threat Intelligence"])


@router.get("/status")
def intel_status(user: dict = Depends(get_current_user)):
    return {
        "external_threat_intel_enabled": settings.ALLOW_EXTERNAL_THREAT_INTEL,
        "external_ip_lookup_enabled": settings.ALLOW_EXTERNAL_IP_LOOKUP,
        "providers": {
            "virustotal": bool(settings.VIRUSTOTAL_API_KEY),
            "urlscan": bool(settings.URLSCAN_API_KEY),
            "abuseipdb": bool(settings.ABUSEIPDB_API_KEY),
            "otx": bool(settings.OTX_API_KEY),
        },
        "disclaimer": "External APIs are optional and disabled until configured. Original evidence is never transmitted.",
    }


@router.get("")
def list_network_intel(case_id: Optional[str] = None, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    q = db.query(NetworkIntelligence)
    if case_id:
        q = q.filter(NetworkIntelligence.case_id == case_id)
    rows = q.order_by(NetworkIntelligence.created_at.desc()).limit(100).all()
    return [
        {
            "intel_id": r.intel_id,
            "case_id": r.case_id,
            "evidence_id": r.evidence_id,
            "provider": r.provider,
            "observable_type": r.observable_type,
            "observable_value": r.observable_value,
            "asn": r.asn,
            "isp_org": r.isp_org,
            "country": r.country,
            "region_city": r.region_city,
            "status": r.status,
            "response_json": r.response_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("")
def create_or_query_network_intel(payload: NetworkIntelRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    try:
        rec = query_ip_or_threat_intel(
            db=db,
            provider=payload.provider,
            observable_type=payload.observable_type,
            observable_value=payload.observable_value,
            case_id=payload.case_id,
            evidence_id=payload.evidence_id,
            user_confirmed=payload.user_confirmed,
            manual_asn=payload.manual_asn,
            manual_isp=payload.manual_isp,
            manual_country=payload.manual_country,
            manual_region=payload.manual_region,
            actor=user["username"],
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        "intel_id": rec.intel_id,
        "provider": rec.provider,
        "observable_value": rec.observable_value,
        "asn": rec.asn,
        "isp_org": rec.isp_org,
        "country": rec.country,
        "region_city": rec.region_city,
        "status": rec.status,
        "response_json": rec.response_json,
    }
