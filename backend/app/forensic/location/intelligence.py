"""Location & Service-Provider Intelligence (never fabricates coordinates or subscriber identity)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.orm import LocationRecord, NetworkIntelligence
from app.services.audit_service import record_audit, record_timeline


def create_location_record(
    db: Session,
    case_id: str,
    location_source: str,
    latitude: Optional[float],
    longitude: Optional[float],
    evidence_id: Optional[str] = None,
    metadata_field: str = "",
    description: str = "",
    confidence_note: str = "",
    actor: str = "investigator",
) -> LocationRecord:
    rec = LocationRecord(
        record_id=f"LOC-{uuid.uuid4().hex[:10].upper()}",
        case_id=case_id,
        evidence_id=evidence_id,
        latitude=latitude,
        longitude=longitude,
        location_source=location_source,
        metadata_field=metadata_field,
        description=description,
        confidence_note=confidence_note or (
            "Extracted directly from metadata." if location_source == "extracted_from_file"
            else "Manually supplied or associated record; requires corroboration."
        ),
    )
    db.add(rec)
    record_timeline(
        db=db,
        case_id=case_id,
        evidence_id=evidence_id,
        event_type="location_recorded",
        actor=actor,
        description=f"Location record added ({location_source}): {latitude}, {longitude} — {description[:100]}",
        timestamp_source="file_metadata" if location_source == "extracted_from_file" else "investigator_added",
    )
    record_audit(db, "record_location", "location", rec.record_id, actor=actor, details={"source": location_source})
    db.commit()
    db.refresh(rec)
    return rec


def query_ip_or_threat_intel(
    db: Session,
    provider: str,
    observable_type: str,
    observable_value: str,
    case_id: Optional[str] = None,
    evidence_id: Optional[str] = None,
    user_confirmed: bool = False,
    manual_asn: Optional[str] = None,
    manual_isp: Optional[str] = None,
    manual_country: Optional[str] = None,
    manual_region: Optional[str] = None,
    actor: str = "investigator",
) -> NetworkIntelligence:
    """
    Support authorized manual telecom/ISP records OR explicit-consent external IP/Threat-Intel lookups.
    Never extracts IPs from raw audio or identifies individual subscribers.
    """
    val = observable_value.strip()

    if provider == "manual_telecom_record":
        rec = NetworkIntelligence(
            intel_id=f"NET-{uuid.uuid4().hex[:10].upper()}",
            case_id=case_id,
            evidence_id=evidence_id,
            provider=provider,
            observable_type=observable_type,
            observable_value=val,
            asn=manual_asn,
            isp_org=manual_isp,
            country=manual_country,
            region_city=manual_region,
            status="manual_record",
            response_json={
                "source": "Authorized Investigator / Telecom Record",
                "disclaimer": "Subscriber identity requires authorized legal records; IP intelligence alone does not identify an individual.",
                "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
            },
            queried_by=actor,
        )
        db.add(rec)
        if case_id:
            record_timeline(db, case_id, "network_record", f"Manual telecom/ISP record logged for {val} ({manual_isp or 'N/A'}).", evidence_id=evidence_id, actor=actor)
        db.commit()
        db.refresh(rec)
        return rec

    if not user_confirmed:
        raise PermissionError("Explicit investigator confirmation required before outbound intelligence queries.")

    status = "unavailable"
    asn = isp_org = country = region_city = None
    payload: Dict[str, Any] = {}

    if provider == "ip_lookup":
        if not settings.ALLOW_EXTERNAL_IP_LOOKUP:
            status = "blocked_local_first"
            payload = {"message": "External IP lookup disabled (ALLOW_EXTERNAL_IP_LOOKUP=false). Enter authorized telecom record manually or enable in .env."}
        else:
            try:
                with httpx.Client(timeout=10.0) as client:
                    r = client.get(f"https://ipapi.co/{val}/json/")
                    if r.status_code == 200:
                        d = r.json()
                        asn = d.get("asn")
                        isp_org = d.get("org")
                        country = d.get("country_name")
                        region_city = f"{d.get('city', '')}, {d.get('region', '')}".strip(", ")
                        status = "success"
                        payload = d
                    else:
                        status = "error"
                        payload = {"http_status": r.status_code}
            except Exception as exc:
                status = "error"
                payload = {"message": str(exc)}
    else:
        key_map = {
            "virustotal": settings.VIRUSTOTAL_API_KEY,
            "urlscan": settings.URLSCAN_API_KEY,
            "abuseipdb": settings.ABUSEIPDB_API_KEY,
            "otx": settings.OTX_API_KEY,
        }
        api_key = key_map.get(provider, "")
        if not settings.ALLOW_EXTERNAL_THREAT_INTEL:
            status = "disabled"
            payload = {"message": "External threat intelligence disabled (ALLOW_EXTERNAL_THREAT_INTEL=false)."}
        elif not api_key:
            status = "unconfigured"
            payload = {"message": f"API key for {provider} is not configured in backend .env."}
        else:
            status, payload = _call_threat_api(provider, observable_type, val, api_key)

    payload["disclaimer"] = "External intelligence is supplementary context only and never identifies a subscriber or proves guilt."
    rec = NetworkIntelligence(
        intel_id=f"NET-{uuid.uuid4().hex[:10].upper()}",
        case_id=case_id,
        evidence_id=evidence_id,
        provider=provider,
        observable_type=observable_type,
        observable_value=val,
        asn=asn,
        isp_org=isp_org,
        country=country,
        region_city=region_city,
        status=status,
        response_json=payload,
        queried_by=actor,
    )
    db.add(rec)
    if case_id:
        record_timeline(db, case_id, "threat_intel_lookup", f"Threat/IP lookup ({provider}) for {val} -> {status}.", evidence_id=evidence_id, actor=actor)
    record_audit(db, "network_intel_lookup", "network_intelligence", rec.intel_id, actor=actor, details={"provider": provider, "status": status})
    db.commit()
    db.refresh(rec)
    return rec


def _call_threat_api(provider: str, obs_type: str, val: str, api_key: str) -> tuple[str, Dict[str, Any]]:
    try:
        with httpx.Client(timeout=12.0) as client:
            if provider == "virustotal":
                ep = {
                    "hash": f"https://www.virustotal.com/api/v3/files/{val}",
                    "domain": f"https://www.virustotal.com/api/v3/domains/{val}",
                    "ip": f"https://www.virustotal.com/api/v3/ip_addresses/{val}",
                }.get(obs_type)
                if not ep:
                    return "error", {"message": f"Unsupported observable {obs_type} for VirusTotal."}
                r = client.get(ep, headers={"x-apikey": api_key})
                return ("success", r.json().get("data", {}).get("attributes", {})) if r.status_code == 200 else ("error", {"http_status": r.status_code})
            if provider == "abuseipdb" and obs_type == "ip":
                r = client.get("https://api.abuseipdb.com/api/v2/check", params={"ipAddress": val, "maxAgeInDays": "90"}, headers={"Key": api_key, "Accept": "application/json"})
                return ("success", r.json().get("data", {})) if r.status_code == 200 else ("error", {"http_status": r.status_code})
            if provider == "urlscan":
                r = client.get("https://urlscan.io/api/v1/search/", params={"q": val}, headers={"API-Key": api_key})
                return ("success", {"total": r.json().get("total", 0)}) if r.status_code == 200 else ("error", {"http_status": r.status_code})
            if provider == "otx":
                tp = {"hash": "file", "domain": "domain", "ip": "IPv4", "url": "url"}.get(obs_type, "domain")
                r = client.get(f"https://otx.alienvault.com/api/v1/indicators/{tp}/{val}/general", headers={"X-OTX-API-KEY": api_key})
                return ("success", {"pulses": r.json().get("pulse_info", {}).get("count", 0)}) if r.status_code == 200 else ("error", {"http_status": r.status_code})
    except Exception as exc:
        return "error", {"message": str(exc)}
    return "error", {"message": "Unsupported query"}
