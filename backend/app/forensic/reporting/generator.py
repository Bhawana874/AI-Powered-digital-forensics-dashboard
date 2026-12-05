"""Forensic Report Generation Module (16-Section ReportLab PDF, JSON, CSV)."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image as RLImage
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.config import settings
from app.forensic.correlation.engine import compute_case_correlation
from app.models.orm import (
    AccentAnalysis,
    ApkAnalysis,
    AudioAnalysis,
    Case,
    ChainOfCustody,
    Evidence,
    ForensicReport,
    ImageAnalysis,
    InvestigatorNote,
    LocationRecord,
    ModelRegistry,
    NetworkIntelligence,
    SyntheticSpeechAnalysis,
    TimelineEvent,
)
from app.services.audit_service import record_audit, record_timeline


LIMITATIONS_LIST = [
    "Automated AI predictions and heuristic scores are investigative aids, NOT conclusive forensic or legal proof.",
    "SHA-256 hashes establish file integrity relative to vault ingestion, not the truthfulness or origin of the file.",
    "WhatsApp-compatible audio parameters (e.g., Ogg/Opus) do not prove a file originated from WhatsApp.",
    "Accent classification must never be used to prove speaker identity, city, nationality, or GPS coordinates.",
    "Error Level Analysis (ELA) is an exploratory technique and not standalone proof of image manipulation.",
    "Do not automatically infer legal conclusions or guilt from correlation matches or uncalibrated scores.",
]


def _collect_payload(
    db: Session,
    case: Case,
    report_id: str,
    report_type: str,
    generated_by: str,
    investigator_conclusion: str,
    evidence_id: Optional[str] = None,
) -> Dict[str, Any]:
    ev_q = db.query(Evidence).filter(Evidence.case_id == case.case_id)
    if evidence_id:
        ev_q = ev_q.filter(Evidence.evidence_id == evidence_id)
    evidences = ev_q.all()
    ev_ids = [e.evidence_id for e in evidences]

    custody = db.query(ChainOfCustody).filter(ChainOfCustody.evidence_id.in_(ev_ids) if ev_ids else False).order_by(ChainOfCustody.timestamp.asc()).all()
    audios = db.query(AudioAnalysis).filter(AudioAnalysis.case_id == case.case_id).all()
    accents = db.query(AccentAnalysis).filter(AccentAnalysis.case_id == case.case_id).all()
    synths = db.query(SyntheticSpeechAnalysis).filter(SyntheticSpeechAnalysis.case_id == case.case_id).all()
    apks = db.query(ApkAnalysis).filter(ApkAnalysis.case_id == case.case_id).all()
    images = db.query(ImageAnalysis).filter(ImageAnalysis.case_id == case.case_id).all()
    locs = db.query(LocationRecord).filter(LocationRecord.case_id == case.case_id).all()
    nets = db.query(NetworkIntelligence).filter(NetworkIntelligence.case_id == case.case_id).all()
    notes = db.query(InvestigatorNote).filter(InvestigatorNote.case_id == case.case_id).all()
    timeline = db.query(TimelineEvent).filter(TimelineEvent.case_id == case.case_id).order_by(TimelineEvent.timestamp.asc()).all()
    models = db.query(ModelRegistry).all()
    correlation = compute_case_correlation(db, case.case_id)

    return {
        "report_id": report_id,
        "report_type": report_type,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "case": {
            "case_id": case.case_id,
            "title": case.title,
            "description": case.description,
            "category": case.category,
            "status": case.status,
            "priority": case.priority,
            "investigator": case.investigator,
            "created_at": case.created_at.isoformat() if case.created_at else None,
        },
        "investigator_info": {
            "generated_by": generated_by,
            "lead_investigator": case.investigator,
        },
        "scope": f"Examination of {len(evidences)} digital evidence item(s) under {report_type}.",
        "evidence": [
            {
                "evidence_id": e.evidence_id,
                "filename": e.original_filename,
                "file_type": e.file_type,
                "file_size": e.file_size,
                "sha256": e.sha256,
                "integrity_status": e.integrity_status,
                "detected_signature": e.detected_signature,
                "evidence_source": e.evidence_source,
            }
            for e in evidences
        ],
        "models_and_tools": [
            {"model_id": m.model_id, "name": m.model_name, "version": m.model_version, "status": m.status}
            for m in models
        ],
        "audio_results": [
            {
                "evidence_id": a.evidence_id,
                "duration_sec": a.duration_sec,
                "sample_rate": a.sample_rate,
                "codec": a.codec,
                "snr_db": a.snr_db,
                "metadata": a.metadata_json,
                "manipulation": a.manipulation_json,
                "waveform_path": a.waveform_path,
                "spectrogram_path": a.spectrogram_path,
            }
            for a in audios
        ],
        "accent_results": [
            {
                "evidence_id": ac.evidence_id,
                "predicted_accent": ac.predicted_accent,
                "confidence": ac.confidence,
                "model_status": ac.model_status,
                "limitations": ac.limitations,
            }
            for ac in accents
        ],
        "synthetic_speech_results": [
            {
                "evidence_id": s.evidence_id,
                "prediction": s.prediction,
                "confidence": s.confidence,
                "model_status": s.model_status,
                "limitations": s.limitations,
            }
            for s in synths
        ],
        "apk_results": [
            {
                "evidence_id": ap.evidence_id,
                "package_name": ap.package_name,
                "risk_score": ap.risk_score,
                "risk_category": ap.risk_category,
                "classification": ap.classification,
                "permissions_count": (ap.permissions_json or {}).get("total", 0),
                "yara_matches": ap.yara_matches_json,
                "risk_breakdown": ap.risk_breakdown_json,
            }
            for ap in apks
        ],
        "image_results": [
            {
                "evidence_id": im.evidence_id,
                "dimensions": f"{im.width}x{im.height}",
                "prediction": im.prediction,
                "confidence": im.confidence,
                "metrics": im.forensic_metrics_json,
                "ela_path": im.ela_path,
            }
            for im in images
        ],
        "location_records": [
            {
                "evidence_id": l.evidence_id,
                "latitude": l.latitude,
                "longitude": l.longitude,
                "source": l.location_source,
                "description": l.description,
            }
            for l in locs
        ],
        "network_intelligence": [
            {
                "provider": n.provider,
                "observable": n.observable_value,
                "asn": n.asn,
                "isp_org": n.isp_org,
                "country": n.country,
                "status": n.status,
            }
            for n in nets
        ],
        "correlation": correlation,
        "timeline": [
            {
                "timestamp": t.timestamp.isoformat() if t.timestamp else None,
                "source": t.timestamp_source,
                "event_type": t.event_type,
                "description": t.description,
            }
            for t in timeline
        ],
        "chain_of_custody": [
            {
                "event_id": c.event_id,
                "evidence_id": c.evidence_id,
                "action": c.action,
                "timestamp": c.timestamp.isoformat() if c.timestamp else None,
                "actor": c.actor,
                "verification_status": c.verification_status,
            }
            for c in custody
        ],
        "investigator_notes": [
            {"author": n.author, "category": n.category, "content": n.content}
            for n in notes
        ],
        "limitations": LIMITATIONS_LIST,
        "conclusion": investigator_conclusion or "Automated observations documented above require qualified investigator interpretation; no legal conclusion is automatically asserted.",
    }


def _render_pdf(p: Dict[str, Any], out_path: Path) -> None:
    doc = SimpleDocTemplate(str(out_path), pagesize=letter, leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("CTTitle", parent=styles["Title"], fontSize=20, textColor=colors.HexColor("#0f172a"))
    sub_s = ParagraphStyle("CTSub", parent=styles["Normal"], fontSize=11, textColor=colors.HexColor("#0284c7"))
    h2_s = ParagraphStyle("CTH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#0f172a"), spaceBefore=10, spaceAfter=4)
    body_s = ParagraphStyle("CTBody", parent=styles["Normal"], fontSize=9, leading=12.5)

    story: List[Any] = []
    # 1. Cover page
    story.append(Spacer(1, 70))
    story.append(Paragraph(f"{settings.APP_NAME}", title_s))
    story.append(Paragraph(f"{settings.APP_SUBTITLE}", sub_s))
    story.append(Paragraph(f"<i>{settings.APP_TAGLINE}</i>", body_s))
    story.append(Spacer(1, 24))
    story.append(Paragraph(f"<b>Report Type:</b> {p['report_type'].replace('_', ' ').title()}", body_s))
    story.append(Paragraph(f"<b>Report ID:</b> {p['report_id']}", body_s))
    story.append(Paragraph(f"<b>Case ID:</b> {p['case']['case_id']} — {p['case']['title']}", body_s))
    story.append(Paragraph(f"<b>Generated (UTC):</b> {p['generated_at_utc']}", body_s))
    story.append(Paragraph(f"<b>Prepared By:</b> {p['investigator_info']['generated_by']}", body_s))
    story.append(PageBreak())

    # 2-4. Case, Investigator & Scope
    story.append(Paragraph("2. Case & Investigator Information", h2_s))
    story.append(Paragraph(f"Case ID: {p['case']['case_id']} | Category: {p['case']['category']} | Priority: {p['case']['priority']} | Status: {p['case']['status']}", body_s))
    story.append(Paragraph(f"Lead Investigator: {p['case']['investigator']} | Description: {p['case']['description'] or 'N/A'}", body_s))
    story.append(Paragraph("3. Scope of Examination", h2_s))
    story.append(Paragraph(p["scope"], body_s))

    # 5-6. Evidence Details & SHA-256
    story.append(Paragraph("4 & 5. Evidence Inventory, Integrity & SHA-256 Hashes", h2_s))
    if p["evidence"]:
        rows = [["ID", "Filename", "Type", "Integrity", "SHA-256 (prefix)"]]
        for e in p["evidence"]:
            rows.append([e["evidence_id"], e["filename"][:26], e["file_type"], e["integrity_status"], e["sha256"][:26] + "..."])
        tbl = Table(rows, colWidths=[85, 145, 55, 70, 165])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ]))
        story.append(tbl)
    else:
        story.append(Paragraph("No evidence items attached.", body_s))

    # 7-8. Methodology & Models
    story.append(Paragraph("6 & 7. Examination Methodology & Model Registry", h2_s))
    story.append(Paragraph("All examinations execute on isolated working copies; original evidence remains read-only and unaltered. APK/EXE binaries are inspected statically without execution.", body_s))
    for m in p["models_and_tools"]:
        story.append(Paragraph(f"• {m['name']} (v{m['version']}) — Status: {m['status']}", body_s))

    # 9-12. Analysis Results, Visualizations, AI Confidence & Findings
    story.append(Paragraph("8–11. Analysis Results, Visualizations & AI Predictions", h2_s))
    for a in p["audio_results"]:
        story.append(Paragraph(f"<b>Audio {a['evidence_id']}</b>: duration={a['duration_sec']}s, sr={a['sample_rate']}Hz, codec={a['codec']}, SNR={a['snr_db']}dB", body_s))
        for img_p in (a.get("waveform_path"), a.get("spectrogram_path")):
            if img_p and Path(img_p).exists():
                story.append(RLImage(img_p, width=440, height=130))
    for ac in p["accent_results"]:
        story.append(Paragraph(f"<b>Accent Analysis ({ac['evidence_id']})</b>: {ac['predicted_accent']} (conf={ac['confidence']}, status={ac['model_status']})", body_s))
    for sy in p["synthetic_speech_results"]:
        story.append(Paragraph(f"<b>Synthetic Speech ({sy['evidence_id']})</b>: {sy['prediction']} (conf={sy['confidence']}, status={sy['model_status']})", body_s))
    for ap in p["apk_results"]:
        story.append(Paragraph(f"<b>APK Static Analysis ({ap['evidence_id']})</b>: pkg={ap['package_name']}, risk={ap['risk_score']}/100 ({ap['risk_category']}), class={ap['classification']}", body_s))
    for im in p["image_results"]:
        story.append(Paragraph(f"<b>Image Forensics ({im['evidence_id']})</b>: {im['dimensions']}, prediction={im['prediction']} (conf={im['confidence']})", body_s))
        if im.get("ela_path") and Path(im["ela_path"]).exists():
            story.append(RLImage(im["ela_path"], width=220, height=150))

    # Correlation
    story.append(Paragraph("12. Multimodal Evidence Correlation", h2_s))
    for dm in p["correlation"].get("direct_matches", []):
        story.append(Paragraph(f"• Direct Match: {dm['explanation']}", body_s))
    if not p["correlation"].get("direct_matches"):
        story.append(Paragraph("No direct multi-evidence indicator overlaps observed.", body_s))

    # 13. Limitations
    story.append(Paragraph("13. Limitations & Scientific Caveats", h2_s))
    for lim in p["limitations"]:
        story.append(Paragraph(f"• {lim}", body_s))

    # 14. Investigator Notes & 15. Chain of Custody & 16. Conclusion
    story.append(Paragraph("14. Investigator Notes", h2_s))
    for n in p["investigator_notes"]:
        story.append(Paragraph(f"[{n['author']} - {n['category']}] {n['content']}", body_s))
    story.append(Paragraph("15. Chain of Custody Summary", h2_s))
    for c in p["chain_of_custody"][:20]:
        story.append(Paragraph(f"• [{c['timestamp']}] {c['evidence_id']} — {c['action']} ({c['verification_status']}) by {c['actor']}", body_s))
    story.append(Paragraph("16. Conclusion (Automated Observations vs Investigator Interpretation)", h2_s))
    story.append(Paragraph(p["conclusion"], body_s))

    doc.build(story)


def generate_report(
    db: Session,
    case: Case,
    report_type: str,
    fmt: str,
    generated_by: str = "investigator",
    investigator_conclusion: str = "",
    evidence_id: Optional[str] = None,
) -> ForensicReport:
    report_id = f"CT-RPT-{uuid.uuid4().hex[:10].upper()}"
    payload = _collect_payload(db, case, report_id, report_type, generated_by, investigator_conclusion, evidence_id)

    out_dir = settings.REPORTS_DIR / case.case_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{report_id}_{report_type}.{fmt}"

    if fmt == "json":
        out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    elif fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["section", "evidence_id", "metric_or_field", "value", "notes"])
        for e in payload["evidence"]:
            w.writerow(["evidence", e["evidence_id"], e["filename"], e["sha256"], e["integrity_status"]])
        for ap in payload["apk_results"]:
            w.writerow(["apk", ap["evidence_id"], ap["package_name"], f"{ap['risk_score']}/100", ap["classification"]])
        for im in payload["image_results"]:
            w.writerow(["image", im["evidence_id"], im["dimensions"], im["prediction"], im["confidence"]])
        out_path.write_text(buf.getvalue(), encoding="utf-8")
    elif fmt == "pdf":
        _render_pdf(payload, out_path)
    else:
        raise ValueError(f"Unsupported report format '{fmt}'.")

    rec = ForensicReport(
        report_id=report_id,
        case_id=case.case_id,
        evidence_id=evidence_id,
        report_type=report_type,
        format=fmt,
        title=f"{case.case_id} — {report_type.replace('_', ' ').title()}",
        file_path=out_path.as_posix(),
        generated_by=generated_by,
        investigator_conclusion=investigator_conclusion,
    )
    db.add(rec)
    record_timeline(db, case.case_id, "report_generated", f"Generated {fmt.upper()} report {report_id} ({report_type}).", evidence_id=evidence_id, actor=generated_by)
    record_audit(db, "generate_report", "report", report_id, actor=generated_by, details={"format": fmt, "type": report_type})
    db.commit()
    db.refresh(rec)
    return rec
