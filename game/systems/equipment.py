"""Hệ thống Trang Bị (6 ô) & Ngoại Trang Thiên Dực Kayle tận dụng trọn bộ tài nguyên Deep-Night UXUI."""

from __future__ import annotations

from dataclasses import dataclass

RARITY_COLORS: dict[str, tuple[int, int, int]] = {
    "common": (182, 192, 206),
    "uncommon": (108, 228, 154),
    "rare": (98, 204, 255),
    "epic": (198, 128, 255),
    "legendary": (255, 206, 84),
    "mythic": (255, 92, 118),
}

RARITY_LABELS: dict[str, str] = {
    "common": "Phàm Phẩm",
    "uncommon": "Linh Phẩm",
    "rare": "Huyền Phẩm",
    "epic": "Địa Phẩm",
    "legendary": "Thiên Phẩm",
    "mythic": "Thần Phẩm",
}

EQUIPMENT_SLOTS: tuple[tuple[str, str, str], ...] = (
    ("head", "Thiên Quán", "dragon_slot_head"),
    ("chest", "Chiến Bào", "dragon_slot_chest"),
    ("boots", "Kinh Công Hài", "dragon_slot_boots"),
    ("weapon", "Thánh Kiếm", "dragon_slot_weapon"),
    ("ring", "Linh Giới", "dragon_slot_ring"),
    ("charm", "Hộ Mệnh Phù", "dragon_slot_neck"),
)


@dataclass(frozen=True)
class GearItem:
    """Một món trang bị có chỉ số thật cộng trực tiếp vào Thiên Dực Kayle."""

    item_id: str
    name: str
    slot: str  # "weapon" | "head" | "chest" | "boots" | "ring" | "charm"
    rarity: str  # "common" | "uncommon" | "rare" | "epic" | "legendary" | "mythic"
    icon_key: str  # Tên file (không .png) trong assets/deep_night/gear/
    cost: int
    lore: str
    hp_bonus: int = 0
    dmg_pct: float = 0.0
    speed_pct: float = 0.0
    cd_pct: float = 0.0
    extra_swords: int = 0
    immortal_bonus: int = 0

    def stat_summary(self) -> str:
        parts: list[str] = []
        if self.hp_bonus:
            parts.append(f"+{self.hp_bonus} HP")
        if self.dmg_pct:
            parts.append(f"+{int(round(self.dmg_pct * 100))}% Công")
        if self.speed_pct:
            parts.append(f"+{int(round(self.speed_pct * 100))}% Tốc")
        if self.cd_pct:
            parts.append(f"-{int(round(self.cd_pct * 100))}% Hồi chiêu")
        if self.extra_swords:
            parts.append(f"+{self.extra_swords} Phi Kiếm")
        if self.immortal_bonus:
            parts.append(f"+{self.immortal_bonus} Khiên Bất Tử")
        return " • ".join(parts) if parts else "Trang bị khởi đầu"


@dataclass(frozen=True)
class CosmeticSkin:
    """Một bộ Ngoại Trang Thiên Dực thay đổi hào quang, màu cánh & màu phi kiếm của Kayle."""

    skin_id: str
    name: str
    rarity: str
    icon_key: str
    cost: int
    lore: str
    aura_rgb: tuple[int, int, int]
    tint_rgb: tuple[int, int, int]
    sword_tint: tuple[int, int, int]
    bonus_desc: str
    dmg_pct: float = 0.0
    speed_pct: float = 0.0
    hp_bonus: int = 0


