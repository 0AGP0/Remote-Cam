"""
Rule-based gesture tespiti. MediaPipe landmark'larından gesture adı.
"""
from __future__ import annotations

import numpy as np
import cv2

from .gesture_types import GestureType
from .hand_types import HandResult, LandmarkIndex

__all__ = ["GestureType", "HandResult", "LandmarkIndex"]

_HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
    (0, 9), (9, 10), (10, 11), (11, 12), (0, 13), (13, 14), (14, 15), (15, 16),
    (0, 17), (17, 18), (18, 19), (19, 20), (5, 9), (9, 13), (13, 17),
)


def _dist(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a[:2] - b[:2]))


def _dist3d(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b))


def draw_landmarks_on_frame(
    image_bgr: np.ndarray,
    landmarks: np.ndarray,
    color: tuple[int, int, int] = (0, 255, 0),
    flip_x: bool = True,
) -> None:
    if landmarks is None or landmarks.shape[0] < 21:
        return
    h, w = image_bgr.shape[:2]
    pts: list[tuple[int, int]] = []
    for i in range(min(21, landmarks.shape[0])):
        x, y = float(landmarks[i, 0]), float(landmarks[i, 1])
        if flip_x:
            x = 1.0 - x
        px, py = int(x * w), int(y * h)
        pts.append((px, py))
    for (i, j) in _HAND_CONNECTIONS:
        if i < len(pts) and j < len(pts):
            cv2.line(image_bgr, pts[i], pts[j], color, 1, cv2.LINE_AA)
    tip_radius = 4
    for i in (4, 8, 12, 16, 20):
        if i < len(pts):
            cv2.circle(image_bgr, pts[i], tip_radius, color, -1, cv2.LINE_AA)
    for i, p in enumerate(pts):
        if i in (4, 8, 12, 16, 20):
            continue
        cv2.circle(image_bgr, p, 2, color, -1, cv2.LINE_AA)


def smooth_landmarks(
    landmarks: np.ndarray,
    prev: np.ndarray | None,
    alpha: float = 0.72,
    outlier_threshold: float = 0.0,
    tips_alpha: float | None = None,
    recovery_threshold: float = 0.0,
    recovery_alpha: float = 0.92,
    pinch_approach_ratio: float = 0.75,
    tips_alpha_fast: float = 0.32,
) -> np.ndarray:
    if prev is None or prev.shape != landmarks.shape:
        return landmarks.copy()

    # Tüm el büyük sıçrama yaptıysa (zor açı, model kararsız) önceki pozu çok ağır yumuşatmayla koru
    if recovery_threshold > 0:
        displacements = np.linalg.norm(landmarks - prev, axis=1)
        max_d = float(np.max(displacements))
        mean_d = float(np.mean(displacements))
        if max_d > recovery_threshold or mean_d > recovery_threshold * 0.6:
            out = (recovery_alpha * prev + (1.0 - recovery_alpha) * landmarks).astype(np.float32)
            return out

    out = (alpha * prev + (1.0 - alpha) * landmarks).astype(np.float32)
    if outlier_threshold > 0:
        alpha_strong = 0.72
        for i in range(landmarks.shape[0]):
            d = float(np.linalg.norm(landmarks[i] - prev[i]))
            if d > outlier_threshold:
                out[i] = (alpha_strong * prev[i] + (1.0 - alpha_strong) * landmarks[i]).astype(np.float32)

    # Parmak uçları: pinch yaklaşırken daha hızlı güncelle (noktaların değmesi için)
    tip_indices = (4, 8, 12, 16, 20)
    if tips_alpha is not None and tips_alpha > 0:
        use_fast = False
        if pinch_approach_ratio > 0 and landmarks.shape[0] > 12:
            wrist = landmarks[0]
            middle_mcp = landmarks[9]
            hand_scale = float(np.linalg.norm(wrist - middle_mcp))
            if hand_scale < 1e-4:
                hand_scale = 0.15
            thumb_tip = landmarks[4]
            for idx in (8, 12, 16, 20):
                if idx < landmarks.shape[0]:
                    d = float(np.linalg.norm(thumb_tip - landmarks[idx]))
                    if (d / hand_scale) < pinch_approach_ratio:
                        use_fast = True
                        break
        effective_tips_alpha = tips_alpha_fast if use_fast else tips_alpha
        for i in tip_indices:
            if i < out.shape[0]:
                out[i] = (effective_tips_alpha * prev[i] + (1.0 - effective_tips_alpha) * out[i]).astype(np.float32)
    return out


