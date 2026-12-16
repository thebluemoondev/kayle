"""Các màn hình Menu thủy mặc tối ưu cao, Chọn Ải, Đột Phá Tâm Pháp, Bí Kíp (10 Đại Trận), Cài Đặt và Kết Thúc."""

import math
import random
import pygame

from ai_cam.config import MOVE_MODE_JOYSTICK, MOVE_MODE_ZONE
from game.config import ASSETS_DIR, SCREEN_HEIGHT, SCREEN_WIDTH, STAGES
from game.systems.combo_chains import FLOOR_FORMATION_IDS, ULTIMATE_MAP
from game.systems.cultivation import REALMS
from game.systems.persistence import PlayerProfile
from game.systems.skills import SKILL_SPECS
from game.ui.theme import (
    BORDER_DIM,
    BORDER_GOLD,
    BORDER_JADE,
    TEXT_CRIMSON,
    TEXT_GOLD,
    TEXT_GREEN,
    TEXT_JADE,
    TEXT_LIGHT,
    TEXT_MUTED,
    ThemeFonts,
    draw_blessing_icon,
    draw_button,
    draw_header_banner,
    draw_ink_seal,
    draw_panel,
    draw_rarity_slot,
    draw_skill_icon,
    draw_text_shadow,
    draw_wrapped_text,
    get_ui_asset,
    render_cached_text,
)

_DIM_CACHE: dict[int, pygame.Surface] = {}
_SHORT_KEY_MAP = {"goi_kiem": "G", "vay_kiem_don": "Sp", "kiem_tran": "E", "ho_the": "Q"}
_STAGE_DIFF_META: dict[int, tuple[str, str, str]] = {
    1: ("Cấp I", "Dễ", "Quái cơ bản • Phù hợp khởi đầu"),
    2: ("Cấp II", "Trung Bình", "Quái +22% HP, +16% Công • Boss Tà Sư"),
    3: ("Cấp III", "Khó", "Quái +44% HP, +32% Công • Boss Băng Cung"),
    4: ("Cấp IV", "Ác Mộng", "Quái +66% HP, +48% Công • Boss Huyết Ma"),
}


