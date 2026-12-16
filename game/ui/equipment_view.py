"""Giao diện Tàng Bảo Các — Trang Bị (6 ô Paperdoll) & Ngoại Trang Thiên Dực Kayle dùng Deep-Night UXUI."""

from __future__ import annotations

import math
import pygame

from game.config import SCREEN_HEIGHT, SCREEN_WIDTH
from game.systems.equipment import (
    COSMETIC_CATALOG,
    COSMETIC_MAP,
    EQUIPMENT_SLOTS,
    GEAR_CATALOG,
    GEAR_MAP,
    RARITY_COLORS,
    RARITY_LABELS,
    compute_equipment_totals,
)
from game.systems.persistence import PlayerProfile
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
    draw_button,
    draw_header_banner,
    draw_ink_seal,
    draw_panel,
    draw_rarity_slot,
    draw_text_shadow,
    draw_wrapped_text,
)


class EquipmentView:
    """Màn hình Trang Bị & Ngoại Trang tận dụng trọn bộ slot, icon & khung Deep-Night UXUI."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.active_tab: str = "gear"  # "gear" | "cosmetic"
        self.selected_slot: str = "all"  # "all" | "weapon" | "head" | "chest" | "boots" | "ring" | "charm"
        self.selected_item_id: str = "sw_starter"
        self.selected_skin_id: str = "kayle_golden_seraph"
        self.feedback_msg: str = ""
        self.feedback_timer: float = 0.0

        self.tab_rects: dict[str, pygame.Rect] = {}
        self.slot_rects: dict[str, pygame.Rect] = {}
        self.item_rects: list[tuple[str, pygame.Rect]] = []
        self.action_rect: pygame.Rect | None = None
        self.back_rect: pygame.Rect | None = None
        self._icon_cache: dict[tuple[str, int], pygame.Surface] = {}
        self._portrait_cache: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}

    def _get_scaled_gear(self, sprites, key: str, size: int) -> pygame.Surface | None:
        ck = (key, size)
        cached = self._icon_cache.get(ck)
        if cached is not None:
            return cached
        raw = getattr(sprites, "dn_gear", {}).get(key) or getattr(sprites, "dn_ui", {}).get(key)
        if raw is None:
            return None
        surf = pygame.transform.smoothscale(raw, (size, size))
        self._icon_cache[ck] = surf
        return surf

    def _get_tinted_portrait(self, portrait: pygame.Surface, tint_rgb: tuple[int, int, int]) -> pygame.Surface:
        key = (id(portrait), tint_rgb)
        cached = self._portrait_cache.get(key)
        if cached is not None:
            return cached
        base = pygame.transform.smoothscale(portrait, (184, 218))
        if tint_rgb != (255, 255, 255):
            base = base.copy()
            base.fill((*tint_rgb, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self._portrait_cache[key] = base
        return base

    def set_feedback(self, text: str) -> None:
        self.feedback_msg = text
        self.feedback_timer = 2.6

    def update(self, dt: float) -> None:
        if self.feedback_timer > 0.0:
            self.feedback_timer = max(0.0, self.feedback_timer - dt)

    def draw(
        self,
        screen: pygame.Surface,
        profile: PlayerProfile,
        sprites,
        mouse_pos: tuple[int, int],
        time_sec: float = 0.0,
    ) -> None:
        totals = compute_equipment_totals(profile.equipped_gear, profile.equipped_cosmetic)

        # Thanh tiêu đề & số dư Linh Thạch
        hdr = pygame.Rect(42, 20, 620, 52)
        draw_header_banner(screen, hdr, "TÀNG BẢO CÁC — TRANG BỊ & NGOẠI TRANG KAYLE", self.fonts.h2, style="scroll")

        stone_box = pygame.Rect(680, 26, 286, 40)
        draw_panel(screen, stone_box, border_rgb=BORDER_GOLD, border_w=2, radius=10, style="panel_arcane")
        coin_ic = self._get_scaled_gear(sprites, "icon_coins", 24)
        if coin_ic is not None:
            screen.blit(coin_ic, (stone_box.x + 14, stone_box.centery - 12))
        draw_text_shadow(
            screen,
            f"Linh Thạch: {profile.spirit_stones}",
            self.fonts.body_bold,
            TEXT_GOLD,
            (stone_box.x + 48, stone_box.y + 9),
        )

        self.back_rect = pygame.Rect(SCREEN_WIDTH - 252, 24, 210, 44)
        draw_button(screen, self.back_rect, "Quay Lại  [Esc]", self.fonts.small_bold, mouse_pos, accent=BORDER_JADE)

        # === CỘT TRÁI: PAPERDOLL THIÊN DỰC KAYLE + 6 Ô TRANG BỊ DEEP-NIGHT ===
        left = pygame.Rect(42, 86, 496, 594)
        draw_panel(screen, left, border_rgb=BORDER_GOLD, border_w=2, radius=14, ornate=True, style="panel_obsidian")
        draw_ink_seal(screen, left.right - 52, left.y + 16, "BẢO", self.fonts.tiny, size=34)
        draw_text_shadow(screen, "THIÊN DỰC KAYLE", self.fonts.h2, TEXT_GOLD, (left.x + 22, left.y + 16))
        draw_text_shadow(screen, f"Ngoại trang: {totals.cosmetic.name}", self.fonts.tiny, totals.cosmetic.aura_rgb, (left.x + 24, left.y + 46))

        # Hào quang Ngoại trang + Chân dung Kayle ở trung tâm Paperdoll
        cx, cy = left.centerx, left.y + 216
        pulse = 0.5 + 0.5 * math.sin(time_sec * 3.0)
        pygame.draw.circle(screen, totals.cosmetic.aura_rgb, (cx, cy), int(106 + pulse * 7), 2)
        pygame.draw.circle(screen, BORDER_GOLD, (cx, cy), 92, 1)
        pframe = self._get_scaled_gear(sprites, "dragon_portrait_frame", 232)
        if pframe is not None:
            screen.blit(pframe, pframe.get_rect(center=(cx, cy + 4)))
        bob = int(math.sin(time_sec * 2.2) * 5)
        k_port = self._get_tinted_portrait(sprites.portrait, totals.cosmetic.tint_rgb)
        screen.blit(k_port, k_port.get_rect(center=(cx, cy + bob)))

        # 6 Ô Trang bị Paperdoll (3 trái: Mão, Áo, Hài; 3 phải: Kiếm, Nhẫn, Phù)
        self.slot_rects.clear()
        slot_sz = 64
        for idx, (slot_id, slot_lbl, socket_key) in enumerate(EQUIPMENT_SLOTS):
            is_right = idx >= 3
            row = idx % 3
            sx = (left.right - 22 - slot_sz) if is_right else (left.x + 22)
            sy = left.y + 92 + row * 94
            srect = pygame.Rect(sx, sy, slot_sz, slot_sz)
            self.slot_rects[slot_id] = srect

            eq_id = profile.equipped_gear.get(slot_id)
            eq_item = GEAR_MAP.get(eq_id) if eq_id else None
            rarity = eq_item.rarity if eq_item else "common"
            rarity_surf = self._get_scaled_gear(sprites, f"rarity_{rarity}", slot_sz)
            if rarity_surf is not None:
                screen.blit(rarity_surf, srect.topleft)
            else:
                draw_rarity_slot(screen, srect, rarity=rarity)

            if eq_item is not None:
                ic = self._get_scaled_gear(sprites, eq_item.icon_key, slot_sz - 16)
                if ic is not None:
                    screen.blit(ic, ic.get_rect(center=srect.center))
            else:
                sock = self._get_scaled_gear(sprites, socket_key, slot_sz - 14)
                if sock is not None:
                    sock.set_alpha(150)
                    screen.blit(sock, sock.get_rect(center=srect.center))

            if self.selected_slot == slot_id or srect.collidepoint(mouse_pos):
                pygame.draw.rect(screen, TEXT_GOLD, srect.inflate(4, 4), 2, border_radius=8)
            draw_text_shadow(screen, slot_lbl, self.fonts.tiny, RARITY_COLORS.get(rarity, TEXT_MUTED), (srect.centerx, srect.bottom + 10), center=True)

        # Bảng Tổng Chỉ Số Trang Bị ở đáy khung trái
        stat_box = pygame.Rect(left.x + 18, left.bottom - 186, left.w - 36, 170)
        draw_panel(screen, stat_box, border_rgb=BORDER_JADE, border_w=1, radius=10, style="panel_arcane")
        draw_text_shadow(screen, "TỔNG CHỈ SỐ TRANG BỊ & NGOẠI TRANG", self.fonts.small_bold, TEXT_GOLD, (stat_box.x + 16, stat_box.y + 16))
        stat_rows = [
            ("Sinh Lực Tối Đa", f"+{totals.hp_bonus} HP", TEXT_GREEN),
            ("Sát Thương Kiếm", f"+{int(round(totals.dmg_pct * 100))}%", TEXT_GOLD),
            ("Tốc Độ Kinh Công", f"+{int(round(totals.speed_pct * 100))}%", TEXT_JADE),
            ("Giảm Hồi Chiêu", f"-{int(round(totals.cd_pct * 100))}%", (196, 152, 255)),
            ("Phi Kiếm Cộng Thêm", f"+{totals.extra_swords} Kiếm", (110, 232, 255)),
            ("Khiên Bất Tử", f"+{totals.immortal_bonus} Lần", TEXT_CRIMSON),
        ]
        col_w = (stat_box.w - 36) // 2
        for i, (k_lbl, v_lbl, v_col) in enumerate(stat_rows):
            col = i % 2
            row = i // 2
            rx = stat_box.x + 16 + col * (col_w + 10)
            ry = stat_box.y + 46 + row * 38
            pill = pygame.Rect(rx, ry, col_w, 30)
            pygame.draw.rect(screen, (14, 18, 28), pill, border_radius=6)
            pygame.draw.rect(screen, BORDER_DIM, pill, 1, border_radius=6)
            draw_text_shadow(screen, k_lbl, self.fonts.tiny, TEXT_MUTED, (pill.x + 10, pill.y + 7))
            val_w = self.fonts.tiny.size(v_lbl)[0]
            draw_text_shadow(screen, v_lbl, self.fonts.tiny, v_col, (pill.right - 10 - val_w, pill.y + 7))

        # === CỘT PHẢI: 2 TAB (TRANG BỊ / NGOẠI TRANG) + LƯỚI VẬT PHẨM + CHI TIẾT ===
        right = pygame.Rect(556, 86, 682, 594)
        draw_panel(screen, right, border_rgb=BORDER_JADE, border_w=2, radius=14, ornate=True, style="panel_obsidian")

        # 2 Tab chính + nút lọc "Tất Cả"
        self.tab_rects.clear()
        t_gear = pygame.Rect(right.x + 18, right.y + 16, 224, 42)
        t_cos = pygame.Rect(t_gear.right + 12, right.y + 16, 224, 42)
        t_all = pygame.Rect(t_cos.right + 12, right.y + 16, right.right - 18 - (t_cos.right + 12), 42)
        self.tab_rects["gear"] = t_gear
        self.tab_rects["cosmetic"] = t_cos
        self.tab_rects["slot_all"] = t_all
        draw_button(screen, t_gear, f"TRANG BỊ ({len(profile.owned_gear)}/{len(GEAR_CATALOG)})", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD, active=(self.active_tab == "gear"))
        draw_button(screen, t_cos, f"NGOẠI TRANG ({len(profile.owned_cosmetics)}/{len(COSMETIC_CATALOG)})", self.fonts.small_bold, mouse_pos, accent=(214, 128, 255), active=(self.active_tab == "cosmetic"))
        flt_lbl = "Lọc: Tất Cả" if self.selected_slot == "all" else f"Lọc: {dict((s, l) for s, l, _ in EQUIPMENT_SLOTS).get(self.selected_slot, '')}"
        draw_button(screen, t_all, flt_lbl, self.fonts.tiny, mouse_pos, accent=BORDER_JADE)

        self.item_rects.clear()
        grid_x = right.x + 18
        grid_y = right.y + 72

        if self.active_tab == "gear":
            items = [g for g in GEAR_CATALOG if self.selected_slot == "all" or g.slot == self.selected_slot]
            if items and self.selected_item_id not in {g.item_id for g in items}:
                self.selected_item_id = items[0].item_id

            cols = 3
            gap_x, gap_y = 12, 10
            card_w = (right.w - 36 - gap_x * (cols - 1)) // cols
            card_h = 68
            for idx, item in enumerate(items[:12]):
                col = idx % cols
                row = idx // cols
                rect = pygame.Rect(grid_x + col * (card_w + gap_x), grid_y + row * (card_h + gap_y), card_w, card_h)
                self.item_rects.append((item.item_id, rect))
                owned = item.item_id in profile.owned_gear
                equipped = profile.equipped_gear.get(item.slot) == item.item_id
                selected = self.selected_item_id == item.item_id
                r_col = RARITY_COLORS.get(item.rarity, BORDER_DIM)

                draw_panel(
                    screen,
                    rect,
                    border_rgb=TEXT_GOLD if selected else (TEXT_GREEN if equipped else r_col),
                    border_w=2 if (selected or equipped) else 1,
                    radius=8,
                    style="panel_arcane" if selected else "panel_obsidian",
                )
                ic_box = pygame.Rect(rect.x + 8, rect.y + 10, 48, 48)
                rs = self._get_scaled_gear(sprites, f"rarity_{item.rarity}", 48)
                if rs is not None:
                    screen.blit(rs, ic_box.topleft)
                ic = self._get_scaled_gear(sprites, item.icon_key, 36)
                if ic is not None:
                    screen.blit(ic, ic.get_rect(center=ic_box.center))

                nm = item.name if len(item.name) <= 18 else item.name[:17] + "…"
                draw_text_shadow(screen, nm, self.fonts.tiny, r_col if owned else TEXT_MUTED, (ic_box.right + 8, rect.y + 12))
                status_txt = "ĐANG MẶC" if equipped else ("ĐÃ SỞ HỮU" if owned else f"{item.cost} Linh Thạch")
                status_col = TEXT_GREEN if equipped else (TEXT_JADE if owned else TEXT_GOLD)
                draw_text_shadow(screen, status_txt, self.fonts.tiny, status_col, (ic_box.right + 8, rect.y + 38))

            # Khung chi tiết món đang chọn ở đáy cột phải
            sel_item = GEAR_MAP.get(self.selected_item_id, GEAR_CATALOG[0])
            self._draw_gear_detail(screen, right, sel_item, profile, sprites, mouse_pos)
        else:
            # Tab Ngoại Trang Thiên Dực Kayle (4 thẻ lớn đẹp mắt)
            cols = 2
            gap_x, gap_y = 16, 14
            card_w = (right.w - 36 - gap_x) // 2
            card_h = 148
            for idx, skin in enumerate(COSMETIC_CATALOG):
                col = idx % cols
                row = idx // cols
                rect = pygame.Rect(grid_x + col * (card_w + gap_x), grid_y + row * (card_h + gap_y), card_w, card_h)
                self.item_rects.append((skin.skin_id, rect))
                owned = skin.skin_id in profile.owned_cosmetics
                equipped = profile.equipped_cosmetic == skin.skin_id
                selected = self.selected_skin_id == skin.skin_id

                draw_panel(
                    screen,
                    rect,
                    border_rgb=TEXT_GOLD if selected else (TEXT_GREEN if equipped else skin.aura_rgb),
                    border_w=2 if (selected or equipped) else 1,
                    radius=10,
                    style="panel_arcane" if selected else "panel_obsidian",
                )
                ic_box = pygame.Rect(rect.x + 14, rect.y + 18, 68, 68)
                rs = self._get_scaled_gear(sprites, f"rarity_{skin.rarity}", 68)
                if rs is not None:
                    screen.blit(rs, ic_box.topleft)
                ic = self._get_scaled_gear(sprites, skin.icon_key, 50)
                if ic is not None:
                    screen.blit(ic, ic.get_rect(center=ic_box.center))

                draw_text_shadow(screen, skin.name, self.fonts.small_bold, skin.aura_rgb, (ic_box.right + 12, rect.y + 16))
                draw_text_shadow(screen, RARITY_LABELS.get(skin.rarity, ""), self.fonts.tiny, RARITY_COLORS.get(skin.rarity, TEXT_GOLD), (ic_box.right + 12, rect.y + 40))
                st_txt = "ĐANG TRANG BỊ" if equipped else ("ĐÃ MỞ KHÓA" if owned else f"Mở khóa: {skin.cost} Linh Thạch")
                draw_text_shadow(screen, st_txt, self.fonts.tiny, TEXT_GREEN if equipped else (TEXT_JADE if owned else TEXT_GOLD), (ic_box.right + 12, rect.y + 64))
                draw_text_shadow(screen, skin.bonus_desc, self.fonts.tiny, TEXT_LIGHT, (rect.x + 14, rect.bottom - 34))

            sel_skin = COSMETIC_MAP.get(self.selected_skin_id, COSMETIC_CATALOG[0])
            self._draw_skin_detail(screen, right, sel_skin, profile, mouse_pos)

        # Thông báo phản hồi nhanh ở đáy màn hình
        if self.feedback_timer > 0.0 and self.feedback_msg:
            fb_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260, SCREEN_HEIGHT - 44, 520, 30)
            draw_panel(screen, fb_rect, border_rgb=BORDER_GOLD, border_w=1, radius=8, style="panel_arcane")
            draw_text_shadow(screen, self.feedback_msg, self.fonts.small_bold, TEXT_GOLD, fb_rect.center, center=True)

    def _draw_gear_detail(
        self,
        screen: pygame.Surface,
        right: pygame.Rect,
        item,
        profile: PlayerProfile,
        sprites,
        mouse_pos: tuple[int, int],
    ) -> None:
        box = pygame.Rect(right.x + 18, right.bottom - 186, right.w - 36, 168)
        r_col = RARITY_COLORS.get(item.rarity, BORDER_GOLD)
        draw_panel(screen, box, border_rgb=r_col, border_w=2, radius=10, style="panel_arcane")

        ic_box = pygame.Rect(box.x + 16, box.y + 20, 72, 72)
        rs = self._get_scaled_gear(sprites, f"rarity_{item.rarity}", 72)
        if rs is not None:
            screen.blit(rs, ic_box.topleft)
        ic = self._get_scaled_gear(sprites, item.icon_key, 54)
        if ic is not None:
            screen.blit(ic, ic.get_rect(center=ic_box.center))

        draw_text_shadow(screen, f"{item.name}  ({RARITY_LABELS.get(item.rarity, '')})", self.fonts.body_bold, r_col, (ic_box.right + 16, box.y + 16))
        draw_text_shadow(screen, item.stat_summary(), self.fonts.small_bold, TEXT_JADE, (ic_box.right + 16, box.y + 46))
        draw_wrapped_text(screen, item.lore, self.fonts.tiny, TEXT_LIGHT, ic_box.right + 16, box.y + 72, box.w - 130, line_gap=4)

        owned = item.item_id in profile.owned_gear
        equipped = profile.equipped_gear.get(item.slot) == item.item_id
        self.action_rect = pygame.Rect(box.right - 252, box.bottom - 54, 234, 42)
        if equipped:
            lbl, acc = "ĐANG TRANG BỊ", TEXT_GREEN
        elif owned:
            lbl, acc = "TRANG BỊ NGAY", BORDER_GOLD
        elif profile.spirit_stones >= item.cost:
            lbl, acc = f"RÈN & MỞ ({item.cost} LT)", TEXT_GOLD
        else:
            lbl, acc = f"Cần {item.cost} Linh Thạch", BORDER_DIM
        draw_button(screen, self.action_rect, lbl, self.fonts.small_bold, mouse_pos, accent=acc, active=(not equipped))

    def _draw_skin_detail(
        self,
        screen: pygame.Surface,
        right: pygame.Rect,
        skin,
        profile: PlayerProfile,
        mouse_pos: tuple[int, int],
    ) -> None:
        box = pygame.Rect(right.x + 18, right.bottom - 186, right.w - 36, 168)
        draw_panel(screen, box, border_rgb=skin.aura_rgb, border_w=2, radius=10, style="panel_arcane")
        draw_text_shadow(screen, f"{skin.name}  —  {RARITY_LABELS.get(skin.rarity, '')}", self.fonts.body_bold, skin.aura_rgb, (box.x + 18, box.y + 16))
        draw_text_shadow(screen, skin.bonus_desc, self.fonts.small_bold, TEXT_GOLD, (box.x + 18, box.y + 48))
        draw_wrapped_text(screen, skin.lore, self.fonts.small, TEXT_LIGHT, box.x + 18, box.y + 76, box.w - 36, line_gap=5)

        owned = skin.skin_id in profile.owned_cosmetics
        equipped = profile.equipped_cosmetic == skin.skin_id
        self.action_rect = pygame.Rect(box.right - 266, box.bottom - 54, 248, 42)
        if equipped:
            lbl, acc = "ĐANG MẶC NGOẠI TRANG", TEXT_GREEN
        elif owned:
            lbl, acc = "MẶC NGOẠI TRANG NÀY", skin.aura_rgb
        elif profile.spirit_stones >= skin.cost:
            lbl, acc = f"MỞ KHÓA ({skin.cost} LT)", TEXT_GOLD
        else:
            lbl, acc = f"Cần {skin.cost} Linh Thạch", BORDER_DIM
        draw_button(screen, self.action_rect, lbl, self.fonts.small_bold, mouse_pos, accent=acc, active=(not equipped))

    def handle_click(self, pos: tuple[int, int], profile: PlayerProfile) -> str | None:
        if self.back_rect is not None and self.back_rect.collidepoint(pos):
            return "back"
        for tkey, rect in self.tab_rects.items():
            if rect.collidepoint(pos):
                if tkey in ("gear", "cosmetic"):
                    self.active_tab = tkey
                elif tkey == "slot_all":
                    self.active_tab = "gear"
                    self.selected_slot = "all"
                return f"tab_{tkey}"
        for slot_id, rect in self.slot_rects.items():
            if rect.collidepoint(pos):
                self.active_tab = "gear"
                self.selected_slot = slot_id
                eq = profile.equipped_gear.get(slot_id)
                if eq:
                    self.selected_item_id = eq
                return f"slot_{slot_id}"
        for iid, rect in self.item_rects:
            if rect.collidepoint(pos):
                if self.active_tab == "gear":
                    self.selected_item_id = iid
                else:
                    self.selected_skin_id = iid
                return f"select_{iid}"
        if self.action_rect is not None and self.action_rect.collidepoint(pos):
            return "action_equip_or_buy"
        return None
