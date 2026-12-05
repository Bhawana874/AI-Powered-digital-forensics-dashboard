"""Image Forensics, EXIF/GPS Extraction, ELA, Noise/FFT/Edge & Deepfake Pipeline."""

from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import ExifTags, Image

from ml.image.pipeline import predict_image_authenticity


def _dms_to_decimal(dms: Any, ref: str) -> Optional[float]:
    try:
        vals = [float(x) for x in dms]
        if len(vals) != 3:
            return None
        dec = vals[0] + vals[1] / 60.0 + vals[2] / 3600.0
        if str(ref).upper() in {"S", "W"}:
            dec = -dec
        return round(dec, 6)
    except Exception:
        return None


def _extract_exif_and_gps(pil_img: Image.Image) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    exif_out: Dict[str, Any] = {}
    gps_coords: Optional[Dict[str, Any]] = None
    try:
        raw = pil_img.getexif()
        if raw:
            for tid, val in raw.items():
                name = ExifTags.TAGS.get(tid, f"Tag_{tid}")
                exif_out[name] = f"<bytes:{len(val)}>" if isinstance(val, bytes) else str(val)[:250]
            if hasattr(raw, "get_ifd"):
                gps_ifd = raw.get_ifd(0x8825)
                if gps_ifd:
                    gps_tags = {ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()}
                    exif_out["GPSInfo"] = {k: str(v)[:120] for k, v in gps_tags.items()}
                    lat = _dms_to_decimal(gps_tags.get("GPSLatitude"), gps_tags.get("GPSLatitudeRef", "N"))
                    lon = _dms_to_decimal(gps_tags.get("GPSLongitude"), gps_tags.get("GPSLongitudeRef", "E"))
                    if lat is not None and lon is not None and not (math.isnan(lat) or math.isnan(lon)):
                        gps_coords = {
                            "latitude": lat,
                            "longitude": lon,
                            "coordinate_reference": "WGS84 (EXIF GPS IFD)",
                            "metadata_source": "Image EXIF GPSInfo",
                        }
    except Exception:
        pass
    return exif_out, gps_coords