def _finger_extended_vec(
    landmarks: np.ndarray,
    tip_idx: int,
    pip_idx: int,
    mcp_idx: int,
    min_dot: float = 0.0,
) -> bool:
    """Parmak açık mı: TIP->PIP ile PIP->MCP aynı yönde. Düşük eşik = açılı elde de açık sayılır."""
    tip = landmarks[tip_idx, :2]
    pip = landmarks[pip_idx, :2]
    mcp = landmarks[mcp_idx, :2]
    v1 = tip - pip
    v2 = pip - mcp
    d1, d2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if d1 < 1e-6 or d2 < 1e-6:
        return False
    return float(np.dot(v1 / d1, v2 / d2)) > min_dot


def _finger_closed(landmarks: np.ndarray, tip_idx: int, pip_idx: int, mcp_idx: int, max_dot: float = 0.2) -> bool:
    """Parmak kapalı mı: TIP->PIP yönü MCP->PIP ile ters (bükük). Hafif eşik = açılı elde de yumruk sayılır."""
    tip = landmarks[tip_idx, :2]
    pip = landmarks[pip_idx, :2]
    mcp = landmarks[mcp_idx, :2]
    v1 = tip - pip
    v2 = pip - mcp
    d1, d2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if d1 < 1e-6 or d2 < 1e-6:
        return True
    return float(np.dot(v1 / d1, v2 / d2)) < max_dot


