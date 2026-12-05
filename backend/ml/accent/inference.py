"""Accent Classification Inference (never fabricates predictions when model weights are missing)."""

from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any, Dict

from app.config import settings
from ml.accent.features import extract_accent_feature_vector

LIMITATION_TEXT = (
    "Accent classification is a probabilistic acoustic/linguistic indicator ONLY. "
    "It MUST NEVER be used to prove speaker identity, exact city, nationality, or GPS location."
)


def predict_accent(audio_path: Path) -> Dict[str, Any]:
    _, feat_summary = extract_accent_feature_vector(audio_path)
    model_path = settings.MODELS_DIR / "accent" / "accent_model.pkl"
    meta_path = settings.MODELS_DIR / "accent" / "metadata.json"

    if not model_path.exists():
        return {
            "predicted_accent": "Inconclusive (Trained accent model weights not loaded)",
            "confidence": None,
            "class_probabilities": {},
            "model_name": "Acoustic Accent Classifier",
            "model_version": "unloaded",
            "model_status": "untrained_or_missing",
            "supported_classes": [],
            "important_features": [{"feature": k, "value": v} for k, v in feat_summary.items()],
            "limitations": f"No trained accent model found in models/accent/. Train via backend/ml/accent/train.py. {LIMITATION_TEXT}",
        }

    with open(model_path, "rb") as f:
        clf = pickle.load(f)
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    vec, feat_summary = extract_accent_feature_vector(audio_path)
    probs = clf.predict_proba(vec.reshape(1, -1))[0]
    classes = list(clf.classes_)
    prob_map = {str(c): round(float(p), 4) for c, p in zip(classes, probs)}
    top_idx = int(probs.argmax())
    top_conf = round(float(probs[top_idx]), 4)
    predicted = str(classes[top_idx]) if top_conf >= 0.45 else "Inconclusive (Low confidence)"

    return {
        "predicted_accent": predicted,
        "confidence": top_conf,
        "class_probabilities": prob_map,
        "model_name": meta.get("model_name", "Accent Classifier"),
        "model_version": meta.get("model_version", "1.0.0"),
        "model_status": "ready",
        "supported_classes": classes,
        "important_features": [{"feature": k, "value": v} for k, v in feat_summary.items()],
        "limitations": LIMITATION_TEXT,
    }
