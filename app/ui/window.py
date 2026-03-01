"""
PySide6 ana pencere. Status, Gestures, Mouse, Camera, Profiles.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from threading import Thread
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QImage, QPixmap, QKeySequence, QShortcut, QIcon, QPainter, QColor, QAction
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QSystemTrayIcon,
    QMenu,
    QFrame,
)

# Pencere hafif import ile açılsın
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.core.config import load_config, save_config
from app.core.gesture_types import GestureType
from app.core.state_machine import StateMachine
if TYPE_CHECKING:
    from app.core.hand_tracker import HandTracker


def _make_tray_icon() -> QIcon:
    size = 32
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(0x1a, 0x73, 0xe8))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(2, 4, 28, 24, 6, 6)
    p.setBrush(QColor(0xff, 0xff, 0xff))
    p.drawEllipse(10, 10, 12, 12)
    p.end()
    icon = QIcon(pix)
    icon.addPixmap(pix, QIcon.Mode.Normal, QIcon.State.Off)
    return icon


class StatusTab(QWidget):
    """Kamera önizleme, FPS, MODE, ACTIVE."""
    _heavy_loaded_signal = Signal()
    camera_state_changed = Signal(bool)

    def __init__(self, parent=None, preloaded_camera=None, preloaded_tracker=None) -> None:
        super().__init__(parent)
        self._heavy_loaded_signal.connect(self._on_heavy_loaded, Qt.ConnectionType.QueuedConnection)
        self.config = load_config()
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        preview_card = QFrame()
        preview_card.setObjectName("previewCard")
        preview_card.setMinimumHeight(280)
        card_layout = QVBoxLayout(preview_card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        self.preview = QLabel()
        self.preview.setMinimumSize(320, 240)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet("background: #0d1117; border-radius: 12px;")
        self.preview.setText("")
        card_layout.addWidget(self.preview, 1)
        layout.addWidget(preview_card)

        self.status_label = QLabel(
            "MODE: REMOTE | ACTIVE: OFF | FPS: --\n"
            "Baş+İşaret=Oynat, Baş+Orta=Sessiz, Baş+Yüzük=Ses+, Baş+Serçe=Ses- · V=Tam ekran · Swipe=İleri/Geri"
        )
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.camera_toggle_btn = QPushButton("Kamerayı Durdur")
        self.camera_toggle_btn.setObjectName("primaryButton")
        self.camera_toggle_btn.setToolTip("Kamera ve el tanımayı durdurur (Ctrl+Alt+C)")
        self.camera_toggle_btn.clicked.connect(self._toggle_camera)
        layout.addWidget(self.camera_toggle_btn)

        if preloaded_camera is not None:
            self.camera = preloaded_camera
            self._camera_pre_opened = True
            self.tracker = preloaded_tracker
            from app.core.preprocess import preprocess
            from app.core.gestures import (
                get_clutch_hand,
                get_command_hand,
                get_primary_gesture_smoothed,
                draw_landmarks_on_frame,
                PinchSeekDetector,
                SwipeDetector,
            )
            self._preprocess_fn = preprocess
            self._get_clutch_hand_fn = get_clutch_hand
            self._get_command_hand_fn = get_command_hand
            self._get_primary_gesture_smoothed_fn = get_primary_gesture_smoothed
            self._draw_landmarks_on_frame_fn = draw_landmarks_on_frame
            self._swipe_detector = SwipeDetector(window_frames=5, min_dx=0.13, max_time_ms=450)
            pinch_seek_cfg = self.config.get("pinch_seek", {})
            self._pinch_seek_detector = PinchSeekDetector(
                min_dx=float(pinch_seek_cfg.get("min_dx", 0.18)),
                cooldown_ms=float(pinch_seek_cfg.get("cooldown_ms", 400)),
            ) if pinch_seek_cfg.get("enabled", True) else None
            self._heavy_loaded = True
        else:
            self.camera = None
            self._camera_pre_opened = False
            self.tracker = preloaded_tracker
        self._executor = None
        self.sm = StateMachine(
            confirm_frames=self.config.get("gesture_confirm_frames", 2),
            neutral_required_frames=self.config.get("neutral_required_frames", 1),
            trigger_lockout_sec=self.config.get("trigger_lockout_sec", 0.32),
            pinch_hold_sec=self.config.get("pinch_hold_sec", 0.45),
            default_cooldown_ms=self.config.get("default_cooldown_ms", 700),
            global_cooldown_ms=self.config.get("global_cooldown_ms", 450),
            on_action=lambda a, h: self._get_executor() and self._get_executor().execute(a),
        )
        self._smoothing_alpha = self.config.get("landmark_smoothing_alpha", 0.72)
        self._outlier_threshold = self.config.get("landmark_outlier_threshold", 0.08)
        self._tips_alpha = self.config.get("landmark_tips_alpha")
        self._recovery_threshold = self.config.get("landmark_recovery_threshold", 0.12)
        self._recovery_alpha = self.config.get("landmark_recovery_alpha", 0.92)
        self._pinch_depth_ratio = self.config.get("pinch_depth_tolerance_ratio", 0.40)

        self._action_map = build_action_map(self.config)
        self._ll = self.config.get("low_light", {})
        self._clutch = self.config.get("clutch", {})

        self._fps_counter = 0
        self._fps_last = 0.0
        self._fail_count = 0
        self._camera_ok = False
        self._swipe_detector = None
        self._pinch_seek_detector = None
        self._heavy_loaded = False
        self._preprocess_fn = None
        self._get_clutch_hand_fn = None
        self._get_command_hand_fn = None
        self._get_primary_gesture_smoothed_fn = None
        self._draw_landmarks_on_frame_fn = None
        self._tracker_error: str | None = None
        self._tracker_pending: list = []
        self._prev_landmarks: dict = {}
        self._prev_command_gesture = None
        self._prev_clutch_gesture = None
        self._camera_paused = False
        self._tracker_status = "bekleniyor"
        self._tracker_loading_in_load_all = False

    def _get_executor(self):
        if self._executor is None:
            from app.core.actions import ActionExecutor
            self._executor = ActionExecutor(profile=self.config.get("profile", "YouTube"))
        return self._executor

    def _toggle_camera(self) -> None:
        """Kamerayı durdur veya yeniden başlat."""
        if self._camera_paused:
            self._resume_camera()
        else:
            self._pause_camera()

    def _pause_camera(self) -> None:
        """Kamerayı ve frame timer'ı durdur; kaynak tasarrufu."""
        if self.camera is None:
            return
        self._camera_paused = True
        if hasattr(self, "_timer"):
            self._timer.stop()
        self.camera.release()
        self.preview.setText("Kamera durduruldu.\nBaşlatmak için \"Kamerayı Başlat\" veya Ctrl+Alt+C.")
        self.status_label.setText("MODE: REMOTE | Kamera kapalı | FPS: --\nEl komutları kullanılamaz.")
        self.camera_toggle_btn.setText("Kamerayı Başlat")
        self.camera_state_changed.emit(False)

    def _resume_camera(self) -> None:
        """Kamerayı yeniden aç ve frame timer'ı başlat."""
        if self.camera is None:
            return
        self._camera_paused = False
        self.camera_toggle_btn.setEnabled(False)
        self.camera_toggle_btn.setText("Başlatılıyor...")
        self.preview.setText("Kamera başlatılıyor...")
        self._camera_open_done = False
        self._camera_open_failed = False

        def open_camera_thread() -> None:
            if self.camera.open():
                self._camera_open_done = True
            else:
                self._camera_open_failed = True

        Thread(target=open_camera_thread, daemon=True).start()

        def check_camera_ready() -> None:
            if self._camera_open_failed:
                self.preview.setText("Kamera açılamadı. Lütfen cihazı kontrol edin.")
                self._camera_paused = True
                self.camera_toggle_btn.setText("Kamerayı Başlat")
                self.camera_toggle_btn.setEnabled(True)
                return
            if not self._camera_open_done:
                QTimer.singleShot(80, check_camera_ready)
                return
            self.camera_toggle_btn.setText("Kamerayı Durdur")
            self.camera_toggle_btn.setEnabled(True)
            self._start_frame_timer_and_tracker()
            self.camera_state_changed.emit(True)

        QTimer.singleShot(80, check_camera_ready)

    def toggle_active(self) -> None:
        """Klavye kısayolu ile ACTIVE aç/kapa."""
        self.sm.set_active(not self.sm.active)

    def start(self) -> None:
        """Onceden kamera/tracker yoksa arka planda yukle (pencere acik, bekleme yok)."""
        if self._camera_pre_opened and self.camera is not None:
            self.status_label.setText(
                "MODE: REMOTE | ACTIVE: OFF | FPS: --\n"
                "Baş+İşaret=Oynat, Baş+Orta=Sessiz, Baş+Yüzük=Ses+, Baş+Serçe=Ses- · V=Tam ekran · Swipe=İleri/Geri"
            )
            self.camera_toggle_btn.setText("Kamerayı Durdur")
            self._start_frame_timer_and_tracker()
            return
        def load_all() -> None:
            try:
                self._tracker_loading_in_load_all = True
                from app.core.camera import Camera, CameraConfig
                cam_cfg = self.config.get("camera", {})
                self.camera = Camera(CameraConfig(
                    device=cam_cfg.get("device", 0),
                    width=640,
                    height=480,
                    fps=min(30, int(cam_cfg.get("fps", 30))),
                    auto_exposure=cam_cfg.get("auto_exposure", True),
                    brightness=cam_cfg.get("brightness"),
                    contrast=cam_cfg.get("contrast"),
                    exposure=cam_cfg.get("exposure"),
                ))
                if not self.camera.open():
                    self.camera = None
                else:
                    for _ in range(3):
                        self.camera.read()
                self._heavy_loaded = True
                self._heavy_loaded_signal.emit()
                from app.core.preprocess import preprocess
                from app.core.gestures import (
                    get_clutch_hand,
                    get_command_hand,
                    get_primary_gesture_smoothed,
                    draw_landmarks_on_frame,
                    PinchSeekDetector,
                    SwipeDetector,
                )
                self._preprocess_fn = preprocess
                self._get_clutch_hand_fn = get_clutch_hand
                self._get_command_hand_fn = get_command_hand
                self._get_primary_gesture_smoothed_fn = get_primary_gesture_smoothed
                self._draw_landmarks_on_frame_fn = draw_landmarks_on_frame
                self._swipe_detector = SwipeDetector(window_frames=5, min_dx=0.13, max_time_ms=450)
                pinch_seek_cfg = self.config.get("pinch_seek", {})
                if pinch_seek_cfg.get("enabled", True):
                    self._pinch_seek_detector = PinchSeekDetector(
                        min_dx=float(pinch_seek_cfg.get("min_dx", 0.18)),
                        cooldown_ms=float(pinch_seek_cfg.get("cooldown_ms", 400)),
                    )
                if self.camera is not None:
                    try:
                        from app.core import hand_tracker as ht_mod
                        ht_mod._ensure_model()
                        from app.core.hand_tracker import HandTracker
                        ht_cfg = self.config.get("hand_tracker", {})
                        self.tracker = HandTracker(
                            min_detection_confidence=ht_cfg.get("min_detection_confidence", 0.5),
                            min_tracking_confidence=ht_cfg.get("min_tracking_confidence", 0.5),
                        )
                    except Exception as te:
                        self._tracker_error = str(te)
                self._tracker_loading_in_load_all = False
            except Exception as e:
                self._tracker_error = str(e)
                self._heavy_loaded = True
                self._tracker_loading_in_load_all = False
                self._heavy_loaded_signal.emit()
        Thread(target=load_all, daemon=True).start()

    def _on_heavy_loaded(self) -> None:
        self.status_label.setText(
            "MODE: REMOTE | ACTIVE: OFF | FPS: --\n"
            "Baş+İşaret=Oynat, Baş+Orta=Sessiz, Baş+Yüzük=Ses+, Baş+Serçe=Ses- · V=Tam ekran · Swipe=İleri/Geri"
        )
        if self.camera is None:
            self.preview.setText("Kamera açılamadı. Lütfen cihazı kontrol edin.")
            return
        self.camera_toggle_btn.setText("Kamerayı Durdur")
        self._start_frame_timer_and_tracker()
        self.camera_state_changed.emit(True)

    def _start_frame_timer_and_tracker(self) -> None:
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_frame)
        self._timer.start(33)
        self._tracker_pending = []
        if self.tracker is not None:
            return
        if getattr(self, "_tracker_loading_in_load_all", False):
            return
        def load_tracker() -> None:
            try:
                from app.core import hand_tracker as ht_mod
                if getattr(ht_mod, "_shared_tracker", None) is not None:
                    t = ht_mod._shared_tracker
                    ht_mod._shared_tracker = None
                    self._tracker_pending.append(t)
                    return
                self._tracker_status = "model_indiriliyor"
                ht_mod._ensure_model()
                self._tracker_status = "yukleniyor"
                from app.core.hand_tracker import HandTracker
                ht_cfg = self.config.get("hand_tracker", {})
                t = HandTracker(
                    min_detection_confidence=ht_cfg.get("min_detection_confidence", 0.5),
                    min_tracking_confidence=ht_cfg.get("min_tracking_confidence", 0.5),
                )
                self._tracker_pending.append(t)
            except Exception as e:
                self._tracker_error = str(e)
        Thread(target=load_tracker, daemon=True).start()

    def _update_frame(self) -> None:
        if self._camera_paused or not self._heavy_loaded or self.camera is None:
            return
        ret, frame = self.camera.read()
        if not ret or frame is None:
            self._fail_count += 1
            if self._fail_count == 5:
                self.preview.setText("Kamera bağlantısı kesildi. Yeniden deneyin.")
            elif self._fail_count > 100:
                self._fail_count = 5
            return
        self._fail_count = 0
        self._camera_ok = True

        if self.tracker is None and self._tracker_pending:
            self.tracker = self._tracker_pending.pop()
        if self.tracker is None and self._tracker_error:
            self.preview.setText(f"El tanıma yüklenemedi:\n{self._tracker_error}\n\nİnternet bağlantısı ve %APPDATA%\\RemoteCam yazma izinlerini kontrol edin.")
            self.status_label.setText(f"Hata: {self._tracker_error}")
            return
        if self.tracker is None:
            h, w = frame.shape[:2]
            qimg = QImage(frame.data, w, h, w * 3, QImage.Format_BGR888)
            self.preview.setPixmap(QPixmap.fromImage(qimg))
            self.status_label.setText(
                "MODE: REMOTE | ACTIVE: OFF | FPS: --\n"
                "Baş+İşaret=Oynat, Baş+Orta=Sessiz, Baş+Yüzük=Ses+, Baş+Serçe=Ses- · V=Tam ekran · Swipe=İleri/Geri"
            )
            return

        out = self._preprocess_fn(
            frame,
            gamma=self._ll.get("gamma") if self._ll.get("enabled") else None,
            clahe=self._ll.get("clahe", False),
            denoise=self._ll.get("denoise", False),
            normalize_light=self.config.get("preprocess", {}).get("normalize_light", True),
        )
        result = self.tracker.process(out, draw=True)

        clutch_hand = self._get_clutch_hand_fn(result.right)
        if clutch_hand:
            prev = self._prev_landmarks.get("Right")
            clutch_gesture, clutch_handedness, clutch_next_prev = self._get_primary_gesture_smoothed_fn(
                clutch_hand, prev, alpha=self._smoothing_alpha,
                outlier_threshold=self._outlier_threshold, tips_alpha=self._tips_alpha,
                recovery_threshold=self._recovery_threshold, recovery_alpha=self._recovery_alpha,
                pinch_depth_tolerance_ratio=self._pinch_depth_ratio,
                prev_gesture=self._prev_clutch_gesture,
            )
            if clutch_next_prev is not None:
                self._prev_landmarks["Right"] = clutch_next_prev
            self._prev_clutch_gesture = clutch_gesture
        else:
            clutch_gesture, clutch_handedness, clutch_next_prev = GestureType.NONE, None, None
            if "Right" in self._prev_landmarks:
                del self._prev_landmarks["Right"]
            self._prev_clutch_gesture = None

        command_hand = self._get_command_hand_fn(result.left, result.right)
        if command_hand:
            prev = self._prev_landmarks.get(command_hand.handedness)
            gesture, handedness, command_next_prev = self._get_primary_gesture_smoothed_fn(
                command_hand, prev, alpha=self._smoothing_alpha,
                outlier_threshold=self._outlier_threshold, tips_alpha=self._tips_alpha,
                recovery_threshold=self._recovery_threshold, recovery_alpha=self._recovery_alpha,
                pinch_depth_tolerance_ratio=self._pinch_depth_ratio,
                prev_gesture=self._prev_command_gesture,
            )
            if command_next_prev is not None:
                self._prev_landmarks[command_hand.handedness] = command_next_prev
            self._prev_command_gesture = gesture
        else:
            gesture, handedness, command_next_prev = GestureType.NONE, None, None
            self._prev_command_gesture = None

        swipe_gesture = GestureType.NONE
        if command_hand:
            wrist_x = command_hand.landmarks[0][0]
            swipe_gesture = self._swipe_detector.update(wrist_x, time.monotonic() * 1000)
        if swipe_gesture != GestureType.NONE:
            gesture = swipe_gesture
        if command_hand and self._pinch_seek_detector is not None and gesture in (
            GestureType.PINCH_INDEX, GestureType.PINCH_MIDDLE,
            GestureType.PINCH_RING, GestureType.PINCH_PINKY,
        ):
            wrist_x = command_hand.landmarks[0][0]
            pinch_swipe = self._pinch_seek_detector.update(
                gesture, wrist_x, time.monotonic() * 1000
            )
            if pinch_swipe != GestureType.NONE:
                gesture = pinch_swipe

        self.sm.update_clutch(
            clutch_gesture,
            clutch_handedness,
            command_gesture=gesture,
            use_left_fist=self._clutch.get("left_fist_active", True),
            use_victory_toggle=True,
        )
        self.sm.feed_gesture(gesture, handedness, self._action_map)

        img = out.copy()
        if command_hand and command_next_prev is not None:
            self._draw_landmarks_on_frame_fn(img, command_next_prev, (0, 255, 0), flip_x=True)
        if clutch_hand and clutch_next_prev is not None:
            self._draw_landmarks_on_frame_fn(img, clutch_next_prev, (255, 165, 0), flip_x=True)

        h, w = img.shape[:2]
        qimg = QImage(img.data, w, h, w * 3, QImage.Format_BGR888)
        self.preview.setPixmap(QPixmap.fromImage(qimg))

        self._fps_counter += 1
        now = time.monotonic()
        fps = self._fps_counter / (now - self._fps_last) if self._fps_last else 0
        if self._fps_last == 0:
            self._fps_last = now
        elif now - self._fps_last >= 1.0:
            self._fps_counter = 0
            self._fps_last = now

        status = "ACTIVE" if self.sm.active else "PASSIVE"
        hand = "EL VAR" if command_hand else "-"
        self.status_label.setText(
            f"MODE: REMOTE | {status} | FPS: {fps:.0f} | {hand}\n"
            "Baş+İşaret=Oynat · Baş+Orta=Sessiz · Baş+Yüzük/Serçe=Ses · Swipe=İleri/Geri · V=Tam ekran"
        )

    def stop(self) -> None:
        self._camera_paused = True
        if hasattr(self, "_timer"):
            self._timer.stop()
        if self.camera is not None:
            self.camera.release()
        if self.tracker is not None:
            self.tracker.close()