class FormationUnlockToast:
    """Thông báo nổi bật mỗi khi người chơi mở khóa / lĩnh ngộ một Đại Kiếm Trận mới."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self._queue: list[tuple[str, float, float]] = []  # (combo_id, remaining, total)

    def push(self, combo_id: str, duration: float = 5.2) -> None:
        if combo_id in ULTIMATE_MAP:
            self._queue.append((combo_id, duration, duration))

    def has_active(self) -> bool:
        return bool(self._queue)

    def update(self, dt: float) -> None:
        if not self._queue:
            return
        cid, rem, tot = self._queue[0]
        rem -= dt
        if rem <= 0.0:
            self._queue.pop(0)
        else:
            self._queue[0] = (cid, rem, tot)

    def draw(self, screen: pygame.Surface) -> None:
        if not self._queue:
            return
        cid, rem, tot = self._queue[0]
        spec = ULTIMATE_MAP.get(cid)
        if spec is None:
            return
        age = tot - rem
        slide_in = min(1.0, age / 0.28)
        slide_out = min(1.0, rem / 0.35)
        ease = (1.0 - (1.0 - slide_in) ** 3) * slide_out
        y = int(-90 + 148 * ease)
        box = pygame.Rect(SCREEN_WIDTH // 2 - 310, y, 620, 78)
        draw_panel(screen, box, border_rgb=BORDER_GOLD, border_w=2, ornate=True, style="panel_gold")
        pygame.draw.rect(screen, spec.accent, (box.x + 12, box.y + 12, 6, box.h - 24), border_radius=3)

        seq_txt = " → ".join(_SHORT_KEY_MAP.get(s, s) for s in spec.steps)
        draw_text_shadow(screen, "» MỞ KHÓA KIẾM TRẬN MỚI — ĐÃ GHI VÀO BÍ KÍP «", self.fonts.tiny, TEXT_GOLD, (box.centerx + 4, box.y + 16), center=True)
        draw_text_shadow(screen, spec.title, self.fonts.h2, spec.accent, (box.centerx + 4, box.y + 39), center=True)
        draw_text_shadow(
            screen,
            f"Chuỗi ấn: {seq_txt}   •   Tồn tại {int(round(spec.duration_sec))}s   •   Quy mô R={int(spec.radius)}",
            self.fonts.small,
            TEXT_LIGHT,
            (box.centerx + 4, box.y + 62),
            center=True,
        )


def _get_dim_overlay(alpha: int) -> pygame.Surface:
    surf = _DIM_CACHE.get(alpha)
    if surf is None:
        surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        surf.fill((6, 9, 15, alpha))
        _DIM_CACHE[alpha] = surf
    return surf


class MenuBackdrop:
    """Nền thủy mặc tiên hiệp đa tầng (pre-bake 1 lần) + đốm linh khí, sao nhấp nháy & sương mây trôi nhẹ."""

    def __init__(self) -> None:
        rng = random.Random(42)
        self._static_bg: pygame.Surface | None = None
        self._mist_band: pygame.Surface | None = None
        self.stars = [
            (rng.randint(24, SCREEN_WIDTH - 24), rng.randint(18, 340), rng.uniform(0.0, math.tau), rng.choice((1, 1, 2)))
            for _ in range(44)
        ]
        self.motes = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(0, SCREEN_HEIGHT),
                rng.uniform(14.0, 34.0),
                rng.uniform(1.6, 3.6),
                rng.choice(((236, 212, 138), (218, 76, 68), (196, 208, 202))),
            ]
            for _ in range(42)
        ]
        self._shoot_timer = 3.2
        self._shoot: list[float] | None = None  # [x, y, vx, vy, life]

    def _ensure_baked(self) -> None:
        if self._static_bg is not None:
            return
        bg = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        # 1) Bầu trời Thủy Mặc Sơn Thủy: mực đậm ở đỉnh -> khói sương giấy xuyến dịu ở chân trời
        for y in range(0, SCREEN_HEIGHT, 2):
            t = y / max(1, SCREEN_HEIGHT - 1)
            r = int(16 + 34 * (t ** 1.15))
            g = int(20 + 38 * (t ** 1.10))
            b = int(22 + 36 * (t ** 1.05))
            pygame.draw.rect(bg, (r, g, b), (0, y, SCREEN_WIDTH, 2))

        # 2) Vầng trăng / nhật ấn Thủy Mặc kết hợp vầng chu sa mờ & mây khói vắt ngang
        moon_x, moon_y = 955, 168
        glow = pygame.Surface((480, 480), pygame.SRCALPHA)
        for rr, a, col in (
            (230, 14, (210, 208, 196)),
            (180, 22, (198, 196, 184)),
            (136, 30, (204, 82, 68)),
            (102, 54, (236, 226, 204)),
        ):
            pygame.draw.circle(glow, (*col, a), (240, 240), rr)
        pygame.draw.circle(glow, (236, 230, 212, 210), (240, 240), 82)
        pygame.draw.circle(glow, (248, 244, 232, 238), (240, 240), 74)
        # Bóng mây mực vắt ngang mặt trăng
        pygame.draw.ellipse(glow, (26, 30, 32, 130), (116, 252, 248, 36))
        bg.blit(glow, (moon_x - 240, moon_y - 240))

        # 3) 4 lớp núi Sơn Thủy Mặc Họa loang từ sương bạc xa tới mực tàu đậm gần
        layers = [
            ((54, 60, 62), [(0, 448), (150, 352), (310, 412), (510, 302), (710, 405), (900, 290), (1100, 372), (1280, 330), (1280, 720), (0, 720)]),
            ((38, 43, 45), [(0, 515), (195, 418), (385, 480), (595, 384), (805, 466), (1020, 360), (1200, 432), (1280, 404), (1280, 720), (0, 720)]),
            ((24, 28, 30), [(0, 584), (240, 492), (465, 558), (710, 464), (930, 538), (1150, 470), (1280, 514), (1280, 720), (0, 720)]),
            ((14, 17, 19), [(0, 648), (310, 598), (620, 644), (940, 588), (1280, 626), (1280, 720), (0, 720)]),
        ]
        for idx_l, (col, pts) in enumerate(layers):
            pygame.draw.polygon(bg, col, pts)
            if idx_l in (0, 1):
                # Lớp sương trắng giấy xuyến tách tầng núi thủy mặc
                fog = pygame.Surface((SCREEN_WIDTH, 110), pygame.SRCALPHA)
                fog_y = 398 if idx_l == 0 else 468
                pygame.draw.rect(fog, (214, 212, 200, 22 if idx_l == 0 else 16), (0, 0, SCREEN_WIDTH, 110))
                bg.blit(fog, (0, fog_y))

        # Đình cổ Kiếm Tông & cành tùng thủy mặc vươn ra từ đỉnh núi phải
        px, py = 1020, 360
        pygame.draw.rect(bg, (16, 18, 20), (px - 14, py - 18, 28, 20))
        pygame.draw.polygon(bg, (16, 18, 20), [(px - 26, py - 16), (px, py - 31), (px + 26, py - 16)])
        pygame.draw.polygon(bg, (16, 18, 20), [(px - 19, py - 26), (px, py - 39), (px + 19, py - 26)])
        pygame.draw.circle(bg, (216, 74, 62), (px, py - 8), 3)

        # Cành mai / tùng mực tàu góc trên trái (điểm hoa chu sa)
        pygame.draw.lines(bg, (12, 14, 16), False, [(0, 22), (82, 46), (168, 34), (242, 52)], 5)
        pygame.draw.lines(bg, (18, 20, 22), False, [(82, 46), (128, 72), (186, 66)], 3)
        for bx, by in ((110, 42), (162, 34), (192, 44), (236, 52), (144, 70), (182, 65)):
            pygame.draw.circle(bg, (198, 62, 56), (bx, by), 4)
            pygame.draw.circle(bg, (242, 168, 152), (bx - 1, by - 1), 1)

        # Viền tranh thủy mặc dịu mắt (mực đậm ngoài + chỉ giấy xuyến mảnh)
        vig = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        pygame.draw.rect(vig, (8, 10, 12, 110), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), 22)
        pygame.draw.rect(vig, (212, 206, 190, 42), (12, 12, SCREEN_WIDTH - 24, SCREEN_HEIGHT - 24), 1)
        bg.blit(vig, (0, 0))
        self._static_bg = bg

        mist = pygame.Surface((520, 62), pygame.SRCALPHA)
        pygame.draw.ellipse(mist, (224, 222, 210, 24), (0, 6, 520, 50))
        pygame.draw.ellipse(mist, (244, 240, 228, 16), (80, 16, 360, 28))
        self._mist_band = mist

    def draw(self, screen: pygame.Surface, dt: float, time_sec: float) -> None:
        self._ensure_baked()
        assert self._static_bg is not None
        screen.blit(self._static_bg, (0, 0))

        # Sao trời nhấp nháy nhẹ
        for sx, sy, phase, sr in self.stars:
            tw = 0.55 + 0.45 * math.sin(time_sec * 2.1 + phase)
            c_v = int(125 + 115 * tw)
            pygame.draw.circle(screen, (c_v, c_v, min(255, c_v + 18)), (sx, sy), sr)

        # Dải mây sương trôi ngang mềm mại
        if self._mist_band is not None:
            mx1 = int((time_sec * 16.0) % (SCREEN_WIDTH + 460)) - 460
            mx2 = int((time_sec * 11.0 + 620.0) % (SCREEN_WIDTH + 460)) - 460
            screen.blit(self._mist_band, (mx1, 442))
            screen.blit(self._mist_band, (mx2, 514))

        # Sao băng hiếm bay chéo bầu trời
        self._shoot_timer -= dt
        if self._shoot_timer <= 0.0 and self._shoot is None:
            self._shoot_timer = random.uniform(4.5, 8.0)
            self._shoot = [random.uniform(220.0, 960.0), random.uniform(24.0, 140.0), 420.0, 155.0, 0.55]
        if self._shoot is not None:
            self._shoot[0] += self._shoot[2] * dt
            self._shoot[1] += self._shoot[3] * dt
            self._shoot[4] -= dt
            if self._shoot[4] <= 0.0:
                self._shoot = None
            else:
                sx, sy = int(self._shoot[0]), int(self._shoot[1])
                pygame.draw.line(screen, (152, 232, 245), (sx - 44, sy - 16), (sx, sy), 2)
                pygame.draw.circle(screen, (255, 250, 236), (sx, sy), 2)

        # Đốm linh khí vàng – ngọc – tím bay lên nhẹ nhàng
        for m in self.motes:
            m[1] -= m[2] * dt
            m[0] += math.sin(time_sec * 1.1 + m[1] * 0.012) * 14.0 * dt
            if m[1] < -10:
                m[1] = SCREEN_HEIGHT + 10
            ix, iy = int(m[0]), int(m[1])
            rad = max(1, int(m[3]))
            pygame.draw.circle(screen, m[4], (ix, iy), rad)
            if rad >= 3:
                pygame.draw.circle(screen, (255, 252, 240), (ix, iy), 1)


class MainMenuView:
    """Menu chính sang trọng tối ưu cache: Chọn Ải, Xuất Sơn, lưới 2×2 và Khung Chân Dung có 2 phi kiếm hộ vệ."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.selected_stage: int = 1
        self.buttons: dict[str, pygame.Rect] = {}
        self.stage_rects: dict[int, pygame.Rect] = {}
        self._cached_portrait_id: int | None = None
        self._scaled_portrait: pygame.Surface | None = None
        self._scaled_pframe: pygame.Surface | None = None
        self._halo_base: pygame.Surface | None = None
        self._halo_rot_cache: dict[int, pygame.Surface] = {}
        self._flank_sword_l: pygame.Surface | None = None
        self._flank_sword_r: pygame.Surface | None = None
        self._spotlight: pygame.Surface | None = None
        self._assets_ready = False

    def _ensure_showcase_assets(self, portrait: pygame.Surface) -> None:
        if self._cached_portrait_id != id(portrait):
            self._cached_portrait_id = id(portrait)
            self._scaled_portrait = pygame.transform.smoothscale(portrait, (242, 288))

        if self._assets_ready:
            return
        self._assets_ready = True

        p_frame = get_ui_asset("portrait_frame")
        if p_frame is not None:
            self._scaled_pframe = pygame.transform.scale(p_frame, (248, 328))

        # Ánh sáng điểm mềm sau chân dung
        spot = pygame.Surface((360, 360), pygame.SRCALPHA)
        for rr, alpha, col in ((176, 18, (86, 212, 202)), (134, 28, (192, 128, 255)), (92, 42, (252, 214, 110))):
            pygame.draw.circle(spot, (*col, alpha), (180, 180), rr)
        self._spotlight = spot

        # Vòng trận đồ Bát Quái + huy hiệu Aetheron pre-bake để xoay siêu mượt
        halo = pygame.Surface((310, 310), pygame.SRCALPHA)
        hc = 155
        pygame.draw.circle(halo, (86, 212, 202, 145), (hc, hc), 140, 2)
        pygame.draw.circle(halo, (252, 214, 110, 130), (hc, hc), 124, 1)
        pygame.draw.circle(halo, (182, 122, 255, 95), (hc, hc), 104, 2)
        for i in range(12):
            ang = i * math.tau / 12
            ca, sa = math.cos(ang), math.sin(ang)
            pygame.draw.line(halo, (252, 214, 110, 155), (hc + ca * 124, hc + sa * 124), (hc + ca * 140, hc + sa * 140), 2)
            if i % 3 == 0:
                px, py = int(hc + ca * 140), int(hc + sa * 140)
                pygame.draw.circle(halo, (112, 238, 222, 220), (px, py), 4)
        emblem_png = ASSETS_DIR / "aetheron_emblem.png"
        if emblem_png.exists():
            try:
                em = pygame.image.load(str(emblem_png)).convert_alpha()
                em_s = pygame.transform.smoothscale(em, (164, 164))
                em_s.set_alpha(78)
                halo.blit(em_s, em_s.get_rect(center=(hc, hc)))
            except Exception:
                pass
        self._halo_base = halo

        # Hai thanh phi kiếm hộ vệ hai bên khung chân dung
        sw_png = ASSETS_DIR / "aetheron_sword.png"
        if sw_png.exists():
            try:
                raw_sw = pygame.image.load(str(sw_png)).convert_alpha()
                rw, rh = raw_sw.get_size()
                sh = 132
                sw = max(26, int(rw * (sh / max(1, rh))))
                base_sw = pygame.transform.smoothscale(raw_sw, (sw, sh))
                self._flank_sword_l = pygame.transform.rotate(base_sw, 14)
                self._flank_sword_r = pygame.transform.rotate(base_sw, -14)
            except Exception:
                pass

    def draw(
        self,
        screen: pygame.Surface,
        portrait: pygame.Surface,
        profile: PlayerProfile,
        cam_available: bool,
        loaded_count: int,
        mouse_pos: tuple[int, int],
        time_sec: float,
        *,
        dev_mode: bool = False,
        unseen_formations: int = 0,
    ) -> None:
        self._ensure_showcase_assets(portrait)
        self.selected_stage = max(1, min(4, self.selected_stage))

        # === CỘT TRÁI: TIÊU ĐỀ, CHỌN ẢI 1→4, SỐ LƯỢNG QUÁI & NÚT CHỨC NĂNG ===
        lx = 64
        lw = 592
        realm_name = REALMS[min(profile.best_realm_idx, len(REALMS) - 1)].name
        unlocked_n = len(profile.unlocked_formations)

        # Tiêu đề lớn kèm ấn triện chu sa đỏ Thủy Mặc & đường kẻ kim – ngọc
        t_rect = draw_text_shadow(screen, "KAYLE: THIÊN DỰC NGỰ KIẾM", self.fonts.h1, TEXT_GOLD, (lx, 42), shadow_col=(16, 12, 8))
        draw_ink_seal(screen, min(lx + lw - 40, t_rect.right + 12), 40, "DỰC", self.fonts.tiny, size=36)
        pygame.draw.line(screen, BORDER_GOLD, (lx, 90), (lx + 240, 90), 2)
        pygame.draw.polygon(screen, TEXT_JADE, [(lx + 252, 85), (lx + 258, 90), (lx + 252, 95), (lx + 246, 90)])
        pygame.draw.line(screen, BORDER_JADE, (lx + 266, 90), (lx + 440, 90), 1)
        sub_txt = (
            "DEV MODE  •  Kayle: Wings of Ten Thousand Swords & DTW AI"
            if dev_mode
            else "Thiên Thần Phán Quyết  •  Chinh Phục Tứ Đại Kiếm Địa"
        )
        draw_text_shadow(screen, sub_txt, self.fonts.body, TEXT_CRIMSON if dev_mode else TEXT_JADE, (lx + 2, 98))

        # Thanh trạng thái theo chế độ (Người Chơi ẩn hoàn toàn thông tin Dev/DTW)
        info_rect = pygame.Rect(lx, 134, lw, 40)
        draw_panel(screen, info_rect, border_rgb=BORDER_JADE, border_w=1, style="panel_obsidian")
        if dev_mode:
            dot_col = TEXT_GREEN if cam_available else TEXT_GOLD
            pygame.draw.circle(screen, dot_col, (info_rect.x + 18, info_rect.centery), 5)
            cam_txt = "Linh Kính: Sẵn sàng" if cam_available else "Bàn Phím (Cam Offline)"
            info_str = f"{cam_txt}   •   DTW: {loaded_count}/4 chiêu   •   {realm_name}"
            draw_text_shadow(screen, info_str, self.fonts.small_bold, TEXT_LIGHT, (info_rect.x + 32, info_rect.centery - 9))
        else:
            pygame.draw.circle(screen, TEXT_GOLD, (info_rect.x + 18, info_rect.centery), 5)
            info_str = f"Chương {profile.story_chapter}/5  •  Linh Thạch: {profile.spirit_stones}  •  Bí Kíp: {unlocked_n}/10  •  Diệt: {profile.total_kills}"
            draw_text_shadow(screen, info_str, self.fonts.small_bold, TEXT_LIGHT, (info_rect.x + 32, info_rect.centery - 9))

        # Chọn Ải 1 → 4 với độ khó tăng dần
        self.stage_rects.clear()
        draw_text_shadow(screen, "Chọn Ải & Độ Khó (1 → 4 tăng dần)", self.fonts.small_bold, TEXT_GOLD, (lx + 2, 184))
        stars_sel, diff_sel, diff_desc = _STAGE_DIFF_META[self.selected_stage]
        draw_text_shadow(
            screen,
            f"{stars_sel} • {diff_sel}",
            self.fonts.small_bold,
            STAGES[self.selected_stage].accent_color,
            (lx + lw - 140, 184),
        )
        card_w = (lw - 3 * 10) // 4
        for idx, st in enumerate(STAGES[1:], start=1):
            rect = pygame.Rect(lx + (idx - 1) * (card_w + 10), 208, card_w, 58)
            self.stage_rects[idx] = rect
            stars_i, diff_i, _ = _STAGE_DIFF_META[idx]
            lbl = f"Ải {idx} • {diff_i}"
            sub_lbl = " ".join(st.name.split()[:2])
            is_sel = self.selected_stage == idx
            draw_button(
                screen,
                rect,
                lbl,
                self.fonts.small_bold,
                mouse_pos,
                accent=st.accent_color,
                sublabel=sub_lbl,
                sub_font=self.fonts.tiny,
                active=is_sel,
            )
            bar_col = TEXT_GOLD if is_sel else st.accent_color
            pygame.draw.rect(screen, bar_col, (rect.x + 12, rect.bottom - 4, rect.w - 24, 2), border_radius=1)

        # Thanh chọn số lượng quái (100 - 1000)
        self.buttons.clear()
        mm_rect = pygame.Rect(lx, 278, 396, 38)
        draw_panel(screen, mm_rect, border_rgb=BORDER_JADE, border_w=1, style="panel_obsidian")
        mm_ratio = max(0.0, min(1.0, (profile.max_monsters_per_map - 100) / 900.0))
        bar_bg = pygame.Rect(mm_rect.x + 14, mm_rect.bottom - 7, mm_rect.w - 28, 3)
        pygame.draw.rect(screen, (32, 42, 56), bar_bg, border_radius=2)
        pygame.draw.rect(screen, TEXT_JADE, (bar_bg.x, bar_bg.y, max(12, int(bar_bg.w * mm_ratio)), 3), border_radius=2)
        draw_text_shadow(
            screen,
            f"Số lượng quái/map: {profile.max_monsters_per_map}  (Boss mỗi 100 quái)",
            self.fonts.small_bold,
            TEXT_LIGHT,
            (mm_rect.centerx, mm_rect.y + 15),
            center=True,
        )
        r_mm_minus = pygame.Rect(lx + 404, 278, 90, 38)
        r_mm_plus = pygame.Rect(lx + 502, 278, 90, 38)
        self.buttons["max_monsters_minus"] = r_mm_minus
        self.buttons["max_monsters_plus"] = r_mm_plus
        draw_button(screen, r_mm_minus, "- 100", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD)
        draw_button(screen, r_mm_plus, "+ 100", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD)

        # Nút chính nổi bật nhất: VÀO THÁNH ĐÀN (HỘI NGỘ 5 NPC & XUẤT SƠN)
        combat_rect = pygame.Rect(lx, 332, lw, 66)
        self.buttons["combat"] = combat_rect
        draw_button(
            screen,
            combat_rect,
            f"VÀO THÁNH ĐÀN — HÀNH TRÌNH (ẢI {self.selected_stage})",
            self.fonts.h2,
            mouse_pos,
            accent=BORDER_GOLD,
            sublabel=f"Gặp 5 NPC cốt truyện • Rèn Trang Bị & Ngoại Trang • Xuất Sơn {STAGES[self.selected_stage].name}",
            sub_font=self.fonts.tiny,
            active=True,
        )

        if dev_mode:
            # === GIAO DIỆN DEV (GIỮ NGUYÊN ĐẦY ĐỦ CHỨC NĂNG HIỆN NAY) ===
            grid_w = (lw - 14) // 2
            grid_h = 62
            grid_specs = [
                ("dojo", "Võ Quán (Dojo)", "Tập Gọi Kiếm & 10 Đại Trận", BORDER_JADE, 0, 0),
                ("lab", "Tàng Kinh Các (DTW)", "Thu mẫu & test cử chỉ tay AI", (185, 135, 255), 1, 0),
                ("codex", "Bí Kíp & 10 Đại Trận", "Xem đủ 10/10 trận & 4 mẫu DTW", (112, 224, 174), 0, 1),
                ("settings", "Cài Đặt Hệ Thống", "Tự Né, DTW, Cam & Âm thanh", BORDER_DIM, 1, 1),
            ]
            gy0 = 412
            for key, label, sub_lbl, col, col_i, row_i in grid_specs:
                rect = pygame.Rect(lx + col_i * (grid_w + 14), gy0 + row_i * (grid_h + 12), grid_w, grid_h)
                self.buttons[key] = rect
                draw_button(screen, rect, label, self.fonts.body_bold, mouse_pos, accent=col, sublabel=sub_lbl, sub_font=self.fonts.tiny)

            quit_rect = pygame.Rect(lx, 564, 186, 40)
            self.buttons["quit"] = quit_rect
            draw_button(screen, quit_rect, "Thoát Giang Hồ", self.fonts.small_bold, mouse_pos, accent=TEXT_CRIMSON)

            tip_rect = pygame.Rect(lx + 198, 564, lw - 198, 40)
            draw_panel(screen, tip_rect, border_rgb=BORDER_DIM, border_w=1, style="panel_obsidian")
            draw_text_shadow(
                screen,
                "[H] 10 Đại Trận  •  [V] Tuyệt Kỹ Ẩn  •  [A] Tự Né",
                self.fonts.tiny,
                TEXT_MUTED,
                tip_rect.center,
                center=True,
            )
        else:
            # === GIAO DIỆN NGƯỜI CHƠI (GỌN SẠCH, KHÔNG HIỆN CHỨC NĂNG DEV HAY PHÍM ĐỔI) ===
            half_w = (lw - 12) // 2
            equip_rect = pygame.Rect(lx, 416, half_w, 64)
            codex_rect = pygame.Rect(lx + half_w + 12, 416, lw - half_w - 12, 64)
            self.buttons["equipment"] = equip_rect
            self.buttons["codex"] = codex_rect
            draw_button(
                screen,
                equip_rect,
                "TRANG BỊ & NGOẠI TRANG",
                self.fonts.body_bold,
                mouse_pos,
                accent=(255, 178, 96),
                sublabel=f"6 ô bảo vật • {profile.spirit_stones} Linh Thạch",
                sub_font=self.fonts.tiny,
            )
            codex_sub = f"Đã lĩnh ngộ {unlocked_n}/10 Đại Trận" if unlocked_n > 0 else "Diệt quái/NPC để mở khóa"
            draw_button(
                screen,
                codex_rect,
                f"BÍ KÍP KIẾM TRẬN ({unlocked_n}/10)",
                self.fonts.body_bold,
                mouse_pos,
                accent=(112, 224, 174),
                sublabel=codex_sub,
                sub_font=self.fonts.tiny,
            )
            if unseen_formations > 0:
                badge = pygame.Rect(codex_rect.right - 84, codex_rect.y + 6, 74, 20)
                pygame.draw.rect(screen, (196, 48, 62), badge, border_radius=6)
                pygame.draw.rect(screen, TEXT_GOLD, badge, 1, border_radius=6)
                b_txt = f"MỚI +{unseen_formations}"
                draw_text_shadow(screen, b_txt, self.fonts.tiny, TEXT_GOLD, badge.center, center=True)

            tri_w = (lw - 20) // 3
            story_rect = pygame.Rect(lx, 494, tri_w, 54)
            set_rect = pygame.Rect(lx + tri_w + 10, 494, tri_w, 54)
            quit_rect = pygame.Rect(lx + (tri_w + 10) * 2, 494, lw - (tri_w + 10) * 2, 54)
            self.buttons["story"] = story_rect
            self.buttons["settings"] = set_rect
            self.buttons["quit"] = quit_rect
            draw_button(screen, story_rect, "Cốt Truyện", self.fonts.body_bold, mouse_pos, accent=TEXT_GOLD, sublabel="Xem lại mở đầu Kayle", sub_font=self.fonts.tiny)
            draw_button(screen, set_rect, "Cài Đặt", self.fonts.body_bold, mouse_pos, accent=BORDER_JADE, sublabel="Âm thanh & Tự né", sub_font=self.fonts.tiny)
            draw_button(screen, quit_rect, "Thoát Game", self.fonts.body_bold, mouse_pos, accent=TEXT_CRIMSON, sublabel="Lưu hồ sơ & rời đi", sub_font=self.fonts.tiny)

            tip_rect = pygame.Rect(lx, 564, lw, 40)
            draw_panel(screen, tip_rect, border_rgb=BORDER_DIM, border_w=1, style="panel_obsidian")
            draw_text_shadow(
                screen,
                "Phím: [F] Đối thoại NPC • [I] Trang Bị • [G] Gọi Kiếm • [Sp] Trảm • [E] Trận • [Q] Khiên",
                self.fonts.tiny,
                TEXT_MUTED,
                tip_rect.center,
                center=True,
            )

        # === CỘT PHẢI: KHUNG CHÂN DUNG ANH HÙNG THÁNH NỮ AETHERON ===
        card = pygame.Rect(694, 62, 524, 594)
        draw_panel(screen, card, border_rgb=BORDER_GOLD, border_w=2, radius=14, ornate=True, style="panel_arcane")
        draw_ink_seal(screen, card.right - 56, card.y + 22, "ĐẠO", self.fonts.tiny, size=34)

        cx, cy = card.centerx, card.y + 206
        if self._spotlight is not None:
            screen.blit(self._spotlight, self._spotlight.get_rect(center=(cx, cy)))

        # Vòng trận đồ xoay nhẹ (cache góc 2 độ)
        if self._halo_base is not None:
            q_deg = int(round((time_sec * 18.0) % 360.0 / 2.0)) % 180
            rot_halo = self._halo_rot_cache.get(q_deg)
            if rot_halo is None:
                if len(self._halo_rot_cache) > 180:
                    self._halo_rot_cache.clear()
                rot_halo = pygame.transform.rotate(self._halo_base, -q_deg * 2.0)
                self._halo_rot_cache[q_deg] = rot_halo
            screen.blit(rot_halo, rot_halo.get_rect(center=(cx, cy)))

        # 2 thanh phi kiếm hộ vệ lơ lửng 2 bên khung chân dung
        bob_sw1 = int(math.sin(time_sec * 2.8) * 9)
        bob_sw2 = int(math.sin(time_sec * 2.8 + math.pi * 0.7) * 9)
        if self._flank_sword_l is not None:
            screen.blit(self._flank_sword_l, self._flank_sword_l.get_rect(center=(cx - 172, cy + 10 + bob_sw1)))
        if self._flank_sword_r is not None:
            screen.blit(self._flank_sword_r, self._flank_sword_r.get_rect(center=(cx + 172, cy + 10 + bob_sw2)))

        if self._scaled_pframe is not None:
            screen.blit(self._scaled_pframe, self._scaled_pframe.get_rect(center=(cx, cy + 6)))

        bob = int(math.sin(time_sec * 2.2) * 7)
        if self._scaled_portrait is not None:
            screen.blit(self._scaled_portrait, self._scaled_portrait.get_rect(center=(cx, cy + bob)))

        st_sel = STAGES[self.selected_stage]
        name_banner = pygame.Rect(card.centerx - 160, card.y + 378, 320, 42)
        draw_header_banner(screen, name_banner, "Thiên Dực Kayle", self.fonts.h2, style="scroll")
        draw_text_shadow(
            screen,
            "“Vỗ cánh thánh quang — kết ấn ngự phong, khai mở vạn kiếm.”",
            self.fonts.small,
            TEXT_MUTED,
            (card.centerx, card.y + 436),
            center=True,
        )

        # Khung thông tin Thủ Lĩnh ải đang chọn
        boss_box = pygame.Rect(card.x + 28, card.y + 462, card.w - 56, 36)
        draw_panel(screen, boss_box, border_rgb=st_sel.accent_color, border_w=1, style="panel_obsidian")
        boss_line = f"Thủ lĩnh Ải {self.selected_stage}: {st_sel.boss_name}" if st_sel.boss_name else st_sel.name
        draw_text_shadow(screen, boss_line, self.fonts.small_bold, st_sel.accent_color, boss_box.center, center=True)

        # 3 ô chỉ số kỷ lục gọn đẹp ở đáy thẻ
        stat_w = (card.w - 56 - 20) // 3
        stats = [
            ("Tổng diệt quái", str(profile.total_kills), TEXT_GOLD),
            ("Liên kích kỷ lục", str(profile.best_combo), TEXT_JADE),
            ("Kiếm Trận" if not dev_mode else "Cảnh giới", f"{unlocked_n}/10" if not dev_mode else realm_name, (196, 152, 255)),
        ]
        for idx_s, (s_lbl, s_val, s_col) in enumerate(stats):
            sr = pygame.Rect(card.x + 28 + idx_s * (stat_w + 10), card.y + 510, stat_w, 56)
            draw_panel(screen, sr, border_rgb=BORDER_DIM, border_w=1, style="panel_obsidian")
            draw_text_shadow(screen, s_lbl, self.fonts.tiny, TEXT_MUTED, (sr.centerx, sr.y + 15), center=True)
            draw_text_shadow(screen, s_val, self.fonts.small_bold, s_col, (sr.centerx, sr.y + 38), center=True)

    def handle_click(self, pos: tuple[int, int], profile: PlayerProfile, *, dev_mode: bool = False) -> str | None:
        for idx, rect in self.stage_rects.items():
            if rect.collidepoint(pos):
                self.selected_stage = idx
                return f"select_stage_{idx}"
        for key, rect in self.buttons.items():
            if rect.collidepoint(pos):
                return key
        return None


