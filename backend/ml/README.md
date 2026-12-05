# CyberTrace AI — ML Training & Dataset Setup Guide

All ML models are trained offline and serialized into `models/` rather than training during API requests. If trained weights are not present, CyberTrace AI clearly marks the model as `untrained_or_missing` and outputs `Inconclusive` instead of fabricating predictions.

## 1. Accent Classification (`backend/ml/accent/train.py`)
- Recommended datasets: Common Voice (English / Hindi-English subsets), Speech Accent Archive (verify dataset license).
- Directory layout: `datasets/accent/<accent_label>/*.wav` (use `<speakerId>_sample.wav` naming for speaker-disjoint splits).
- Run:
  ```powershell
  python -m ml.accent.train --dataset ..\datasets\accent --output ..\models\accent
  ```

## 2. Synthetic Speech / Deepfake Detection (`backend/ml/synthetic_speech/pipeline.py`)
- Recommended datasets: ASVspoof 2019/2021, WaveFake, Fake-or-Real (FoR), In-the-Wild.
- Directory layout: `datasets/synthetic_speech/bonafide/*.wav` and `datasets/synthetic_speech/spoof/*.wav`.
- Evaluates MFCC+SVM, LFCC+SVM, and Fused MLP with Accuracy, Precision, Recall, Macro F1, ROC-AUC, and Equal Error Rate (EER).

## 3. Image Deepfake Detection (`backend/ml/image/pipeline.py`)
- Recommended datasets: GenImage, CIFAKE (verify license before download).
- Directory layout: `datasets/image/real/*` and `datasets/image/ai_generated/*`.
- Performs SHA-256 deduplication prior to train/test splitting to prevent leakage.
