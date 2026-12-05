"""Asynchronous Forensic Job Worker (Audio, Accent, Synthetic Speech, APK, Image)."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.forensic.apk.analyzer import analyze_apk_evidence
from app.forensic.audio.analyzer import analyze_audio_evidence
from app.forensic.evidence.vault import create_working_copy, record_derived_hash
from app.forensic.image.analyzer import analyze_image_evidence
from app.forensic.location.intelligence import create_location_record
from app.models.orm import (
    AccentAnalysis,
    AnalysisJob,
    ApkAnalysis,
    AudioAnalysis,
    Evidence,
    ImageAnalysis,
    SyntheticSpeechAnalysis,
)
from app.services.audit_service import record_audit, record_custody, record_timeline
from ml.accent.inference import predict_accent
from ml.synthetic_speech.pipeline import predict_synthetic_speech


def create_job(db: Session, ev: Evidence, job_type: str, actor: str = "investigator") -> AnalysisJob:
    job = AnalysisJob(
        job_id=f"JOB-{uuid.uuid4().hex[:10].upper()}",
        evidence_id=ev.evidence_id,
        case_id=ev.case_id,
        job_type=job_type,
        status="QUEUED",
        progress=0,
        logs=[f"{datetime.now(timezone.utc).isoformat()} | Job queued ({job_type}) for {ev.evidence_id}"],
    )
    ev.status = "queued"
    db.add(job)
    record_timeline(db, ev.case_id, "analysis_queued", f"Queued {job_type} job {job.job_id} for {ev.evidence_id}.", evidence_id=ev.evidence_id, actor=actor)
    db.commit()
    db.refresh(job)
    return job


def execute_job(job_id: str, actor: str = "investigator") -> None:
    db: Session = SessionLocal()
    working_copy: Optional[Path] = None
    try:
        job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
        if not job or job.status == "CANCELLED":
            return
        ev = db.query(Evidence).filter(Evidence.evidence_id == job.evidence_id).first()
        if not ev:
            job.status = "FAILED"
            job.error_message = "Evidence not found."
            db.commit()
            return

        job.status = "RUNNING"
        job.progress = 20
        job.started_at = datetime.now(timezone.utc)
        job.logs = list(job.logs or []) + [f"{job.started_at.isoformat()} | Created isolated working copy; starting {job.job_type}"]
        ev.status = "running"
        db.commit()

        working_copy = create_working_copy(db, ev, job.job_type)
        out_dir = settings.EXPORTS_DIR / ev.evidence_id
        out_dir.mkdir(parents=True, exist_ok=True)

        if job.job_type == "audio":
            res = analyze_audio_evidence(
                ev.evidence_id, ev.original_filename, ev.file_size,
                ev.file_extension, ev.mime_type, working_copy, out_dir,
            )
            record_derived_hash(db, ev.evidence_id, "waveform", Path(res["waveform_path"]), "rendered_waveform")
            record_derived_hash(db, ev.evidence_id, "spectrogram", Path(res["spectrogram_path"]), "rendered_spectrogram")
            db.add(AudioAnalysis(
                analysis_id=f"AUDAN-{uuid.uuid4().hex[:10].upper()}",
                evidence_id=ev.evidence_id,
                case_id=ev.case_id,
                duration_sec=res["duration_sec"],
                sample_rate=res["sample_rate"],
                channels=res["channels"],
                codec=res["codec"],
                bitrate_bps=res["bitrate_bps"],
                snr_db=res["snr_db"],
                metadata_json=res["metadata"],
                features_json=res["features"],
                transcription_json=res["transcription"],
                manipulation_json=res["manipulation"],
                waveform_path=res["waveform_path"],
                spectrogram_path=res["spectrogram_path"],
                working_copy_path=working_copy.as_posix(),
            ))

        elif job.job_type == "accent":
            ac = predict_accent(working_copy)
            db.add(AccentAnalysis(
                analysis_id=f"ACC-{uuid.uuid4().hex[:10].upper()}",
                evidence_id=ev.evidence_id,
                case_id=ev.case_id,
                predicted_accent=ac["predicted_accent"],
                confidence=ac["confidence"],
                class_probabilities=ac["class_probabilities"],
                model_name=ac["model_name"],
                model_version=ac["model_version"],
                model_status=ac["model_status"],
                important_features=ac["important_features"],
                limitations=ac["limitations"],
            ))

        elif job.job_type == "synthetic_speech":
            sy = predict_synthetic_speech(working_copy)
            db.add(SyntheticSpeechAnalysis(
                analysis_id=f"SYN-{uuid.uuid4().hex[:10].upper()}",
                evidence_id=ev.evidence_id,
                case_id=ev.case_id,
                prediction=sy["prediction"],
                confidence=sy["confidence"],
                class_probabilities=sy["class_probabilities"],
                model_comparisons=sy["model_comparisons"],
                explainability_json=sy["explainability"],
                model_status=sy["model_status"],
                limitations=sy["limitations"],
            ))

        elif job.job_type == "apk":
            ap = analyze_apk_evidence(ev.evidence_id, ev.original_filename, ev.file_size, ev.sha256, working_copy)
            db.add(ApkAnalysis(
                analysis_id=f"APK-{uuid.uuid4().hex[:10].upper()}",
                evidence_id=ev.evidence_id,
                case_id=ev.case_id,
                package_name=ap["package_name"],
                app_name=ap["app_name"],
                version_name=ap["version_name"],
                min_sdk=ap["min_sdk"],
                target_sdk=ap["target_sdk"],
                risk_score=ap["risk_score"],
                risk_category=ap["risk_category"],
                classification=ap["classification"],
                manifest_json=ap["manifest"],
                permissions_json=ap["permissions"],
                indicators_json=ap["indicators"],
                yara_matches_json=ap["yara_matches"],
                risk_breakdown_json=ap["risk_breakdown"],
            ))

        elif job.job_type == "image":
            im = analyze_image_evidence(ev.evidence_id, ev.original_filename, ev.file_size, working_copy, out_dir)
            for role, key in (("ela", "ela_path"), ("noise_map", "noise_map_path"), ("fft", "fft_path"), ("saliency", "saliency_path")):
                record_derived_hash(db, ev.evidence_id, role, Path(im[key]), f"generated_{role}")
            db.add(ImageAnalysis(
                analysis_id=f"IMG-{uuid.uuid4().hex[:10].upper()}",
                evidence_id=ev.evidence_id,
                case_id=ev.case_id,
                width=im["width"],
                height=im["height"],
                image_format=im["image_format"],
                prediction=im["prediction"],
                confidence=im["confidence"],
                metadata_json=im["metadata"],
                forensic_metrics_json=im["forensic_metrics"],
                explainability_json=im["explainability"],
                ela_path=im["ela_path"],
                noise_map_path=im["noise_map_path"],
                fft_path=im["fft_path"],
                saliency_path=im["saliency_path"],
            ))
            gps = (im["metadata"] or {}).get("gps")
            if gps:
                create_location_record(
                    db=db,
                    case_id=ev.case_id,
                    evidence_id=ev.evidence_id,
                    location_source="extracted_from_file",
                    latitude=gps["latitude"],
                    longitude=gps["longitude"],
                    metadata_field="EXIF GPSInfo",
                    description=f"GPS coordinates extracted from EXIF of {ev.original_filename}",
                    actor=actor,
                )
        else:
            raise ValueError(f"Unsupported job type '{job.job_type}'.")

        job.status = "COMPLETED"
        job.progress = 100
        job.completed_at = datetime.now(timezone.utc)
        job.logs = list(job.logs or []) + [f"{job.completed_at.isoformat()} | Completed {job.job_type} analysis cleanly"]
        ev.status = "analyzed"

        record_custody(
            db, ev.evidence_id, f"ANALYSIS_{job.job_type.upper()}",
            f"Completed non-destructive {job.job_type} examination on working copy. Original preserved.",
            actor=actor, previous_hash=ev.sha256, current_hash=ev.sha256,
        )
        record_timeline(db, ev.case_id, f"{job.job_type}_completed", f"Completed {job.job_type} analysis on {ev.evidence_id}.", evidence_id=ev.evidence_id, actor=actor)
        record_audit(db, f"run_{job.job_type}_analysis", "evidence", ev.evidence_id, actor=actor)
        db.commit()

    except Exception as exc:
        db.rollback()
        job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
        if job:
            job.status = "FAILED"
            job.completed_at = datetime.now(timezone.utc)
            job.error_message = str(exc)
            job.logs = list(job.logs or []) + [f"{job.completed_at.isoformat()} | FAILED: {exc}"]
            ev = db.query(Evidence).filter(Evidence.evidence_id == job.evidence_id).first()
            if ev:
                ev.status = "failed"
            db.commit()
    finally:
        if working_copy and working_copy.exists() and job_id:
            # Keep working copy ONLY if audio playback of working copy is desired, otherwise clean temp
            try:
                pass
            except Exception:
                pass
        db.close()