STORY_CHAPTERS: list[dict[str, str | tuple[int, int, int]]] = [
    {
        "seal": "I",
        "chapter": "CHƯƠNG I",
        "title": "THIÊN GIỚI RẠN NỨT",
        "subtitle": "Huyết Nguyệt giáng lâm • Phong ấn Tứ Đại Ma Tướng vỡ tan",
        "body": (
            "Trên đỉnh Cửu Trùng Thủy Mặc, Thiên Thần Phán Quyết Kayle từng nắm giữ "
            "Thánh Kiếm Công Lý trấn giữ ranh giới tiên – ma.\n\n"
            "Một đêm Huyết Nguyệt, Tứ Đại Ma Tướng bất ngờ phá vỡ phong ấn cổ, "
            "nhuộm đen cả bốn vùng linh địa giang hồ thành cõi tà ma đầy binh đao."
        ),
        "quote": "“Ánh sáng công lý chỉ tạm lùi bước — chưa bao giờ tắt.”",
        "accent": (244, 78, 96),
        "art": "eclipse",
    },
    {
        "seal": "II",
        "chapter": "CHƯƠNG II",
        "title": "ĐÔI CÁNH GIÁNG TRẦN",
        "subtitle": "Từ bỏ ngai vàng thiên giới • Lĩnh ngộ Cổ Kiếm Đạo phương Đông",
        "body": (
            "Không cam lòng nhìn nhân gian chìm trong kiếp nạn, Kayle rời bỏ ngai vàng "
            "thiên giới, thu đôi cánh vàng giáng xuống giang hồ.\n\n"
            "Nàng dung hợp Thánh Quang với Cổ Kiếm Đạo — dùng chính đôi tay kết ấn "
            "để triệu hồi Vạn Thanh Phi Kiếm truy kích ma đạo."
        ),
        "quote": "“Mỗi ấn pháp trong lòng bàn tay là một thanh thánh kiếm xuất vỏ.”",
        "accent": (246, 208, 102),
        "art": "kayle",
    },
    {
        "seal": "III",
        "chapter": "CHƯƠNG III",
        "title": "THẬP ĐẠI KIẾM TRẬN",
        "subtitle": "Bát Quái • Tứ Tượng • Lạc Thư • Cấm Thuật Nhất Kiếm Đoạt Thiên Địa",
        "body": (
            "Giữa bốn cõi ma chướng, Kayle lần lượt lĩnh ngộ 10 Đại Kiếm Trận cổ xưa "
            "từ Bát Quái Lưỡng Nghi, Tứ Tượng Thanh Long – Chu Tước đến Cửu Cung Vạn Kiếm.\n\n"
            "Sâu trong tàn tích còn ẩn giấu cấm thuật thất truyền "
            "Nhất Kiếm Đoạt Thiên Địa — chỉ khai mở khi hội tụ đủ 5 thanh thánh kiếm."
        ),
        "quote": "“Vạn trận quy tâm — nhất kiếm phá thương khung.”",
        "accent": (188, 126, 255),
        "art": "formation",
    },
    {
        "seal": "IV",
        "chapter": "CHƯƠNG IV",
        "title": "KHAI ẤN PHÁN QUYẾT",
        "subtitle": "Thanh Vân • Cổ Tự • Hàn Băng • Huyết Ma Tế Đàn",
        "body": (
            "Từ Rừng Trúc Thanh Vân, Cổ Tự Hoang Phế, Hàn Băng Kiếm Trì cho tới "
            "Huyết Ma Tế Đàn — hành trình thanh trừng chính thức bắt đầu.\n\n"
            "Hãy giơ đôi tay lên trước Linh Kính hoặc nắm chắc phím kiếm quyết, "
            "cùng Thiên Dực Kayle phán quyết tà đạo và khôi phục ánh sáng giang hồ!"
        ),
        "quote": "“Hãy bước vào giang hồ — đôi cánh phán quyết đã sẵn sàng!”",
        "accent": (92, 232, 212),
        "art": "journey",
    },
]


