"""
Profil bazlı key mappings.
"""
from __future__ import annotations

from typing import Any

PROFILES: dict[str, dict[str, Any]] = {
    "YouTube": {
        "PlayPause": ("media", "play_pause"),
        "Mute": ("media", "volume_mute"),
        "VolumeUp": ("media", "volume_up"),
        "VolumeDown": ("media", "volume_down"),
        "SeekForward": ("key", ["l"]),
        "SeekBackward": ("key", ["j"]),
        "Fullscreen": ("key", ["f"]),
        "NextVideo": ("key", ["shift", "n"]),
        "PrevVideo": ("key", ["p"]),
    },
    "Netflix": {
        "PlayPause": ("media", "play_pause"),
        "Mute": ("media", "volume_mute"),
        "VolumeUp": ("media", "volume_up"),
        "VolumeDown": ("media", "volume_down"),
        "SeekForward": ("key", ["right"]),
        "SeekBackward": ("key", ["left"]),
        "Fullscreen": ("key", ["f"]),
        "NextVideo": ("key", ["shift", "n"]),
        "PrevVideo": ("key", ["p"]),
    },
    "Generic": {
        "PlayPause": ("media", "play_pause"),
        "Mute": ("media", "volume_mute"),
        "VolumeUp": ("media", "volume_up"),
        "VolumeDown": ("media", "volume_down"),
        "SeekForward": ("key", ["right"]),
        "SeekBackward": ("key", ["left"]),
        "Fullscreen": ("key", ["f"]),
        "NextVideo": ("key", ["n"]),
        "PrevVideo": ("key", ["p"]),
    },
}


def get_action_binding(profile: str, action_key: str) -> tuple[str, Any] | None:
    p = PROFILES.get(profile, PROFILES["Generic"])
    return p.get(action_key)
