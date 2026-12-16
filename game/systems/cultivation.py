"""Hệ thống Cảnh Giới Tu Tiên và Tâm Pháp Đột Phá."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CultivationRealm:
    name: str
    qi_needed: int
    damage_mult: float
    max_hp_bonus: int
    speed_bonus: float
    color: tuple[int, int, int]


REALMS: list[CultivationRealm] = [
    CultivationRealm("Luyện Khí", 100, 1.00, 0, 0.0, (130, 210, 235)),
    CultivationRealm("Trúc Cơ", 180, 1.18, 25, 18.0, (110, 235, 175)),
    CultivationRealm("Kim Đan", 280, 1.38, 55, 32.0, (255, 210, 88)),
    CultivationRealm("Nguyên Anh", 420, 1.62, 90, 48.0, (215, 135, 255)),
    CultivationRealm("Hóa Thần", 9999, 1.92, 135, 65.0, (255, 110, 120)),
]


@dataclass(frozen=True)
class MindArtCard:
    """Thẻ Tâm Pháp người chơi chọn sau mỗi ải hoặc khi đột phá."""

    art_id: str
    title: str
    subtitle: str
    description: str
    accent: tuple[int, int, int]


MIND_ART_POOL: list[MindArtCard] = [
    MindArtCard(
        art_id="thien_cuong",
        title="Thiên Cương Kiếm Trận",
        subtitle="Tăng Số Phi Kiếm",
        description="Triệu hồi thêm Tử Điện Kiếm thứ 3 sau lưng, sát thương kiếm tăng +18%.",
        accent=(185, 125, 255),
    ),
    MindArtCard(
        art_id="thanh_lien",
        title="Thanh Liên Kiếm Ý",
        subtitle="Cường Hóa Kiếm Khí",
        description="Phi kiếm bay nhanh hơn +22%, tỷ lệ chí mạng +20% và xuyên qua kẻ địch.",
        accent=(95, 235, 215),
    ),
    MindArtCard(
        art_id="huyen_vu",
        title="Huyền Vũ Hộ Tâm",
        subtitle="Bền Bỉ & Hồi Phục",
        description="Tăng +40 Sinh Lực tối đa, hồi ngay 50% máu và giảm 20% sát thương nhận.",
        accent=(115, 225, 130),
    ),
    MindArtCard(
        art_id="lang_ba",
        title="Lăng Ba Vi Bộ",
        subtitle="Thân Pháp Phiêu Dật",
        description="Tốc độ di chuyển +18%, giảm 35% hồi chiêu Kinh Công & hồi Linh Lực nhanh.",
        accent=(255, 210, 95),
    ),
    MindArtCard(
        art_id="van_phap",
        title="Vạn Pháp Quy Nhất",
        subtitle="Ngự Kiếm Liên Hoàn",
        description="Giảm 25% hồi chiêu toàn bộ kỹ năng, tăng +35% sát thương Vạn Kiếm Quy Tông.",
        accent=(255, 120, 135),
    ),
]


class CultivationState:
    """Theo dõi cảnh giới, linh khí tích lũy và các Tâm Pháp đã lĩnh ngộ."""

    def __init__(self) -> None:
        self.realm_idx: int = 0
        self.essence: int = 0
        self.acquired_arts: list[str] = []
        self.pending_breakthrough: bool = False

    @property
    def current_realm(self) -> CultivationRealm:
        return REALMS[min(self.realm_idx, len(REALMS) - 1)]

    def add_essence(self, amount: int) -> bool:
        """Cộng linh khí; trả về True nếu vừa đủ điều kiện đột phá cảnh giới mới."""
        if self.realm_idx >= len(REALMS) - 1:
            self.essence = min(self.essence + amount, self.current_realm.qi_needed)
            return False
        self.essence += amount
        if self.essence >= self.current_realm.qi_needed:
            self.essence -= self.current_realm.qi_needed
            self.realm_idx += 1
            self.pending_breakthrough = True
            return True
        return False

    def has_art(self, art_id: str) -> bool:
        return art_id in self.acquired_arts

    def acquire_art(self, art_id: str) -> None:
        if art_id not in self.acquired_arts:
            self.acquired_arts.append(art_id)

    def get_candidate_cards(self, count: int = 3) -> list[MindArtCard]:
        remaining = [c for c in MIND_ART_POOL if c.art_id not in self.acquired_arts]
        if len(remaining) >= count:
            return remaining[:count]
        fallback = [c for c in MIND_ART_POOL if c not in remaining]
        return (remaining + fallback)[:count]