class StoryIntroView:
    """Màn cốt truyện mở đầu 4 chương phong cách Thủy Mặc khi vừa vào game Kayle: Thiên Dực Ngự Kiếm."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.chapter_idx: int = 0
        self.chapter_time: float = 0.0
        self.chars_per_sec: float = 52.0
        self.next_rect: pygame.Rect | None = None
        self.skip_rect: pygame.Rect | None = None
        self._portrait_scaled: pygame.Surface | None = None
        self._portrait_id: int | None = None
        self._sword_l: pygame.Surface | None = None
        self._sword_r: pygame.Surface | None = None
        self._emblem_surf: pygame.Surface | None = None
        self._formation_sigil: pygame.Surface | None = None
        self._assets_loaded: bool = False
        self._veil: pygame.Surface | None = None

    def reset(self) -> None:
        self.chapter_idx = 0
        self.chapter_time = 0.0

    def _ensure_assets(self, portrait: pygame.Surface) -> None:
        if self._portrait_id != id(portrait):
            self._portrait_id = id(portrait)
            self._portrait_scaled = pygame.transform.smoothscale(portrait, (256, 304))
        if self._assets_loaded:
            return
        self._assets_loaded = True
        sw_png = ASSETS_DIR / "aetheron_sword.png"
        if sw_png.exists():
            try:
                raw_sw = pygame.image.load(str(sw_png)).convert_alpha()
                rw, rh = raw_sw.get_size()
                sh = 148
                sw = max(28, int(rw * (sh / max(1, rh))))
                base_sw = pygame.transform.smoothscale(raw_sw, (sw, sh))
                self._sword_l = pygame.transform.rotate(base_sw, 16)
                self._sword_r = pygame.transform.rotate(base_sw, -16)
            except Exception:
                pass
        em_png = ASSETS_DIR / "aetheron_emblem.png"
        if em_png.exists():
            try:
                raw_em = pygame.image.load(str(em_png)).convert_alpha()
                self._emblem_surf = pygame.transform.smoothscale(raw_em, (210, 210))
            except Exception:
                pass
        try:
            from game.graphics.vfx import _bake_floor_formation_surface
            sig = _bake_floor_formation_surface("nine_palaces", 150, (248, 208, 96), (92, 236, 212))
            self._formation_sigil = pygame.transform.smoothscale(sig, (310, 310))
        except Exception:
            pass

    def _is_text_fully_revealed(self) -> bool:
        body = str(STORY_CHAPTERS[self.chapter_idx]["body"])
        return int(self.chapter_time * self.chars_per_sec) >= len(body)

    def advance(self) -> bool:
        """Nhấn Tiếp Theo: hiện hết chữ chương hiện tại hoặc chuyển sang chương sau; trả về True khi kết thúc cốt truyện."""
        if not self._is_text_fully_revealed():
            body = str(STORY_CHAPTERS[self.chapter_idx]["body"])
            self.chapter_time = len(body) / self.chars_per_sec + 0.1
            return False
        self.chapter_idx += 1
        self.chapter_time = 0.0
        if self.chapter_idx >= len(STORY_CHAPTERS):
            self.chapter_idx = 0
            return True
        return False

    def update(self, dt: float) -> None:
        self.chapter_time += dt

    def handle_click(self, pos: tuple[int, int]) -> str:
        if self.skip_rect is not None and self.skip_rect.collidepoint(pos):
            return "skip"
        return "next"

    def _draw_chapter_artwork(
        self,
        screen: pygame.Surface,
        art_kind: str,
        accent: tuple[int, int, int],
        card: pygame.Rect,
        time_sec: float,
    ) -> None:
        cx, cy = card.centerx, card.centery - (42 if art_kind == "journey" else 12)
        pulse = 0.5 + 0.5 * math.sin(time_sec * 3.0)
        r_out = int((128 if art_kind == "journey" else 148) + pulse * 9)
        r_in = 108 if art_kind == "journey" else 124
        pygame.draw.circle(screen, (*accent[:3],), (cx, cy), r_out, 2)
        pygame.draw.circle(screen, BORDER_GOLD, (cx, cy), r_in, 1)

        if art_kind == "eclipse":
            # Huyết Nguyệt rạn nứt & 4 mảnh phong ấn Tứ Đại Ma Tướng
            pygame.draw.circle(screen, (156, 24, 46), (cx, cy - 10), 96)
            pygame.draw.circle(screen, (18, 12, 22), (cx + 22, cy - 18), 82)
            pygame.draw.circle(screen, accent, (cx, cy - 10), 96, 3)
            for i in range(4):
                ang = time_sec * 0.45 + i * math.pi / 2 + math.pi / 4
                px = int(cx + math.cos(ang) * 140)
                py = int(cy - 10 + math.sin(ang) * 124)
                st_col = STAGES[i + 1].accent_color
                pygame.draw.polygon(screen, st_col, [(px, py - 14), (px + 12, py), (px, py + 14), (px - 12, py)])
                pygame.draw.line(screen, (255, 220, 140), (cx, cy - 10), (px, py), 1)
            draw_text_shadow(screen, "TỨ ĐẠI MA TƯỚNG PHÁ PHONG ẤN", self.fonts.small_bold, accent, (cx, card.bottom - 44), center=True)
        elif art_kind == "kayle":
            # Thiên Dực Kayle giáng trần với đôi cánh vàng & song kiếm hộ vệ
            bob = int(math.sin(time_sec * 2.5) * 8)
            if self._sword_l is not None:
                screen.blit(self._sword_l, self._sword_l.get_rect(center=(cx - 144, cy + 6 - bob)))
            if self._sword_r is not None:
                screen.blit(self._sword_r, self._sword_r.get_rect(center=(cx + 144, cy + 6 + bob)))
            if self._portrait_scaled is not None:
                screen.blit(self._portrait_scaled, self._portrait_scaled.get_rect(center=(cx, cy + bob)))
            draw_text_shadow(screen, "THIÊN DỰC KAYLE • THÁNH NỮ PHÁN QUYẾT", self.fonts.small_bold, TEXT_GOLD, (cx, card.bottom - 44), center=True)
        elif art_kind == "formation":
            # Đại Trận Cửu Cung xoay rực rỡ + tia sét tím cấm thuật Nhất Kiếm Đoạt Thiên Địa
            if self._formation_sigil is not None:
                rot = pygame.transform.rotate(self._formation_sigil, -(time_sec * 24.0) % 360.0)
                screen.blit(rot, rot.get_rect(center=(cx, cy)))
            # Tia sét tím cắt dọc biểu trưng cấm thuật
            pts = [(cx + int(math.sin(time_sec * 9.0 + k) * 18), card.y + 38 + k * 54) for k in range(7)]
            pygame.draw.lines(screen, (192, 112, 255), False, pts, 5)
            pygame.draw.lines(screen, (255, 250, 238), False, pts, 2)
            draw_text_shadow(screen, "THẬP ĐẠI KIẾM TRẬN  •  CẤM THUẬT ẨN", self.fonts.small_bold, (210, 162, 255), (cx, card.bottom - 44), center=True)
        else:
            # Hành trình 4 ải + Huy hiệu Kayle sáng rực
            if self._emblem_surf is not None:
                screen.blit(self._emblem_surf, self._emblem_surf.get_rect(center=(cx, cy)))
            stage_y = card.bottom - 108
            xs = [card.x + 58 + i * ((card.w - 116) // 3) for i in range(4)]
            pygame.draw.line(screen, BORDER_GOLD, (xs[0], stage_y), (xs[-1], stage_y), 2)
            for idx_st, sx in enumerate(xs, start=1):
                st_c = STAGES[idx_st].accent_color
                pygame.draw.circle(screen, (16, 20, 28), (sx, stage_y), 14)
                pygame.draw.circle(screen, st_c, (sx, stage_y), 14, 2)
                draw_text_shadow(screen, str(idx_st), self.fonts.tiny, TEXT_LIGHT, (sx, stage_y), center=True)
                short_st = " ".join(STAGES[idx_st].name.split()[:2])
                draw_text_shadow(screen, short_st, self.fonts.tiny, st_c, (sx, stage_y + 26), center=True)
            draw_text_shadow(screen, "TỨ ĐẠI KIẾM ĐỊA ĐANG CHỜ PHÁN QUYẾT", self.fonts.small_bold, TEXT_JADE, (cx, card.bottom - 40), center=True)

    def draw(self, screen: pygame.Surface, portrait: pygame.Surface, mouse_pos: tuple[int, int], time_sec: float) -> None:
        self._ensure_assets(portrait)
        if self._veil is None or self._veil.get_size() != screen.get_size():
            self._veil = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        self._veil.fill((6, 9, 14, 148))
        screen.blit(self._veil, (0, 0))

        # Hai dải viền điện ảnh trên / dưới phong cách thủy mặc
        pygame.draw.rect(screen, (8, 10, 15), (0, 0, SCREEN_WIDTH, 54))
        pygame.draw.rect(screen, (8, 10, 15), (0, SCREEN_HEIGHT - 54, SCREEN_WIDTH, 54))
        pygame.draw.line(screen, BORDER_GOLD, (0, 54), (SCREEN_WIDTH, 54), 2)
        pygame.draw.line(screen, BORDER_GOLD, (0, SCREEN_HEIGHT - 54), (SCREEN_WIDTH, SCREEN_HEIGHT - 54), 2)
        draw_text_shadow(screen, "KAYLE: THIÊN DỰC NGỰ KIẾM  —  KHAI THIÊN CỐT TRUYỆN", self.fonts.small_bold, TEXT_GOLD, (SCREEN_WIDTH // 2, 27), center=True)

        ch = STORY_CHAPTERS[self.chapter_idx]
        accent = ch["accent"]
        assert isinstance(accent, tuple)

        # Cột trái: Cuộn thư cốt truyện Thủy Mặc
        left_card = pygame.Rect(64, 92, 650, 534)
        draw_panel(screen, left_card, border_rgb=BORDER_GOLD, border_w=2, radius=14, ornate=True, style="panel_obsidian")
        draw_ink_seal(screen, left_card.x + 28, left_card.y + 24, str(ch["seal"]), self.fonts.h2, size=50)
        draw_text_shadow(screen, str(ch["chapter"]), self.fonts.tiny, accent, (left_card.x + 92, left_card.y + 18))
        draw_text_shadow(screen, str(ch["title"]), self.fonts.h1, TEXT_GOLD, (left_card.x + 92, left_card.y + 34))
        draw_text_shadow(screen, str(ch["subtitle"]), self.fonts.small, TEXT_MUTED, (left_card.x + 92, left_card.y + 72))
        pygame.draw.line(screen, BORDER_JADE, (left_card.x + 28, left_card.y + 104), (left_card.right - 28, left_card.y + 104), 1)

        # Hiệu ứng chữ hiện dần (typewriter) mượt mà, tách đoạn rõ ràng
        full_body = str(ch["body"])
        shown_n = min(len(full_body), int(self.chapter_time * self.chars_per_sec))
        shown_txt = full_body[:shown_n]
        cur_y = left_card.y + 124
        for para in shown_txt.split("\n\n"):
            if para.strip():
                cur_y = draw_wrapped_text(
                    screen,
                    para.strip(),
                    self.fonts.body,
                    TEXT_LIGHT,
                    left_card.x + 32,
                    cur_y,
                    left_card.w - 64,
                    line_gap=7,
                )
                cur_y += 14

        # Câu thoại điểm nhấn khi chữ đã hiện gần hết
        if shown_n >= int(len(full_body) * 0.72):
            quote_box = pygame.Rect(left_card.x + 32, left_card.y + 372, left_card.w - 64, 54)
            draw_panel(screen, quote_box, border_rgb=accent, border_w=1, radius=8, style="panel_arcane")
            draw_text_shadow(screen, str(ch["quote"]), self.fonts.small_bold, TEXT_GOLD, quote_box.center, center=True)

        # Chấm tiến trình 4 chương
        dot_y = left_card.bottom - 86
        for i in range(len(STORY_CHAPTERS)):
            dx = left_card.x + 42 + i * 26
            is_cur = i == self.chapter_idx
            pygame.draw.circle(screen, accent if is_cur else BORDER_DIM, (dx, dot_y), 7 if is_cur else 5)
            if is_cur:
                pygame.draw.circle(screen, TEXT_GOLD, (dx, dot_y), 10, 1)
        draw_text_shadow(screen, f"Chương {self.chapter_idx + 1} / {len(STORY_CHAPTERS)}", self.fonts.tiny, TEXT_MUTED, (left_card.x + 158, dot_y - 7))

        # 2 Nút: Tiếp Theo / Bắt Đầu & Bỏ Qua
        is_last = self.chapter_idx == len(STORY_CHAPTERS) - 1 and self._is_text_fully_revealed()
        next_lbl = "BƯỚC VÀO GIANG HỒ  [Space]" if is_last else "Tiếp Theo  [Space / Click]"
        self.next_rect = pygame.Rect(left_card.x + 32, left_card.bottom - 62, 370, 44)
        self.skip_rect = pygame.Rect(left_card.right - 208, left_card.bottom - 62, 176, 44)
        draw_button(screen, self.next_rect, next_lbl, self.fonts.body_bold, mouse_pos, accent=BORDER_GOLD, active=True)
        draw_button(screen, self.skip_rect, "Bỏ Qua  [Esc]", self.fonts.small_bold, mouse_pos, accent=BORDER_DIM)

        # Cột phải: Khung tranh minh họa động riêng từng chương
        art_card = pygame.Rect(736, 92, 480, 534)
        draw_panel(screen, art_card, border_rgb=accent, border_w=2, radius=14, ornate=True, style="panel_arcane")
        self._draw_chapter_artwork(screen, str(ch["art"]), accent, art_card, time_sec)

        draw_text_shadow(
            screen,
            "Nhấn [Space] hoặc Click để tiếp tục  •  [Esc] để bỏ qua vào Menu chính",
            self.fonts.tiny,
            TEXT_MUTED,
            (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 27),
            center=True,
        )


class BreakthroughView:
    """Màn chọn 1 trong 3 thẻ Phúc Chúc sau mỗi mốc 100 quái."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.card_rects: list[tuple[str, pygame.Rect]] = []

    def draw(
        self,
        screen: pygame.Surface,
        cards: list,
        stage_name: str,
        mouse_pos: tuple[int, int],
        kills: int = 0,
    ) -> None:
        screen.blit(_get_dim_overlay(195), (0, 0))

        hdr_rect = pygame.Rect(SCREEN_WIDTH // 2 - 330, 56, 660, 58)
        draw_header_banner(screen, hdr_rect, "PHÚC CHÚC THANH TẨY 100 QUÁI", self.fonts.h1, style="scroll")
        sub_str = f"Đã tiêu diệt {kills} quái tại {stage_name}! Chọn 1 trong 3 hiệu ứng (nhấn 1 / 2 / 3 hoặc click):"
        draw_text_shadow(screen, sub_str, self.fonts.body, TEXT_LIGHT, (SCREEN_WIDTH // 2, 140), center=True)

        self.card_rects.clear()
        cw, ch, gap = 314, 368, 30
        start_x = (SCREEN_WIDTH - (len(cards) * cw + (len(cards) - 1) * gap)) // 2
        for idx, card in enumerate(cards):
            rect = pygame.Rect(start_x + idx * (cw + gap), 178, cw, ch)
            self.card_rects.append((card.art_id, rect))
            hovered = rect.collidepoint(mouse_pos)
            draw_panel(
                screen,
                rect,
                bg_rgba=(32, 42, 56, 248) if hovered else (22, 28, 38, 240),
                border_rgb=card.accent if hovered else BORDER_GOLD,
                border_w=3 if hovered else 2,
                radius=12,
                ornate=True,
                style="panel_ornate" if hovered else "panel_obsidian",
            )
            draw_text_shadow(screen, f"[{idx + 1}]", self.fonts.h2, card.accent, (rect.x + 22, rect.y + 18))
            draw_blessing_icon(screen, card.art_id, rect.centerx, rect.y + 68, size=44)

            draw_text_shadow(screen, card.title, self.fonts.h2, TEXT_GOLD if hovered else TEXT_LIGHT, (rect.centerx, rect.y + 132), center=True)
            draw_text_shadow(screen, card.subtitle, self.fonts.small_bold, card.accent, (rect.centerx, rect.y + 162), center=True)
            pygame.draw.line(screen, BORDER_GOLD if hovered else BORDER_DIM, (rect.x + 28, rect.y + 184), (rect.right - 28, rect.y + 184), 1)
            draw_wrapped_text(screen, card.description, self.fonts.body, TEXT_LIGHT, rect.x + 26, rect.y + 202, cw - 52, 6)

            hint_rect = pygame.Rect(rect.centerx - 96, rect.bottom - 52, 192, 30)
            draw_header_banner(
                screen,
                hint_rect,
                "Nhấn để lĩnh ngộ",
                self.fonts.small_bold,
                style="crimson" if hovered else "ice",
                text_color=TEXT_GOLD if hovered else TEXT_LIGHT,
            )

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        for art_id, rect in self.card_rects:
            if rect.collidepoint(pos):
                return art_id
        return None


class CodexView:
    """Màn Bí Kíp: Ở chế độ Người Chơi chỉ hiện kiếm trận đã mở; ở chế độ Dev hiện đủ 10 Đại Trận + 4 mẫu DTW."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.back_rect = pygame.Rect(64, 636, 210, 48)
        self.lab_rect: pygame.Rect | None = pygame.Rect(292, 636, 320, 48)

    def draw(
        self,
        screen: pygame.Surface,
        loaded_skills: set[str],
        mouse_pos: tuple[int, int],
        *,
        unlocked_formations: list[str] | None = None,
        dev_mode: bool = False,
    ) -> None:
        if not dev_mode:
            self._draw_player_codex(screen, unlocked_formations or [], mouse_pos)
            return

        self.lab_rect = pygame.Rect(292, 636, 320, 48)
        hdr = pygame.Rect(64, 24, 660, 54)
        draw_header_banner(screen, hdr, "BÍ KÍP ĐIỀU KHIỂN & 10 ĐẠI KIẾM TRẬN", self.fonts.h1, style="ice")

        # Cột trái: Điều khiển + Bảng 10 Đại Kiếm Trận & Tuyệt Kỹ Ẩn
        left_rect = pygame.Rect(64, 94, 578, 526)
        draw_panel(screen, left_rect, border_rgb=BORDER_JADE, border_w=2, ornate=True, style="panel_obsidian")
        draw_text_shadow(screen, "1. Phím Tắt & 10 Đại Kiếm Trận (Tồn Tại 20–26s)", self.fonts.h2, TEXT_JADE, (86, 110))

        ctrl_box = pygame.Rect(84, 140, 538, 82)
        draw_panel(screen, ctrl_box, border_rgb=BORDER_DIM, border_w=1, style="panel_obsidian")
        draw_text_shadow(screen, "Phím chiêu: [G] Gọi Kiếm • [Sp] Vẩy Kiếm • [E] Kiếm Trận • [Q] Hộ Thể", self.fonts.small_bold, TEXT_GOLD, (96, 149))
        draw_text_shadow(screen, "Hỗ trợ: [A] Bật/Tắt Tự Né • [H] Bảng 10 Trận & +1 Kiếm • [Shift] Kinh Công", self.fonts.small, TEXT_LIGHT, (96, 173))
        draw_text_shadow(screen, "Tuyệt Kỹ Ẩn (Video HD): G → G → G → G → G → E  hoặc [V] (đủ 5 kiếm)", self.fonts.small_bold, (206, 142, 255), (96, 196))

        # Danh sách 10 Đại Kiếm Trận (2 cột × 5 hàng)
        col_w = 264
        row_h = 68
        for idx, cid in enumerate(FLOOR_FORMATION_IDS):
            spec = ULTIMATE_MAP[cid]
            col_i = idx // 5
            row_i = idx % 5
            rx = 84 + col_i * (col_w + 10)
            ry = 232 + row_i * (row_h + 6)
            box = pygame.Rect(rx, ry, col_w, row_h)
            draw_panel(screen, box, border_rgb=spec.accent, border_w=1, style="panel_obsidian")
            short_name = spec.title.replace(" ĐẠI TRẬN", "")
            seq_txt = " → ".join(_SHORT_KEY_MAP.get(s, s) for s in spec.steps)
            draw_text_shadow(screen, f"{idx + 1}. {short_name}", self.fonts.small_bold, spec.accent, (rx + 10, ry + 7))
            draw_text_shadow(screen, f"{seq_txt}  •  {int(spec.duration_sec)}s", self.fonts.tiny, TEXT_GOLD, (rx + 10, ry + 28))
            draw_text_shadow(screen, f"Quy mô R={int(spec.radius)} • Mọc trụ & bắn đạn", self.fonts.tiny, TEXT_MUTED, (rx + 10, ry + 46))

        # Cột phải: 4 kỹ năng cần thu đặc trưng DTW
        right_rect = pygame.Rect(658, 94, 558, 526)
        draw_panel(screen, right_rect, border_rgb=BORDER_GOLD, border_w=2, ornate=True, style="panel_arcane")
        draw_text_shadow(screen, "2. 4 Động Tác Cần Thu Mẫu Tay (DTW)", self.fonts.h2, TEXT_GOLD, (682, 110))

        rarities = ("legendary", "rare", "epic", "mythic")
        sy = 148
        for idx, spec in enumerate(SKILL_SPECS):
            card = pygame.Rect(680, sy, 514, 108)
            has_tpl = spec.skill_id in loaded_skills
            draw_panel(
                screen,
                card,
                bg_rgba=(24, 32, 44, 228),
                border_rgb=spec.accent if has_tpl else BORDER_DIM,
                border_w=1,
                style="panel_gold" if has_tpl else "panel_obsidian",
            )
            slot_r = pygame.Rect(card.x + 14, card.y + 28, 50, 50)
            draw_rarity_slot(screen, slot_r, rarity=rarities[idx % len(rarities)])
            draw_skill_icon(screen, spec.skill_id, slot_r.centerx, slot_r.centery, spec.accent, dimmed=False, size=32)

            status = "Đã có mẫu" if has_tpl else "Chưa thu mẫu"
            st_col = TEXT_GREEN if has_tpl else TEXT_CRIMSON
            draw_text_shadow(screen, f"{spec.display_name} ({spec.skill_id})", self.fonts.body_bold, spec.accent, (card.x + 76, card.y + 10))
            screen.blit(render_cached_text(f"[{spec.hand_type}] • CD {spec.cooldown:.1f}s • {status}", self.fonts.small_bold, st_col), (card.x + 76, card.y + 34))
            draw_wrapped_text(screen, f"Động tác: {spec.gesture_guide}", self.fonts.small, TEXT_LIGHT, card.x + 76, card.y + 58, 424, 2)
            sy += 116

        draw_button(screen, self.back_rect, "← Về Menu (Esc)", self.fonts.body_bold, mouse_pos, accent=BORDER_DIM)
        draw_button(screen, self.lab_rect, "Mở Tàng Kinh Các Thu Mẫu →", self.fonts.body_bold, mouse_pos, accent=(185, 135, 255))

    def _draw_player_codex(
        self,
        screen: pygame.Surface,
        unlocked_formations: list[str],
        mouse_pos: tuple[int, int],
    ) -> None:
        self.lab_rect = None
        unlocked_specs = [ULTIMATE_MAP[cid] for cid in unlocked_formations if cid in ULTIMATE_MAP]

        hdr = pygame.Rect(64, 24, 520, 54)
        draw_header_banner(screen, hdr, "BÍ KÍP KIẾM TRẬN", self.fonts.h1, style="scroll")

        prog_box = pygame.Rect(604, 30, 310, 42)
        draw_panel(screen, prog_box, border_rgb=BORDER_GOLD, border_w=1, style="panel_obsidian")
        draw_text_shadow(
            screen,
            f"Đã lĩnh ngộ: {len(unlocked_specs)} / {len(FLOOR_FORMATION_IDS)} Đại Kiếm Trận",
            self.fonts.small_bold,
            TEXT_GOLD,
            prog_box.center,
            center=True,
        )

        # Thanh phím cơ bản ngắn gọn cho người chơi
        ctrl_rect = pygame.Rect(64, 92, 1152, 46)
        draw_panel(screen, ctrl_rect, border_rgb=BORDER_JADE, border_w=1, style="panel_obsidian")
        draw_text_shadow(
            screen,
            "Phím cơ bản: [G] Gọi Kiếm  •  [Sp] Vẩy Kiếm  •  [E] Kiếm Trận  •  [Q] Hộ Thể  •  [A] Tự Né  •  [Shift] Kinh Công",
            self.fonts.small_bold,
            TEXT_LIGHT,
            ctrl_rect.center,
            center=True,
        )

        main_box = pygame.Rect(64, 150, 1152, 470)
        draw_panel(screen, main_box, border_rgb=BORDER_GOLD, border_w=2, ornate=True, style="panel_arcane")

        if not unlocked_specs:
            empty_card = pygame.Rect(main_box.centerx - 360, main_box.centery - 92, 720, 184)
            draw_panel(screen, empty_card, border_rgb=BORDER_JADE, border_w=1, style="panel_obsidian")
            draw_text_shadow(screen, "Chưa Lĩnh Ngộ Đại Kiếm Trận Nào", self.fonts.h1, TEXT_GOLD, (empty_card.centerx, empty_card.y + 44), center=True)
            draw_wrapped_text(
                screen,
                "Hãy xuất sơn chiến đấu, vượt mốc 100 quái / đánh bại Thủ Lĩnh hoặc tự kết ấn liên hoàn 4–5 chiêu thức để khai mở Đại Kiếm Trận.\nMỗi khi lĩnh ngộ kiếm trận mới, hệ thống sẽ hiện thông báo và tự động ghi vào Bí Kíp này!",
                self.fonts.body,
                TEXT_LIGHT,
                empty_card.x + 36,
                empty_card.y + 84,
                empty_card.w - 72,
                6,
            )
        else:
            col_w = 544
            row_h = 84
            for idx, spec in enumerate(unlocked_specs[:10]):
                col_i = idx // 5
                row_i = idx % 5
                rx = main_box.x + 24 + col_i * (col_w + 16)
                ry = main_box.y + 16 + row_i * (row_h + 6)
                card = pygame.Rect(rx, ry, col_w, row_h)
                draw_panel(screen, card, border_rgb=spec.accent, border_w=1, style="panel_obsidian")
                pygame.draw.rect(screen, spec.accent, (card.x + 8, card.y + 10, 4, card.h - 20), border_radius=2)
                seq_txt = " → ".join(_SHORT_KEY_MAP.get(s, s) for s in spec.steps)
                draw_text_shadow(screen, f"{idx + 1}. {spec.title}", self.fonts.small_bold, spec.accent, (card.x + 20, card.y + 8))
                draw_text_shadow(
                    screen,
                    f"Ấn pháp: {seq_txt}   •   {int(round(spec.duration_sec))}s   •   R={int(spec.radius)}",
                    self.fonts.small_bold,
                    TEXT_GOLD,
                    (card.x + 20, card.y + 29),
                )
                draw_wrapped_text(screen, spec.effect_summary, self.fonts.tiny, TEXT_LIGHT, card.x + 20, card.y + 50, card.w - 32, 2)

        draw_button(screen, self.back_rect, "← Về Menu (Esc)", self.fonts.body_bold, mouse_pos, accent=BORDER_GOLD)

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        if self.back_rect.collidepoint(pos):
            return "back"
        if self.lab_rect is not None and self.lab_rect.collidepoint(pos):
            return "lab"
        return None


class SettingsView:
    """Màn cài đặt: Người Chơi gọn gàng (Tự Né, Âm Thanh, Max Quái); Dev hiện đủ cả DTW & Chế Độ Cam."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.rects: dict[str, pygame.Rect] = {}

    def draw(
        self,
        screen: pygame.Surface,
        profile: PlayerProfile,
        mouse_pos: tuple[int, int],
        *,
        dev_mode: bool = False,
    ) -> None:
        hdr = pygame.Rect(110, 40, 620, 56)
        title_txt = "CÀI ĐẶT LINH KÍNH & HỆ THỐNG" if dev_mode else "CÀI ĐẶT TRÒ CHƠI"
        draw_header_banner(screen, hdr, title_txt, self.fonts.h1, style="ice")

        panel = pygame.Rect(110, 114, 1060, 488)
        draw_panel(screen, panel, border_rgb=BORDER_GOLD, border_w=2, ornate=True, style="panel_arcane")

        self.rects.clear()
        col1_x = 148
        col1_w = 480
        draw_text_shadow(screen, "1. Thân Pháp Tự Né Quái (Auto-Pilot)", self.fonts.h2, TEXT_GOLD, (col1_x, 144))
        r_auto = pygame.Rect(col1_x, 180, col1_w, 46)
        self.rects["toggle_auto_dodge"] = r_auto
        auto_lbl = "Tự Né Quái [A]: ĐANG BẬT — Tập trung kết ấn" if profile.auto_dodge else "Tự Né Quái [A]: ĐANG TẮT (Di chuyển thủ công)"
        draw_button(screen, r_auto, auto_lbl, self.fonts.small_bold, mouse_pos, accent=TEXT_GREEN if profile.auto_dodge else BORDER_GOLD, active=profile.auto_dodge)

        if dev_mode:
            draw_text_shadow(screen, "2. Di Chuyển Tay Trái (Khi Tắt Tự Né)", self.fonts.h2, TEXT_LIGHT, (col1_x, 248))
            r_joy = pygame.Rect(col1_x, 284, 232, 44)
            r_zone = pygame.Rect(col1_x + 248, 284, 232, 44)
            self.rects["mode_joystick"] = r_joy
            self.rects["mode_zone"] = r_zone
            draw_button(screen, r_joy, "Joystick Động", self.fonts.body_bold, mouse_pos, accent=BORDER_JADE, active=profile.move_mode == MOVE_MODE_JOYSTICK)
            draw_button(screen, r_zone, "Vùng Nửa Trái", self.fonts.body_bold, mouse_pos, accent=BORDER_JADE, active=profile.move_mode == MOVE_MODE_ZONE)

            draw_text_shadow(screen, f"3. Ngưỡng Nhận Diện DTW: {profile.dtw_threshold:.0f}%", self.fonts.h2, TEXT_LIGHT, (col1_x, 354))
            draw_text_shadow(screen, "Thấp dễ ra chiêu hơn; cao tránh nhận nhầm khi cử động nhẹ.", self.fonts.small, TEXT_MUTED, (col1_x, 384))
            bar_dtw = pygame.Rect(col1_x, 412, col1_w, 8)
            pygame.draw.rect(screen, (28, 36, 48), bar_dtw, border_radius=4)
            dtw_fill = int(bar_dtw.w * max(0.0, min(1.0, (profile.dtw_threshold - 40.0) / 55.0)))
            pygame.draw.rect(screen, TEXT_JADE, (bar_dtw.x, bar_dtw.y, max(10, dtw_fill), 8), border_radius=4)
            r_minus = pygame.Rect(col1_x, 434, 150, 42)
            r_plus = pygame.Rect(col1_x + 168, 434, 150, 42)
            self.rects["thresh_minus"] = r_minus
            self.rects["thresh_plus"] = r_plus
            draw_button(screen, r_minus, "- 2%", self.fonts.body_bold, mouse_pos, accent=BORDER_GOLD)
            draw_button(screen, r_plus, "+ 2%", self.fonts.body_bold, mouse_pos, accent=BORDER_GOLD)
        else:
            guide_box = pygame.Rect(col1_x, 252, col1_w, 278)
            draw_panel(screen, guide_box, border_rgb=BORDER_JADE, border_w=1, style="panel_obsidian")
            draw_text_shadow(screen, "Hướng Dẫn Cơ Bản Cho Kiếm Khách", self.fonts.h2, TEXT_JADE, (col1_x + 18, 270))
            draw_wrapped_text(
                screen,
                "• [G] Triệu Hồi Phi Kiếm — mở khóa kiếm trước khi tung chiêu.\n• [Space] Vẩy Kiếm Đơn • [E] Vạn Kiếm Quy Tông • [Q] Hộ Thể.\n• [WASD] Di chuyển thủ công • [Shift] Kinh Công lướt nhanh.\n• [A] Bật/tắt Thân Pháp Tự Né Quái tự động.\n• Diệt mốc 100 quái hoặc đánh Boss để lĩnh ngộ thêm Đại Kiếm Trận mới!",
                self.fonts.small,
                TEXT_LIGHT,
                col1_x + 18,
                312,
                col1_w - 36,
                7,
            )

        # Đường phân cách mảnh giữa 2 cột
        pygame.draw.line(screen, BORDER_DIM, (654, 144), (654, 568), 1)

        # CỘT PHẢI: Âm thanh & Quy mô chiến trường
        col2_x = 684
        col2_w = 446
        draw_text_shadow(screen, "Nhạc Nền & Hiệu Ứng Âm Thanh", self.fonts.h2, TEXT_LIGHT, (col2_x, 144))
        r_snd = pygame.Rect(col2_x, 180, col2_w, 46)
        self.rects["toggle_sound"] = r_snd
        snd_lbl = "Âm Thanh (BGM + SFX + Lồng Tiếng): ĐANG BẬT" if profile.sound_enabled else "Âm Thanh: ĐANG TẮT"
        draw_button(screen, r_snd, snd_lbl, self.fonts.small_bold, mouse_pos, accent=TEXT_GREEN if profile.sound_enabled else TEXT_CRIMSON, active=profile.sound_enabled)

        draw_text_shadow(screen, f"Số Lượng Quái Mỗi Map: {profile.max_monsters_per_map}", self.fonts.h2, TEXT_GOLD, (col2_x, 248))
        draw_text_shadow(screen, "Phạm vi 100 – 1000 quái • Mỗi 100 quái xuất hiện 1 Đại Boss.", self.fonts.small, TEXT_MUTED, (col2_x, 278))
        bar_mm = pygame.Rect(col2_x, 306, col2_w, 8)
        pygame.draw.rect(screen, (28, 36, 48), bar_mm, border_radius=4)
        mm_fill = int(bar_mm.w * max(0.0, min(1.0, (profile.max_monsters_per_map - 100) / 900.0)))
        pygame.draw.rect(screen, TEXT_GOLD, (bar_mm.x, bar_mm.y, max(12, mm_fill), 8), border_radius=4)
        r_mm_minus = pygame.Rect(col2_x, 328, 160, 42)
        r_mm_plus = pygame.Rect(col2_x + 178, 328, 160, 42)
        self.rects["max_monsters_minus"] = r_mm_minus
        self.rects["max_monsters_plus"] = r_mm_plus
        draw_button(screen, r_mm_minus, "- 100 quái", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD)
        draw_button(screen, r_mm_plus, "+ 100 quái", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD)

        note_box = pygame.Rect(col2_x, 404, col2_w, 126)
        draw_panel(screen, note_box, border_rgb=BORDER_JADE, border_w=1, style="panel_obsidian")
        draw_text_shadow(screen, "Mẹo Tối Ưu Chiến Đấu:", self.fonts.small_bold, TEXT_JADE, (col2_x + 16, 418))
        note_txt = (
            "• Nhấn [H] trong trận để mở/ẩn bảng 10 Đại Kiếm Trận và nút +1 Kiếm.\n• Mọi Đại Kiếm Trận đều tồn tại 20–26s, tự mọc trụ/gai và bắn đạn linh khí liên tục."
            if dev_mode
            else "• Xem công thức các Đại Kiếm Trận đã mở trong mục Bí Kíp Kiếm Trận.\n• Mọi Đại Kiếm Trận đều tồn tại 20–26s, tự mọc trụ/gai và bắn đạn linh khí liên tục."
        )
        draw_wrapped_text(
            screen,
            note_txt,
            self.fonts.small,
            TEXT_LIGHT,
            col2_x + 16,
            444,
            col2_w - 32,
            5,
        )

        r_back = pygame.Rect(110, 622, 240, 48)
        self.rects["back"] = r_back
        draw_button(screen, r_back, "← Lưu & Về Menu", self.fonts.body_bold, mouse_pos, accent=BORDER_GOLD)

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        for k, rect in self.rects.items():
            if rect.collidepoint(pos):
                return k
        return None


class ModalOverlay:
    """Hộp thoại Tạm Dừng, Chiến Thắng hoặc Thất Bại (dùng chung lớp phủ mờ cached)."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.buttons: dict[str, pygame.Rect] = {}

    def draw(
        self,
        screen: pygame.Surface,
        mode: str,  # "paused" | "victory" | "gameover"
        subtitle: str,
        stats_line: str,
        mouse_pos: tuple[int, int],
    ) -> None:
        screen.blit(_get_dim_overlay(185), (0, 0))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 265, SCREEN_HEIGHT // 2 - 200, 530, 400)
        border = TEXT_GOLD if mode != "gameover" else TEXT_CRIMSON
        p_style = "panel_crimson" if mode == "gameover" else "panel_ornate"
        draw_panel(screen, box, border_rgb=border, border_w=2, radius=14, ornate=True, style=p_style)

        title_map = {
            "paused": ("TẠM DỪNG", "ice"),
            "victory": ("ĐẠI THẮNG GIANG HỒ!", "scroll"),
            "gameover": ("TRỌNG THƯƠNG BẠI TRẬN", "crimson"),
        }
        title, hdr_style = title_map[mode]
        hdr_rect = pygame.Rect(box.centerx - 210, box.y + 24, 420, 54)
        draw_header_banner(screen, hdr_rect, title, self.fonts.h1, style=hdr_style)
        draw_text_shadow(screen, subtitle, self.fonts.body, TEXT_LIGHT, (box.centerx, box.y + 108), center=True)
        draw_text_shadow(screen, stats_line, self.fonts.small, TEXT_JADE, (box.centerx, box.y + 140), center=True)

        self.buttons.clear()
        if mode == "paused":
            btn_list = [
                ("resume", "Tiếp Tục Chiến Đấu (Esc)", BORDER_JADE),
                ("hub", "Về Thánh Đàn (5 NPC & Trang Bị)", BORDER_GOLD),
                ("restart", "Đấu Lại Ải Này", (196, 152, 255)),
                ("menu", "Quay Về Menu Chính", TEXT_CRIMSON),
            ]
        else:
            btn_list = [
                ("hub", "Về Thánh Đàn (NPC & Trang Bị)", BORDER_GOLD),
                ("restart", "Chinh Chiến Lại", BORDER_JADE),
                ("menu", "Quay Về Menu Chính", BORDER_DIM),
            ]

        y = box.y + 168
        step_y = 52 if len(btn_list) >= 4 else 58
        for k, lbl, acc in btn_list:
            rect = pygame.Rect(box.centerx - 165, y, 330, 44 if len(btn_list) >= 4 else 48)
            self.buttons[k] = rect
            draw_button(screen, rect, lbl, self.fonts.body_bold, mouse_pos, accent=acc)
            y += step_y

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        for k, rect in self.buttons.items():
            if rect.collidepoint(pos):
                return k
        return None


class NpcDialogueView:
    """Hộp thoại tương tác NPC phong cách Thủy Mặc Visual Novel (Song chân dung NPC & Kayle + lựa chọn nhiệm vụ)."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.choice_rects: list[tuple[str, pygame.Rect]] = []
        self._kayle_portrait: pygame.Surface | None = None
        self._kayle_portrait_id: int | None = None

    def _get_kayle_portrait(self, portrait: pygame.Surface) -> pygame.Surface:
        if self._kayle_portrait_id != id(portrait) or self._kayle_portrait is None:
            self._kayle_portrait_id = id(portrait)
            self._kayle_portrait = pygame.transform.smoothscale(portrait, (156, 186))
        return self._kayle_portrait

    def draw(
        self,
        screen: pygame.Surface,
        npc,
        sprites,
        mouse_pos: tuple[int, int],
        time_sec: float = 0.0,
    ) -> None:
        screen.blit(_get_dim_overlay(182), (0, 0))

        frame = pygame.Rect(68, 56, 1144, 608)
        draw_panel(screen, frame, border_rgb=BORDER_GOLD, border_w=2, radius=14, ornate=True, style="panel_obsidian")

        # === CỘT TRÁI: CHÂN DUNG NPC ===
        npc_card = pygame.Rect(frame.x + 22, frame.y + 22, 232, 260)
        draw_panel(screen, npc_card, border_rgb=npc.accent_color, border_w=2, radius=12, ornate=True, style="panel_arcane")
        draw_ink_seal(screen, npc_card.x + 12, npc_card.y + 12, npc.seal[:4], self.fonts.tiny, size=34)
        npc_p = getattr(sprites, "npc_portraits", {}).get(npc.npc_id)
        if npc_p is not None:
            bob = int(math.sin(time_sec * 2.4) * 4)
            screen.blit(npc_p, npc_p.get_rect(center=(npc_card.centerx, npc_card.y + 104 + bob)))
        name_font = self.fonts.tiny if self.fonts.small_bold.size(npc.name)[0] > npc_card.w - 26 else self.fonts.small_bold
        draw_text_shadow(screen, npc.name, name_font, TEXT_GOLD, (npc_card.centerx, npc_card.bottom - 42), center=True)
        draw_text_shadow(screen, npc.title, self.fonts.tiny, npc.accent_color, (npc_card.centerx, npc_card.bottom - 20), center=True)

        # === CỘT PHẢI: CHÂN DUNG THIÊN DỰC KAYLE ===
        kayle_card = pygame.Rect(frame.right - 254, frame.y + 22, 232, 260)
        draw_panel(screen, kayle_card, border_rgb=BORDER_GOLD, border_w=2, radius=12, ornate=True, style="panel_arcane")
        draw_ink_seal(screen, kayle_card.right - 46, kayle_card.y + 12, "DỰC", self.fonts.tiny, size=34)
        kp = self._get_kayle_portrait(sprites.portrait)
        kbob = int(math.sin(time_sec * 2.4 + 1.4) * 4)
        screen.blit(kp, kp.get_rect(center=(kayle_card.centerx, kayle_card.y + 104 + kbob)))
        draw_text_shadow(screen, "Thiên Dực Kayle", self.fonts.small_bold, TEXT_GOLD, (kayle_card.centerx, kayle_card.bottom - 42), center=True)
        draw_text_shadow(screen, "Thánh Nữ Phán Quyết", self.fonts.tiny, TEXT_JADE, (kayle_card.centerx, kayle_card.bottom - 20), center=True)

        # === KHUNG HỘI THOẠI TRUNG TÂM ===
        mid = pygame.Rect(npc_card.right + 16, frame.y + 22, kayle_card.left - npc_card.right - 32, 260)
        draw_panel(screen, mid, border_rgb=BORDER_JADE, border_w=1, radius=12, style="panel_obsidian")
        is_turnin = npc.has_pending_turnin()
        hdr_title = (
            f"HOÀN THÀNH NHIỆM VỤ  •  {npc.name.upper()}"
            if is_turnin
            else f"KỲ NGỘ GIANG HỒ  •  {npc.name.upper()}"
        )
        draw_text_shadow(screen, hdr_title, self.fonts.small_bold, TEXT_GOLD if is_turnin else npc.accent_color, (mid.x + 18, mid.y + 14))
        pygame.draw.line(screen, BORDER_DIM, (mid.x + 16, mid.y + 38), (mid.right - 16, mid.y + 38), 1)

        lines = npc.quest_done_lines if is_turnin else npc.greeting_lines
        cur_y = mid.y + 48
        for para in lines:
            cur_y = draw_wrapped_text(screen, para, self.fonts.small, TEXT_LIGHT, mid.x + 18, cur_y, mid.w - 36, line_gap=5)
            cur_y += 8

        # Khung lời đáp của Kayle ở đáy khung giữa
        reply_box = pygame.Rect(mid.x + 14, mid.bottom - 64, mid.w - 28, 52)
        draw_panel(screen, reply_box, border_rgb=BORDER_GOLD, border_w=1, radius=8, style="panel_arcane")
        draw_wrapped_text(
            screen,
            f"Kayle: {npc.kayle_reply}",
            self.fonts.tiny,
            TEXT_GOLD,
            reply_box.x + 14,
            reply_box.y + 9,
            reply_box.w - 28,
            line_gap=4,
        )

        # === THANH BÍ MẬT CỔ KIẾM / NHIỆM VỤ ===
        lore_bar = pygame.Rect(frame.x + 22, npc_card.bottom + 14, frame.w - 44, 38)
        draw_panel(screen, lore_bar, border_rgb=npc.accent_color, border_w=1, radius=8, style="panel_arcane")
        if npc.quest is not None and npc.quest.accepted and not npc.quest.completed:
            bar_txt = f"Nhiệm vụ đang làm: {npc.quest.title} ({npc.quest.progress}/{npc.quest.target_kills})  •  {npc.lore_secret}"
        else:
            bar_txt = npc.lore_secret
        draw_text_shadow(screen, bar_txt, self.fonts.tiny, TEXT_JADE, lore_bar.center, center=True)

        # === DANH SÁCH LỰA CHỌN TƯƠNG TÁC ([1]..[4] HOẶC CLICK) ===
        draw_text_shadow(
            screen,
            "CHỌN DUYÊN PHẬN / NHIỆM VỤ  (Click hoặc nhấn phím [1] – [4] • [Esc] để thoát)",
            self.fonts.small_bold,
            TEXT_GOLD,
            (frame.x + 26, lore_bar.bottom + 14),
        )

        choices = npc.get_active_choices()
        self.choice_rects.clear()
        grid_x = frame.x + 22
        grid_y = lore_bar.bottom + 42
        grid_w = frame.w - 44
        cols = 2 if len(choices) >= 3 else 1
        gap_x, gap_y = 18, 14
        card_w = (grid_w - gap_x * (cols - 1)) // cols
        card_h = 84 if len(choices) <= 4 else 68

        for idx, ch in enumerate(choices):
            col = idx % cols
            row = idx // cols
            rect = pygame.Rect(grid_x + col * (card_w + gap_x), grid_y + row * (card_h + gap_y), card_w, card_h)
            self.choice_rects.append((ch.choice_id, rect))
            is_primary = ch.reward_kind in ("claim_quest", "accept_quest")
            draw_button(
                screen,
                rect,
                f"[{idx + 1}]  {ch.label}",
                self.fonts.small_bold,
                mouse_pos,
                accent=ch.accent,
                sublabel=ch.sublabel,
                sub_font=self.fonts.tiny,
                active=is_primary,
            )

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        for cid, rect in self.choice_rects:
            if rect.collidepoint(pos):
                return cid
        return None
