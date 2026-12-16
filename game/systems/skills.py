"""Định nghĩa kỹ năng kiếm quyết, hồi chiêu, phím tắt và hướng dẫn thu mẫu tay."""

from dataclasses import dataclass

from game.config import (
    COOLDOWN_GOI_KIEM,
    COOLDOWN_HO_THE,
    COOLDOWN_KIEM_TRAN,
    COOLDOWN_VAY_KIEM,
)


@dataclass(frozen=True)
class SkillSpec:
    skill_id: str
    display_name: str
    hotkey_label: str
    cooldown: float
    qi_cost: float
    hand_type: str  # "2 tay" | "1 tay phải"
    gesture_guide: str
    combat_desc: str
    accent: tuple[int, int, int]


SKILL_SPECS: list[SkillSpec] = [
    SkillSpec(
        skill_id="goi_kiem",
        display_name="Triệu Hồi Phi Kiếm",
        hotkey_label="G / 1",
        cooldown=COOLDOWN_GOI_KIEM,
        qi_cost=10.0,
        hand_type="2 tay",
        gesture_guide="Hai tay chắp kiếm quyết trước ngực rồi mở rộng sang hai bên.",
        combat_desc="Kiếm mặc định ẩn; kết ấn gọi Thanh Sương & Kim Ô lơ lửng sau lưng.",
        accent=(92, 232, 215),
    ),
    SkillSpec(
        skill_id="vay_kiem_don",
        display_name="Ngự Kiếm Trảm",
        hotkey_label="Space / J",
        cooldown=COOLDOWN_VAY_KIEM,
        qi_cost=8.0,
        hand_type="1 tay phải",
        gesture_guide="Tay phải dựng ngón trỏ-giữa (kiếm chỉ) vẩy dứt khoát từ trên xuống.",
        combat_desc="Phóng phi kiếm tự truy kích mục tiêu gần nhất cùng vệt lụa kiếm khí.",
        accent=(255, 205, 90),
    ),
    SkillSpec(
        skill_id="kiem_tran",
        display_name="Vạn Kiếm Quy Tông",
        hotkey_label="E / 2",
        cooldown=COOLDOWN_KIEM_TRAN,
        qi_cost=34.0,
        hand_type="2 tay",
        gesture_guide="Hai tay đưa từ dưới vòng lên cao tạo hình vòng tròn trận pháp.",
        combat_desc="Khai mở Bát Quái Kiếm Trận, triệu mưa kiếm giáng xuống quanh mục tiêu.",
        accent=(185, 130, 255),
    ),
    SkillSpec(
        skill_id="ho_the",
        display_name="Hộ Thể Kiếm Thuẫn",
        hotkey_label="Q / 3",
        cooldown=COOLDOWN_HO_THE,
        qi_cost=24.0,
        hand_type="1 tay phải",
        gesture_guide="Tay phải xòe bàn tay đẩy tròn một vòng trước thân bảo hộ.",
        combat_desc="Triệu vòng kiếm hộ thể xoay quanh thân, triệt tiêu đạn & đẩy lùi quái.",
        accent=(115, 235, 165),
    ),
]

SKILL_MAP: dict[str, SkillSpec] = {s.skill_id: s for s in SKILL_SPECS}
