"""Lớp phủ Võ Quán Luyện Tập (Dojo) và Tàng Kinh Các (Gesture Lab - Test DTW & Thu mẫu trực tiếp)."""

import pygame

from game.config import SCREEN_HEIGHT, SCREEN_WIDTH
from game.systems.combat import CombatSystem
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
    draw_button,
    draw_header_banner,
    draw_panel,
    draw_rarity_slot,
    draw_skill_icon,
    draw_text_shadow,
    draw_wrapped_text,
)


class DojoOverlay:
    """Bảng hướng dẫn tương tác trong Võ Quán (luyện Gọi Kiếm, Vẩy Kiếm & Tổ Hợp Tuyệt Kỹ)."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.menu_rect = pygame.Rect(14, 368, 156, 40)
        self.combat_rect = pygame.Rect(178, 368, 180, 40)

    def draw(self, screen: pygame.Surface, combat: CombatSystem, mouse_pos: tuple[int, int], ultimate_count: int = 0) -> None:
        panel = pygame.Rect(14, 134, 344, 224)
        draw_panel(screen, panel, border_rgb=BORDER_JADE, border_w=2, ornate=True)
        screen.blit(self.fonts.body_bold.render("Võ Quán Luyện Ấn & Tổ Hợp", True, TEXT_GOLD), (28, 144))

        steps = [
            (combat.dojo_summoned, "1. Kết ấn Gọi Kiếm (goi_kiem / phím G)"),
            (combat.dojo_dummy_hits >= 3, f"2. Vẩy Kiếm đánh Mộc Nhân ({min(3, combat.dojo_dummy_hits)}/3)"),
            (combat.dojo_skill_tested, "3. Dùng Kiếm Trận [E] hoặc Hộ Thể [Q]"),
            (ultimate_count >= 1, "4. Tung Tuyệt Kỹ (vd: G×5 → E hoặc [V])"),
        ]
        y = 178
        for done, label in steps:
            mark = "[✓]" if done else "[ ]"
            col = TEXT_GREEN if done else TEXT_LIGHT
            screen.blit(self.fonts.small_bold.render(f"{mark} {label}", True, col), (26, y))
            y += 29

        all_done = all(d for d, _ in steps)
        foot = "Hoàn thành! Có thể Xuất Sơn ngay." if all_done else "Nhân vật tự né quái — bạn chỉ việc kết ấn!"
        screen.blit(self.fonts.tiny.render(foot, True, TEXT_JADE if all_done else TEXT_MUTED), (26, 314))

        draw_button(screen, self.menu_rect, "← Về Menu", self.fonts.small_bold, mouse_pos, accent=BORDER_DIM)
        draw_button(
            screen,
            self.combat_rect,
            "Xuất Sơn Chiến Đấu →",
            self.fonts.small_bold,
            mouse_pos,
            accent=TEXT_GOLD if all_done else BORDER_JADE,
            active=all_done,
        )

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        if self.menu_rect.collidepoint(pos):
            return "menu"
        if self.combat_rect.collidepoint(pos):
            return "start_combat"
        return None


class TangKinhCacView:
    """Tàng Kinh Các: Kiểm tra thanh phần trăm DTW trực tiếp và thu mẫu động tác tay trong game."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.selected_skill: str = SKILL_SPECS[0].skill_id
        self.skill_rects: dict[str, pygame.Rect] = {}
        self.action_rects: dict[str, pygame.Rect] = {}

    def draw(
        self,
        screen: pygame.Surface,
        cam_snapshot: dict,
        template_meta: list[tuple[str, int, bool]],
        threshold: float,
        rec_state: str,
        rec_status: str,
        mouse_pos: tuple[int, int],
    ) -> None:
        hdr = pygame.Rect(48, 22, 740, 56)
        draw_header_banner(screen, hdr, "TÀNG KINH CÁC — PHÒNG LUYỆN ĐỘNG TÁC (DTW)", self.fonts.h1, style="ice")

        meta_map = {name: (count, is_2h) for name, count, is_2h in template_meta}
        scores = cam_snapshot.get("last_skill_scores", {})
        cam_ok = cam_snapshot.get("camera_available", False)
        lab_surf = cam_snapshot.get("lab_surface")

        # Khung Camera lớn bên trái
        cam_box = pygame.Rect(48, 92, 468, 344)
        draw_panel(screen, cam_box, border_rgb=BORDER_JADE, border_w=2)
        if cam_ok and lab_surf is not None:
            screen.blit(lab_surf, (cam_box.x + 14, cam_box.y + 14))
            pygame.draw.rect(screen, BORDER_JADE, (cam_box.x + 14, cam_box.y + 14, 440, 248), 1)
        else:
            off = pygame.Rect(cam_box.x + 14, cam_box.y + 14, 440, 248)
            pygame.draw.rect(screen, (20, 24, 32), off)
            t1 = self.fonts.h2.render("Chưa kết nối được Webcam", True, TEXT_CRIMSON)
            t2 = self.fonts.small.render("Hãy cắm webcam để thu mẫu & test DTW trực tiếp", True, TEXT_MUTED)
            screen.blit(t1, t1.get_rect(center=(off.centerx, off.centery - 14)))
            screen.blit(t2, t2.get_rect(center=(off.centerx, off.centery + 16)))

        dbg = cam_snapshot.get("live_debug", "")
        screen.blit(self.fonts.body_bold.render(f"DTW Live: {dbg}", True, TEXT_JADE), (cam_box.x + 16, cam_box.y + 274))
        rec_col = TEXT_GOLD if rec_state == "IDLE" else TEXT_CRIMSON
        status_txt = rec_status if rec_status else "Chọn một chiêu bên phải rồi nhấn Thu Mẫu (thu 3-5 mẫu/chiêu)."
        draw_wrapped_text(screen, status_txt, self.fonts.small, rec_col, cam_box.x + 16, cam_box.y + 302, 436, 3)

        # Khung hướng dẫn & chỉnh ngưỡng dưới camera
        ctrl_box = pygame.Rect(48, 450, 468, 174)
        draw_panel(screen, ctrl_box, border_rgb=BORDER_GOLD, border_w=1)
        spec_sel = next((s for s in SKILL_SPECS if s.skill_id == self.selected_skill), SKILL_SPECS[0])
        screen.blit(self.fonts.body_bold.render(f"Đang chọn: {spec_sel.display_name} ({spec_sel.skill_id})", True, spec_sel.accent), (64, 464))
        draw_wrapped_text(screen, f"Hướng dẫn tay: {spec_sel.gesture_guide}", self.fonts.small, TEXT_LIGHT, 64, 492, 436, 3)
        screen.blit(self.fonts.body_bold.render(f"Ngưỡng kích hoạt DTW: {threshold:.0f}%", True, TEXT_GOLD), (64, 548))

        self.action_rects.clear()
        r_m = pygame.Rect(64, 578, 72, 34)
        r_p = pygame.Rect(144, 578, 72, 34)
        r_rec = pygame.Rect(232, 574, 268, 40)
        self.action_rects["thresh_minus"] = r_m
        self.action_rects["thresh_plus"] = r_p
        self.action_rects["record"] = r_rec
        draw_button(screen, r_m, "- 2%", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD)
        draw_button(screen, r_p, "+ 2%", self.fonts.small_bold, mouse_pos, accent=BORDER_GOLD)
        rec_lbl = "● Bắt Đầu Thu Mẫu (1.8s)" if rec_state == "IDLE" else f"Đang ghi ({rec_state})..."
        draw_button(screen, r_rec, rec_lbl, self.fonts.small_bold, mouse_pos, accent=TEXT_CRIMSON if rec_state != "IDLE" else TEXT_GREEN)

        # Danh sách các chiêu + Thanh phần trăm DTW bên phải
        list_box = pygame.Rect(540, 92, 692, 532)
        draw_panel(screen, list_box, border_rgb=BORDER_GOLD, border_w=2, ornate=True, style="panel_arcane")
        draw_text_shadow(screen, "Độ Tương Đồng DTW Trực Tiếp & Bộ Mẫu Đã Lưu", self.fonts.h2, TEXT_GOLD, (564, 110))

        self.skill_rects.clear()
        rarities = ("legendary", "rare", "epic", "mythic")
        y = 148
        for idx, spec in enumerate(SKILL_SPECS):
            card = pygame.Rect(562, y, 648, 108)
            self.skill_rects[spec.skill_id] = card
            is_sel = spec.skill_id == self.selected_skill
            draw_panel(
                screen,
                card,
                bg_rgba=(34, 44, 58, 240) if is_sel else (22, 28, 38, 220),
                border_rgb=spec.accent if is_sel else BORDER_DIM,
                border_w=2 if is_sel else 1,
                style="panel_gold" if is_sel else "panel_obsidian",
            )
            slot_r = pygame.Rect(card.x + 12, card.y + 12, 34, 34)
            draw_rarity_slot(screen, slot_r, rarity=rarities[idx % len(rarities)])
            draw_skill_icon(screen, spec.skill_id, slot_r.centerx, slot_r.centery, spec.accent, size=24)

            cnt, is_2h = meta_map.get(spec.skill_id, (0, spec.hand_type == "2 tay"))
            hand_lbl = "2 tay" if is_2h else "1 tay phải"
            cnt_col = TEXT_GREEN if cnt >= 3 else (TEXT_GOLD if cnt > 0 else TEXT_CRIMSON)
            draw_text_shadow(
                screen,
                f"{spec.display_name}  [{spec.skill_id}]",
                self.fonts.body_bold,
                spec.accent,
                (card.x + 54, card.y + 12),
            )
            screen.blit(
                self.fonts.small_bold.render(f"Mẫu: {cnt} ({hand_lbl})", True, cnt_col),
                (card.right - 170, card.y + 14),
            )

            # Thanh phần trăm DTW + vạch ngưỡng
            score = float(scores.get(spec.skill_id, 0.0))
            bar = pygame.Rect(card.x + 54, card.y + 44, card.w - 150, 20)
            pygame.draw.rect(screen, (18, 22, 30), bar, border_radius=5)
            fill_w = int(bar.w * max(0.0, min(1.0, score / 100.0)))
            bar_col = TEXT_GREEN if score >= threshold else spec.accent
            if fill_w > 0:
                pygame.draw.rect(screen, bar_col, (bar.x, bar.y, fill_w, bar.h), border_radius=5)
            # Vạch ngưỡng threshold
            tx = bar.x + int(bar.w * (threshold / 100.0))
            pygame.draw.line(screen, TEXT_GOLD, (tx, bar.y - 3), (tx, bar.bottom + 3), 2)
            pygame.draw.rect(screen, BORDER_DIM, bar, 1, border_radius=5)

            pct_surf = self.fonts.body_bold.render(f"{score:4.1f}%", True, TEXT_LIGHT)
            screen.blit(pct_surf, (bar.right + 14, bar.y))

            draw_wrapped_text(screen, spec.combat_desc, self.fonts.tiny, TEXT_MUTED, card.x + 14, card.y + 74, card.w - 28, 2)
            y += 116

        r_reload = pygame.Rect(540, 642, 220, 46)
        r_back = pygame.Rect(1012, 642, 220, 46)
        self.action_rects["reload"] = r_reload
        self.action_rects["back"] = r_back
        draw_button(screen, r_reload, "↻ Nạp Lại Mẫu JSON", self.fonts.body_bold, mouse_pos, accent=BORDER_JADE)
        draw_button(screen, r_back, "← Về Menu (Esc)", self.fonts.body_bold, mouse_pos, accent=BORDER_GOLD)

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        for sid, rect in self.skill_rects.items():
            if rect.collidepoint(pos):
                self.selected_skill = sid
                return f"select:{sid}"
        for k, rect in self.action_rects.items():
            if rect.collidepoint(pos):
                return k
        return None
