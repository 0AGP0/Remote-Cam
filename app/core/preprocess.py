"""
Düşük ışık ön işleme: gamma, CLAHE, denoise.
"""
from __future__ import annotations

import cv2
import numpy as np


def apply_gamma(frame: np.ndarray, gamma: float) -> np.ndarray:
    """Gamma düzeltmesi (0.7..1.6 önerilir)."""
    inv = 1.0 / gamma
    lut = np.array([((i / 255.0) ** inv) * 255 for i in range(256)], dtype=np.uint8)
    return cv2.LUT(frame, lut)


def apply_clahe(frame: np.ndarray, clip_limit: float = 2.0, tile_size: int = 8) -> np.ndarray:
    """CLAHE ile L kanalında kontrast artırma (el/parmak kontrastı için)."""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_size, tile_size))
    l = clahe.apply(l)
    lab = cv2.merge([l, a, b])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def apply_denoise(frame: np.ndarray) -> np.ndarray:
    """Hafif denoise."""
    return cv2.fastNlMeansDenoisingColored(frame, None, h=6, hForColorComponents=6, templateWindowSize=7, searchWindowSize=21)


def preprocess(
    frame: np.ndarray,
    gamma: float | None = None,
    clahe: bool = False,
    denoise: bool = False,
    normalize_light: bool = True,
) -> np.ndarray:
    """Ön işleme: normalize_light el kontrastını artırır, gamma/clahe/denoise düşük ışık için."""
    out = frame
    if normalize_light or clahe:
        clip = 2.5 if (normalize_light and clahe) else 2.0
        out = apply_clahe(out, clip_limit=clip, tile_size=8)
    if gamma is not None and gamma != 1.0:
        out = apply_gamma(out, gamma)
    if denoise:
        out = apply_denoise(out)
    return out