GEAR_CATALOG: tuple[GearItem, ...] = (
    # --- VŨ KHÍ (THÁNH KIẾM) ---
    GearItem("sw_starter", "Thanh Vân Thiết Kiếm", "weapon", "common", "dn_evo_sword_t1", 0, "Thanh kiếm đầu tiên Lão Kiếm Sư trao khi Kayle giáng trần.", dmg_pct=0.06),
    GearItem("sw_jade", "Thanh Sương Ngọc Kiếm", "weapon", "rare", "dn_evo_sword_t3", 120, "Ngưng tụ thanh phong rừng trúc, mỗi đường kiếm cắt gió như lụa.", hp_bonus=15, dmg_pct=0.16),
    GearItem("sw_holy", "Thánh Quang Phán Quyết", "weapon", "legendary", "dn_sword24_holy", 260, "Kiếm thánh Cửu Trùng tái hiện, gọi thêm 1 thanh phi kiếm hộ vệ.", dmg_pct=0.25, extra_swords=1),
    GearItem("sw_eclipse", "Nhật Thực Vạn Kiếm", "weapon", "mythic", "dn_evo_sword_t6", 440, "Kết tinh ánh sáng Kayle và bóng tối Morgana — tối thượng kiếm đạo.", dmg_pct=0.35, cd_pct=0.10, extra_swords=1),
    # --- THIÊN QUÁN (MÃO / VƯƠNG MIỆN) ---
    GearItem("hd_starter", "Băng Trán Thanh Vân", "head", "common", "dn_helm_valkyrie", 0, "Dải lụa ngọc giữ thanh tâm trước yêu khí giang hồ.", hp_bonus=15),
    GearItem("hd_valkyrie", "Thiên Dực Chiến Quán", "head", "epic", "dn_helm_valkyrie", 180, "Mão bạc đúc theo hình đôi cánh thiên thần phán quyết.", hp_bonus=35, cd_pct=0.08),
    GearItem("hd_crown", "Vương Miện Cửu Trùng", "head", "legendary", "dn_helm_crown", 330, "Vương miện xưa trên ngai vàng thiên giới của Kayle.", hp_bonus=55, dmg_pct=0.12, cd_pct=0.10),
    # --- CHIẾN BÀO ---
    GearItem("ch_starter", "Tiên Bào Sơ Nhập", "chest", "common", "dn_cloak_royal", 0, "Chiến bào trắng thủy mặc nhẹ nhàng khi mới xuống núi.", hp_bonus=20),
    GearItem("ch_paladin", "Thánh Quang Kim Giáp", "chest", "epic", "dn_armor_paladin", 200, "Giáp vàng dệt từ linh khí Cổ Tự, chống chịu vượt trội.", hp_bonus=50, dmg_pct=0.08),
    GearItem("ch_berserk", "Huyết Ma Chiến Khải", "chest", "mythic", "dn_armor_berserker", 380, "Rèn lại từ tàn giáp Huyết Ma Lão Tổ — bộc phát sát khí ngút trời.", hp_bonus=70, dmg_pct=0.18),
    # --- KINH CÔNG HÀI ---
    GearItem("bt_starter", "Thanh Phong Hài", "boots", "common", "dn_boots_winged", 0, "Đôi hài nhẹ giúp bước kinh công thanh thoát giữa rừng trúc.", speed_pct=0.06),
    GearItem("bt_winged", "Thiên Dực Phi Hài", "boots", "rare", "dn_boots_winged", 150, "Đính lông vũ vàng giúp lướt gió nhanh như tia chớp.", speed_pct=0.14, cd_pct=0.06),
    GearItem("bt_gale", "Lăng Ba Tiên Hài", "boots", "legendary", "skill_wing", 290, "Bước chân không chạm đất, né tránh đạn Boss cực mượt.", hp_bonus=25, speed_pct=0.22, cd_pct=0.10),
    # --- LINH GIỚI (NHẪN) ---
    GearItem("rg_jade", "Thanh Ngọc Giới Chỉ", "ring", "uncommon", "dn_ring_ruby", 90, "Chiếc nhẫn ngọc bích tăng tốc độ tụ ấn linh khí.", dmg_pct=0.10, cd_pct=0.05),
    GearItem("rg_ruby", "Huyết Ngọc Ma Giới", "ring", "epic", "dn_ring_ruby", 220, "Tỏa ánh đỏ rực của Huyết Nguyệt, khuếch đại sát thương kiếm.", hp_bonus=25, dmg_pct=0.18),
    GearItem("rg_rune", "Cửu Cung Kiếm Ấn Giới", "ring", "legendary", "dn_gloves_spiked", 350, "Khắc Cửu Cung Lạc Thư — xuất chiêu liên hoàn thần tốc.", dmg_pct=0.22, cd_pct=0.12),
    # --- HỘ MỆNH PHÙ ---
    GearItem("cm_holy", "Thánh Quang Hộ Phù", "charm", "rare", "dn_charm_holy", 160, "Lá bùa Sư Thái Vô Trần gia trì, bảo vệ kinh mạch.", hp_bonus=30, cd_pct=0.08),
    GearItem("cm_bulwark", "Kim Cương Bất Hoại Thuẫn", "charm", "epic", "dn_shield_bulwark", 260, "Chặn đứng một đòn chí tử của Đại Boss khi sinh tử ngàn cân.", hp_bonus=60, immortal_bonus=1),
    GearItem("cm_morgana", "Song Dực Ma Phù", "charm", "mythic", "dn_shield_demon", 410, "Tín vật Morgana trao chị gái Kayle trước Huyết Ma Tế Đàn.", hp_bonus=45, dmg_pct=0.20, immortal_bonus=1),
)

GEAR_MAP: dict[str, GearItem] = {g.item_id: g for g in GEAR_CATALOG}

STARTER_OWNED_GEAR: tuple[str, ...] = ("sw_starter", "hd_starter", "ch_starter", "bt_starter")
STARTER_EQUIPPED_GEAR: dict[str, str] = {
    "weapon": "sw_starter",
    "head": "hd_starter",
    "chest": "ch_starter",
    "boots": "bt_starter",
}

