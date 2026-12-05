"""Security helpers: file signature validation, path traversal guard, hashing, and RBAC auth."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "evidence.bin").name
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    return (cleaned or "evidence.bin")[:180]


def safe_resolve_within(base_dir: Path, target_rel: str) -> Path:
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / target_rel).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise ValueError(f"Path traversal blocked: {target_rel}")
    return candidate


def compute_file_hashes(file_path: Path, chunk_size: int = 1024 * 1024) -> Dict[str, str]:
    sha256 = hashlib.sha256()
    sha512 = hashlib.sha512()
    sha1 = hashlib.sha1()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            sha256.update(chunk)
            sha512.update(chunk)
            sha1.update(chunk)
    return {
        "sha256": sha256.hexdigest(),
        "sha512": sha512.hexdigest(),
        "sha1": sha1.hexdigest(),
    }


def detect_file_signature(file_path: Path, extension: str = "") -> Tuple[str, str, bool]:
    """Validate actual magic bytes without executing the uploaded file."""
    with open(file_path, "rb") as f:
        header = f.read(64)

    ext = extension.lower()
    if not header:
        return ("Empty file", "application/x-empty", False)

    if header.startswith(b"MZ"):
        return ("Windows PE Executable (MZ)", "application/vnd.microsoft.portable-executable", ext == ".exe")
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("PNG Image", "image/png", ext == ".png")
    if header.startswith(b"\xff\xd8\xff"):
        return ("JPEG Image", "image/jpeg", ext in {".jpg", ".jpeg"})
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return ("WebP Image", "image/webp", ext == ".webp")
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return ("RIFF WAVE Audio", "audio/wav", ext == ".wav")
    if header.startswith(b"OggS"):
        with open(file_path, "rb") as f:
            head_block = f.read(512)
        if b"OpusHead" in head_block:
            return ("Ogg Opus Audio", "audio/opus", ext in {".opus", ".ogg"})
        return ("Ogg Container Audio", "audio/ogg", ext in {".ogg", ".opus"})
    if header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0):
        if len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xF6) == 0xF0 and ext == ".aac":
            return ("AAC ADTS Audio", "audio/aac", True)
        return ("MPEG / MP3 Audio", "audio/mpeg", ext in {".mp3", ".aac"})
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12].decode("ascii", errors="ignore")
        return (f"MP4/M4A Audio ({brand})", "audio/mp4", ext in {".m4a", ".aac"})
    if header.startswith(b"PK\x03\x04"):
        is_apk = False
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                names = set(zf.namelist()[:200])
                if "AndroidManifest.xml" in names or any(n.endswith(".dex") for n in names):
                    is_apk = True
        except Exception:
            pass
        if is_apk:
            return ("Android Application Package (APK)", "application/vnd.android.package-archive", ext == ".apk")
        return ("ZIP Archive (Invalid APK structure)", "application/zip", False)
    if header.startswith(b"\x7fELF"):
        return ("ELF Binary (Unsupported)", "application/x-elf", False)

    return ("Unknown / Unrecognized Binary", "application/octet-stream", False)


def set_file_readonly(file_path: Path) -> None:
    try:
        os.chmod(file_path, 0o444)
    except Exception:
        pass


def hash_password(password: str, salt: Optional[str] = None) -> str:
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt.encode("utf-8"), 150_000).hex()
    return f"pbkdf2_sha256${actual_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, _ = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        return hmac.compare_digest(hash_password(password, salt), stored_hash)
    except Exception:
        return False


def create_access_token(username: str, role: str = "investigator") -> str:
    payload = {
        "sub": username,
        "role": role,
        "exp": int(time.time()) + settings.SESSION_EXPIRE_MINUTES * 60,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(settings.SECRET_KEY.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Verify Bearer token when AUTH_REQUIRED is enabled; allow local investigator fallback when disabled."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if payload:
            return {"username": payload["sub"], "role": payload.get("role", "investigator")}
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")

    # Also allow ?token= for browser audio/image media tags and report downloads
    q_token = request.query_params.get("token")
    if q_token:
        payload = decode_access_token(q_token)
        if payload:
            return {"username": payload["sub"], "role": payload.get("role", "investigator")}
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")

    if settings.AUTH_REQUIRED:
        raise HTTPException(status_code=401, detail="Authentication required. Please log in to CyberTrace AI.")
    return {"username": "investigator", "role": "admin"}