def analyze_image_evidence(
    evidence_id: str,
    original_filename: str,
    file_size: int,
    working_path: Path,
    out_dir: Path,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(working_path) as pil:
        width, height = pil.size
        img_format = pil.format or working_path.suffix.lstrip(".").upper()
        color_mode = pil.mode
        exif_dict, gps_coords = _extract_exif_and_gps(pil)
        rgb = pil.convert("RGB")

    # 1. Error Level Analysis (ELA) — exploratory
    ela_buf = io.BytesIO()
    rgb.save(ela_buf, format="JPEG", quality=90)
    ela_buf.seek(0)
    resaved = Image.open(ela_buf).convert("RGB")

    orig_arr = np.asarray(rgb, dtype=np.int16)
    diff_arr = np.abs(orig_arr - np.asarray(resaved, dtype=np.int16))
    ela_mean = round(float(np.mean(diff_arr)), 4)
    ela_std = round(float(np.std(diff_arr)), 4)
    ela_max = int(np.max(diff_arr))
    scale = min(18.0, 255.0 / max(ela_max, 1))
    ela_vis = np.clip(diff_arr * scale, 0, 255).astype(np.uint8)
    ela_path = out_dir / f"{evidence_id}_ela.png"
    Image.fromarray(ela_vis).save(ela_path)

    # 2. Noise Residual & Edge Analysis
    bgr = cv2.cvtColor(np.asarray(rgb, dtype=np.uint8), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    residual = np.abs(gray - cv2.GaussianBlur(gray, (5, 5), 0))
    noise_mean = round(float(np.mean(residual)), 4)

    bh, bw = max(16, height // 8), max(16, width // 8)
    bvars = [
        float(np.var(residual[y0 : y0 + bh, x0 : x0 + bw]))
        for y0 in range(0, height - bh + 1, bh)
        for x0 in range(0, width - bw + 1, bw)
    ]
    noise_ratio = round(float(np.max(bvars) / (np.median(bvars) + 1e-4)), 2) if bvars else 1.0

    noise_norm = cv2.normalize(residual, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    noise_map = cv2.applyColorMap(noise_norm, cv2.COLORMAP_INFERNO)
    noise_path = out_dir / f"{evidence_id}_noise_map.png"
    cv2.imwrite(str(noise_path), noise_map)

    # 3. 2D FFT Spectrum
    mag = np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(gray))))
    fft_vis = cv2.applyColorMap(cv2.normalize(mag, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8), cv2.COLORMAP_VIRIDIS)
    fft_path = out_dir / f"{evidence_id}_fft_spectrum.png"
    cv2.imwrite(str(fft_path), fft_vis)

    # 4. Spatial Gradient Saliency / Edge Map (Explainability overlay)
    edges = cv2.Canny(gray.astype(np.uint8), 80, 180)
    sal_blend = cv2.addWeighted(bgr, 0.65, cv2.applyColorMap(edges, cv2.COLORMAP_JET), 0.35, 0)
    saliency_path = out_dir / f"{evidence_id}_saliency.png"
    cv2.imwrite(str(saliency_path), sal_blend)

    # Color histogram summary (16 bins per channel for Recharts)
    arr_u8 = np.asarray(rgb, dtype=np.uint8)
    hist_bins = []
    for b in range(16):
        lo, hi = b * 16, (b + 1) * 16
        hist_bins.append({
            "bin": f"{lo}-{hi - 1}",
            "r": int(np.sum((arr_u8[:, :, 0] >= lo) & (arr_u8[:, :, 0] < hi))),
            "g": int(np.sum((arr_u8[:, :, 1] >= lo) & (arr_u8[:, :, 1] < hi))),
            "b": int(np.sum((arr_u8[:, :, 2] >= lo) & (arr_u8[:, :, 2] < hi))),
        })

    # 5. Deepfake Classifier Inference (honest status when weights missing)
    ai_res = predict_image_authenticity(working_path)

    unavailable_meta: List[str] = []
    if not exif_dict:
        unavailable_meta.append("EXIF metadata absent (common on messaging/social media platforms; absence alone does NOT prove manipulation).")
    if gps_coords is None:
        unavailable_meta.append("No embedded GPS metadata found in image EXIF.")

    return {
        "width": width,
        "height": height,
        "image_format": img_format,
        "color_mode": color_mode,
        "prediction": ai_res["prediction"],
        "confidence": ai_res["confidence"],
        "metadata": {
            "filename": original_filename,
            "file_size": file_size,
            "exif": exif_dict,
            "camera_make": exif_dict.get("Make"),
            "camera_model": exif_dict.get("Model"),
            "software": exif_dict.get("Software"),
            "datetime_original": exif_dict.get("DateTimeOriginal") or exif_dict.get("DateTime"),
            "orientation": exif_dict.get("Orientation"),
            "gps": gps_coords,
            "unavailable_fields": unavailable_meta,
        },
        "forensic_metrics": {
            "ela_mean": ela_mean,
            "ela_std": ela_std,
            "ela_max": ela_max,
            "ela_disclaimer": "ELA is an exploratory visual technique and NOT conclusive proof of manipulation.",
            "noise_residual_mean": noise_mean,
            "noise_block_variance_ratio": noise_ratio,
            "histogram": hist_bins,
        },
        "explainability": {
            "model_name": ai_res["model_name"],
            "model_version": ai_res["model_version"],
            "model_status": ai_res["model_status"],
            "class_probabilities": ai_res["class_probabilities"],
            "features": ai_res["features"],
            "limitations": ai_res["limitations"],
        },
        "ela_path": ela_path.as_posix(),
        "noise_map_path": noise_path.as_posix(),
        "fft_path": fft_path.as_posix(),
        "saliency_path": saliency_path.as_posix(),
    }