def classify_static(
    landmarks: np.ndarray,
    handedness: str | None = None,
    pinch_depth_tolerance_ratio: float = 0.40,
    prev_gesture: GestureType | None = None,
) -> GestureType:
    """
    Baş parmak + hangi parmak birleşiyor (pinch)? 3D mesafe oranına göre karar verilir.
    Yan dönük el: Pinch sayılan parmak hem 3D’de hem derinlikte (z) baş parmağa en yakın olmalı;
    parmaklar değmiyorsa (farklı derinlikte) bu tutarlılık bozulur ve pinch reddedilir. Avuç yönü zorunlu değil.
    """
    thumb_tip = landmarks[LandmarkIndex.THUMB_TIP]
    index_tip = landmarks[LandmarkIndex.INDEX_TIP]
    middle_tip = landmarks[LandmarkIndex.MIDDLE_TIP]
    ring_tip = landmarks[LandmarkIndex.RING_TIP]
    pinky_tip = landmarks[LandmarkIndex.PINKY_TIP]
    wrist = landmarks[0]
    middle_mcp = landmarks[9]

    # V işareti (pinch'ten önce)
    index_ext = _finger_extended_vec(landmarks, 8, 6, 5)
    middle_ext = _finger_extended_vec(landmarks, 12, 10, 9)
    ring_ext = _finger_extended_vec(landmarks, 16, 14, 13)
    pinky_ext = _finger_extended_vec(landmarks, 20, 18, 17)
    if index_ext and middle_ext and not ring_ext and not pinky_ext:
        # Açılı elde V yanlış tetiklenmesin diye hafif anatomik kontrol (takas varsa NONE)
        index_mcp_v = landmarks[5]
        middle_mcp_v = landmarks[9]
        d_i_to_own = _dist3d(index_tip, index_mcp_v)
        d_i_to_mid = _dist3d(index_tip, middle_mcp_v)
        d_m_to_own = _dist3d(middle_tip, middle_mcp_v)
        d_m_to_idx = _dist3d(middle_tip, index_mcp_v)
        # Bariz takas: işaret ucu orta MCP'ye çok daha yakın veya orta uç işaret MCP'ye çok daha yakın
        if d_i_to_mid < d_i_to_own * 0.85 or d_m_to_idx < d_m_to_own * 0.85:
            return GestureType.NONE
        return GestureType.VICTORY

    # Yumruk (clutch için)
    index_closed = _finger_closed(landmarks, 8, 6, 5)
    middle_closed = _finger_closed(landmarks, 12, 10, 9)
    ring_closed = _finger_closed(landmarks, 16, 14, 13)
    pinky_closed = _finger_closed(landmarks, 20, 18, 17)
    if index_closed and middle_closed and ring_closed and pinky_closed:
        return GestureType.FIST

    # Yumruk/gevşek yumruk iken pinch sayma: 3+ parmak kapalıysa NONE (yanlış pinch tetiklenmesin)
    closed_count = sum([index_closed, middle_closed, ring_closed, pinky_closed])
    if closed_count >= 3:
        return GestureType.NONE

    # Pinch: normalize 3D mesafe + histerezi (giriş/çıkış iki eşik = sınırda titreme yok)
    wrist, middle_mcp = landmarks[0], landmarks[9]
    scale_a = _dist3d(wrist, middle_mcp)
    scale_b = _dist3d(landmarks[5], landmarks[17])  # index MCP – pinky MCP (avuç genişliği)
    hand_scale = max(0.5 * (scale_a + scale_b), 0.01)
    enter_ratio = pinch_depth_tolerance_ratio * 0.9   # pinch'e girmek için daha sıkı
    exit_ratio = pinch_depth_tolerance_ratio * 1.2   # pinch'ten çıkmak için daha gevşek
    max_ratio = exit_ratio if (prev_gesture in (
        GestureType.PINCH_INDEX, GestureType.PINCH_MIDDLE, GestureType.PINCH_RING, GestureType.PINCH_PINKY
    )) else enter_ratio
    margin = 0.05
    second_min = 0.38
    candidates = [
        (_dist3d(thumb_tip, index_tip) / hand_scale, GestureType.PINCH_INDEX),
        (_dist3d(thumb_tip, middle_tip) / hand_scale, GestureType.PINCH_MIDDLE),
        (_dist3d(thumb_tip, ring_tip) / hand_scale, GestureType.PINCH_RING),
        (_dist3d(thumb_tip, pinky_tip) / hand_scale, GestureType.PINCH_PINKY),
    ]
    candidates.sort(key=lambda t: t[0])
    best_r, best_gesture = candidates[0]
    second_r = candidates[1][0]
    if best_r >= max_ratio or (second_r - best_r) < margin or second_r < second_min:
        return GestureType.NONE
    index_mcp, middle_mcp = landmarks[5], landmarks[9]
    if best_gesture in (GestureType.PINCH_INDEX, GestureType.PINCH_MIDDLE) and (second_r - best_r) < 0.10:
        if best_gesture == GestureType.PINCH_INDEX:
            if _dist3d(index_tip, middle_mcp) < _dist3d(index_tip, index_mcp):
                return GestureType.PINCH_MIDDLE
        else:
            if _dist3d(middle_tip, index_mcp) < _dist3d(middle_tip, middle_mcp):
                return GestureType.PINCH_INDEX
    return best_gesture


def get_primary_gesture(result: HandResult | None) -> tuple[GestureType, str | None]:
    """Ana gesture (tek el)."""
    if result is None:
        return GestureType.NONE, None
    g = classify_static(result.landmarks, result.handedness)
    return g, result.handedness


def get_primary_gesture_smoothed(
    result: HandResult | None,
    prev_landmarks: np.ndarray | None,
    alpha: float = 0.72,
    outlier_threshold: float = 0.08,
    tips_alpha: float | None = None,
    recovery_threshold: float = 0.12,
    recovery_alpha: float = 0.92,
    pinch_depth_tolerance_ratio: float = 0.40,
    prev_gesture: GestureType | None = None,
) -> tuple[GestureType, str | None, np.ndarray | None]:
    """Landmark yumuşatıp sınıflandırır. prev_gesture histerezi için (pinch giriş/çıkış eşikleri)."""
    if result is None:
        return GestureType.NONE, None, None
    smoothed = smooth_landmarks(
        result.landmarks,
        prev_landmarks,
        alpha=alpha,
        outlier_threshold=outlier_threshold,
        tips_alpha=tips_alpha,
        recovery_threshold=recovery_threshold,
        recovery_alpha=recovery_alpha,
    )
    g = classify_static(
        smoothed, result.handedness,
        pinch_depth_tolerance_ratio=pinch_depth_tolerance_ratio,
        prev_gesture=prev_gesture,
    )
    return g, result.handedness, smoothed


