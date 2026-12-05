"""Reproducible Accent Classification Training & Evaluation Script (SVM vs RandomForest)."""

from __future__ import annotations

import argparse
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from ml.accent.features import extract_accent_feature_vector


def train_accent_models(dataset_dir: Path, output_dir: Path) -> Dict:
    """
    Expects dataset_dir/<accent_label>/*.wav|mp3|ogg|flac
    Supports optional speaker ID prefix `<speakerId>_*.wav` for speaker-disjoint splitting.
    """
    X: List[np.ndarray] = []
    y: List[str] = []
    groups: List[str] = []

    exts = {".wav", ".mp3", ".ogg", ".opus", ".flac", ".m4a"}
    for label_dir in sorted(p for p in dataset_dir.iterdir() if p.is_dir()):
        label = label_dir.name
        for audio_file in sorted(label_dir.rglob("*")):
            if audio_file.suffix.lower() not in exts:
                continue
            try:
                vec, _ = extract_accent_feature_vector(audio_file)
                X.append(vec)
                y.append(label)
                groups.append(audio_file.stem.split("_")[0])
            except Exception:
                continue

    if len(set(y)) < 2 or len(X) < 10:
        raise ValueError("Need at least 2 accent classes and 10 valid audio samples to train.")

    X_arr = np.vstack(X)
    y_arr = np.array(y)
    groups_arr = np.array(groups)

    if len(set(groups_arr)) >= 4:
        gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
        tr_idx, te_idx = next(gss.split(X_arr, y_arr, groups=groups_arr))
        X_train, X_test = X_arr[tr_idx], X_arr[te_idx]
        y_train, y_test = y_arr[tr_idx], y_arr[te_idx]
        split_method = "speaker_disjoint_group_split"
    else:
        X_train, X_test, y_train, y_test = train_test_split(
            X_arr, y_arr, test_size=0.2, random_state=42, stratify=y_arr
        )
        split_method = "stratified_random_split"

    candidates = {
        "SVM-RBF": Pipeline([("scaler", StandardScaler()), ("clf", SVC(probability=True, kernel="rbf", random_state=42))]),
        "RandomForest": Pipeline([("scaler", StandardScaler()), ("clf", RandomForestClassifier(n_estimators=200, random_state=42))]),
    }

    comparison = {}
    best_name = ""
    best_f1 = -1.0
    best_model = None

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        acc = float(accuracy_score(y_test, preds))
        macro_f1 = float(f1_score(y_test, preds, average="macro"))
        comparison[name] = {
            "accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4),
            "confusion_matrix": confusion_matrix(y_test, preds).tolist(),
            "report": classification_report(y_test, preds, output_dict=True, zero_division=0),
        }
        if macro_f1 > best_f1:
            best_f1 = macro_f1
            best_name = name
            best_model = pipe

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "accent_model.pkl"
    with open(model_path, "wb") as f:
        pickle.dump(best_model, f)

    meta = {
        "model_id": "accent-classifier-v1",
        "model_name": f"Accent Classifier ({best_name})",
        "model_version": "1.0.0",
        "dataset": dataset_dir.name,
        "training_date": datetime.now(timezone.utc).isoformat(),
        "split_method": split_method,
        "supported_classes": sorted(set(y)),
        "evaluation_metrics": comparison[best_name],
        "model_comparison": comparison,
        "model_file_path": model_path.as_posix(),
        "status": "ready",
    }
    (output_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("models/accent"))
    args = parser.parse_args()
    print(json.dumps(train_accent_models(args.dataset, args.output), indent=2))
