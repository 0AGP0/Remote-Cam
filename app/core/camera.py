"""
OpenCV kamera yakalama.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Generator

import cv2


@dataclass
class CameraConfig:
    device: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    auto_exposure: bool = True
    brightness: float | None = None
    contrast: float | None = None
    exposure: float | None = None


def _windows_backends() -> list[int]:
    return [
        cv2.CAP_DSHOW,
        cv2.CAP_MSMF,
        cv2.CAP_ANY,
    ]


class Camera:
    def __init__(self, config: CameraConfig | None = None) -> None:
        self.config = config or CameraConfig()
        self._cap: cv2.VideoCapture | None = None

    def open(self) -> bool:
        device = self.config.device
        backends = _windows_backends() if sys.platform == "win32" else [cv2.CAP_ANY]

        for api in backends:
            cap = cv2.VideoCapture(device, api)
            if not cap.isOpened():
                cap.release()
                continue
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass
            self._cap = cap
            return True
        return False

    def read(self):
        if self._cap is None:
            return False, None
        return self._cap.read()

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> Camera:
        self.open()
        return self

    def __exit__(self, *args) -> None:
        self.release()


def iter_frames(
    config: CameraConfig | None = None,
) -> Generator[tuple[bool, any], None, None]:
    cam = Camera(config)
    if not cam.open():
        yield False, None
        return
    try:
        while True:
            ret, frame = cam.read()
            yield ret, frame
            if not ret:
                break
    finally:
        cam.release()


def list_devices(limit: int = 5) -> list[int]:
    backends = _windows_backends() if sys.platform == "win32" else [cv2.CAP_ANY]
    devices: list[int] = []
    for i in range(limit):
        for api in backends:
            cap = cv2.VideoCapture(i, api)
            if cap.isOpened():
                devices.append(i)
                cap.release()
                break
    return devices
