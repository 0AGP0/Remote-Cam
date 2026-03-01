"""
pynput / pycaw ile klavye, mouse, ses aksiyonları.
"""
from __future__ import annotations

from typing import Any

from .profiles import get_action_binding

try:
    from pynput.keyboard import Controller as KeyController, Key
    from pynput.mouse import Button, Controller as MouseController
except ImportError:
    KeyController = None
    Key = None
    Button = None
    MouseController = None

try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    from ctypes import cast, POINTER
except ImportError:
    AudioUtilities = None


# Key name -> pynput Key veya str
_KEY_MAP = {
    "f": "f",
    "j": "j",
    "l": "l",
    "n": "n",
    "p": "p",
    "right": Key.right if Key else None,
    "left": Key.left if Key else None,
    "shift": Key.shift if Key else None,
}


class ActionExecutor:
    def __init__(self, profile: str = "YouTube") -> None:
        self.profile = profile
        self._keyboard = KeyController() if KeyController else None
        self._mouse = MouseController() if MouseController else None
        self._volume_interface = None
        if AudioUtilities:
            self._init_volume()

    def _init_volume(self) -> None:
        try:
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            self._volume_interface = cast(interface, POINTER(IAudioEndpointVolume))
        except Exception:
            self._volume_interface = None

    def set_profile(self, profile: str) -> None:
        self.profile = profile

    def execute(self, action_key: str) -> None:
        binding = get_action_binding(self.profile, action_key)
        if not binding:
            return
        typ, value = binding

        if typ == "media":
            self._media(value)
        elif typ == "key":
            self._key_press(value)

    def _media(self, cmd: str) -> None:
        if cmd == "play_pause":
            self._key_press([Key.media_play_pause] if Key else ["play/pause media"])
        elif cmd == "volume_mute":
            self._key_press([Key.media_volume_mute] if Key else ["volume mute"])
        elif cmd == "volume_up":
            self._key_press([Key.media_volume_up] if Key else ["volume up"])
        elif cmd == "volume_down":
            self._key_press([Key.media_volume_down] if Key else ["volume down"])
        else:
            self._key_press([f"media_{cmd}"])

    def _key_press(self, keys: list[Any]) -> None:
        if not self._keyboard:
            return
        resolved = []
        for k in keys:
            if isinstance(k, str) and k in _KEY_MAP:
                key = _KEY_MAP[k]
                if key is not None:
                    resolved.append(key)
            elif k is not None:
                resolved.append(k)
        for key in resolved:
            self._keyboard.press(key)
        for key in reversed(resolved):
            self._keyboard.release(key)

    def move_mouse(self, dx: float, dy: float) -> None:
        if self._mouse:
            self._mouse.move(dx, dy)

    def click(self, button: str = "left") -> None:
        if not self._mouse:
            return
        b = Button.left if button == "left" else Button.right
        self._mouse.click(b)