def get_command_hand(left: HandResult | None, right: HandResult | None) -> HandResult | None:
    """
    Komut için sadece MediaPipe'ın "Left" etiketli eli (genelde senin sağ elin) kullanılır.
    Ayna/konumda "Right" etiketli el yanlış eşleşebildiği için Left = komut eli yapıyoruz.
    """
    return left if left else None


def get_clutch_hand(right: HandResult | None) -> HandResult | None:
    """Clutch (ACTIVE aç/kapa) için MediaPipe'ın Right etiketli eli (genelde senin sol elin)."""
    return right


# Swipe tespiti: daha düşük eşik ve biraz daha uzun süre = ileri/geri sarma kolay tetiklensin
class SwipeDetector:
    def __init__(self, window_frames: int = 5, min_dx: float = 0.13, max_time_ms: int = 450) -> None:
        self.window_frames = window_frames
        self.min_dx = min_dx
        self.max_time_ms = max_time_ms
        self._history: list[tuple[float, float]] = []
        self._last_swipe_emit: float = 0.0
        self._swipe_cooldown_ms: float = 700.0

    def update(self, wrist_x: float, timestamp_ms: float) -> GestureType:
        """Swipe var mı kontrol et. Tetikledikten sonra cooldown."""
        if timestamp_ms - self._last_swipe_emit < self._swipe_cooldown_ms:
            return GestureType.NONE
        self._history.append((wrist_x, timestamp_ms))
        if len(self._history) > self.window_frames:
            self._history.pop(0)
        if len(self._history) < self.window_frames:
            return GestureType.NONE

        x0, t0 = self._history[0]
        x1, t1 = self._history[-1]
        dt = (t1 - t0) / 1000.0 if t1 > t0 else 0
        if dt > self.max_time_ms / 1000.0:
            return GestureType.NONE

        dx = x1 - x0
        if dx > self.min_dx:
            self._last_swipe_emit = timestamp_ms
            return GestureType.SWIPE_RIGHT
        if dx < -self.min_dx:
            self._last_swipe_emit = timestamp_ms
            return GestureType.SWIPE_LEFT
        return GestureType.NONE


# Pinch + yatay bilek hareketi = seek (Gesture Controlled Media Player tarzı)
_PINCH_GESTURES = (
    GestureType.PINCH_INDEX,
    GestureType.PINCH_MIDDLE,
    GestureType.PINCH_RING,
    GestureType.PINCH_PINKY,
)


class PinchSeekDetector:
    """Pinch aktifken bilek yatay hareketi ile seek ileri/geri. Swipe'a alternatif veya ek."""
    def __init__(self, min_dx: float = 0.18, cooldown_ms: float = 400.0) -> None:
        self.min_dx = min_dx
        self.cooldown_ms = cooldown_ms
        self._pinch_start_x: float | None = None
        self._last_emit_ts: float = 0.0

    def update(
        self,
        gesture: GestureType,
        wrist_x: float,
        timestamp_ms: float,
    ) -> GestureType:
        """Pinch varken yatay hareket eşiği aşılırsa SWIPE_RIGHT/SWIPE_LEFT döner."""
        if gesture not in _PINCH_GESTURES:
            self._pinch_start_x = None
            return GestureType.NONE
        if timestamp_ms - self._last_emit_ts < self.cooldown_ms:
            return GestureType.NONE
        if self._pinch_start_x is None:
            self._pinch_start_x = wrist_x
            return GestureType.NONE
        dx = wrist_x - self._pinch_start_x
        if dx >= self.min_dx:
            self._last_emit_ts = timestamp_ms
            self._pinch_start_x = wrist_x
            return GestureType.SWIPE_RIGHT
        if dx <= -self.min_dx:
            self._last_emit_ts = timestamp_ms
            self._pinch_start_x = wrist_x
            return GestureType.SWIPE_LEFT
        return GestureType.NONE
