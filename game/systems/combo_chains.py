"""Hệ thống Tổ Hợp Chiêu Thức Nhiều Bước: Tuyệt Kỹ Ẩn Nhất Kiếm Đoạt Thiên Địa + 10 Đại Kiếm Trận Sàn (>= 20s)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class UltimateComboSpec:
    combo_id: str
    title: str
    hanzi_title: str
    hanzi_timings: tuple[float, ...]
    hanzi_palette: tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]
    subtitle: str
    steps: tuple[str, ...]
    accent: tuple[int, int, int]
    damage_mult: float
    effect_summary: str
    is_secret: bool = False
    has_cutscene: bool = True
    floor_style: str = ""
    duration_sec: float = 0.0
    radius: float = 0.0


ULTIMATE_COMBOS: list[UltimateComboSpec] = [
    # === TUYỆT KỸ ẨN DUY NHẤT CÓ VIDEO FULL HD (6 ĐỘNG TÁC) ===
    UltimateComboSpec(
        combo_id="nhat_kiem_doat_thien_dia",
        title="NHẤT KIẾM ĐOẠT THIÊN ĐỊA",
        hanzi_title="一 剑 夺 天 地",
        hanzi_timings=(0.20, 0.48, 0.78, 1.04, 1.24),
        hanzi_palette=((255, 238, 118), (196, 108, 255), (82, 236, 255)),
        subtitle="Bí mật 6 ấn: Gọi Kiếm ×5 → Kiếm Trận (G → G → G → G → G → E)",
        steps=("goi_kiem", "goi_kiem", "goi_kiem", "goi_kiem", "goi_kiem", "kiem_tran"),
        accent=(192, 112, 255),
        damage_mult=4.8,
        effect_summary="Sau hoạt ảnh Full HD, Đại Kiếm giáng xuống cắm đất & phóng sét 3 sắc xanh dương – vàng – tím toàn map.",
        is_secret=True,
        has_cutscene=True,
    ),
    # === 10 ĐẠI KIẾM TRẬN SÀN (KHÔNG HOẠT ẢNH, QUY MÔ LỚN 430–520px, TỒN TẠI 20–26s, ĐỀU >= 4 ĐỘNG TÁC) ===
    UltimateComboSpec(
        combo_id="bat_quai_luong_nghi",
        title="BÁT QUÁI LƯỠNG NGHI ĐẠI TRẬN",
        hanzi_title="八 卦 两 仪 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((250, 248, 236), (255, 214, 92), (168, 132, 255)),
        subtitle="4 ấn: E → Q → E → Q (22s • R=430)",
        steps=("kiem_tran", "ho_the", "kiem_tran", "ho_the"),
        accent=(255, 224, 124),
        damage_mult=4.2,
        effect_summary="Đại Trận Thái Cực 2 tầng xoay ngược 22s (R=430): xóa đạn liên tục, hồi máu, hộ thể & phóng lôi âm dương.",
        is_secret=False,
        has_cutscene=False,
        floor_style="taiji",
        duration_sec=22.0,
        radius=430.0,
    ),
    UltimateComboSpec(
        combo_id="chu_tuoc_phan_thien",
        title="CHU TƯỚC PHẦN THIÊN ĐẠI TRẬN",
        hanzi_title="朱 雀 焚 天 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((255, 118, 52), (255, 220, 88), (255, 58, 48)),
        subtitle="4 ấn: Space → Space → E → Space (20.5s • R=450)",
        steps=("vay_kiem_don", "vay_kiem_don", "kiem_tran", "vay_kiem_don"),
        accent=(255, 114, 48),
        damage_mult=5.0,
        effect_summary="Đại Trận Ngũ Giác Chu Tước 20.5s (R=450): 5 hỏa cầu quay quanh & liên hoàn hỏa trụ thiêu đốt toàn trận.",
        is_secret=False,
        has_cutscene=False,
        floor_style="phoenix",
        duration_sec=20.5,
        radius=450.0,
    ),
    UltimateComboSpec(
        combo_id="huyen_bang_cuu_u",
        title="HUYỀN BĂNG CỬU U ĐẠI TRẬN",
        hanzi_title="玄 冰 九 幽 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((108, 236, 255), (218, 252, 255), (76, 152, 255)),
        subtitle="4 ấn: Q → Q → E → Space (23s • R=460)",
        steps=("ho_the", "ho_the", "kiem_tran", "vay_kiem_don"),
        accent=(98, 228, 255),
        damage_mult=4.6,
        effect_summary="Đại Trận Lục Giác Huyền Băng 23s (R=460): đóng băng làm chậm sâu 60% quái & phóng băng thương sét lam.",
        is_secret=False,
        has_cutscene=False,
        floor_style="frost",
        duration_sec=23.0,
        radius=460.0,
    ),
    UltimateComboSpec(
        combo_id="that_tinh_bac_dau",
        title="THẤT TINH BẮC ĐẨU ĐẠI TRẬN",
        hanzi_title="七 星 北 斗 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((126, 216, 255), (255, 238, 142), (168, 146, 255)),
        subtitle="4 ấn: E → Space → Space → E (22s • R=470)",
        steps=("kiem_tran", "vay_kiem_don", "vay_kiem_don", "kiem_tran"),
        accent=(142, 214, 255),
        damage_mult=5.4,
        effect_summary="Tinh Đồ Bắc Đẩu 7 đỉnh 22s (R=470): 7 cột thiên tinh khai trận & giáng liên hoàn tinh lôi xuyên giáp.",
        is_secret=False,
        has_cutscene=False,
        floor_style="big_dipper",
        duration_sec=22.0,
        radius=470.0,
    ),
    UltimateComboSpec(
        combo_id="thanh_long_pha_van",
        title="THANH LONG PHÁ VÂN ĐẠI TRẬN",
        hanzi_title="青 龙 破 云 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((58, 246, 174), (166, 255, 224), (74, 216, 255)),
        subtitle="4 ấn: G → G → E → Space (22.5s • R=455)",
        steps=("goi_kiem", "goi_kiem", "kiem_tran", "vay_kiem_don"),
        accent=(64, 244, 176),
        damage_mult=4.9,
        effect_summary="Song Xoáy Thanh Long ngọc bích 22.5s (R=455): cuộn lốc hút quái về tâm & trảm kiếm khí ngọc liên tục.",
        is_secret=False,
        has_cutscene=False,
        floor_style="dragon",
        duration_sec=22.5,
        radius=455.0,
    ),
    UltimateComboSpec(
        combo_id="bach_ho_sat_phat",
        title="BẠCH HỔ SÁT PHẠT ĐẠI TRẬN",
        hanzi_title="白 虎 杀 伐 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((246, 250, 255), (184, 220, 255), (255, 224, 132)),
        subtitle="4 ấn: Space → E → Space → E (20s • R=445)",
        steps=("vay_kiem_don", "kiem_tran", "vay_kiem_don", "kiem_tran"),
        accent=(234, 244, 255),
        damage_mult=5.8,
        effect_summary="Lưới Kiếm Bạch Hổ 20s (R=445): 100% bạo kích chí mạng kèm liên hoàn kiếm trảm bạch kim xé toàn vùng.",
        is_secret=False,
        has_cutscene=False,
        floor_style="tiger",
        duration_sec=20.0,
        radius=445.0,
    ),
    UltimateComboSpec(
        combo_id="tran_hon_kim_cuong",
        title="TRẤN HỒN KIM CƯƠNG ĐẠI TRẬN",
        hanzi_title="镇 魂 金 刚 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((255, 220, 82), (255, 248, 198), (255, 162, 56)),
        subtitle="4 ấn: Q → E → Q → E (25s • R=440)",
        steps=("ho_the", "kiem_tran", "ho_the", "kiem_tran"),
        accent=(255, 214, 78),
        damage_mult=4.4,
        effect_summary="Mạn Đà La Kim Cương 25s (R=440): xóa đạn liên tục, hồi 30% HP + tự hồi máu & bất tử hộ thể trong trận.",
        is_secret=False,
        has_cutscene=False,
        floor_style="vajra",
        duration_sec=25.0,
        radius=440.0,
    ),
    UltimateComboSpec(
        combo_id="huyet_sat_tu_la",
        title="HUYẾT SÁT TU LA ĐẠI TRẬN",
        hanzi_title="血 杀 修 罗 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((252, 56, 86), (186, 20, 56), (255, 146, 122)),
        subtitle="4 ấn: Space → Q → Space → E (21s • R=460)",
        steps=("vay_kiem_don", "ho_the", "vay_kiem_don", "kiem_tran"),
        accent=(244, 62, 92),
        damage_mult=6.0,
        effect_summary="Huyết Trận Tu La 21s (R=460): 8 huyết kiếm quay quanh, chém huyết trảm cực mạnh & hút máu liên tục.",
        is_secret=False,
        has_cutscene=False,
        floor_style="blood",
        duration_sec=21.0,
        radius=460.0,
    ),
    UltimateComboSpec(
        combo_id="thai_hu_tinh_ha",
        title="THÁI HƯ TINH HÀ ĐẠI TRẬN",
        hanzi_title="太 虚 星 河 阵",
        hanzi_timings=(0.14, 0.30, 0.46, 0.62, 0.78),
        hanzi_palette=((186, 118, 255), (86, 216, 255), (246, 196, 255)),
        subtitle="5 ấn: E → E → Q → Space → E (24s • R=495)",
        steps=("kiem_tran", "kiem_tran", "ho_the", "vay_kiem_don", "kiem_tran"),
        accent=(182, 122, 255),
        damage_mult=6.5,
        effect_summary="Ngân Hà Hư Không 24s (R=495): hố đen kéo mạnh toàn bộ quái về tâm & nổ tinh vân kèm hư không lôi.",
        is_secret=False,
        has_cutscene=False,
        floor_style="galaxy",
        duration_sec=24.0,
        radius=495.0,
    ),
    UltimateComboSpec(
        combo_id="cuu_cung_van_kiem",
        title="CỬU CUNG VẠN KIẾM ĐẠI TRẬN",
        hanzi_title="九 宫 万 剑 大 阵",
        hanzi_timings=(0.12, 0.25, 0.38, 0.51, 0.64, 0.77),
        hanzi_palette=((255, 212, 92), (88, 242, 216), (255, 136, 76)),
        subtitle="5 ấn: G → E → G → E → Space (26s • R=520)",
        steps=("goi_kiem", "kiem_tran", "goi_kiem", "kiem_tran", "vay_kiem_don"),
        accent=(255, 206, 98),
        damage_mult=7.2,
        effect_summary="Cửu Cung Khổng Lồ 26s (R=520): 36 mưa kiếm khai trận, 9 kiếm quang quay quanh & liên tục triệu kiếm toàn cung.",
        is_secret=False,
        has_cutscene=False,
        floor_style="nine_palaces",
        duration_sec=26.0,
        radius=520.0,
    ),
]

ULTIMATE_MAP: dict[str, UltimateComboSpec] = {u.combo_id: u for u in ULTIMATE_COMBOS}
FLOOR_FORMATION_IDS: tuple[str, ...] = tuple(u.combo_id for u in ULTIMATE_COMBOS if not u.has_cutscene)


class ComboChainTracker:
    """Theo dõi chuỗi cử chỉ/kỹ năng liên hoàn để kích hoạt Tuyệt Kỹ Ẩn & 10 Đại Kiếm Trận Sàn."""

    def __init__(self, step_timeout_sec: float = 5.5) -> None:
        self.step_timeout_sec = step_timeout_sec
        self.active_seq: list[str] = []
        self.timer: float = 0.0
        self.completed_ultimates: int = 0

    def reset(self) -> None:
        self.active_seq.clear()
        self.timer = 0.0

    def update(self, dt: float) -> None:
        if self.active_seq and self.timer > 0.0:
            self.timer -= dt
            if self.timer <= 0.0:
                self.reset()

    def would_advance(self, skill_id: str) -> bool:
        """Kiểm tra nếu tung thêm skill_id có tiếp nối chuỗi ấn hoặc hoàn thành 1 chiêu thức hay không."""
        probe = self.active_seq + [skill_id]
        for ult in ULTIMATE_COMBOS:
            n = len(ult.steps)
            if len(probe) >= n and tuple(probe[-n:]) == ult.steps:
                return True
        if self.active_seq:
            cur_plus = tuple(probe)
            for start in range(len(cur_plus)):
                cand = cur_plus[start:]
                if len(cand) > len(self.active_seq) and any(
                    len(cand) < len(u.steps) and u.steps[: len(cand)] == cand for u in ULTIMATE_COMBOS
                ):
                    return True
        return False

    def register_skill(self, skill_id: str) -> UltimateComboSpec | None:
        """Ghi nhận 1 bước chiêu thức; nếu hoàn thành tổ hợp sẽ trả về UltimateComboSpec."""
        self.active_seq.append(skill_id)
        self.timer = self.step_timeout_sec

        # Kiểm tra khớp hậu tố dài nhất trước (6 bước -> 5 bước -> 4 bước)
        ordered = sorted(ULTIMATE_COMBOS, key=lambda u: len(u.steps), reverse=True)
        for ult in ordered:
            n = len(ult.steps)
            if len(self.active_seq) >= n and tuple(self.active_seq[-n:]) == ult.steps:
                self.reset()
                self.completed_ultimates += 1
                return ult

        # Giữ hậu tố dài nhất còn khớp tiền tố của ít nhất 1 tổ hợp
        best_prefix: list[str] = []
        for start in range(len(self.active_seq)):
            cand = tuple(self.active_seq[start:])
            if any(len(cand) < len(u.steps) and u.steps[: len(cand)] == cand for u in ULTIMATE_COMBOS):
                best_prefix = list(cand)
                break
        self.active_seq = best_prefix
        if not self.active_seq:
            self.timer = 0.0
        return None

    def get_progress_rows(self, include_secret: bool = False) -> list[tuple[UltimateComboSpec, int]]:
        """Trả về tiến độ hiện tại (số bước đã hoàn thành) của từng chiêu thức để hiển thị trên HUD."""
        cur = tuple(self.active_seq)
        rows: list[tuple[UltimateComboSpec, int]] = []
        for ult in ULTIMATE_COMBOS:
            if ult.is_secret and not include_secret:
                continue
            matched = 0
            if cur and len(cur) < len(ult.steps) and ult.steps[: len(cur)] == cur:
                matched = len(cur)
            rows.append((ult, matched))
        return rows
