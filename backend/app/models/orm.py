"""SQLAlchemy ORM database schema for CyberTrace AI (all 19+ forensic tables)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(128), nullable=False)
    role = Column(String(32), default="investigator", nullable=False)  # admin, investigator, reviewer
    password_hash = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Case(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(32), unique=True, nullable=False, index=True)
    title = Column(String(256), nullable=False)
    description = Column(Text, default="", nullable=False)
    category = Column(String(64), default="other_cybercrime", nullable=False)
    investigator = Column(String(128), default="Lead Investigator", nullable=False)
    status = Column(String(32), default="open", nullable=False)  # open, active, review, closed, archived
    priority = Column(String(32), default="medium", nullable=False)  # low, medium, high, critical
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    evidence_items = relationship("Evidence", back_populates="case", cascade="all, delete-orphan")
    notes = relationship("InvestigatorNote", back_populates="case", cascade="all, delete-orphan")
    timeline_events = relationship("TimelineEvent", back_populates="case", cascade="all, delete-orphan")
    reports = relationship("ForensicReport", back_populates="case", cascade="all, delete-orphan")
    relationships = relationship("EvidenceRelationship", back_populates="case", cascade="all, delete-orphan")


class Evidence(Base):
    __tablename__ = "evidence"

    id = Column(Integer, primary_key=True, autoincrement=True)
    evidence_id = Column(String(32), unique=True, nullable=False, index=True)
    case_id = Column(String(32), ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(256), nullable=False)
    file_extension = Column(String(32), nullable=False)
    file_type = Column(String(32), nullable=False, index=True)  # audio, apk, image, exe
    mime_type = Column(String(128), nullable=False)
    detected_signature = Column(String(128), nullable=False)
    signature_valid = Column(Boolean, default=True, nullable=False)
    file_size = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False, index=True)
    sha512 = Column(String(128), nullable=False)
    storage_path = Column(String(512), nullable=False)
    evidence_source = Column(String(256), default="", nullable=False)
    uploaded_by = Column(String(128), default="investigator", nullable=False)
    status = Column(String(32), default="pending", nullable=False)  # pending, queued, running, analyzed, failed
    integrity_status = Column(String(32), default="VERIFIED", nullable=False)  # VERIFIED, MODIFIED, MISSING, ERROR
    last_verified_at = Column(DateTime(timezone=True), default=utcnow, nullable=True)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    case = relationship("Case", back_populates="evidence_items")
    hashes = relationship("EvidenceHash", back_populates="evidence", cascade="all, delete-orphan")
    custody_logs = relationship("ChainOfCustody", back_populates="evidence", cascade="all, delete-orphan")
    jobs = relationship("AnalysisJob", back_populates="evidence", cascade="all, delete-orphan")


class EvidenceHash(Base):
    __tablename__ = "evidence_hashes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    artifact_role = Column(String(64), nullable=False)  # original, working_copy, spectrogram, waveform, ela, saliency
    artifact_path = Column(String(512), nullable=False)
    sha256 = Column(String(64), nullable=False)
    transformation = Column(String(256), default="original_vault_seal", nullable=False)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    evidence = relationship("Evidence", back_populates="hashes")


class ChainOfCustody(Base):
    __tablename__ = "chain_of_custody"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(128), nullable=False)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    actor = Column(String(128), nullable=False)
    previous_hash = Column(String(64), nullable=True)
    current_hash = Column(String(64), nullable=True)
    description = Column(Text, nullable=False)
    verification_status = Column(String(32), default="VERIFIED", nullable=False)

    evidence = relationship("Evidence", back_populates="custody_logs")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(32), nullable=False, index=True)
    job_type = Column(String(64), nullable=False)  # audio, accent, synthetic_speech, apk, image, exe
    status = Column(String(32), default="QUEUED", nullable=False, index=True)  # QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED
    progress = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    logs = Column(JSON, default=list, nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    evidence = relationship("Evidence", back_populates="jobs")


class AudioAnalysis(Base):
    __tablename__ = "audio_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(32), nullable=False, index=True)
    duration_sec = Column(Float, nullable=True)
    sample_rate = Column(Integer, nullable=True)
    channels = Column(Integer, nullable=True)
    codec = Column(String(64), nullable=True)
    bitrate_bps = Column(Integer, nullable=True)
    snr_db = Column(Float, nullable=True)
    metadata_json = Column(JSON, default=dict, nullable=False)
    features_json = Column(JSON, default=dict, nullable=False)
    transcription_json = Column(JSON, default=dict, nullable=False)
    manipulation_json = Column(JSON, default=dict, nullable=False)
    waveform_path = Column(String(512), nullable=True)
    spectrogram_path = Column(String(512), nullable=True)
    working_copy_path = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AccentAnalysis(Base):
    __tablename__ = "accent_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(32), nullable=False, index=True)
    predicted_accent = Column(String(128), nullable=False)
    confidence = Column(Float, nullable=True)
    class_probabilities = Column(JSON, default=dict, nullable=False)
    model_name = Column(String(128), nullable=False)
    model_version = Column(String(64), nullable=False)
    model_status = Column(String(64), nullable=False)
    important_features = Column(JSON, default=list, nullable=False)
    limitations = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SyntheticSpeechAnalysis(Base):
    __tablename__ = "synthetic_speech_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(32), nullable=False, index=True)
    prediction = Column(String(128), nullable=False)  # Likely genuine speech, Likely AI-generated or synthetic speech, Inconclusive audio
    confidence = Column(Float, nullable=True)
    class_probabilities = Column(JSON, default=dict, nullable=False)
    model_comparisons = Column(JSON, default=list, nullable=False)
    explainability_json = Column(JSON, default=dict, nullable=False)
    model_status = Column(String(64), nullable=False)
    limitations = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ApkAnalysis(Base):
    __tablename__ = "apk_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(32), nullable=False, index=True)
    package_name = Column(String(256), nullable=True)
    app_name = Column(String(256), nullable=True)
    version_name = Column(String(64), nullable=True)
    min_sdk = Column(String(16), nullable=True)
    target_sdk = Column(String(16), nullable=True)
    risk_score = Column(Float, default=0.0, nullable=False)
    risk_category = Column(String(32), default="Low", nullable=False)
    classification = Column(String(64), default="Inconclusive", nullable=False)
    manifest_json = Column(JSON, default=dict, nullable=False)
    permissions_json = Column(JSON, default=dict, nullable=False)
    indicators_json = Column(JSON, default=list, nullable=False)
    yara_matches_json = Column(JSON, default=list, nullable=False)
    risk_breakdown_json = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ImageAnalysis(Base):
    __tablename__ = "image_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(40), unique=True, nullable=False, index=True)
    evidence_id = Column(String(32), ForeignKey("evidence.evidence_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(32), nullable=False, index=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    image_format = Column(String(32), nullable=True)
    prediction = Column(String(128), nullable=False)
    confidence = Column(Float, nullable=True)
    metadata_json = Column(JSON, default=dict, nullable=False)
    forensic_metrics_json = Column(JSON, default=dict, nullable=False)
    explainability_json = Column(JSON, default=dict, nullable=False)
    ela_path = Column(String(512), nullable=True)
    noise_map_path = Column(String(512), nullable=True)
    fft_path = Column(String(512), nullable=True)
    saliency_path = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class LocationRecord(Base):
    __tablename__ = "location_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_id = Column(String(40), unique=True, nullable=False, index=True)
    case_id = Column(String(32), ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = Column(String(32), nullable=True, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_source = Column(String(64), nullable=False)  # extracted_from_file, associated_evidence, manual_investigator, unverified_claim
    metadata_field = Column(String(128), default="", nullable=False)
    description = Column(Text, default="", nullable=False)
    confidence_note = Column(Text, default="", nullable=False)
    recorded_timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class NetworkIntelligence(Base):
    __tablename__ = "network_intelligence"

    id = Column(Integer, primary_key=True, autoincrement=True)
    intel_id = Column(String(40), unique=True, nullable=False, index=True)
    case_id = Column(String(32), nullable=True, index=True)
    evidence_id = Column(String(32), nullable=True, index=True)
    provider = Column(String(64), nullable=False)  # manual_telecom_record, ip_lookup, virustotal, urlscan, abuseipdb, otx
    observable_type = Column(String(32), nullable=False)  # ip, domain, url, hash
    observable_value = Column(String(512), nullable=False, index=True)
    asn = Column(String(128), nullable=True)
    isp_org = Column(String(256), nullable=True)
    country = Column(String(128), nullable=True)
    region_city = Column(String(128), nullable=True)
    status = Column(String(32), nullable=False)
    response_json = Column(JSON, default=dict, nullable=False)
    queried_by = Column(String(128), default="investigator", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class EvidenceRelationship(Base):
    __tablename__ = "evidence_relationships"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rel_id = Column(String(40), unique=True, nullable=False, index=True)
    case_id = Column(String(32), ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    source_evidence_id = Column(String(64), nullable=False)
    target_evidence_id = Column(String(64), nullable=False)
    matching_indicator = Column(String(512), nullable=False)
    match_type = Column(String(64), nullable=False)  # direct_match, possible_association, investigator_hypothesis
    source_info = Column(String(128), default="correlation_engine", nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)
    verification_status = Column(String(32), default="unverified", nullable=False)  # verified, unverified, hypothesis
    explanation = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    case = relationship("Case", back_populates="relationships")


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(40), unique=True, nullable=False, index=True)
    case_id = Column(String(32), ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = Column(String(32), nullable=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    timezone_label = Column(String(32), default="UTC", nullable=False)
    timestamp_source = Column(String(64), default="system_utc", nullable=False)  # system_utc, file_metadata, exif_timestamp, investigator_added
    event_type = Column(String(64), nullable=False)
    actor = Column(String(128), default="system", nullable=False)
    description = Column(Text, nullable=False)

    case = relationship("Case", back_populates="timeline_events")


class ForensicReport(Base):
    __tablename__ = "forensic_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_id = Column(String(40), unique=True, nullable=False, index=True)
    case_id = Column(String(32), ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = Column(String(32), nullable=True, index=True)
    report_type = Column(String(64), nullable=False)
    format = Column(String(16), nullable=False)  # pdf, json, csv
    title = Column(String(256), nullable=False)
    file_path = Column(String(512), nullable=False)
    generated_by = Column(String(128), default="investigator", nullable=False)
    investigator_conclusion = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    case = relationship("Case", back_populates="reports")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    audit_id = Column(String(40), unique=True, nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    actor = Column(String(128), nullable=False)
    action = Column(String(128), nullable=False)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=False)
    details = Column(JSON, default=dict, nullable=False)
    status = Column(String(32), default="success", nullable=False)


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(String(64), unique=True, nullable=False)
    model_name = Column(String(128), nullable=False)
    model_version = Column(String(32), nullable=False)
    domain = Column(String(32), nullable=False)  # audio_accent, audio_deepfake, image_deepfake, apk_heuristic
    dataset = Column(String(128), default="Not yet trained on external dataset", nullable=False)
    training_date = Column(String(64), nullable=True)
    supported_classes = Column(JSON, default=list, nullable=False)
    evaluation_metrics = Column(JSON, default=dict, nullable=False)
    model_file_path = Column(String(512), nullable=True)
    status = Column(String(32), default="untrained", nullable=False)  # ready, untrained, unavailable
    limitations = Column(Text, default="", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class InvestigatorNote(Base):
    __tablename__ = "investigator_notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    note_id = Column(String(40), unique=True, nullable=False, index=True)
    case_id = Column(String(32), ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = Column(String(32), nullable=True, index=True)
    author = Column(String(128), nullable=False)
    category = Column(String(64), default="observation", nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    case = relationship("Case", back_populates="notes")