def build_action_map(config: dict) -> dict:
    from app.core.gesture_types import GestureType
    gconf = config.get("gestures", {})
    mapping = {}
    for gname, action_key in [
        ("pinch_index", "PlayPause"),
        ("pinch_middle", "Mute"),
        ("pinch_ring", "VolumeUp"),
        ("pinch_pinky", "VolumeDown"),
        ("swipe_right", "SeekForward"),
        ("swipe_left", "SeekBackward"),
        ("victory", "Fullscreen"),
    ]:
        if gname not in gconf:
            continue
        meta = gconf[gname]
        action = meta.get("action", action_key)
        cooldown = meta.get("cooldown_ms", 600)
        repeat_interval = meta.get("repeat_interval_ms", 0)
        try:
            mapping[GestureType(gname)] = (action, cooldown, repeat_interval)
        except ValueError:
            pass
    return mapping


APP_STYLESHEET = """
    QMainWindow, QWidget { background-color: #161b22; }
    QTabWidget::pane {
        border: 1px solid #30363d;
        border-radius: 10px;
        background: #21262d;
        margin-top: 4px;
    }
    QTabBar::tab {
        background: #21262d;
        color: #8b949e;
        padding: 10px 20px;
        margin-right: 2px;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
    }
    QTabBar::tab:selected { background: #161b22; color: #e6edf3; }
    QTabBar::tab:hover:!selected { background: #30363d; }
    #previewCard {
        background: #0d1117;
        border: 1px solid #30363d;
        border-radius: 12px;
    }
    #statusLabel {
        color: #8b949e;
        font-size: 13px;
        line-height: 1.5;
        padding: 8px 0;
    }
    #primaryButton {
        background: #238636;
        color: white;
        border: none;
        border-radius: 8px;
        padding: 12px 20px;
        font-size: 14px;
        font-weight: bold;
    }
    #primaryButton:hover { background: #2ea043; }
    #primaryButton:pressed { background: #196c2e; }
    #primaryButton:disabled { background: #21262d; color: #8b949e; }
"""


