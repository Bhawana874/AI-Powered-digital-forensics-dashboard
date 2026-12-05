"""Pydantic schemas for CyberTrace AI API endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=128)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="investigator", pattern="^(admin|investigator|reviewer)$")


class CaseCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=256)
    description: str = ""
    category: str = "other_cybercrime"
    investigator: str = "Lead Investigator"
    priority: str = "medium"


class CaseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    investigator: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None


class NoteCreate(BaseModel):
    evidence_id: Optional[str] = None
    category: str = "observation"
    content: str = Field(..., min_length=1)


class AnalyzeRequest(BaseModel):
    evidence_id: str
    run_sync: bool = True


class TranscriptUpdate(BaseModel):
    corrected_text: str


class LocationCreate(BaseModel):
    case_id: str
    evidence_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_source: str = Field(default="manual_investigator", pattern="^(extracted_from_file|associated_evidence|manual_investigator|unverified_claim)$")
    metadata_field: str = ""
    description: str = ""
    confidence_note: str = ""


class NetworkIntelRequest(BaseModel):
    provider: str = Field(..., pattern="^(manual_telecom_record|ip_lookup|virustotal|urlscan|abuseipdb|otx)$")
    observable_type: str = Field(..., pattern="^(ip|domain|url|hash)$")
    observable_value: str = Field(..., min_length=2, max_length=512)
    case_id: Optional[str] = None
    evidence_id: Optional[str] = None
    user_confirmed: bool = False
    manual_asn: Optional[str] = None
    manual_isp: Optional[str] = None
    manual_country: Optional[str] = None
    manual_region: Optional[str] = None


class RelationshipCreate(BaseModel):
    case_id: str
    source_evidence_id: str
    target_evidence_id: str
    matching_indicator: str
    match_type: str = Field(default="investigator_hypothesis", pattern="^(direct_match|possible_association|investigator_hypothesis)$")
    verification_status: str = Field(default="unverified", pattern="^(verified|unverified|hypothesis)$")
    explanation: str = ""


class TimelineCreate(BaseModel):
    case_id: str
    evidence_id: Optional[str] = None
    timestamp: datetime
    timezone_label: str = "UTC"
    event_type: str = "investigator_milestone"
    description: str = Field(..., min_length=2)


class ReportCreate(BaseModel):
    case_id: str
    evidence_id: Optional[str] = None
    report_type: str = Field(
        default="full_investigation",
        pattern="^(full_investigation|audio_forensic|apk_static|image_forensic|evidence_integrity|evidence_correlation|investigation_timeline)$",
    )
    format: str = Field(default="pdf", pattern="^(pdf|json|csv)$")
    investigator_conclusion: str = ""