# Phần thưởng trang bị mở khóa tự động khi vượt từng ải
STAGE_CLEAR_GEAR_REWARDS: dict[int, tuple[str, str]] = {
    1: ("sw_jade", "kayle_jade_bamboo"),
    2: ("hd_valkyrie", ""),
    3: ("sw_holy", "kayle_frost_valkyrie"),
    4: ("sw_eclipse", "kayle_morgana_eclipse"),
}

COSMETIC_CATALOG: tuple[CosmeticSkin, ...] = (
    CosmeticSkin(
        skin_id="kayle_golden_seraph",
        name="Thiên Dực Kim Quang",
        rarity="legendary",
        icon_key="skill_wing",
        cost=0,
        lore="Ngoại trang nguyên bản của Thiên Thần Phán Quyết Kayle với đôi cánh vàng rực rỡ.",
        aura_rgb=(255, 214, 96),
        tint_rgb=(255, 255, 255),
        sword_tint=(255, 240, 185),
        bonus_desc="Hào quang Kim Quang • +5% Sát Thương",
        dmg_pct=0.05,
    ),
    CosmeticSkin(
        skin_id="kayle_jade_bamboo",
        name="Thanh Vân Kiếm Tiên",
        rarity="epic",
        icon_key="dn_cloak_royal",
        cost=180,
        lore="Tiên bào ngọc bích thủy mặc hòa cùng kiếm khí Rừng Trúc Thanh Vân.",
        aura_rgb=(88, 242, 192),
        tint_rgb=(194, 255, 228),
        sword_tint=(130, 255, 214),
        bonus_desc="Hào quang Ngọc Bích • +10% Tốc Chạy & +20 HP",
        speed_pct=0.10,
        hp_bonus=20,
    ),
    CosmeticSkin(
        skin_id="kayle_frost_valkyrie",
        name="Hàn Băng Võ Thần",
        rarity="legendary",
        icon_key="skill_frost",
        cost=280,
        lore="Thánh y băng tinh kết từ Hàn Băng Kiếm Trì — tỏa sương lam lạnh giá.",
        aura_rgb=(104, 236, 255),
        tint_rgb=(196, 242, 255),
        sword_tint=(138, 246, 255),
        bonus_desc="Hào quang Hàn Băng • +12% Công & +30 HP",
        dmg_pct=0.12,
        hp_bonus=30,
    ),
    CosmeticSkin(
        skin_id="kayle_morgana_eclipse",
        name="Song Dực Nhật Thực",
        rarity="mythic",
        icon_key="skill_bloodblade",
        cost=380,
        lore="Giao hòa Thánh Quang Kayle & Hắc Dực Morgana — vầng nhật thực tím kim uy nghi.",
        aura_rgb=(218, 118, 255),
        tint_rgb=(234, 190, 255),
        sword_tint=(224, 142, 255),
        bonus_desc="Hào quang Song Dực • +18% Công & +10% Tốc",
        dmg_pct=0.18,
        speed_pct=0.10,
    ),
)

COSMETIC_MAP: dict[str, CosmeticSkin] = {c.skin_id: c for c in COSMETIC_CATALOG}


@dataclass(frozen=True)
class EquipmentTotals:
    """Tổng chỉ số cộng thêm từ toàn bộ trang bị + ngoại trang đang mặc."""

    hp_bonus: int = 0
    dmg_pct: float = 0.0
    speed_pct: float = 0.0
    cd_pct: float = 0.0
    extra_swords: int = 0
    immortal_bonus: int = 0
    cosmetic: CosmeticSkin = COSMETIC_CATALOG[0]


def compute_equipment_totals(equipped_gear: dict[str, str], equipped_cosmetic_id: str) -> EquipmentTotals:
    hp = 0
    dmg = 0.0
    spd = 0.0
    cd = 0.0
    swords = 0
    imm = 0
    for slot_id, item_id in equipped_gear.items():
        item = GEAR_MAP.get(item_id)
        if item is not None and item.slot == slot_id:
            hp += item.hp_bonus
            dmg += item.dmg_pct
            spd += item.speed_pct
            cd += item.cd_pct
            swords += item.extra_swords
            imm += item.immortal_bonus
    skin = COSMETIC_MAP.get(equipped_cosmetic_id, COSMETIC_CATALOG[0])
    hp += skin.hp_bonus
    dmg += skin.dmg_pct
    spd += skin.speed_pct
    return EquipmentTotals(
        hp_bonus=hp,
        dmg_pct=dmg,
        speed_pct=spd,
        cd_pct=min(0.45, cd),
        extra_swords=swords,
        immortal_bonus=imm,
        cosmetic=skin,
    )
