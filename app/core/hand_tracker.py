"""
MediaPipe HandLandmarker ile el takibi.
"""
from __future__ import annotations

import os
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .hand_types import HandResult, LandmarkIndex

try:
    from mediapipe.tasks.python.vision import (
        HandLandmarker,
        HandLandmarkerOptions,
        HandLandmarkerResult,
        HandLandmarksConnections,
        drawing_utils as mp_drawing_utils,
        drawing_styles as mp_drawing_styles,
    )
    from mediapipe.tasks.python.vision.core.vision_task_running_mode import (
        VisionTaskRunningMode,
    )
    from mediapipe.tasks.python.core import base_options as base_options_lib
    from mediapipe.tasks.python.vision.core import image as image_lib
    _MP_AVAILABLE = True
except ImportError:
    _MP_AVAILABLE = False


MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
MODEL_FILENAME = "hand_landmarker.task"

_shared_tracker: "HandTracker | None" = None


def _project_models_dir() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "models"


def _project_model_path() -> Path:
    return _project_models_dir() / MODEL_FILENAME


def _appdata_model_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / ".config"))
    else:
        base = Path.home() / ".config"
    folder = base / "RemoteCam" / "models"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / MODEL_FILENAME


def _model_path() -> Path:
    if _project_model_path().exists():
        return _project_model_path()
    return _appdata_model_path()


def _ensure_model() -> Path:
    project_path = _project_model_path()
    appdata_path = _appdata_model_path()

    if project_path.exists():
        return project_path
    if appdata_path.exists():
        return appdata_path

    target = project_path
    target.parent.mkdir(parents=True, exist_ok=True)
    import socket
    old_timeout = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(120)
        urllib.request.urlretrieve(MODEL_URL, target)
    except Exception as e:
        if target.exists():
            try:
                target.unlink()
            except OSError:
                pass
        raise RuntimeError(f"El modeli indirilemedi: {e}. İnternet bağlantısını kontrol edin.") from e
    finally:
        socket.setdefaulttimeout(old_timeout)
    return target


@dataclass
class TrackerResult:
    left: HandResult | None = None
    right: HandResult | None = None
    annotated_image: np.ndarray | None = None


class HandTracker:
    def __init__(
        self,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        max_num_hands: int = 2,
        use_video_mode: bool = True,
    ) -> None:
        if not _MP_AVAILABLE:
            raise ImportError("mediapipe.tasks.python.vision gerekli (pip install mediapipe)")
        model_path = _ensure_model()
        base_opt = base_options_lib.BaseOptions(model_asset_path=str(model_path))
        self._video_mode = use_video_mode
        self._start_time = None
        running_mode = (
            VisionTaskRunningMode.VIDEO if use_video_mode else VisionTaskRunningMode.IMAGE
        )
        options = HandLandmarkerOptions(
            base_options=base_opt,
            running_mode=running_mode,
            num_hands=max_num_hands,
            min_hand_detection_confidence=min_detection_confidence,
            min_hand_presence_confidence=min_tracking_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._landmarker = HandLandmarker.create_from_options(options)
        self._start_time: float | None = None

    def process(
        self,
        frame: np.ndarray,
        draw: bool = False,
        flip_horizontal: bool = True,
        timestamp_ms: int | None = None,
    ) -> TrackerResult:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if flip_horizontal:
            rgb = cv2.flip(rgb, 1)

        mp_image = image_lib.Image(
            image_format=image_lib.ImageFormat.SRGB,
            data=rgb.astype(np.uint8),
        )
        if self._video_mode:
            if self._start_time is None:
                self._start_time = time.monotonic()
            if timestamp_ms is None:
                timestamp_ms = int((time.monotonic() - self._start_time) * 1000)
            result: HandLandmarkerResult = self._landmarker.detect_for_video(
                mp_image, timestamp_ms
            )
        else:
            result = self._landmarker.detect(mp_image)

        left: HandResult | None = None
        right: HandResult | None = None

        for i, hand_landmarks in enumerate(result.hand_landmarks):
            if i >= len(result.handedness):
                break
            cat_list = result.handedness[i]
            label = cat_list[0].category_name if cat_list else "Unknown"
            pts = np.array(
                [(lm.x, lm.y, lm.z) for lm in hand_landmarks],
                dtype=np.float32,
            )
            hr = HandResult(landmarks=pts, handedness=label)
            if label == "Left":
                left = hr
            else:
                right = hr

        annotated = None
        if draw and result.hand_landmarks and _MP_AVAILABLE:
            annotated = rgb.copy()
            for hand_landmarks in result.hand_landmarks:
                mp_drawing_utils.draw_landmarks(
                    annotated,
                    hand_landmarks,
                    HandLandmarksConnections.HAND_CONNECTIONS,
                    mp_drawing_styles.get_default_hand_landmarks_style(),
                    mp_drawing_styles.get_default_hand_connections_style(),
                )
            annotated = cv2.cvtColor(annotated, cv2.COLOR_RGB2BGR)
            if flip_horizontal:
                annotated = cv2.flip(annotated, 1)

        return TrackerResult(left=left, right=right, annotated_image=annotated)

    def close(self) -> None:
        if hasattr(self._landmarker, "close"):
            self._landmarker.close()
