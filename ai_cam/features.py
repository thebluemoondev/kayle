"""Trích xuất đặc trưng bất biến cho cử chỉ động: tọa độ 3D chuẩn hóa + góc gập ngón + vận tốc động học."""

from typing import Any

import numpy as np

from ai_cam.config import FINGER_FLEXION_JOINTS

SINGLE_HAND_STATIC_DIM = 68  # 63 (21x3 landmarks) + 5 (góc gập 5 ngón)
TWO_HAND_STATIC_DIM = SINGLE_HAND_STATIC_DIM * 2


def extract_single_hand_features(hand_obj: dict[str, Any] | None) -> np.ndarray:
    """
    Trích xuất vector 68 chiều cho 1 bàn tay:
    - 63 chiều: tọa độ (x,y,z) tịnh tiến theo cổ tay (0) và chuẩn hóa theo độ dài bàn tay ||p9 - p0||.
    - 5 chiều: góc gập khớp ngón tay (độc lập với góc xoay bàn tay).
    """
    if not hand_obj or not hand_obj.get("landmarks"):
        return np.zeros(SINGLE_HAND_STATIC_DIM, dtype=np.float32)

    coords = np.array(
        [[p["x"], p["y"], p["z"]] for p in hand_obj["landmarks"]],
        dtype=np.float32,
    )
    if coords.shape != (21, 3):
        return np.zeros(SINGLE_HAND_STATIC_DIM, dtype=np.float32)

    shifted = coords - coords[0]
    scale = float(np.linalg.norm(shifted[9, :2]))
    if scale < 1e-5:
        scale = float(np.linalg.norm(shifted[9]))
    if scale < 1e-5:
        scale = 1.0

    norm_landmarks = (shifted / scale).flatten()

    angles = np.zeros(len(FINGER_FLEXION_JOINTS), dtype=np.float32)
    for idx, (a, b, d) in enumerate(FINGER_FLEXION_JOINTS):
        v1 = coords[b] - coords[a]
        v2 = coords[d] - coords[b]
        n1 = float(np.linalg.norm(v1)) + 1e-6
        n2 = float(np.linalg.norm(v2)) + 1e-6
        cos_val = float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))
        angles[idx] = float(np.arccos(cos_val) / np.pi) * 1.4

    return np.concatenate([norm_landmarks, angles]).astype(np.float32)


def frame_to_feature_vector(frame_dict: dict[str, Any]) -> np.ndarray:
    """
    Ghép đặc trưng 2 tay (136 chiều: [MediaPipe Left 68 | MediaPipe Right 68]).
    Tương thích hoàn toàn với toàn bộ JSON mẫu trong gesture_templates/.
    """
    left_vec = np.zeros(SINGLE_HAND_STATIC_DIM, dtype=np.float32)
    right_vec = np.zeros(SINGLE_HAND_STATIC_DIM, dtype=np.float32)
    unlabeled = []

    for h in frame_dict.get("hands", []):
        label = h.get("handedness", "")
        if label == "Left":
            left_vec = extract_single_hand_features(h)
        elif label == "Right":
            right_vec = extract_single_hand_features(h)
        else:
            unlabeled.append(h)

    for h in unlabeled:
        if np.all(left_vec == 0):
            left_vec = extract_single_hand_features(h)
        elif np.all(right_vec == 0):
            right_vec = extract_single_hand_features(h)

    return np.concatenate([left_vec, right_vec], axis=0)


def append_kinematic_velocity(static_seq: np.ndarray, vel_weight: float = 0.42) -> np.ndarray:
    """Bổ sung đặc trưng vận tốc giữa các khung hình [Pose+Angle | Velocity] cho DTW."""
    if len(static_seq) == 0:
        return static_seq
    vel = np.zeros_like(static_seq)
    if len(static_seq) > 1:
        vel[1:] = (static_seq[1:] - static_seq[:-1]) * vel_weight
    return np.concatenate([static_seq, vel], axis=1)


def compute_motion_energy(static_seq: np.ndarray | None) -> float:
    """Đo năng lượng chuyển động tay để lọc nhiễu khi tay đứng yên."""
    if static_seq is None or len(static_seq) < 2:
        return 0.0
    return float(np.mean(np.std(static_seq, axis=0)))
