"""AI Explainability & Model Registry routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.orm import AccentAnalysis, ApkAnalysis, ImageAnalysis, SyntheticSpeechAnalysis
from app.security.auth_security import get_current_user
from app.services.tool_health import sync_model_registry

router = APIRouter(prefix="/models", tags=["AI Models & Explainability"])


@router.get("")
def list_models(refresh: bool = False, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return {"models": sync_model_registry(db)}


@router.get("/explainability")
def explainability_overview(db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    """Aggregate explainability records across all AI-assisted modules."""
    records = []
    for a in db.query(AccentAnalysis).order_by(AccentAnalysis.created_at.desc()).limit(30).all():
        records.append({
            "analysis_id": a.analysis_id,
            "evidence_id": a.evidence_id,
            "domain": "Accent Classification",
            "model_used": a.model_name,
            "model_version": a.model_version,
            "predicted_class": a.predicted_accent,
            "confidence": a.confidence,
            "probabilities": a.class_probabilities,
            "features": a.important_features,
            "limitations": a.limitations,
            "timestamp": a.created_at.isoformat() if a.created_at else None,
        })
    for s in db.query(SyntheticSpeechAnalysis).order_by(SyntheticSpeechAnalysis.created_at.desc()).limit(30).all():
        records.append({
            "analysis_id": s.analysis_id,
            "evidence_id": s.evidence_id,
            "domain": "Audio Deepfake Detection",
            "model_used": "Synthetic Speech Ensemble",
            "model_version": s.model_status,
            "predicted_class": s.prediction,
            "confidence": s.confidence,
            "probabilities": s.class_probabilities,
            "features": s.explainability_json,
            "limitations": s.limitations,
            "timestamp": s.created_at.isoformat() if s.created_at else None,
        })
    for i in db.query(ImageAnalysis).order_by(ImageAnalysis.created_at.desc()).limit(30).all():
        records.append({
            "analysis_id": i.analysis_id,
            "evidence_id": i.evidence_id,
            "domain": "Image Authenticity",
            "model_used": (i.explainability_json or {}).get("model_name", "Image Detector"),
            "model_version": (i.explainability_json or {}).get("model_version", "unloaded"),
            "predicted_class": i.prediction,
            "confidence": i.confidence,
            "probabilities": (i.explainability_json or {}).get("class_probabilities", {}),
            "features": (i.explainability_json or {}).get("features", {}),
            "limitations": (i.explainability_json or {}).get("limitations", ""),
            "timestamp": i.created_at.isoformat() if i.created_at else None,
        })
    for ap in db.query(ApkAnalysis).order_by(ApkAnalysis.created_at.desc()).limit(30).all():
        records.append({
            "analysis_id": ap.analysis_id,
            "evidence_id": ap.evidence_id,
            "domain": "APK Static Risk Engine",
            "model_used": "Rule-Based Heuristic Scorer",
            "model_version": "1.0.0",
            "predicted_class": f"{ap.classification} ({ap.risk_score}/100)",
            "confidence": round(ap.risk_score / 100.0, 3),
            "probabilities": {},
            "features": ap.risk_breakdown_json,
            "limitations": "Transparent additive rule score; not a probabilistic malware guarantee.",
            "timestamp": ap.created_at.isoformat() if ap.created_at else None,
        })
    return {"records": records}
