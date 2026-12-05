"""Acoustic feature extraction for Accent Classification (MFCC, LFCC, Spectral, Pitch)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import librosa
import numpy as np
from scipy.fftpack import dct


def compute_lfcc(y: np.ndarray, sr: int = 16000, n_lfcc: int = 20, n_fft: int = 512, hop: int = 256) -> np.ndarray:
    S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop)) ** 2
    freqs = np.linspace(0, sr / 2.0, n_fft // 2 + 1)
    n_filters = 40
    edges = np.linspace(0, sr / 2.0, n_filters + 2)
    fb = np.zeros((n_filters, len(freqs)), dtype=np.float32)
    for i in range(n_filters):
        l, c, r = edges[i], edges[i + 1], edges[i + 2]
        if c > l:
            m = (freqs >= l) & (freqs <= c)
            fb[i, m] = (freqs[m] - l) / (c - l)
        if r > c:
            m = (freqs >= c) & (freqs <= r)
            fb[i, m] = (r - freqs[m]) / (r - c)
    lin = np.log(np.maximum(np.dot(fb, S), 1e-10))
    return dct(lin, type=2, axis=0, norm="ortho")[:n_lfcc, :]


def extract_accent_feature_vector(audio_path: Path, sr_target: int = 16000) -> Tuple[np.ndarray, Dict[str, float]]:
    y, sr = librosa.load(str(audio_path), sr=sr_target, mono=True)
    if len(y) < 512:
        raise ValueError("Audio too short for accent feature extraction.")

    mfcc = librosa.feature.mfcc(y=y, sr=sr_target, n_mfcc=20, n_fft=512, hop_length=256)
    lfcc = compute_lfcc(y, sr=sr_target, n_lfcc=20)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr_target)[0]
    bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr_target)[0]
    rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr_target)[0]
    zcr = librosa.feature.zero_crossing_rate(y=y)[0]

    vec = np.concatenate([
        np.mean(mfcc, axis=1),
        np.std(mfcc, axis=1),
        np.mean(lfcc, axis=1),
        np.std(lfcc, axis=1),
        np.array([
            float(np.mean(centroid)),
            float(np.std(centroid)),
            float(np.mean(bandwidth)),
            float(np.mean(rolloff)),
            float(np.mean(zcr)),
            float(np.std(zcr)),
        ]),
    ]).astype(np.float32)

    summary = {
        "mfcc_1_mean": round(float(np.mean(mfcc[0])), 4),
        "mfcc_2_mean": round(float(np.mean(mfcc[1])), 4),
        "lfcc_1_mean": round(float(np.mean(lfcc[0])), 4),
        "spectral_centroid_hz": round(float(np.mean(centroid)), 2),
        "spectral_bandwidth_hz": round(float(np.mean(bandwidth)), 2),
        "spectral_rolloff_hz": round(float(np.mean(rolloff)), 2),
        "zero_crossing_rate": round(float(np.mean(zcr)), 5),
    }
    return vec, summary
