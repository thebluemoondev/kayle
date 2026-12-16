"""Hệ thống Cốt Truyện Sống (Story Director) phát triển song hành cùng lúc chơi của Kayle: Thiên Dực Ngự Kiếm."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import pygame

from game.config import SCREEN_HEIGHT, SCREEN_WIDTH
from game.ui.theme import (
    BORDER_GOLD,
    BORDER_JADE,
    TEXT_GOLD,
    TEXT_JADE,
    TEXT_LIGHT,
    ThemeFonts,
    draw_panel,
    draw_text_shadow,
    draw_wrapped_text,
)


CHAPTER_TITLES: dict[int, tuple[str, str]] = {
    1: ("CHƯƠNG I: ĐÔI CÁNH GIÁNG TRẦN", "Gặp Lão Kiếm Sư & xuất sơn thanh tẩy Rừng Trúc Thanh Vân"),
    2: ("CHƯƠNG II: CỔ TỰ PHÁ PHONG ẤN", "Theo lời Sư Thái Vô Trần tiến vào Cổ Tự đánh bại U Minh Tà Sư"),
    3: ("CHƯƠNG III: HÀN BĂNG KIẾM TRÌ", "Cùng Kiếm Linh Băng Ngọc giải phong vạn thanh cổ kiếm"),
    4: ("CHƯƠNG IV: SONG DỰC PHÁN QUYẾT", "Hợp lực cùng Morgana tiêu diệt Huyết Ma Lão Tổ tại Tế Đàn"),
    5: ("ĐẠI KẾT CỤC: THIÊN DỰC BÌNH ĐỊNH", "Huyết Nguyệt tan biến — Thiên Dực Kayle bảo hộ vĩnh hằng giang hồ"),
}


@dataclass(frozen=True)
class StoryBeat:
    """Một câu thoại cốt truyện phát trực tiếp lúc chơi mà không làm gián đoạn nhịp chiến đấu."""

    speaker: str
    role: str
    portrait_key: str  # "kayle" | "sage_thanh_van" | "monk_vo_tran" | "spirit_bang_ngoc" | "morgana_echo" | "artisan_van_nghe"
    text: str
    accent: tuple[int, int, int] = BORDER_GOLD
    duration: float = 5.2


class StoryDirector:
    """Quản lý hàng đợi thoại cốt truyện sống theo từng chương, từng ải, mốc diệt quái và Boss."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.queue: deque[StoryBeat] = deque()
        self.current: StoryBeat | None = None
        self.timer: float = 0.0
        self._stage_flags: set[str] = set()
        self._mini_kayle: pygame.Surface | None = None
        self._mini_kayle_id: int | None = None
        self._mini_npc_cache: dict[str, pygame.Surface] = {}

    def clear_stage_flags(self) -> None:
        self._stage_flags.clear()

    def clear(self) -> None:
        self.queue.clear()
        self.current = None
        self.timer = 0.0
        self._stage_flags.clear()

    def push(self, *beats: StoryBeat, replace: bool = False) -> None:
        if replace:
            self.queue.clear()
            self.current = None
            self.timer = 0.0
        for b in beats:
            self.queue.append(b)
        if self.current is None and self.queue:
            self.current = self.queue.popleft()
            self.timer = self.current.duration

    def trigger_hub_arrival(self, chapter: int) -> None:
        ch = max(1, min(5, chapter))
        if ch == 1:
            self.push(
                StoryBeat("Lão Kiếm Sư Thanh Vân", "Trưởng Lão Thánh Đàn", "sage_thanh_van",
                          "Thiên Dực Kayle đã giáng lâm Thánh Đàn! Hãy ghé Tiên Nữ Vân Nghê chỉnh trang bị, rồi nói chuyện với lão phu để xuất sơn Ải 1!", (110, 232, 178), 5.8),
                StoryBeat("Thiên Dực Kayle", "Thánh Nữ Phán Quyết", "kayle",
                          "“Ta đã cảm nhận được yêu khí từ Rừng Trúc Thanh Vân. Chuẩn bị xong ta sẽ xuất phát ngay.”", TEXT_GOLD, 4.6),
                replace=True,
            )
        elif ch == 2:
            self.push(
                StoryBeat("Sư Thái Vô Trần", "Hộ Tự Cổ Tăng", "monk_vo_tran",
                          "Đa tạ Kayle đã bình định Thanh Vân! Nhưng phong ấn Cổ Tự vừa rạn nứt — U Minh Tà Sư đang tụ tập ma tăng!", (246, 202, 96), 5.8),
                replace=True,
            )
        elif ch == 3:
            self.push(
                StoryBeat("Kiếm Linh Băng Ngọc", "Thủ Hộ Kiếm Trì", "spirit_bang_ngoc",
                          "Hàn khí đang tràn ngập Kiếm Trì! Đừng quên rèn Thánh Kiếm mới tại Tàng Bảo Các trước khi đối đầu Hàn Băng Long Vương.", (112, 232, 255), 5.8),
                replace=True,
            )
        elif ch == 4:
            self.push(
                StoryBeat("Morgana — Tàn Ảnh Song Sinh", "Hắc Dực Phán Quyết", "morgana_echo",
                          "Chị gái Kayle... đã đến chương cuối cùng. Huyết Ma Lão Tổ đang chờ ở Tế Đàn — hãy nói chuyện với ta trước khi xuất sơn!", (214, 128, 255), 6.0),
                replace=True,
            )
        else:
            self.push(
                StoryBeat("Thiên Dực Kayle", "Thánh Nữ Phán Quyết", "kayle",
                          "Huyết Nguyệt đã bị thanh tẩy! Thánh Đàn Thanh Vân nay trở lại yên bình — nhưng ta vẫn sẵn sàng tái chiến bất cứ khi nào ma đạo trỗi dậy.", TEXT_GOLD, 6.0),
                replace=True,
            )

    def trigger_stage_start(self, stage_idx: int) -> None:
        self.clear_stage_flags()
        scripts: dict[int, tuple[StoryBeat, StoryBeat]] = {
            1: (
                StoryBeat("Lão Kiếm Sư Thanh Vân", "Ẩn Sĩ Rừng Trúc", "sage_thanh_van",
                          "Sơn đạo đầy yêu tặc! Ta đang đợi ngay phía trước — lại gần nhấn [F] nhận Linh Dược & nhiệm vụ thanh tẩy!", (110, 232, 178), 5.2),
                StoryBeat("Thiên Dực Kayle", "Thánh Nữ Phán Quyết", "kayle",
                          "“Vạn thanh phi kiếm — xuất vỏ! Hắc Phong Đao Khách, giờ phán quyết của ngươi đã điểm!”", TEXT_GOLD, 4.4),
            ),
            2: (
                StoryBeat("Sư Thái Vô Trần", "Hộ Tự Cổ Tăng", "monk_vo_tran",
                          "A Di Đà Phật! U Minh Tà Sư đã nguyền rủa Cổ Tự. Hãy gặp bần tăng [F] nhận Phật Quang Kim Thân trước khi giao tranh!", (246, 202, 96), 5.2),
                StoryBeat("Thiên Dực Kayle", "Thánh Nữ Phán Quyết", "kayle",
                          "“Ánh sáng công lý sẽ xua tan bóng tối Cổ Tự này!”", TEXT_GOLD, 4.2),
            ),
            3: (
                StoryBeat("Kiếm Linh Băng Ngọc", "Thủ Hộ Kiếm Trì", "spirit_bang_ngoc",
                          "Mặt hồ Kiếm Trì đã hóa băng! Hãy tìm ta [F] để lĩnh ngộ Hàn Băng Kiếm Tâm phá giáp Long Vương!", (112, 232, 255), 5.2),
                StoryBeat("Thiên Dực Kayle", "Thánh Nữ Phán Quyết", "kayle",
                          "“Ngọn lửa thiên giới sẽ nung chảy mọi xiềng xích băng giá.”", TEXT_GOLD, 4.2),
            ),
            4: (
                StoryBeat("Morgana — Tàn Ảnh Song Sinh", "Hắc Dực Phán Quyết", "morgana_echo",
                          "Huyết Ma Tế Đàn ở ngay trước mắt, Kayle! Lại gần ta [F] nhận Hắc Quang Song Dực — hôm nay hai ta cùng phán quyết Lão Tổ!", (214, 128, 255), 5.5),
                StoryBeat("Thiên Dực Kayle", "Thánh Nữ Phán Quyết", "kayle",
                          "“Song Dực hợp nhất — chấm dứt Huyết Nguyệt ngay đêm nay!”", TEXT_GOLD, 4.4),
            ),
        }
        pair = scripts.get(stage_idx)
        if pair is not None:
            self.push(*pair, replace=True)

    def trigger_mid_stage(self, stage_idx: int) -> None:
        key = f"mid_{stage_idx}"
        if key in self._stage_flags:
            return
        self._stage_flags.add(key)
        lines = {
            1: ("Lão Kiếm Sư Thanh Vân", "sage_thanh_van", "Yêu khí đang dồn tụ mạnh hơn — Hắc Phong Đao Khách sắp tự mình xuất hiện! Hãy giữ đủ kiếm chuẩn bị!", (110, 232, 178)),
            2: ("Sư Thái Vô Trần", "monk_vo_tran", "Cẩn thận các U Minh Pháp Sư bắn đạn từ xa! Hãy dùng Kiếm Thuẫn [Q] hoặc Đại Trận để tịnh hóa!", (246, 202, 96)),
            3: ("Kiếm Linh Băng Ngọc", "spirit_bang_ngoc", "Hàn Băng Long Vương đã thức tỉnh dưới đáy hồ! Kết ấn Đại Trận để phá thế bao vây!", (112, 232, 255)),
            4: ("Morgana — Tàn Ảnh Song Sinh", "morgana_echo", "Huyết Tế Đàn đang rung chuyển! Khi tụ đủ 5 kiếm, hãy tung Nhất Kiếm Đoạt Thiên Địa (G×5 → E)!", (214, 128, 255)),
        }
        info = lines.get(stage_idx)
        if info:
            self.push(StoryBeat(info[0], "Truyền Âm Cốt Truyện", info[1], info[2], info[3], 5.0))

    def trigger_boss_spawn(self, stage_idx: int, boss_name: str) -> None:
        key = f"boss_{stage_idx}_{boss_name}"
        if key in self._stage_flags:
            return
        self._stage_flags.add(key)
        self.push(
            StoryBeat("Thiên Dực Kayle", "Đối Đầu Thủ Lĩnh", "kayle",
                      f"“{boss_name} đã xuất hiện! Hãy đón nhận lưỡi kiếm phán quyết của Thiên Dực!”", (255, 92, 118), 4.8),
            replace=True,
        )

    def trigger_stage_clear(self, stage_idx: int, unlocked_reward_text: str = "") -> None:
        extra = f" • {unlocked_reward_text}" if unlocked_reward_text else ""
        if stage_idx >= 4:
            self.push(
                StoryBeat("Morgana — Tàn Ảnh Song Sinh", "Đại Kết Cục", "morgana_echo",
                          f"Huyết Ma Lão Tổ đã tan thành tro bụi! Chị đã làm được rồi, Thiên Dực Kayle{extra}", (214, 128, 255), 6.2),
                replace=True,
            )
        else:
            self.push(
                StoryBeat("Thiên Dực Kayle", "Tiến Triển Cốt Truyện", "kayle",
                          f"Một cõi linh địa nữa đã được thanh tẩy! Cốt truyện bước sang Chương {stage_idx + 1}{extra}", TEXT_GOLD, 5.6),
                replace=True,
            )

    def update(self, dt: float) -> None:
        if self.current is None:
            if self.queue:
                self.current = self.queue.popleft()
                self.timer = self.current.duration
            return
        self.timer -= dt
        if self.timer <= 0.0:
            self.current = self.queue.popleft() if self.queue else None
            self.timer = self.current.duration if self.current is not None else 0.0

    def _get_avatar(self, sprites, key: str) -> pygame.Surface | None:
        if key == "kayle":
            if self._mini_kayle_id != id(sprites.portrait) or self._mini_kayle is None:
                self._mini_kayle_id = id(sprites.portrait)
                self._mini_kayle = pygame.transform.smoothscale(sprites.portrait, (54, 62))
            return self._mini_kayle
        cached = self._mini_npc_cache.get(key)
        if cached is not None:
            return cached
        raw = getattr(sprites, "npc_portraits", {}).get(key)
        if raw is None:
            return None
        surf = pygame.transform.smoothscale(raw, (54, 62))
        self._mini_npc_cache[key] = surf
        return surf

    def draw(self, screen: pygame.Surface, sprites, bottom_y: int = SCREEN_HEIGHT - 102) -> None:
        """Vẽ dải thoại cốt truyện sống nhỏ gọn phía trên thanh kỹ năng (không chắn tầm nhìn chiến đấu)."""
        if self.current is None:
            return
        beat = self.current
        box_w, box_h = 740, 74
        rect = pygame.Rect(SCREEN_WIDTH // 2 - box_w // 2, bottom_y - box_h, box_w, box_h)
        draw_panel(screen, rect, border_rgb=beat.accent, border_w=2, radius=10, ornate=True, style="panel_obsidian")

        av_box = pygame.Rect(rect.x + 10, rect.y + 6, 56, 62)
        pygame.draw.rect(screen, (18, 22, 32), av_box, border_radius=8)
        pygame.draw.rect(screen, beat.accent, av_box, 1, border_radius=8)
        av = self._get_avatar(sprites, beat.portrait_key)
        if av is not None:
            screen.blit(av, av.get_rect(center=av_box.center))

        draw_text_shadow(screen, f"{beat.speaker}  •  {beat.role}", self.fonts.tiny, beat.accent, (av_box.right + 12, rect.y + 8))
        draw_wrapped_text(screen, beat.text, self.fonts.tiny, TEXT_LIGHT, av_box.right + 12, rect.y + 26, rect.w - 86, line_gap=3)
