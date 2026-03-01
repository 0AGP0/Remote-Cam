"""
El landmark tipleri — MediaPipe'tan bağımsız.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


class LandmarkIndex:
    WRIST = 0
    THUMB_CMC = 1
    THUMB_IP = 2
    THUMB_TIP = 4
    INDEX_MCP = 5
    INDEX_TIP = 8
    MIDDLE_MCP = 9
    MIDDLE_TIP = 12
    RING_TIP = 16
    PINKY_TIP = 20


@dataclass
class HandResult:
    landmarks: np.ndarray
    handedness: str
