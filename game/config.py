"""Cấu hình trung tâm cho game 2D Kiếm Hiệp Ngự Kiếm Giang Hồ."""

from dataclasses import dataclass
from pathlib import Path
import sys

from ai_cam.config import SKILL_COOLDOWNS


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
DATA_DIR = RUNTIME_ROOT / "data"
PROFILE_PATH = DATA_DIR / "profile.json"
ASSETS_DIR = PROJECT_ROOT / "assets"

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
GAME_TITLE = "Kayle: Thiên Dực Ngự Kiếm — 2D Thủy Mặc Kiếm Hiệp"

TILE_SIZE = 32
ARENA_LEFT = 56
ARENA_RIGHT = SCREEN_WIDTH - 56
ARENA_TOP = 84
ARENA_BOTTOM = SCREEN_HEIGHT - 108

# Thông số nhân vật kiếm khách
PLAYER_RADIUS = 16
PLAYER_BASE_HP = 130
PLAYER_BASE_QI = 100.0
PLAYER_QI_REGEN = 14.0
PLAYER_BASE_SPEED = 275.0
PLAYER_IFRAME_SEC = 0.55

# Kinh công (Dash)
DASH_SPEED = 740.0
DASH_DURATION = 0.17
DASH_COOLDOWN = 0.85
DASH_QI_COST = 10.0

# Thông số Phi Kiếm
SWORD_ORBIT_DIST = 34.0
SWORD_SPEED = 940.0
SWORD_RETURN_SPEED = 860.0
SWORD_HIT_RADIUS = 28.0
SWORD_BASE_DAMAGE = 26

# Hồi chiêu kỹ năng (đồng bộ với ai_cam/config.py)
COOLDOWN_GOI_KIEM = SKILL_COOLDOWNS.get("goi_kiem", 1.10)
COOLDOWN_VAY_KIEM = SKILL_COOLDOWNS.get("vay_kiem_don", 0.55)
COOLDOWN_KIEM_TRAN = SKILL_COOLDOWNS.get("kiem_tran", 10.0)
COOLDOWN_HO_THE = SKILL_COOLDOWNS.get("ho_the", 2.5)


@dataclass(frozen=True)
class StageConfig:
    """Thông tin từng khu vực (Võ Quán + 4 Ải giang hồ)."""

    stage_id: int
    name: str
    subtitle: str
    theme: str  # "dojo" | "bamboo" | "temple" | "ice" | "blood"
    waves: int
    base_enemies: int
    boss_kind: str | None
    boss_name: str | None
    boss_title: str | None
    ambient_color: tuple[int, int, int]
    accent_color: tuple[int, int, int]


STAGES: list[StageConfig] = [
    StageConfig(
        stage_id=0,
        name="Võ Quán Thanh Vân",
        subtitle="Màn Luyện Tập: Gọi Kiếm & Vẩy Kiếm Đơn",
        theme="dojo",
        waves=1,
        base_enemies=3,
        boss_kind=None,
        boss_name=None,
        boss_title=None,
        ambient_color=(24, 30, 36),
        accent_color=(230, 195, 105),
    ),
    StageConfig(
        stage_id=1,
        name="Thanh Vân Sơn Đạo",
        subtitle="Ải I — Rừng Trúc Sơn Tặc",
        theme="bamboo",
        waves=8,
        base_enemies=9,
        boss_kind="boss_blade",
        boss_name="Hắc Phong Đao Khách",
        boss_title="Sơn Trại Đại Đương Gia",
        ambient_color=(18, 32, 26),
        accent_color=(110, 225, 160),
    ),
    StageConfig(
        stage_id=2,
        name="Cổ Tự Hoang Phế",
        subtitle="Ải II — Tà Đạo Trú Ngụ",
        theme="temple",
        waves=9,
        base_enemies=11,
        boss_kind="boss_monk",
        boss_name="U Minh Tà Sư",
        boss_title="Cổ Tự Chưởng Ấn",
        ambient_color=(28, 22, 34),
        accent_color=(200, 145, 255),
    ),
    StageConfig(
        stage_id=3,
        name="Hàn Băng Kiếm Trì",
        subtitle="Ải III — Tuyết Vực Vô Cực",
        theme="ice",
        waves=10,
        base_enemies=12,
        boss_kind="boss_ice",
        boss_name="Băng Cung Yêu Hậu",
        boss_title="Chủ Nhân Kiếm Trì",
        ambient_color=(16, 28, 44),
        accent_color=(115, 225, 255),
    ),
    StageConfig(
        stage_id=4,
        name="Huyết Ma Tế Đàn",
        subtitle="Ải IV — Quyết Chiến Đỉnh Tế Đàn",
        theme="blood",
        waves=12,
        base_enemies=14,
        boss_kind="boss_blood",
        boss_name="Huyết Ma Lão Tổ",
        boss_title="Ma Giáo Chí Tôn",
        ambient_color=(36, 14, 18),
        accent_color=(255, 95, 105),
    ),
]
