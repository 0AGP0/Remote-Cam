"""
Jest türü enum — hafif modül (numpy/cv2 yok).
Pencere hemen açılsın diye state_machine ve window bu modülü kullanır;
gestures ise hem bu hem hand_types kullanır.
"""
from __future__ import annotations

from enum import Enum


class GestureType(str, Enum):
    NONE = "none"
    PINCH_INDEX = "pinch_index"
    PINCH_MIDDLE = "pinch_middle"
    PINCH_RING = "pinch_ring"
    PINCH_PINKY = "pinch_pinky"
    VICTORY = "victory"
    SWIPE_RIGHT = "swipe_right"
    SWIPE_LEFT = "swipe_left"
    OPEN_PALM = "open_palm"
    FIST = "fist"
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"
    INDEX_POINT = "index_point"
    PINCH = "pinch"
    PINCH_RIGHT = "pinch_right"
