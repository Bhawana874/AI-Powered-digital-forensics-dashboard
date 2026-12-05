"""Synthetic Speech / Audio Deepfake Features, Training (MFCC/LFCC/MLP + EER) & Inference."""

from __future__ import annotations

import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import librosa
import numpy as np
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score, roc_curve
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from app.config import settings
from ml.accent.features import compute_lfcc


def extract_deepfake_features(audio_path: Path, sr_target: int = 16000) -> Tuple[np.ndarray, Dict[str, float]]:
    y, _ = librosa.load(str(audio_path), sr=sr_target, mono=True)
    if len(y) < 512:
        raise ValueError("Audio too short for synthetic speech analysis.")

    mfcc = librosa.feature.mfcc(y=y, sr=sr_target, n_mfcc=20, n_fft=512, hop_length=256)
    lfcc = compute_lfcc(y, sr=sr_target, n_lfcc=20)
    flatness = librosa.feature.spectral_flatness(y=y, n_fft=512, hop_length=256)[0]
    zcr = librosa.feature.zero_crossing_rate(y=y)[0]
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr_target)[0]
    mfcc_delta = np.diff(mfcc, axis=1) if mfcc.shape[1] > 1 else np.zeros_like(mfcc)

    vec = np.concatenate([
        np.mean(mfcc, axis=1),
        np.std(mfcc, axis=1),
        np.mean(lfcc, axis=1),
        np.std(lfcc, axis=1),
        np.mean(np.abs(mfcc_delta), axis=1),
        np.array([
            float(np.mean(flatness)),
            float(np.std(flatness)),
            float(np.mean(zcr)),
            float(np.mean(centroid)),
        ]),
    ]).astype(np.float32)

    summary = {
        "spectral_flatness_mean": round(float(np.mean(flatness)), 5),
        "mfcc_delta_mean": round(float(np.mean(np.abs(mfcc_delta))), 4),
        "lfcc_mean_energy": round(float(np.mean(lfcc[0])), 4),
        "zero_crossing_rate": round(float(np.mean(zcr)), 5),
        "spectral_centroid_hz": round(float(np.mean(centroid)), 2),
    }
    return vec, summary


def compute_eer(y_true: np.ndarray, y_scores: np.ndarray) -> float:
    fpr, tpr, _ = roc_curve(y_true, y_scores, pos_label=1)
    fnr = 1 - tpr
    idx = int(np.nanargmin(np.abs(fnr - fpr)))
    return round(float((fpr[idx] + fnr[idx]) / 2.0), 4)


