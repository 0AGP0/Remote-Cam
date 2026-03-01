"""
Config yükleme/kaydetme. JSON, %APPDATA%/RemoteCam veya uygulama klasörü.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _config_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / ".config"))
    else:
        base = Path.home() / ".config"
    folder = base / "RemoteCam"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "config.json"


DEFAULT_CONFIG = {
    "mode": "REMOTE",
    "active": False,
    "camera": {
        "device": 0,
        "width": 800,
        "height": 600,
        "fps": 30,
        "auto_exposure": True,
        "brightness": None,
        "contrast": None,
        "exposure": None,
    },
    "preprocess": {
        "normalize_light": True,
    },
    "hand_tracker": {
        "min_detection_confidence": 0.5,
        "min_tracking_confidence": 0.5,
    },
    "pinch_depth_tolerance_ratio": 0.40,
    "low_light": {
        "enabled": False,
        "gamma": 1.2,
        "clahe": False,
        "denoise": False,
    },
    "gesture_confirm_frames": 2,
    "neutral_required_frames": 1,
    "trigger_lockout_sec": 0.32,
    "pinch_hold_sec": 0.45,
    "pinch_seek": {
        "enabled": True,
        "min_dx": 0.18,
        "cooldown_ms": 400,
    },
    "landmark_smoothing_alpha": 0.58,
    "landmark_outlier_threshold": 0.12,
    "landmark_tips_alpha": None,
    "landmark_recovery_threshold": 0.18,
    "landmark_recovery_alpha": 0.86,
    "default_cooldown_ms": 300,
    "global_cooldown_ms": 180,
    "gestures": {
        "pinch_index": {"action": "PlayPause", "cooldown_ms": 200, "repeat": False},
        "pinch_middle": {"action": "Mute", "cooldown_ms": 280, "repeat": False},
        "pinch_ring": {"action": "VolumeUp", "cooldown_ms": 200, "repeat": True, "repeat_interval_ms": 120},
        "pinch_pinky": {"action": "VolumeDown", "cooldown_ms": 200, "repeat": True, "repeat_interval_ms": 120},
        "swipe_right": {"action": "SeekForward", "cooldown_ms": 350, "repeat": False},
        "swipe_left": {"action": "SeekBackward", "cooldown_ms": 350, "repeat": False},
        "victory": {"action": "Fullscreen", "cooldown_ms": 350, "repeat": False},
    },
    "clutch": {
        "left_fist_active": True,
        "victory_toggle_sec": 1.5,
    },
    "mouse": {
        "sensitivity_x": 1.0,
        "sensitivity_y": 1.0,
        "smoothing": 0.6,
        "dead_zone": 0.05,
        "pinch_threshold": 0.04,
        "dwell_click": False,
        "dwell_time_ms": 500,
    },
    "hotkeys": {
        "mode_toggle": "ctrl+alt+m",
        "active_toggle": "ctrl+alt+k",
    },
    "profile": "YouTube",
}


def load_config() -> dict[str, Any]:
    """Config dosyasını yükle; yoksa varsayılan döner."""
    path = _config_path()
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            return _deep_merge(DEFAULT_CONFIG.copy(), data)
        except (json.JSONDecodeError, OSError):
            pass
    return DEFAULT_CONFIG.copy()


def save_config(config: dict[str, Any]) -> None:
    """Config dosyasına kaydet."""
    path = _config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def _deep_merge(base: dict, override: dict) -> dict:
    """base üzerine override'ı merge eder (nested)."""
    result = base.copy()
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result
