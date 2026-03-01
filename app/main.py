"""
RemoteCam — Entry point.
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("OPENCV_LOG_LEVEL", "3")


def build_action_map(config: dict):
    """Config'ten gesture -> (action_key, cooldown_ms, repeat_interval_ms) map."""
    from app.core.gesture_types import GestureType
    gconf = config.get("gestures", {})
    mapping = {}
    gesture_to_action = {
        "pinch_index": "PlayPause",
        "pinch_middle": "Mute",
        "pinch_ring": "VolumeUp",
        "pinch_pinky": "VolumeDown",
        "swipe_right": "SeekForward",
        "swipe_left": "SeekBackward",
        "victory": "Fullscreen",
    }
    for gname, action_key in gesture_to_action.items():
        if gname not in gconf:
            continue
        meta = gconf[gname]
        action = meta.get("action", action_key)
        cooldown = meta.get("cooldown_ms", config.get("default_cooldown_ms", 600))
        repeat_interval = meta.get("repeat_interval_ms", 0)
        try:
            gt = GestureType(gname)
            mapping[gt] = (action, cooldown, repeat_interval)
        except ValueError:
            pass
    return mapping


def run_headless() -> None:
    """UI olmadan çalıştır (Sprint 1 test için)."""
    import cv2
    if getattr(cv2, "setLogLevel", None) is not None:
        cv2.setLogLevel(3)
    from app.core.actions import ActionExecutor
    from app.core.camera import Camera, CameraConfig
    from app.core.config import load_config
    from app.core.gestures import (
        GestureType,
        get_clutch_hand,
        get_command_hand,
        get_primary_gesture_smoothed,
        PinchSeekDetector,
        SwipeDetector,
    )
    from app.core.hand_tracker import HandTracker
    from app.core.preprocess import preprocess
    from app.core.state_machine import StateMachine

    config = load_config()
    cam_cfg = config.get("camera", {})
    cc = CameraConfig(
        device=cam_cfg.get("device", 0),
        width=cam_cfg.get("width", 640),
        height=cam_cfg.get("height", 480),
        fps=cam_cfg.get("fps", 30),
        auto_exposure=cam_cfg.get("auto_exposure", True),
        brightness=cam_cfg.get("brightness"),
        contrast=cam_cfg.get("contrast"),
        exposure=cam_cfg.get("exposure"),
    )
    ll = config.get("low_light", {})
    profile = config.get("profile", "YouTube")
    executor = ActionExecutor(profile=profile)

    def on_action(action_key: str, _handedness: str | None) -> None:
        executor.execute(action_key)
        print(f"  -> {action_key}")

    confirm_frames = config.get("gesture_confirm_frames", 4)
    sm = StateMachine(
        confirm_frames=confirm_frames,
        neutral_required_frames=config.get("neutral_required_frames", 3),
        default_cooldown_ms=config.get("default_cooldown_ms", 700),
        global_cooldown_ms=config.get("global_cooldown_ms", 450),
        trigger_lockout_sec=config.get("trigger_lockout_sec", 0.32),
        pinch_hold_sec=config.get("pinch_hold_sec", 0.45),
        on_action=on_action,
    )
    action_map = build_action_map(config)
    clutch_cfg = config.get("clutch", {})
    smoothing_alpha = config.get("landmark_smoothing_alpha", 0.72)
    outlier_threshold = config.get("landmark_outlier_threshold", 0.08)
    tips_alpha = config.get("landmark_tips_alpha")
    recovery_threshold = config.get("landmark_recovery_threshold", 0.12)
    recovery_alpha = config.get("landmark_recovery_alpha", 0.92)
    pinch_depth_ratio = config.get("pinch_depth_tolerance_ratio", 0.40)
    swipe_detector = SwipeDetector(window_frames=5, min_dx=0.13, max_time_ms=450)
    pinch_seek_cfg = config.get("pinch_seek", {})
    pinch_seek_detector: PinchSeekDetector | None = None
    if pinch_seek_cfg.get("enabled", True):
        pinch_seek_detector = PinchSeekDetector(
            min_dx=float(pinch_seek_cfg.get("min_dx", 0.18)),
            cooldown_ms=float(pinch_seek_cfg.get("cooldown_ms", 400)),
        )
    prev_landmarks = {}
    prev_command_gesture = None
    prev_clutch_gesture = None

    ht_cfg = config.get("hand_tracker", {})
    tracker = HandTracker(
        min_detection_confidence=ht_cfg.get("min_detection_confidence", 0.5),
        min_tracking_confidence=ht_cfg.get("min_tracking_confidence", 0.5),
    )
    camera = Camera(cc)
    if not camera.open():
        print("Kamera açılamadı.")
        sys.exit(1)

    print("RemoteCam başlatıldı. Çıkmak için Ctrl+C.")
    print("  ACTIVE: Sol el yumruk 0.5 sn veya V 1.5 sn = aç/kapa (açık kalır).")
    print("  ACTIVE iken: open_palm=PlayPause, fist=Mute, thumbs=Volume, swipe=Seek")

    frame_count = 0
    last_print = time.monotonic()
    try:
        while True:
            ret, frame = camera.read()
            if not ret or frame is None:
                break
            frame_count += 1

            out = preprocess(
                frame,
                gamma=ll.get("gamma") if ll.get("enabled") else None,
                clahe=ll.get("clahe", False),
                denoise=ll.get("denoise", False),
                normalize_light=config.get("preprocess", {}).get("normalize_light", True),
            )

            result = tracker.process(out, draw=False)

            clutch_hand = get_clutch_hand(result.right)
            if clutch_hand:
                prev = prev_landmarks.get("Right")
                clutch_gesture, clutch_handedness, next_prev = get_primary_gesture_smoothed(
                    clutch_hand, prev, alpha=smoothing_alpha,
                    outlier_threshold=outlier_threshold, tips_alpha=tips_alpha,
                    recovery_threshold=recovery_threshold, recovery_alpha=recovery_alpha,
                    pinch_depth_tolerance_ratio=pinch_depth_ratio,
                    prev_gesture=prev_clutch_gesture,
                )
                if next_prev is not None:
                    prev_landmarks["Right"] = next_prev
                prev_clutch_gesture = clutch_gesture
            else:
                clutch_gesture, clutch_handedness = GestureType.NONE, None
                prev_landmarks.pop("Right", None)
                prev_clutch_gesture = None

            command_hand = get_command_hand(result.left, result.right)
            if command_hand:
                prev = prev_landmarks.get(command_hand.handedness)
                gesture, handedness, next_prev = get_primary_gesture_smoothed(
                    command_hand, prev, alpha=smoothing_alpha,
                    outlier_threshold=outlier_threshold, tips_alpha=tips_alpha,
                    recovery_threshold=recovery_threshold, recovery_alpha=recovery_alpha,
                    pinch_depth_tolerance_ratio=pinch_depth_ratio,
                    prev_gesture=prev_command_gesture,
                )
                if next_prev is not None:
                    prev_landmarks[command_hand.handedness] = next_prev
                prev_command_gesture = gesture
            else:
                gesture, handedness = GestureType.NONE, None
                prev_command_gesture = None

            # Swipe
            if command_hand:
                wrist_x = command_hand.landmarks[0][0]
                swipe = swipe_detector.update(wrist_x, time.monotonic() * 1000)
                if swipe != GestureType.NONE:
                    gesture = swipe
                if pinch_seek_detector is not None and gesture in (
                    GestureType.PINCH_INDEX, GestureType.PINCH_MIDDLE,
                    GestureType.PINCH_RING, GestureType.PINCH_PINKY,
                ):
                    pinch_swipe = pinch_seek_detector.update(
                        gesture, wrist_x, time.monotonic() * 1000
                    )
                    if pinch_swipe != GestureType.NONE:
                        gesture = pinch_swipe

            sm.update_clutch(
                clutch_gesture,
                clutch_handedness,
                command_gesture=gesture,
                use_left_fist=clutch_cfg.get("left_fist_active", True),
                use_victory_toggle=True,
            )
            sm.feed_gesture(gesture, handedness, action_map)

            now = time.monotonic()
            if now - last_print >= 5.0:
                fps = frame_count / (now - last_print) if last_print else 0
                status = "ACTIVE" if sm.active else "PASSIVE"
                print(f"  FPS: {fps:.1f} | {status} | hand: {'detected' if command_hand else '-'}")
                frame_count = 0
                last_print = now

    except KeyboardInterrupt:
        pass
    finally:
        camera.release()
        tracker.close()


def run_with_ui() -> None:
    """Pencere açılır; kamera arka planda yüklenir (splash yok)."""
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print(f"UI başlatılamadı (PySide6 gerekli): {e}")
        run_headless()
        return

    app = QApplication(sys.argv)

    def _preload() -> None:
        import cv2  # noqa: F401
        from app.core.camera import Camera, CameraConfig  # noqa: F401
        from app.core.preprocess import preprocess  # noqa: F401
        from app.core.gestures import (  # noqa: F401
            get_clutch_hand, get_command_hand, get_primary_gesture_smoothed,
            draw_landmarks_on_frame, PinchSeekDetector, SwipeDetector,
        )
    import threading
    t = threading.Thread(target=_preload, daemon=True)
    t.start()
    t.join(timeout=12)

    from app.ui.window import MainWindow
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--headless":
        run_headless()
    else:
        run_with_ui()
