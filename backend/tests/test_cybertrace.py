"""Comprehensive pytest suite for CyberTrace AI."""

from __future__ import annotations

import io
import math
import os
import sys
import wave
import zipfile
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import database as db_mod
from app import main as app_main
from app.config import settings
from app.database import Base
from app.security.auth_security import safe_resolve_within, sanitize_filename
from app.workers import pipeline as worker_pipeline
from ml.accent.train import train_accent_models
from ml.synthetic_speech.pipeline import train_deepfake_models


def _make_wav(freq: float = 200.0, dur: float = 2.0) -> bytes:
    sr = 16000
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    sig = 0.3 * np.sin(2 * math.pi * freq * t)
    pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _make_apk() -> bytes:
    manifest = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.cybertrace.testapp">'
        '<uses-permission android:name="android.permission.INTERNET"/>'
        '<uses-permission android:name="android.permission.READ_SMS"/>'
        '<application android:debuggable="true">'
        '<activity android:name=".MainActivity"/>'
        '</application></manifest>'
    ).encode("utf-8")
    dex = b"dex\n035\x00" + b"https://c2.example.invalid/gate\n198.51.100.77\nSmsManager\nDexClassLoader\n"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("AndroidManifest.xml", manifest)
        zf.writestr("classes.dex", dex)
    return buf.getvalue()


