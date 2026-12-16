"""Cấu hình tập trung cho module AI, Camera, Feature Engineering, DTW và tối ưu di chuyển."""

from pathlib import Path
import sys


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def _runtime_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = _bundle_root()
RUNTIME_ROOT = _runtime_root()
AI_CAM_DIR = PROJECT_ROOT / "ai_cam"
MODEL_PATH = str(
    AI_CAM_DIR / "hand_landmarker.task"
    if (AI_CAM_DIR / "hand_landmarker.task").exists()
    else PROJECT_ROOT / "hand_landmarker.task"
)
BUNDLED_TEMPLATES_DIR = PROJECT_ROOT / "gesture_templates"
TEMPLATES_DIR = RUNTIME_ROOT / "gesture_templates"

# Kết nối 21 điểm mốc bàn tay MediaPipe
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# Bộ 3 điểm tính góc gập 5 ngón tay (MCP - PIP - TIP)
FINGER_FLEXION_JOINTS = [
    (1, 2, 4),    # Ngón cái
    (5, 6, 8),    # Ngón trỏ
    (9, 10, 12),  # Ngón giữa
    (13, 14, 16), # Ngón áp út
    (17, 18, 20), # Ngón út
]

# Thông số Camera
CAM_INDEX = 0
CAM_WIDTH = 640
CAM_HEIGHT = 360
CAM_ASPECT_RATIO = CAM_WIDTH / CAM_HEIGHT
CAM_FPS = 60
PIP_WIDTH = 240
PIP_HEIGHT = 135

# Thông số MediaPipe HandLandmarker
MIN_DETECTION_CONFIDENCE = 0.45
MIN_TRACKING_CONFIDENCE = 0.45

# Thông số nhận diện chiêu thức DTW (Pose + Finger Angles + Velocity)
SLIDING_WINDOW_SEC = 1.65
EVAL_INTERVAL_SEC = 0.16
MAX_SEQ_STEPS = 28
SAKOE_CHIBA_RADIUS = 7
SCALE_FACTOR = 4.0
DEFAULT_UNLOCK_THRESHOLD = 62.0
MIN_CONSECUTIVE_HITS = 2
MIN_HAND_MOTION = 0.020
MIN_SCORE_MARGIN = 6.0  # Chênh lệch tối thiểu so với chiêu đứng thứ 2 để tránh nhảy loạn
GLOBAL_SKILL_GAP_SEC = 0.45

# Hồi chiêu mặc định theo từng kỹ năng (giây)
SKILL_COOLDOWNS = {
    "goi_kiem": 1.10,
    "vay_kiem_don": 0.55,
    "kiem_tran": 10.0,
    "ho_the": 2.5,
}
DEFAULT_SKILL_COOLDOWN_SEC = 1.0

# Chế độ di chuyển tay trái (theo đầu ngón giữa - landmark 12)
MOVE_MODE_JOYSTICK = "joystick"
MOVE_MODE_ZONE = "zone"

# One-Euro Filter (tọa độ chuẩn hóa đẳng hướng): đứng yên không rung, vẩy không trễ
ONE_EURO_MIN_CUTOFF = 1.4
ONE_EURO_BETA = 7.5
ONE_EURO_D_CUTOFF = 1.0

# Adaptive Floating Joystick (tính theo đơn vị chiều cao khung hình đẳng hướng)
JOYSTICK_DEADZONE = 0.018
JOYSTICK_MAX_RADIUS = 0.140
ANCHOR_FOLLOW_RATIO = 1.25
ANCHOR_LOST_GRACE_SEC = 0.35
MOVE_COAST_GRACE_SEC = 0.18
PINCH_RECENTER_DIST = 0.042

# Screen-Zone Direct (vị trí đầu ngón giữa ở nửa trái màn hình camera)
ZONE_CENTER = (0.25, 0.48)
ZONE_DEADZONE = 0.032
ZONE_MAX_RADIUS = 0.185
