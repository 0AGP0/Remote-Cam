"""
ACTIVE gating, cooldown, gesture confirm.
"""
from __future__ import annotations

import time
from collections import Counter, deque
from typing import Callable

from .gesture_types import GestureType


class StateMachine:
    """Clutch + confirm + cooldown yönetimi."""

    def __init__(
        self,
        confirm_frames: int = 3,
        neutral_required_frames: int = 2,
        default_cooldown_ms: int = 300,
        global_cooldown_ms: int = 180,
        trigger_lockout_sec: float = 0.32,
        pinch_hold_sec: float = 0.0,
        on_action: Callable[[str, str | None], None] | None = None,
    ) -> None:
        self.confirm_frames = confirm_frames
        self.neutral_required_frames = neutral_required_frames
        self.default_cooldown_ms = default_cooldown_ms
        self.global_cooldown_ms = global_cooldown_ms
        self._lockout_sec = trigger_lockout_sec
        self._pinch_hold_sec = max(0.0, pinch_hold_sec)
        self.on_action = on_action or (lambda a, h: None)
        self._active = False
        self._gesture_history: deque[GestureType] = deque(maxlen=confirm_frames)
        self._last_trigger: dict[str, float] = {}
        self._last_any_trigger: float = 0.0
        self._clutch_fist_frames = 0
        self._clutch_fist_toggle_start: float | None = None
        self._clutch_victory_start: float | None = None
        self._victory_toggle_sec = 1.5
        self._fist_toggle_sec = 0.5
        self._victory_consumed_until = 0.0
        self._neutral_count = 0
        self._pending_gesture: GestureType | None = None
        self._trigger_lockout_until: float = 0.0
        self._last_single_shot_gesture: GestureType | None = None
        self._pinch_index_hold_start: float | None = None
        self._repeat_gesture: GestureType | None = None
        self._repeat_last_trigger: float = 0.0

    @property
    def active(self) -> bool:
        return self._active

    def set_active(self, value: bool) -> None:
        self._active = value

    def toggle_active(self) -> bool:
        self._active = not self._active
        return self._active

    def _gesture_key(self, g: GestureType) -> str:
        return g.value if g != GestureType.NONE else "_"

    def _can_trigger(self, action_key: str, cooldown_ms: int) -> bool:
        now = time.monotonic()
        last = self._last_trigger.get(action_key, 0)
        if (now - last) * 1000 < cooldown_ms:
            return False
        return True

    def _mark_triggered(self, action_key: str) -> None:
        self._last_trigger[action_key] = time.monotonic()

    def update_clutch(
        self,
        clutch_gesture: GestureType,
        clutch_handedness: str | None,
        command_gesture: GestureType = GestureType.NONE,
        use_left_fist: bool = True,
        use_victory_toggle: bool = True,
    ) -> None:
        now = time.monotonic()

        if use_left_fist and clutch_handedness == "Right" and clutch_gesture == GestureType.FIST:
            if command_gesture == GestureType.FIST:
                self._clutch_fist_toggle_start = None
            else:
                if self._clutch_fist_toggle_start is None:
                    self._clutch_fist_toggle_start = now
                elif (now - self._clutch_fist_toggle_start) >= self._fist_toggle_sec:
                    self.toggle_active()
                    self._clutch_fist_toggle_start = None
        else:
            self._clutch_fist_toggle_start = None

        g = command_gesture if use_victory_toggle else GestureType.NONE
        if use_victory_toggle and g == GestureType.VICTORY:
            if self._clutch_victory_start is None:
                self._clutch_victory_start = now
            elif (now - self._clutch_victory_start) >= self._victory_toggle_sec:
                self.toggle_active()
                self._clutch_victory_start = None
                self._victory_consumed_until = now + 0.5
        else:
            self._clutch_victory_start = None

    def feed_gesture(
        self,
        gesture: GestureType,
        handedness: str | None,
        action_map: dict[GestureType, tuple[str, int]],
    ) -> None:
        if not self._active:
            return
        now = time.monotonic()
        in_lockout = now < self._trigger_lockout_until

        if gesture == GestureType.NONE:
            self._gesture_history.clear()
            self._repeat_gesture = None
            self._pending_gesture = None
            self._last_single_shot_gesture = None
            self._pinch_index_hold_start = None
            return

        if in_lockout:
            return
        if gesture == GestureType.VICTORY and now < self._victory_consumed_until:
            return

        if gesture in (GestureType.SWIPE_LEFT, GestureType.SWIPE_RIGHT):
            if gesture in action_map:
                t = action_map[gesture]
                action_key, cooldown_ms = t[0], t[1]
                if (now - self._last_any_trigger) * 1000 >= self.global_cooldown_ms and self._can_trigger(action_key, cooldown_ms):
                    self._last_any_trigger = now
                    self._mark_triggered(action_key)
                    self.on_action(action_key, handedness)
                    self._trigger_lockout_until = now + self._lockout_sec
            self._gesture_history.clear()
            return

        self._gesture_history.append(gesture)
        if len(self._gesture_history) < self.confirm_frames:
            return

        non_none = [g for g in self._gesture_history if g != GestureType.NONE]
        if not non_none:
            return
        most_common = Counter(non_none).most_common(1)[0]
        confirmed, count = most_common[0], most_common[1]
        min_confirm_count = 2
        if count < min_confirm_count:
            return
        if confirmed not in action_map:
            return

        t = action_map[confirmed]
        action_key, cooldown_ms = t[0], t[1]
        repeat_interval_ms = t[2] if len(t) > 2 else 0
        is_repeat = action_key in ("VolumeUp", "VolumeDown") and repeat_interval_ms > 0

        if is_repeat:
            if self._repeat_gesture == confirmed:
                if (now - self._repeat_last_trigger) * 1000 >= repeat_interval_ms:
                    if self._can_trigger(action_key, cooldown_ms):
                        self._repeat_last_trigger = now
                        self._mark_triggered(action_key)
                        self.on_action(action_key, handedness)
            else:
                self._repeat_gesture = confirmed
                if self._can_trigger(action_key, cooldown_ms):
                    self._repeat_last_trigger = now
                    self._mark_triggered(action_key)
                    self.on_action(action_key, handedness)
            return

        if confirmed == self._last_single_shot_gesture:
            self._gesture_history.clear()
            return
        if confirmed == GestureType.PINCH_INDEX and self._pinch_hold_sec > 0:
            if self._pinch_index_hold_start is None:
                self._pinch_index_hold_start = now
            if (now - self._pinch_index_hold_start) < self._pinch_hold_sec:
                return
            self._pinch_index_hold_start = None
        if (now - self._last_any_trigger) * 1000 >= self.global_cooldown_ms and self._can_trigger(action_key, cooldown_ms):
            self._last_any_trigger = now
            self._mark_triggered(action_key)
            self.on_action(action_key, handedness)
            self._trigger_lockout_until = now + self._lockout_sec
        self._last_single_shot_gesture = confirmed
        self._gesture_history.clear()