def _make_jpeg_with_gps() -> bytes:
    img = Image.new("RGB", (256, 256), color=(30, 80, 140))
    exif = Image.Exif()
    # Tag 271 Make, 272 Model, 34853 GPSInfo IFD
    exif[271] = "CyberTraceTestCam"
    exif[272] = "ModelX"
    exif[34853] = {
        1: "N",
        2: (28.0, 36.0, 50.0),
        3: "E",
        4: (77.0, 12.0, 32.0),
    }
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp_root = tmp_path_factory.mktemp("cybertrace_test")
    settings.STORAGE_ROOT = tmp_root
    settings.ORIGINALS_DIR = tmp_root / "originals"
    settings.WORKING_DIR = tmp_root / "working"
    settings.REPORTS_DIR = tmp_root / "reports"
    settings.EXPORTS_DIR = tmp_root / "exports"
    settings.MODELS_DIR = tmp_root / "models"
    settings.ensure_directories()

    test_url = f"sqlite:///{(tmp_root / 'test.db').as_posix()}"
    eng = create_engine(test_url, connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _pragma(conn, _):
        c = conn.cursor()
        c.execute("PRAGMA foreign_keys=ON")
        c.close()

    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db_mod.engine = eng
    db_mod.SessionLocal = TestSession
    app_main.SessionLocal = TestSession
    worker_pipeline.SessionLocal = TestSession
    Base.metadata.create_all(bind=eng)

    with TestClient(app_main.app) as c:
        yield c


def test_path_traversal_and_auth_protection(client: TestClient, tmp_path):
    assert sanitize_filename("../../etc/passwd") == "passwd"
    with pytest.raises(ValueError):
        safe_resolve_within(tmp_path, "../escape.txt")

    # Unauthorized request rejected when AUTH_REQUIRED=true
    unauth = client.get("/api/cases")
    assert unauth.status_code == 401

    login = client.post("/api/auth/login", json={"username": "investigator", "password": "CyberTrace2026!"})
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_full_forensic_workflow(client: TestClient):
    token = client.post("/api/auth/login", json={"username": "investigator", "password": "CyberTrace2026!"}).json()["access_token"]
    hdrs = {"Authorization": f"Bearer {token}"}

    # 1. Create Case
    c_res = client.post("/api/cases", headers=hdrs, json={
        "title": "M.Tech Phishing & Deepfake Investigation",
        "description": "End-to-end multimodal verification",
        "category": "phishing",
        "priority": "high",
    })
    assert c_res.status_code == 201
    cid = c_res.json()["case_id"]

    # 2. Reject invalid extension
    bad = client.post("/api/evidence/upload", headers=hdrs, data={"case_id": cid}, files={"file": ("malware.bat", b"echo 1", "text/plain")})
    assert bad.status_code == 400

    # 3. Upload Audio, APK, Image
    ev_wav = client.post("/api/evidence/upload", headers=hdrs, data={"case_id": cid, "evidence_source": "WhatsApp export"}, files={"file": ("msg.wav", _make_wav(), "audio/wav")}).json()
    ev_apk = client.post("/api/evidence/upload", headers=hdrs, data={"case_id": cid, "evidence_source": "Seized Android"}, files={"file": ("app.apk", _make_apk(), "application/vnd.android.package-archive")}).json()
    ev_img = client.post("/api/evidence/upload", headers=hdrs, data={"case_id": cid, "evidence_source": "Photo attachment"}, files={"file": ("photo.jpg", _make_jpeg_with_gps(), "image/jpeg")}).json()

    assert len(ev_wav["sha256"]) == 64
    assert ev_wav["integrity_status"] == "VERIFIED"

    # 4. Run Audio, Accent (untrained fallback), Synthetic Speech (untrained fallback)
    assert client.post("/api/audio/analyze", headers=hdrs, json={"evidence_id": ev_wav["evidence_id"]}).status_code == 200
    aud = client.get(f"/api/audio/{ev_wav['evidence_id']}", headers=hdrs).json()["analysis"]
    assert aud["duration_sec"] > 1.5
    assert "GPS coordinates are not available" in aud["metadata"]["gps_status"]
    assert client.get(f"/api/audio/{ev_wav['evidence_id']}/export?fmt=csv", headers=hdrs).status_code == 200

    assert client.post("/api/accent/analyze", headers=hdrs, json={"evidence_id": ev_wav["evidence_id"]}).status_code == 200
    acc = client.get(f"/api/accent/{ev_wav['evidence_id']}", headers=hdrs).json()["analysis"]
    assert acc["model_status"] == "untrained_or_missing"

    assert client.post("/api/synthetic-speech/analyze", headers=hdrs, json={"evidence_id": ev_wav["evidence_id"]}).status_code == 200
    syn = client.get(f"/api/synthetic-speech/{ev_wav['evidence_id']}", headers=hdrs).json()["analysis"]
    assert "Inconclusive" in syn["prediction"]

    # 5. Run APK Static Analysis
    assert client.post("/api/apk/analyze", headers=hdrs, json={"evidence_id": ev_apk["evidence_id"]}).status_code == 200
    apk = client.get(f"/api/apk/{ev_apk['evidence_id']}", headers=hdrs).json()["analysis"]
    assert apk["package_name"] == "com.cybertrace.testapp"
    assert apk["risk_score"] > 0
    assert "198.51.100.77" in apk["indicators"]["ip_addresses"]

    # 6. Run Image Forensics & EXIF GPS Extraction
    assert client.post("/api/image/analyze", headers=hdrs, json={"evidence_id": ev_img["evidence_id"]}).status_code == 200
    img = client.get(f"/api/image/{ev_img['evidence_id']}", headers=hdrs).json()["analysis"]
    assert img["metadata"]["gps"]["latitude"] == pytest.approx(28.613889, abs=0.01)
    assert client.get(f"/api/evidence/{ev_img['evidence_id']}/artifact/ela", headers=hdrs).status_code == 200

    # 7. Network Intel + Correlation
    assert client.post("/api/network-intelligence", headers=hdrs, json={
        "provider": "manual_telecom_record",
        "observable_type": "ip",
        "observable_value": "198.51.100.77",
        "case_id": cid,
        "evidence_id": ev_wav["evidence_id"],
        "manual_isp": "Example Telecom",
    }).status_code == 200

    corr = client.get(f"/api/correlation?case_id={cid}", headers=hdrs).json()
    assert len(corr["direct_matches"]) >= 1

    # 8. Report Generation (PDF, JSON, CSV)
    for fmt in ("pdf", "json", "csv"):
        rpt = client.post("/api/reports", headers=hdrs, json={"case_id": cid, "report_type": "full_investigation", "format": fmt})
        assert rpt.status_code == 201
        dl = client.get(f"/api/reports/{rpt.json()['report_id']}/download", headers=hdrs)
        assert dl.status_code == 200 and len(dl.content) > 100

    # 9. Integrity Tamper Detection
    p = Path(ev_img["storage_path"])
    os.chmod(p, 0o644)
    p.write_bytes(b"corrupted")
    tamper = client.post(f"/api/evidence/{ev_img['evidence_id']}/verify", headers=hdrs).json()
    assert tamper["status"] == "MODIFIED"


def test_ml_training_and_inference_pipelines(tmp_path):
    # Verify real ML training scripts on a controlled synthetic audio folder
    ds_acc = tmp_path / "ds_accent"
    for cls, freq in (("indian_english", 180.0), ("british_english", 320.0)):
        d = ds_acc / cls
        d.mkdir(parents=True)
        for idx in range(6):
            (d / f"spk{idx}_sample.wav").write_bytes(_make_wav(freq=freq + idx * 5, dur=1.2))
    acc_meta = train_accent_models(ds_acc, tmp_path / "out_accent")
    assert acc_meta["status"] == "ready"
    assert "macro_f1" in acc_meta["evaluation_metrics"]

    ds_df = tmp_path / "ds_df"
    for cls, freq in (("bonafide", 170.0), ("spoof", 420.0)):
        d = ds_df / cls
        d.mkdir(parents=True)
        for idx in range(7):
            (d / f"u{idx}.wav").write_bytes(_make_wav(freq=freq + idx * 4, dur=1.2))
    df_meta = train_deepfake_models(ds_df, tmp_path / "out_df")
    assert df_meta["status"] == "ready"
    assert "eer" in df_meta["evaluation_metrics"]
