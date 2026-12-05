"""Image Authenticity / Deepfake Feature Extraction, Training (Deduplicated Splits) & Inference."""

from __future__ import annotations

import hashlib
import io
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

import cv2
import numpy as np
from PIL import Image
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.config import settings


def extract_image_feature_vector(img_path: Path) -> Tuple[np.ndarray, Dict[str, float]]:
    with Image.open(img_path) as pil:
        rgb = pil.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=90)
        buf.seek(0)
        resaved = Image.open(buf).convert("RGB")

    arr = np.asarray(rgb, dtype=np.float32)
    ela = np.abs(arr - np.asarray(resaved, dtype=np.float32))
    gray = cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)

    # Noise & Edge
    lap = cv2.Laplacian(gray, cv2.CV_32F)
    edges = cv2.Canny(gray.astype(np.uint8), 80, 180)
    edge_density = float(np.mean(edges > 0))

    # 2D FFT radial ratio
    mag = np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(gray))))
    h, w = gray.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.ogrid[:h, :w]
    dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    max_r = max(1.0, float(min(cy, cx)))
    hf = float(np.mean(mag[dist > 0.55 * max_r]))
    lf = float(np.mean(mag[dist <= 0.25 * max_r])) + 1e-5

    # Color channel stats
    ch_means = np.mean(arr, axis=(0, 1))
    ch_stds = np.std(arr, axis=(0, 1))

    vec = np.concatenate([
        ch_means,
        ch_stds,
        np.array([
            float(np.mean(ela)),
            float(np.std(ela)),
            float(np.max(ela)),
            float(np.var(lap)),
            edge_density,
            hf / lf,
        ]),
    ]).astype(np.float32)

    summary = {
        "ela_mean": round(float(np.mean(ela)), 4),
        "ela_std": round(float(np.std(ela)), 4),
        "laplacian_noise_var": round(float(np.var(lap)), 3),
        "edge_density": round(edge_density, 4),
        "fft_hf_lf_ratio": round(hf / lf, 4),
    }
    return vec, summary


def train_image_deepfake_model(dataset_dir: Path, output_dir: Path) -> Dict[str, Any]:
    """Expects dataset_dir/real/* and dataset_dir/ai_generated/* with SHA-256 deduplication."""
    seen_hashes = set()
    X, y = [], []
    for label_val, sub in ((0, "real"), (1, "ai_generated")):
        folder = dataset_dir / sub
        if not folder.exists():
            continue
        for p in sorted(folder.rglob("*")):
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                h = hashlib.sha256(p.read_bytes()).hexdigest()
                if h in seen_hashes:
                    continue
                seen_hashes.add(h)
                try:
                    vec, _ = extract_image_feature_vector(p)
                    X.append(vec)
                    y.append(label_val)
                except Exception:
                    continue

    if len(X) < 12 or len(set(y)) < 2:
        raise ValueError("Need >=12 deduplicated images across 'real' and 'ai_generated' folders.")

    X_arr = np.vstack(X)
    y_arr = np.array(y)
    X_tr, X_te, y_tr, y_te = train_test_split(X_arr, y_arr, test_size=0.25, random_state=42, stratify=y_arr)

    pipe = Pipeline([("sc", StandardScaler()), ("clf", RandomForestClassifier(n_estimators=200, random_state=42))])
    pipe.fit(X_tr, y_tr)
    probs = pipe.predict_proba(X_te)[:, 1]
    preds = (probs >= 0.5).astype(int)

    metrics = {
        "accuracy": round(float(accuracy_score(y_te, preds)), 4),
        "precision": round(float(precision_score(y_te, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_te, preds, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_te, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_te, probs)), 4),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "image_deepfake_model.pkl"
    with open(model_path, "wb") as f:
        pickle.dump(pipe, f)

    meta = {
        "model_id": "image-deepfake-detector-v1",
        "model_name": "Frequency & Noise Image Authenticity Classifier",
        "model_version": "1.0.0",
        "dataset": dataset_dir.name,
        "training_date": datetime.now(timezone.utc).isoformat(),
        "evaluation_metrics": metrics,
        "model_file_path": model_path.as_posix(),
        "status": "ready",
    }
    (output_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def predict_image_authenticity(img_path: Path) -> Dict[str, Any]:
    vec, feat_summary = extract_image_feature_vector(img_path)
    model_path = settings.MODELS_DIR / "image" / "image_deepfake_model.pkl"
    meta_path = settings.MODELS_DIR / "image" / "metadata.json"

    if not model_path.exists():
        return {
            "prediction": "Inconclusive",
            "confidence": None,
            "class_probabilities": {},
            "model_status": "untrained_or_missing",
            "model_name": "Image Authenticity / Deepfake Classifier",
            "model_version": "unloaded",
            "features": feat_summary,
            "limitations": (
                "No trained image deepfake weights found in models/image/ (train on GenImage/CIFAKE via backend/ml/image/pipeline.py). "
                "Exploratory ELA, noise, and FFT visualizations remain active; neural scores are not fabricated."
            ),
        }

    with open(model_path, "rb") as f:
        clf = pickle.load(f)
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    probs = clf.predict_proba(vec.reshape(1, -1))[0]
    p_real = round(float(probs[0]), 4)
    p_ai = round(float(probs[1]), 4)
    if max(p_real, p_ai) < 0.60:
        pred = "Inconclusive"
    elif p_ai >= 0.60:
        pred = "Likely AI-generated or manipulated"
    else:
        pred = "Likely authentic/real"

    return {
        "prediction": pred,
        "confidence": round(max(p_real, p_ai), 4),
        "class_probabilities": {"authentic_real": p_real, "ai_generated_or_manipulated": p_ai},
        "model_status": "ready",
        "model_name": meta.get("model_name", "Image Authenticity Classifier"),
        "model_version": meta.get("model_version", "1.0.0"),
        "features": feat_summary,
        "limitations": "Deepfake detectors do not generalize universally across unseen diffusion/GAN generators and post-processing.",
    }
