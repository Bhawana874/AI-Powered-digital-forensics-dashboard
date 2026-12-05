"""Runtime Tool Availability & ML Model Registry Synchronization."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import shutil
import subprocess
import sys
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.config import settings
from app.models.orm import ModelRegistry


_DIST_MAP = {"cv2": "opencv-python-headless", "PIL": "pillow", "sklearn": "scikit-learn", "yara": "yara-python", "whisper": "openai-whisper"}


def probe_environment() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = [{
        "name": "Python Runtime",
        "category": "core",
        "status": "installed",
        "version": sys.version.split()[0],
    }]

    for bin_name, label, args in (
        ("ffmpeg", "FFmpeg", ["-version"]),
        ("ffprobe", "FFprobe", ["-version"]),
        ("exiftool", "ExifTool", ["-ver"]),
        ("strings", "GNU Strings", ["--version"]),
    ):
        p = shutil.which(bin_name)
        if not p:
            items.append({"name": label, "category": "cli", "status": "missing", "version": None})
        else:
            try:
                out = subprocess.run([p, *args], capture_output=True, text=True, timeout=4, shell=False)
                ver = (out.stdout or out.stderr or "").strip().splitlines()[0][:80]
                items.append({"name": label, "category": "cli", "status": "installed", "version": ver})
            except Exception:
                items.append({"name": label, "category": "cli", "status": "installed", "version": "available"})

    for mod, label in (
        ("librosa", "Librosa"),
        ("soundfile", "SoundFile"),
        ("mutagen", "Mutagen"),
        ("androguard", "Androguard"),
        ("pyaxmlparser", "pyaxmlparser"),
        ("pefile", "pefile"),
        ("yara", "yara-python"),
        ("cv2", "OpenCV"),
        ("PIL", "Pillow"),
        ("sklearn", "Scikit-learn"),
        ("networkx", "NetworkX"),
        ("reportlab", "ReportLab"),
        ("torch", "PyTorch"),
        ("transformers", "Hugging Face Transformers"),
        ("shap", "SHAP"),
        ("whisper", "Whisper ASR"),
    ):
        spec = importlib.util.find_spec(mod)
        if spec is None:
            items.append({"name": label, "category": "python", "status": "missing", "version": None})
        else:
            try:
                ver = importlib.metadata.version(_DIST_MAP.get(mod, mod))
            except Exception:
                ver = "installed"
            items.append({"name": label, "category": "python", "status": "installed", "version": ver})
    return items


def sync_model_registry(db: Session) -> List[Dict[str, Any]]:
    specs = [
        ("accent-classifier-v1", "Acoustic Accent Classifier (SVM / RandomForest / Wav2Vec2)", "audio_accent", settings.MODELS_DIR / "accent" / "metadata.json", settings.MODELS_DIR / "accent" / "accent_model.pkl", "Accent is linguistic/acoustic only; never identifies speaker identity, city, or GPS."),
        ("synthetic-speech-detector-v1", "Synthetic Speech Deepfake Detector (MFCC/LFCC/MLP)", "audio_deepfake", settings.MODELS_DIR / "synthetic_speech" / "metadata.json", settings.MODELS_DIR / "synthetic_speech" / "deepfake_model.pkl", "Evaluated via Accuracy, Macro F1, ROC-AUC, and EER; requires ASVspoof/WaveFake/FoR weights."),
        ("image-deepfake-detector-v1", "Image Authenticity & Deepfake Classifier (Frequency/Noise/CNN)", "image_deepfake", settings.MODELS_DIR / "image" / "metadata.json", settings.MODELS_DIR / "image" / "image_deepfake_model.pkl", "Requires GenImage/CIFAKE weights; ELA and FFT remain exploratory aids."),
        ("apk-heuristic-risk-v1", "Android APK Static Risk Scorer & YARA Rule Engine", "apk_heuristic", None, None, "Transparent 0-100 static heuristic score; not a universal malware standard."),
    ]

    for mid, mname, dom, meta_p, model_p, lim in specs:
        if dom == "apk_heuristic":
            status = "ready"
            ver = "1.0.0"
            dataset = "Static YARA & Android Permission Taxonomy"
            classes = ["Benign indicators observed", "Suspicious", "High-risk"]
            metrics = {"scoring": "Deterministic additive rule weights [0-100]"}
            mpath = "yara/rules/apk_indicators.yar"
        elif meta_p and meta_p.exists() and model_p and model_p.exists():
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            status = "ready"
            ver = meta.get("model_version", "1.0.0")
            dataset = meta.get("dataset", "User-provided dataset")
            classes = meta.get("supported_classes", [])
            metrics = meta.get("evaluation_metrics", {})
            mpath = model_p.as_posix()
        else:
            status = "untrained"
            ver = "unloaded"
            dataset = "Awaiting offline training dataset"
            classes = []
            metrics = {}
            mpath = str(model_p) if model_p else ""

        row = db.query(ModelRegistry).filter(ModelRegistry.model_id == mid).first()
        if row:
            row.model_name = mname
            row.model_version = ver
            row.domain = dom
            row.dataset = dataset
            row.supported_classes = classes
            row.evaluation_metrics = metrics
            row.model_file_path = mpath
            row.status = status
            row.limitations = lim
        else:
            db.add(ModelRegistry(
                model_id=mid, model_name=mname, model_version=ver, domain=dom,
                dataset=dataset, supported_classes=classes, evaluation_metrics=metrics,
                model_file_path=mpath, status=status, limitations=lim,
            ))
    db.commit()
    return [
        {
            "model_id": r.model_id,
            "model_name": r.model_name,
            "model_version": r.model_version,
            "domain": r.domain,
            "dataset": r.dataset,
            "supported_classes": r.supported_classes,
            "evaluation_metrics": r.evaluation_metrics,
            "model_file_path": r.model_file_path,
            "status": r.status,
            "limitations": r.limitations,
        }
        for r in db.query(ModelRegistry).all()
    ]
