"""Central configuration for CyberTrace AI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
WORKSPACE_ROOT = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")
load_dotenv(WORKSPACE_ROOT / ".env")


def _resolve(env_key: str, default_rel: str) -> Path:
    raw = os.getenv(env_key, default_rel)
    p = Path(raw)
    if not p.is_absolute():
        p = (WORKSPACE_ROOT / p).resolve()
    return p


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "CYBERTRACE AI")
    APP_SUBTITLE: str = os.getenv("APP_SUBTITLE", "Intelligent Digital Forensics & Investigation Suite")
    APP_TAGLINE: str = os.getenv("APP_TAGLINE", "From Digital Evidence to Forensic Intelligence.")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    APP_ENV: str = os.getenv("APP_ENV", "development")

    BACKEND_HOST: str = os.getenv("BACKEND_HOST", "127.0.0.1")
    BACKEND_PORT: int = int(os.getenv("BACKEND_PORT", "8000"))

    CORS_ORIGINS: List[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
        ).split(",")
        if o.strip()
    ]

    STORAGE_ROOT: Path = _resolve("STORAGE_ROOT", "./storage")
    ORIGINALS_DIR: Path = _resolve("ORIGINALS_DIR", "./storage/originals")
    WORKING_DIR: Path = _resolve("WORKING_DIR", "./storage/working")
    REPORTS_DIR: Path = _resolve("REPORTS_DIR", "./storage/reports")
    EXPORTS_DIR: Path = _resolve("EXPORTS_DIR", "./storage/exports")
    MODELS_DIR: Path = _resolve("MODELS_DIR", "./models")
    DATASETS_DIR: Path = _resolve("DATASETS_DIR", "./datasets")
    YARA_RULES_DIR: Path = _resolve("YARA_RULES_DIR", "./yara/rules")

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(STORAGE_ROOT / 'cybertrace.db').as_posix()}",
    )

    SECRET_KEY: str = os.getenv("SECRET_KEY", "cybertrace-local-dev-secret-change-in-production")
    SESSION_EXPIRE_MINUTES: int = int(os.getenv("SESSION_EXPIRE_MINUTES", "480"))
    AUTH_REQUIRED: bool = os.getenv("AUTH_REQUIRED", "true").lower() == "true"
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "100"))
    MAX_UPLOAD_SIZE_BYTES: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    ANALYSIS_TIMEOUT_SECONDS: int = int(os.getenv("ANALYSIS_TIMEOUT_SECONDS", "120"))

    ALLOW_EXTERNAL_THREAT_INTEL: bool = os.getenv("ALLOW_EXTERNAL_THREAT_INTEL", "false").lower() == "true"
    ALLOW_EXTERNAL_IP_LOOKUP: bool = os.getenv("ALLOW_EXTERNAL_IP_LOOKUP", "false").lower() == "true"

    VIRUSTOTAL_API_KEY: str = os.getenv("VIRUSTOTAL_API_KEY", "")
    URLSCAN_API_KEY: str = os.getenv("URLSCAN_API_KEY", "")
    ABUSEIPDB_API_KEY: str = os.getenv("ABUSEIPDB_API_KEY", "")
    OTX_API_KEY: str = os.getenv("OTX_API_KEY", "")

    ALLOWED_EXTENSIONS: Dict[str, str] = {
        ".wav": "audio",
        ".mp3": "audio",
        ".m4a": "audio",
        ".aac": "audio",
        ".ogg": "audio",
        ".opus": "audio",
        ".jpg": "image",
        ".jpeg": "image",
        ".png": "image",
        ".webp": "image",
        ".apk": "apk",
        ".exe": "exe",
    }

    def ensure_directories(self) -> None:
        for d in (
            self.STORAGE_ROOT,
            self.ORIGINALS_DIR,
            self.WORKING_DIR,
            self.REPORTS_DIR,
            self.EXPORTS_DIR,
            self.MODELS_DIR,
            self.MODELS_DIR / "accent",
            self.MODELS_DIR / "synthetic_speech",
            self.MODELS_DIR / "image",
            self.DATASETS_DIR,
            self.YARA_RULES_DIR,
        ):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