def train_deepfake_models(dataset_dir: Path, output_dir: Path) -> Dict[str, Any]:
    """
    Expects dataset_dir/bonafide/* and dataset_dir/spoof/* (ASVspoof / WaveFake / FoR layout).
    Trains and compares MFCC+SVM, LFCC+SVM, and Combined+MLP classifiers with EER and ROC-AUC.
    """
    X, y = [], []
    for label_val, sub in ((0, "bonafide"), (1, "spoof")):
        folder = dataset_dir / sub
        if not folder.exists():
            continue
        for p in sorted(folder.rglob("*")):
            if p.suffix.lower() in {".wav", ".mp3", ".ogg", ".flac", ".opus", ".m4a"}:
                try:
                    vec, _ = extract_deepfake_features(p)
                    X.append(vec)
                    y.append(label_val)
                except Exception:
                    continue

    if len(X) < 12 or len(set(y)) < 2:
        raise ValueError("Need >=12 samples across 'bonafide' and 'spoof' directories.")

    X_arr = np.vstack(X)
    y_arr = np.array(y)
    X_tr, X_te, y_tr, y_te = train_test_split(X_arr, y_arr, test_size=0.25, random_state=42, stratify=y_arr)

    models = {
        "MFCC_SVM": (slice(0, 40), Pipeline([("sc", StandardScaler()), ("clf", SVC(probability=True, random_state=42))])),
        "LFCC_SVM": (slice(40, 80), Pipeline([("sc", StandardScaler()), ("clf", SVC(probability=True, random_state=42))])),
        "Fused_MLP_Neural": (slice(None), Pipeline([("sc", StandardScaler()), ("clf", MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, random_state=42))])),
    }

    comp = {}
    best_pipe = None
    best_auc = -1.0
    best_name = ""

    for name, (sl, pipe) in models.items():
        pipe.fit(X_tr[:, sl], y_tr)
        probs = pipe.predict_proba(X_te[:, sl])[:, 1]
        preds = (probs >= 0.5).astype(int)
        auc = float(roc_auc_score(y_te, probs))
        comp[name] = {
            "accuracy": round(float(accuracy_score(y_te, preds)), 4),
            "precision": round(float(precision_score(y_te, preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_te, preds, zero_division=0)), 4),
            "macro_f1": round(float(f1_score(y_te, preds, average="macro")), 4),
            "roc_auc": round(auc, 4),
            "eer": compute_eer(y_te, probs),
        }
        if name == "Fused_MLP_Neural" and auc >= best_auc:
            best_auc = auc
            best_pipe = pipe
            best_name = name

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "deepfake_model.pkl"
    with open(model_path, "wb") as f:
        pickle.dump(best_pipe, f)

    meta = {
        "model_id": "synthetic-speech-detector-v1",
        "model_name": f"Synthetic Speech Detector ({best_name})",
        "model_version": "1.0.0",
        "dataset": dataset_dir.name,
        "training_date": datetime.now(timezone.utc).isoformat(),
        "evaluation_metrics": comp[best_name],
        "model_comparison": comp,
        "model_file_path": model_path.as_posix(),
        "status": "ready",
    }
    (output_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def predict_synthetic_speech(audio_path: Path) -> Dict[str, Any]:
    vec, feat_summary = extract_deepfake_features(audio_path)
    model_path = settings.MODELS_DIR / "synthetic_speech" / "deepfake_model.pkl"
    meta_path = settings.MODELS_DIR / "synthetic_speech" / "metadata.json"

    if not model_path.exists():
        return {
            "prediction": "Inconclusive audio",
            "confidence": None,
            "class_probabilities": {},
            "model_status": "untrained_or_missing",
            "model_comparisons": [
                {
                    "model_name": "MFCC + SVM / LFCC + SVM / Spectrogram Neural Classifier",
                    "status": "untrained_or_missing",
                    "prediction": "Unavailable (No trained ASVspoof/WaveFake weights in models/synthetic_speech/)",
                    "confidence": None,
                }
            ],
            "explainability": {
                "methodology": "Acoustic Feature Attribution (MFCC, LFCC, Spectral Flatness, Delta Flux)",
                "features": feat_summary,
                "note": "Model weights unavailable; no synthetic speech score was fabricated.",
            },
            "limitations": (
                "No trained synthetic speech weights found in models/synthetic_speech/. "
                "Train on ASVspoof/WaveFake/FoR using backend/ml/synthetic_speech/train.py. "
                "AI predictions are never standalone forensic proof."
            ),
        }

    with open(model_path, "rb") as f:
        clf = pickle.load(f)
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    probs = clf.predict_proba(vec.reshape(1, -1))[0]
    p_real = round(float(probs[0]), 4)
    p_synth = round(float(probs[1]), 4)

    if max(p_real, p_synth) < 0.60:
        pred = "Inconclusive audio"
    elif p_synth >= 0.60:
        pred = "Likely AI-generated or synthetic speech"
    else:
        pred = "Likely genuine speech"

    return {
        "prediction": pred,
        "confidence": round(max(p_real, p_synth), 4),
        "class_probabilities": {"genuine_speech": p_real, "synthetic_speech": p_synth},
        "model_status": "ready",
        "model_comparisons": [
            {
                "model_name": meta.get("model_name", "Synthetic Speech Classifier"),
                "status": "ready",
                "prediction": pred,
                "confidence": round(max(p_real, p_synth), 4),
                "metrics": meta.get("evaluation_metrics", {}),
            }
        ],
        "explainability": {
            "methodology": "LFCC + MFCC Acoustic Attribution",
            "features": feat_summary,
        },
        "limitations": "Model predictions are probabilistic indicators sensitive to codecs, noise, and unseen vocoders; never treat as standalone proof.",
    }
