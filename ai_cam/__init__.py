"""Gói AI & Camera cho điều khiển đầu ngón giữa tay trái và nhận diện chiêu thức DTW."""

from ai_cam.camera_worker import CameraGestureWorker
from ai_cam.features import compute_motion_energy, extract_single_hand_features, frame_to_feature_vector
from ai_cam.gesture_dtw import (
    GestureRecognizerState,
    SkillTemplateSet,
    evaluate_live_windows,
    fast_dtw_distance,
    load_templates,
)
from ai_cam.movement_controller import LeftHandMovementController, MovementState

__all__ = [
    "CameraGestureWorker",
    "GestureRecognizerState",
    "LeftHandMovementController",
    "MovementState",
    "SkillTemplateSet",
    "compute_motion_energy",
    "evaluate_live_windows",
    "extract_single_hand_features",
    "fast_dtw_distance",
    "frame_to_feature_vector",
    "load_templates",
]
