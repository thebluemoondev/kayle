"""Bộ bọc MediaPipe HandLandmarker và phân tách tay trái / tay phải người dùng."""

from dataclasses import dataclass
from typing import Any

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from ai_cam.config import (
    MIN_DETECTION_CONFIDENCE,
    MIN_TRACKING_CONFIDENCE,
    MODEL_PATH,
)


@dataclass
class SplitHandsResult:
    """Kết quả bàn tay sau khi phân tách theo tay thật của người dùng (trên ảnh đã lật gương)."""

    user_left_hand: dict[str, Any] | None
    user_right_hand: dict[str, Any] | None
    all_hands: list[dict[str, Any]]


def extract_hands_from_result(result: Any) -> list[dict[str, Any]]:
    """Chuyển kết quả MediaPipe sang danh sách dict chuẩn để dùng cho DTW và ghi mẫu."""
    hands_list: list[dict[str, Any]] = []
    if not result or not result.hand_landmarks:
        return hands_list

    for i, hand_lms in enumerate(result.hand_landmarks):
        label = "Unknown"
        score = 0.0
        if result.handedness and i < len(result.handedness):
            top = result.handedness[i][0]
            label = top.category_name
            score = float(top.score)

        hands_list.append(
            {
                "handedness": label,
                "score": score,
                "landmarks": [
                    {"x": float(lm.x), "y": float(lm.y), "z": float(lm.z)}
                    for lm in hand_lms
                ],
            }
        )
    return hands_list


def split_user_hands(result: Any) -> SplitHandsResult:
    """
    Phân tách tay trái thật (di chuyển) và tay phải thật (tung chiêu) trên frame đã cv2.flip(frame, 1).

    Lưu ý: Trên ảnh đã lật gương, MediaPipe thường gắn nhãn:
    - Tay trái thật của người dùng (bên trái ảnh, x < 0.5) -> 'Right'
    - Tay phải thật của người dùng (bên phải ảnh, x >= 0.5) -> 'Left'
    """
    all_hands = extract_hands_from_result(result)
    user_left = None
    user_right = None

    for hand_obj in all_hands:
        label = hand_obj["handedness"]
        mid_x = hand_obj["landmarks"][9]["x"]
        is_user_left = (label == "Right") or (label == "Unknown" and mid_x < 0.48)

        if is_user_left:
            if user_left is None or hand_obj["score"] > user_left["score"]:
                user_left = hand_obj
        else:
            if user_right is None or hand_obj["score"] > user_right["score"]:
                # Giữ nguyên nhãn 'Left' (hoặc đổi 'Unknown' -> 'Left') để khớp hoàn toàn với template đã thu
                if hand_obj["handedness"] == "Unknown":
                    hand_obj = {**hand_obj, "handedness": "Left"}
                user_right = hand_obj

    return SplitHandsResult(
        user_left_hand=user_left,
        user_right_hand=user_right,
        all_hands=all_hands,
    )


class HandTracker:
    """Quản lý vòng đời MediaPipe HandLandmarker ở chế độ VIDEO."""

    def __init__(
        self,
        model_path: str = MODEL_PATH,
        num_hands: int = 2,
        min_detection_confidence: float = MIN_DETECTION_CONFIDENCE,
        min_tracking_confidence: float = MIN_TRACKING_CONFIDENCE,
    ):
        base_options = python.BaseOptions(model_asset_path=model_path)
        self._options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=num_hands,
            min_hand_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._detector = None

    def __enter__(self) -> "HandTracker":
        self._detector = vision.HandLandmarker.create_from_options(self._options)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._detector is not None:
            self._detector.close()
            self._detector = None

    def detect(self, rgb_frame, timestamp_ms: int):
        if self._detector is None:
            raise RuntimeError("HandTracker phải được dùng bên trong khối 'with'.")
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        return self._detector.detect_for_video(mp_image, timestamp_ms)
