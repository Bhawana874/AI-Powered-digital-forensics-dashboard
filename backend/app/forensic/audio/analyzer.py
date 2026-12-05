"""WhatsApp Voice Note & Digital Audio Forensic Analysis Pipeline."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import librosa
import matplotlib
import numpy as np
import soundfile as sf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ml.accent.features import compute_lfcc

try:
    import mutagen
except ImportError:
    mutagen = None


def _run_ffprobe(file_path: Path) -> Optional[Dict[str, Any]]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(file_path)],
            capture_output=True,
            text=True,
            timeout=15,
            shell=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout)
    except Exception:
        pass
    return None


def _load_audio_signal(working_path: Path) -> Tuple[np.ndarray, int, Dict[str, Any]]:
    ext = working_path.suffix.lower()
    try:
        info = sf.info(str(working_path))
        data, sr = sf.read(str(working_path), dtype="float32", always_2d=True)
        mono = np.mean(data, axis=1)
        return mono, int(sr), {
            "sample_rate": int(info.samplerate),
            "channels": int(info.channels),
            "duration_sec": round(float(info.duration), 4),
            "sf_format": info.format,
            "sf_subtype": info.subtype,
            "bit_depth": 16 if "16" in str(info.subtype) else (24 if "24" in str(info.subtype) else None),
            "decoder": f"soundfile-{sf.__version__}",
        }
    except Exception:
        pass

    if ext == ".wav":
        with wave.open(str(working_path), "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        dtype = np.int16 if sw == 2 else np.int8
        arr = np.frombuffer(raw, dtype=dtype).astype(np.float32) / float(2 ** (8 * sw - 1))
        if ch > 1:
            arr = arr.reshape(-1, ch).mean(axis=1)
        return arr, sr, {
            "sample_rate": sr,
            "channels": ch,
            "duration_sec": round(n_frames / float(sr), 4) if sr else 0.0,
            "bit_depth": sw * 8,
            "decoder": "python-wave",
        }

    y, sr = librosa.load(str(working_path), sr=None, mono=True)
    return y.astype(np.float32), int(sr), {
        "sample_rate": int(sr),
        "channels": 1,
        "duration_sec": round(len(y) / float(sr), 4) if sr else 0.0,
        "bit_depth": None,
        "decoder": f"librosa-{librosa.__version__}",
    }


def analyze_audio_evidence(
    evidence_id: str,
    original_filename: str,
    file_size: int,
    file_extension: str,
    mime_type: str,
    working_path: Path,
    out_dir: Path,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ffprobe_data = _run_ffprobe(working_path)

    explicit_tags: Dict[str, Any] = {}
    mutagen_info: Dict[str, Any] = {}
    if mutagen is not None:
        try:
            mf = mutagen.File(str(working_path))
            if mf is not None:
                if getattr(mf, "tags", None):
                    for k, v in mf.tags.items():
                        explicit_tags[str(k)] = str(v)[:250]
                if getattr(mf, "info", None):
                    for attr in ("length", "bitrate", "sample_rate", "channels", "bits_per_sample", "codec"):
                        val = getattr(mf.info, attr, None)
                        if val is not None:
                            mutagen_info[attr] = val
        except Exception:
            pass

    codec = None
    bitrate_bps = None
    if ffprobe_data:
        fmt = ffprobe_data.get("format", {})
        for k, v in (fmt.get("tags") or {}).items():
            explicit_tags[f"ffprobe:{k}"] = v
        streams = ffprobe_data.get("streams", [])
        if streams:
            codec = streams[0].get("codec_name")
            bitrate_bps = fmt.get("bit_rate") or streams[0].get("bit_rate")

    y, sr, tech = _load_audio_signal(working_path)
    if len(y) < 128:
        raise ValueError("Audio stream too short for acoustic forensic analysis.")

    duration_sec = float(len(y)) / float(sr) if sr > 0 else 0.0
    if bitrate_bps is None:
        bitrate_bps = mutagen_info.get("bitrate") or (int((file_size * 8) / duration_sec) if duration_sec > 0 else None)
    else:
        bitrate_bps = int(bitrate_bps)

    codec = codec or mutagen_info.get("codec") or tech.get("sf_subtype") or file_extension.lstrip(".")

    # Embedded GPS check in audio tags (explicit only — never fabricated)
    gps_found = None
    for k, v in explicit_tags.items():
        if any(g in k.lower() for g in ("gps", "location", "xyz", "lat")):
            gps_found = {k: v}

    unavailable_metadata: List[str] = []
    if not explicit_tags:
        unavailable_metadata.append("Container metadata tags (absent)")
    if ffprobe_data is None:
        unavailable_metadata.append("FFprobe stream inspection (FFprobe not installed on host)")
    if gps_found is None:
        unavailable_metadata.append("GPS coordinates are not available in the supplied audio evidence.")

    # Resample in-memory copy to 16 kHz for feature consistency
    y16 = librosa.resample(y, orig_sr=sr, target_sr=16000) if sr != 16000 else y
    sr16 = 16000
    hop = 256
    n_fft = 512

    mfcc = librosa.feature.mfcc(y=y16, sr=sr16, n_mfcc=20, n_fft=n_fft, hop_length=hop)
    lfcc = compute_lfcc(y16, sr=sr16, n_lfcc=20)
    centroid = librosa.feature.spectral_centroid(y=y16, sr=sr16, n_fft=n_fft, hop_length=hop)[0]
    bandwidth = librosa.feature.spectral_bandwidth(y=y16, sr=sr16, n_fft=n_fft, hop_length=hop)[0]
    rolloff = librosa.feature.spectral_rolloff(y=y16, sr=sr16, n_fft=n_fft, hop_length=hop)[0]
    flatness = librosa.feature.spectral_flatness(y=y16, n_fft=n_fft, hop_length=hop)[0]
    zcr = librosa.feature.zero_crossing_rate(y=y16, frame_length=n_fft, hop_length=hop)[0]
    rms_frames = librosa.feature.rms(y=y16, frame_length=n_fft, hop_length=hop)[0]

    # Pitch F0
    try:
        f0 = librosa.yin(y16, fmin=60, fmax=450, sr=sr16, frame_length=1024, hop_length=hop)
        voiced = f0[(f0 > 65) & (f0 < 440)]
        f0_mean = round(float(np.mean(voiced)), 2) if len(voiced) else None
        f0_std = round(float(np.std(voiced)), 2) if len(voiced) else None
    except Exception:
        f0_mean, f0_std = None, None

    # Clipping & SNR
    clipping_count = int(np.sum(np.abs(y) >= 0.995))
    clipping_ratio = round(clipping_count / float(len(y)), 6)
    rms_db = librosa.amplitude_to_db(np.maximum(rms_frames, 1e-8))
    snr_db = round(max(0.0, float(np.percentile(rms_db, 90)) - float(np.percentile(rms_db, 15))), 2)

    # Silence & VAD segments
    frame_times = librosa.frames_to_time(np.arange(len(rms_frames)), sr=sr16, hop_length=hop)
    thresh = float(np.percentile(rms_frames, 25)) * 1.8 + 1e-4
    speech_mask = rms_frames > thresh
    silence_segments: List[Dict[str, float]] = []
    speech_segments: List[Dict[str, float]] = []
    if len(speech_mask):
        cur = bool(speech_mask[0])
        t0 = float(frame_times[0])
        for idx in range(1, len(speech_mask)):
            st = bool(speech_mask[idx])
            if st != cur:
                t1 = float(frame_times[idx])
                if t1 - t0 >= 0.08:
                    (speech_segments if cur else silence_segments).append({
                        "start_sec": round(t0, 3),
                        "end_sec": round(t1, 3),
                        "duration_sec": round(t1 - t0, 3),
                    })
                cur = st
                t0 = t1
        if duration_sec - t0 >= 0.08:
            (speech_segments if cur else silence_segments).append({
                "start_sec": round(t0, 3),
                "end_sec": round(duration_sec, 3),
                "duration_sec": round(duration_sec - t0, 3),
            })

    # Manipulation & editing indicators (cepstral/spectral discontinuity flags)
    mfcc_delta = np.linalg.norm(np.diff(mfcc, axis=1), axis=0) if mfcc.shape[1] > 1 else np.array([0.0])
    z_spikes = (mfcc_delta - float(np.mean(mfcc_delta))) / (float(np.std(mfcc_delta)) + 1e-6)
    anomaly_markers: List[Dict[str, Any]] = []
    for idx in np.where(z_spikes > 3.2)[0][:15]:
        t = float(frame_times[min(int(idx), len(frame_times) - 1)])
        anomaly_markers.append({
            "timestamp_sec": round(t, 3),
            "indicator": "Rule-based cepstral/spectral discontinuity flag",
            "z_score": round(float(z_spikes[idx]), 2),
            "classification": "rule_based_flag",
            "note": "Abrupt transition detected; may reflect plosive speech, pause boundary, or splice. Not conclusive proof of editing.",
        })

    # Render Waveform + Spectrogram PNGs with anomaly markers
    waveform_png = out_dir / f"{evidence_id}_waveform.png"
    spec_png = out_dir / f"{evidence_id}_spectrogram.png"

    fig, ax = plt.subplots(figsize=(10, 2.7), dpi=120)
    fig.patch.set_facecolor("#09111e")
    ax.set_facecolor("#09111e")
    times = np.linspace(0, duration_sec, num=len(y))
    step = max(1, len(y) // 4000)
    ax.plot(times[::step], y[::step], color="#22d3ee", linewidth=0.75)
    for m in anomaly_markers:
        ax.axvline(x=m["timestamp_sec"], color="#f59e0b", linestyle="--", linewidth=0.9, alpha=0.8)
    ax.set_title(f"Waveform & Discontinuity Markers — {evidence_id}", color="#e2e8f0", fontsize=10)
    ax.set_xlabel("Time (s)", color="#94a3b8", fontsize=8)
    ax.set_ylabel("Amplitude", color="#94a3b8", fontsize=8)
    ax.tick_params(colors="#94a3b8", labelsize=8)
    ax.grid(True, color="#1e293b", linewidth=0.5)
    plt.tight_layout()
    fig.savefig(waveform_png)
    plt.close(fig)

    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=96, fmax=min(8000, sr // 2))
    S_dB = librosa.power_to_db(S, ref=np.max)
    fig2, ax2 = plt.subplots(figsize=(10, 3.1), dpi=120)
    fig2.patch.set_facecolor("#09111e")
    ax2.set_facecolor("#09111e")
    img = librosa.display.specshow(S_dB, x_axis="time", y_axis="mel", sr=sr, fmax=min(8000, sr // 2), ax=ax2, cmap="magma")
    cbar = fig2.colorbar(img, ax=ax2, format="%+2.0f dB")
    cbar.ax.yaxis.set_tick_params(color="#94a3b8")
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color="#94a3b8", fontsize=8)
    for m in anomaly_markers:
        ax2.axvline(x=m["timestamp_sec"], color="#22d3ee", linestyle=":", linewidth=0.9, alpha=0.85)
    ax2.set_title(f"Mel Spectrogram — {evidence_id}", color="#e2e8f0", fontsize=10)
    ax2.tick_params(colors="#94a3b8", labelsize=8)
    plt.tight_layout()
    fig2.savefig(spec_png)
    plt.close(fig2)

    # Interactive waveform envelope for Recharts
    n_bins = min(220, max(20, len(y)))
    waveform_envelope = [
        {
            "t": round((i + 0.5) * duration_sec / n_bins, 3),
            "rms": round(float(np.sqrt(np.mean(c ** 2))), 4),
            "peak": round(float(np.max(np.abs(c))), 4),
        }
        for i, c in enumerate(np.array_split(y, n_bins))
    ]

    # Optional Whisper ASR (Hindi / English)
    transcription: Dict[str, Any] = {
        "available": False,
        "status": "unavailable",
        "disclaimer": "Automatic transcription unavailable (requires openai-whisper + FFmpeg). Do not present unverified ASR as exact forensic transcript.",
        "text": "",
        "language": None,
        "segments": [],
    }
    try:
        import whisper  # type: ignore

        if shutil.which("ffmpeg"):
            model = whisper.load_model("tiny")
            asr = model.transcribe(str(working_path))
            transcription = {
                "available": True,
                "status": "completed",
                "disclaimer": "Automatic AI transcription — requires human verification before forensic use.",
                "text": asr.get("text", "").strip(),
                "language": asr.get("language"),
                "segments": [
                    {"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip()}
                    for s in asr.get("segments", [])
                ],
            }
    except ImportError:
        pass
    except Exception as exc:
        transcription["disclaimer"] = f"Whisper unavailable or failed safely: {exc}"

    # WhatsApp container/codec assessment (never infers WhatsApp provenance from codec alone)
    is_opus = file_extension in {".opus", ".ogg"} or "opus" in str(codec).lower()
    whatsapp_note = (
        "Container/codec parameters align with WhatsApp Opus voice note format, which is NOT proof of WhatsApp origin."
        if is_opus
        else f"Format ({file_extension}, codec={codec}) differs from native WhatsApp Ogg/Opus voice notes; possible transcoding or non-WhatsApp source."
    )

    return {
        "duration_sec": round(duration_sec, 4),
        "sample_rate": sr,
        "channels": tech.get("channels"),
        "codec": str(codec),
        "bitrate_bps": bitrate_bps,
        "snr_db": snr_db,
        "waveform_path": waveform_png.as_posix(),
        "spectrogram_path": spec_png.as_posix(),
        "metadata": {
            "filename": original_filename,
            "extension": file_extension,
            "mime_type": mime_type,
            "file_size": file_size,
            "bit_depth": tech.get("bit_depth") or mutagen_info.get("bits_per_sample"),
            "explicit_tags": explicit_tags,
            "gps_embedded": gps_found,
            "gps_status": "GPS coordinates extracted from metadata." if gps_found else "GPS coordinates are not available in the supplied audio evidence.",
            "unavailable_fields": unavailable_metadata,
            "whatsapp_compatibility_note": whatsapp_note,
            "decoder_used": tech.get("decoder"),
        },
        "features": {
            "mfcc_mean": [round(float(v), 4) for v in np.mean(mfcc, axis=1)],
            "lfcc_mean": [round(float(v), 4) for v in np.mean(lfcc, axis=1)],
            "spectral_centroid_hz": round(float(np.mean(centroid)), 2),
            "spectral_bandwidth_hz": round(float(np.mean(bandwidth)), 2),
            "spectral_rolloff_hz": round(float(np.mean(rolloff)), 2),
            "spectral_flatness": round(float(np.mean(flatness)), 5),
            "zero_crossing_rate": round(float(np.mean(zcr)), 5),
            "rms_energy": round(float(np.sqrt(np.mean(y ** 2))), 5),
            "f0_mean_hz": f0_mean,
            "f0_std_hz": f0_std,
            "clipping_samples": clipping_count,
            "clipping_ratio": clipping_ratio,
            "snr_db": snr_db,
            "speech_segments": speech_segments,
            "silence_segments": silence_segments,
            "waveform_envelope": waveform_envelope,
        },
        "transcription": transcription,
        "manipulation": {
            "discontinuity_count": len(anomaly_markers),
            "markers": anomaly_markers,
            "disclaimer": "Observed signal characteristics and rule-based flags are exploratory indicators only, NOT conclusive proof of editing.",
        },
    }
