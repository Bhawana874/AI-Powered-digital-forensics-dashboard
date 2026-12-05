# CYBERTRACE AI

**Intelligent Digital Forensics & Investigation Suite**  
*From Digital Evidence to Forensic Intelligence.*

---

## Overview

**CyberTrace AI** is a locally deployed, research-grade digital forensics platform integrating:
1. **WhatsApp Voice-Message & Digital Audio Forensics** (Metadata, Waveform/Mel Spectrogram, MFCC/LFCC, Whisper ASR, Accent Classification, Synthetic Speech Detection, Manipulation Flags, Location & Service-Provider Intelligence)
2. **Android APK Static Malware Analysis** (Manifest, Permission Taxonomy, Components, API/URL/IP Indicators, Defensive YARA Rules, Transparent 0–100 Risk Assessment — strictly static, never executed)
3. **Image Forensics & Deepfake Detection** (EXIF/GPS extraction + Leaflet map, Error Level Analysis, Noise Residual, 2D FFT, Saliency, RGB Histogram, Deepfake Classifier Pipeline)
4. **Multimodal Evidence Correlation Engine (NetworkX)**, **Forensic Timeline**, **AI Explainability Center**, **Threat Intelligence**, **Audit Logs**, and **16-Section ReportLab PDF Forensic Reports**.

---

## Localhost Deployment (Windows 10/11)

- **Frontend:** `http://localhost:5173`
- **Backend API:** `http://localhost:8000`
- **Swagger OpenAPI Docs:** `http://localhost:8000/docs`
- **Default Investigator Credentials:** `investigator` / `CyberTrace2026!`

### One-Click Startup
Double-click or run from PowerShell/CMD:
```bat
start_cybertrace.bat
```

### Manual Startup
1. **Initialize Database:**
   ```powershell
   backend\.venv\Scripts\python.exe scripts\init_db.py
   ```
2. **Start Backend:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Start Frontend:**
   ```powershell
   cd frontend
   npm.cmd run dev -- --host 127.0.0.1 --port 5173
   ```

---

## Prerequisites & Setup

- **Python 3.11+** (verified on Python `3.13.2`)
- **Node.js 20+ LTS & npm** (verified on Node `v22.14.0`)
- **Optional CLI Tools:** `ffmpeg` / `ffprobe` (for compressed audio decoding & Whisper), `exiftool` (extended metadata)

### Backend Setup
```powershell
cd backend
python -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Frontend Setup
```powershell
cd frontend
npm.cmd install
npm.cmd run build
```

### ML Model & Dataset Setup
See [backend/ml/README.md](backend/ml/README.md) for offline training scripts and dataset directory structures (`ASVspoof`, `WaveFake`, `FoR`, `CommonVoice`, `GenImage`, `CIFAKE`). Trained models are saved under `models/`. When weights are absent, CyberTrace AI explicitly reports `untrained_or_missing` / `Inconclusive` and never fabricates AI scores.

---

## Automated Testing

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_cybertrace.py -v
```

---

## Forensic Limitations & Safeguards

- Uploaded `APK` and `EXE` files are **never executed**.
- Original evidence files are preserved read-only in `storage/originals/` and never modified during processing.
- SHA-256 hashes verify file integrity relative to upload, not source authenticity.
- Accent classification never proves speaker identity, city, nationality, or GPS coordinates.
- GPS coordinates are never fabricated when absent from metadata.
- External threat intelligence (`VirusTotal`, `URLScan`, `AbuseIPDB`, `OTX`) is disabled by default unless API keys are configured in `.env` and explicitly confirmed by the investigator.