class MainWindow(QMainWindow):
    def __init__(self, preloaded_camera=None, preloaded_tracker=None) -> None:
        super().__init__()
        self.setWindowTitle("RemoteCam — Media Remote + Air-Mouse")
        self.setMinimumSize(600, 500)
        self.resize(800, 620)
        self.setStyleSheet(APP_STYLESHEET)
        self.setWindowIcon(_make_tray_icon())

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)

        tabs = QTabWidget()
        self.status_tab = StatusTab(
            preloaded_camera=preloaded_camera,
            preloaded_tracker=preloaded_tracker,
        )
        tabs.addTab(self.status_tab, "Status")
        layout.addWidget(tabs)

        shortcut_active = QShortcut(QKeySequence("Ctrl+Alt+K"), self)
        shortcut_active.activated.connect(self.status_tab.toggle_active)
        shortcut_camera = QShortcut(QKeySequence("Ctrl+Alt+C"), self)
        shortcut_camera.activated.connect(self._toggle_camera_from_shortcut)

        self._tray = QSystemTrayIcon(self)
        self._tray.setIcon(_make_tray_icon())
        self._tray.setToolTip("RemoteCam — Kamera kapalı (tıkla: aç/kapa)")
        self._tray.activated.connect(self._on_tray_activated)
        menu = QMenu()
        act_toggle = QAction("Kamera aç / kapat (Ctrl+Alt+C)", self)
        act_toggle.triggered.connect(self.status_tab._toggle_camera)
        menu.addAction(act_toggle)
        menu.addSeparator()
        act_show = QAction("Pencereyi göster", self)
        act_show.triggered.connect(self.showNormal)
        act_show.triggered.connect(self.raise_)
        act_show.triggered.connect(self.activateWindow)
        menu.addAction(act_show)
        act_quit = QAction("Çıkış", self)
        act_quit.triggered.connect(QApplication.quit)
        menu.addAction(act_quit)
        self._tray.setContextMenu(menu)
        self._tray.show()

        self.status_tab.camera_state_changed.connect(self._on_camera_state_changed)

        QTimer.singleShot(0, self.status_tab.start)

    def _toggle_camera_from_shortcut(self) -> None:
        self.status_tab._toggle_camera()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.status_tab._toggle_camera()

    def _on_camera_state_changed(self, camera_on: bool) -> None:
        if camera_on:
            self._tray.setToolTip("RemoteCam — Kamera açık (tıkla: kapat)")
        else:
            self._tray.setToolTip("RemoteCam — Kamera kapalı (tıkla: aç)")

    def closeEvent(self, event) -> None:
        self.status_tab.stop()
        self._tray.hide()
        event.accept()
