"""HUD trong trận: Sinh lực mượt, Tự Né [A], Bảng Tổ Hợp Ấn Pháp, Linh Kính PIP, Boss bar và Thanh kỹ năng."""

import pygame

from ai_cam.config import MOVE_MODE_JOYSTICK, PIP_HEIGHT, PIP_WIDTH
from game.config import SCREEN_HEIGHT, SCREEN_WIDTH
from game.entities.enemy import Enemy
from game.entities.player import Player
from game.systems.combat import CombatSystem
from game.systems.combo_chains import ComboChainTracker
from game.systems.skills import SKILL_SPECS
from game.systems.stage_manager import StageManager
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
    draw_header_banner,
    draw_panel,
    draw_rarity_slot,
    draw_skill_icon,
    draw_text_shadow,
)

_KEY_PILL_LABEL = {
    "goi_kiem": "G",
    "vay_kiem_don": "Sp",
    "kiem_tran": "E",
    "ho_the": "Q",
}


class GameHUD:
    """Vẽ toàn bộ giao diện chiến đấu."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self._player_hp_trail: float | None = None
        self._boss_hp_trail: float | None = None
        self._boss_id_tracked: int | None = None
        self._cd_overlay = pygame.Surface((190, 74), pygame.SRCALPHA)
        self._cd_overlay.fill((12, 14, 20, 182))
        self._banner_surf = pygame.Surface((840, 52), pygame.SRCALPHA)
        self._dn_bar_cache: dict[tuple[str, str, int, int], tuple[pygame.Surface, pygame.Surface, int, int]] = {}
        self._dn_scaled_cache: dict[tuple[str, int, int], pygame.Surface] = {}
        self._formation_icon_cache: dict[str, pygame.Surface] = {}
        self._hud_time: float = 0.0
        self.formation_slot_rects: list[pygame.Rect] = []
        self.show_combo_panel: bool = False
        self.combo_toggle_rect: pygame.Rect | None = None
        self.add_sword_rect: pygame.Rect | None = None

    def hide_combo_panel(self) -> None:
        self.show_combo_panel = False
        self.combo_toggle_rect = None
        self.add_sword_rect = None

    def toggle_combo_panel(self) -> bool:
        self.show_combo_panel = not self.show_combo_panel
        if not self.show_combo_panel:
            self.combo_toggle_rect = None
            self.add_sword_rect = None
        return self.show_combo_panel

    def handle_click_action(self, pos: tuple[int, int]) -> str | None:
        if self.show_combo_panel and self.combo_toggle_rect is not None and self.combo_toggle_rect.collidepoint(pos):
            self.toggle_combo_panel()
            return "toggle_combo"
        if self.show_combo_panel and self.add_sword_rect is not None and self.add_sword_rect.collidepoint(pos):
            return "add_sword"
        return None

    def handle_click(self, pos: tuple[int, int]) -> bool:
        return self.handle_click_action(pos) is not None

    def draw(
        self,
        screen: pygame.Surface,
        player: Player,
        combat: CombatSystem,
        stage_mgr: StageManager,
        enemies: list[Enemy],
        cam_snapshot: dict,
        loaded_skills: set[str],
        combo_tracker: ComboChainTracker | None = None,
        auto_dodge: bool = True,
        dt: float = 1 / 60,
        mouse_pos: tuple[int, int] = (0, 0),
        sprites=None,
        loot_items: list | None = None,
        unlocked_formations: list[str] | None = None,
        dev_mode: bool = True,
        npcs: list | None = None,
    ) -> None:
        dn_ui = getattr(sprites, "dn_ui", {}) if sprites is not None else {}
        self._hud_time += dt
        self._draw_player_panel(screen, player, combat, auto_dodge, dt, dn_ui=dn_ui)
        slot_bottom_y = self._draw_formation_cooldowns(screen, combat)
        if combo_tracker is not None:
            base_y = 418 if stage_mgr.current_stage.theme == "dojo" else 148
            panel_y = max(base_y, slot_bottom_y + 8) if slot_bottom_y > 0 else base_y
            self._draw_combo_chains_panel(
                screen,
                combo_tracker,
                panel_y,
                mouse_pos=mouse_pos,
                unlocked_formations=unlocked_formations,
                dev_mode=dev_mode,
                combat=combat,
            )
        self._draw_stage_and_boss(screen, stage_mgr, enemies, dt, dn_ui=dn_ui)
        self._draw_npc_quest_tracker(screen, npcs or [], enemies)
        self._draw_camera_pip(screen, cam_snapshot, auto_dodge)
        self._draw_combo(screen, combat)
        self._draw_skill_bar(screen, player, combat, loaded_skills)
        self._draw_minimap(screen, player, enemies, loot_items or [], stage_mgr, dn_ui=dn_ui, npcs=npcs or [])
        self._draw_stage_banner(screen, stage_mgr)

    def _get_dn_bar(
        self,
        dn_ui: dict[str, pygame.Surface],
        frame_key: str,
        fill_key: str,
        width: int,
        height: int,
    ) -> tuple[pygame.Surface, pygame.Surface, int, int] | None:
        key = (frame_key, fill_key, width, height)
        cached = self._dn_bar_cache.get(key)
        if cached is not None:
            return cached
        raw_fr = dn_ui.get(frame_key)
        raw_fl = dn_ui.get(fill_key)
        if raw_fr is None or raw_fl is None:
            return None
        fr_s = pygame.transform.scale(raw_fr, (width, height))
        fl_s = pygame.transform.scale(raw_fl, (width, height))
        bbox = fl_s.get_bounding_rect()
        act_x = max(0, bbox.x)
        act_w = max(1, bbox.w)
        entry = (fr_s, fl_s, act_x, act_w)
        self._dn_bar_cache[key] = entry
        return entry

    def _draw_player_panel(
        self,
        screen: pygame.Surface,
        player: Player,
        combat: CombatSystem,
        auto_dodge: bool,
        dt: float,
        dn_ui: dict[str, pygame.Surface] | None = None,
    ) -> None:
        dn_ui = dn_ui or {}
        panel = pygame.Rect(14, 12, 328, 122)
        draw_panel(screen, panel, border_rgb=BORDER_GOLD, border_w=2, ornate=True)

        name_txt = self.fonts.small_bold.render("Thiên Dực Kayle", True, TEXT_GOLD)
        screen.blit(name_txt, (26, 18))

        sword_col = TEXT_JADE if player.swords_summoned else TEXT_GOLD
        sword_label = "Phi Kiếm: Xuất Vỏ" if player.swords_summoned else "Kiếm Ẩn [G / goi_kiem]"
        sw_txt = self.fonts.tiny.render(sword_label, True, sword_col)
        screen.blit(sw_txt, (panel.right - 14 - sw_txt.get_width(), 20))

        # Thanh Sinh Lực (ưu tiên frame Deep-Night winged bar + vệt sát thương mượt)
        hp_ratio = max(0.0, min(1.0, player.hp / max(1, player.max_hp)))
        if self._player_hp_trail is None or self._player_hp_trail < hp_ratio:
            self._player_hp_trail = hp_ratio
        else:
            self._player_hp_trail = max(hp_ratio, self._player_hp_trail - dt * 0.45)

        hp_rect = pygame.Rect(24, 40, 304, 26)
        dn_hp = self._get_dn_bar(dn_ui, "hp_frame", "hp_fill", hp_rect.w, hp_rect.h)
        if dn_hp is not None:
            fr_s, fl_s, ax, aw = dn_hp
            screen.blit(fr_s, hp_rect.topleft)
            if self._player_hp_trail > hp_ratio:
                trail_w = max(1, int(aw * self._player_hp_trail))
                pygame.draw.rect(screen, (250, 205, 115), (hp_rect.x + ax, hp_rect.y + 11, trail_w, max(4, hp_rect.h - 17)))
            if hp_ratio > 0.0:
                fill_w = max(1, int(aw * hp_ratio))
                screen.blit(fl_s, (hp_rect.x + ax, hp_rect.y), area=pygame.Rect(ax, 0, fill_w, hp_rect.h))
            hp_str = self.fonts.tiny.render(f"Sinh Lực {int(player.hp)}/{player.max_hp}", True, TEXT_LIGHT)
            screen.blit(hp_str, hp_str.get_rect(center=(hp_rect.centerx, hp_rect.centery - 1)))
        else:
            pygame.draw.rect(screen, (36, 20, 24), hp_rect, border_radius=4)
            if self._player_hp_trail > hp_ratio:
                pygame.draw.rect(
                    screen,
                    (250, 205, 115),
                    (hp_rect.x, hp_rect.y, int(hp_rect.w * self._player_hp_trail), hp_rect.h),
                    border_radius=4,
                )
            pygame.draw.rect(screen, (222, 62, 74), (hp_rect.x, hp_rect.y, int(hp_rect.w * hp_ratio), hp_rect.h), border_radius=4)
            pygame.draw.rect(screen, (130, 68, 72), hp_rect, 1, border_radius=4)
            hp_str = self.fonts.tiny.render(f"Sinh Lực  {int(player.hp)} / {player.max_hp}", True, TEXT_LIGHT)
            screen.blit(hp_str, (hp_rect.x + 7, hp_rect.y + 4))

        # Thanh Linh Lực (Qi) — ưu tiên Deep-Night arcane bar
        qi_rect = pygame.Rect(24, 70, 304, 24)
        qi_ratio = max(0.0, min(1.0, player.qi / max(1.0, player.max_qi)))
        dn_qi = self._get_dn_bar(dn_ui, "qi_frame", "qi_fill", qi_rect.w, qi_rect.h)
        if dn_qi is not None:
            fr_s, fl_s, ax, aw = dn_qi
            screen.blit(fr_s, qi_rect.topleft)
            if qi_ratio > 0.0:
                fill_w = max(1, int(aw * qi_ratio))
                screen.blit(fl_s, (qi_rect.x + ax, qi_rect.y), area=pygame.Rect(ax, 0, fill_w, qi_rect.h))
            qi_str = self.fonts.tiny.render(f"Linh Lực {int(player.qi)}/{int(player.max_qi)}", True, TEXT_LIGHT)
            screen.blit(qi_str, qi_str.get_rect(center=qi_rect.center))
        else:
            pygame.draw.rect(screen, (18, 30, 44), qi_rect, border_radius=4)
            pygame.draw.rect(screen, (66, 186, 236), (qi_rect.x, qi_rect.y, int(qi_rect.w * qi_ratio), qi_rect.h), border_radius=4)
            pygame.draw.rect(screen, (68, 126, 162), qi_rect, 1, border_radius=4)
            qi_str = self.fonts.tiny.render(f"Linh Lực  {int(player.qi)} / {int(player.max_qi)}", True, TEXT_LIGHT)
            screen.blit(qi_str, (qi_rect.x + 7, qi_rect.y + 4))

        dodge_lbl = "Tự Né: BẬT [A]" if auto_dodge else "Tự Né: TẮT [A]"
        dodge_col = TEXT_GREEN if auto_dodge else TEXT_MUTED
        imm_txt = f"  •  Bất tử: x{player.immortal_charges}" if player.immortal_charges > 0 else ""
        kill_lbl = self.fonts.tiny.render(
            f"Diệt: {combat.session_kills}/{combat.next_blessing_kills}{imm_txt}  •  Kiếm: {player.max_swords_limit}",
            True,
            TEXT_GOLD if player.immortal_charges > 0 else TEXT_MUTED,
        )
        screen.blit(kill_lbl, (26, 104))
        d_surf = self.fonts.tiny.render(dodge_lbl, True, dodge_col)
        screen.blit(d_surf, (panel.right - 14 - d_surf.get_width(), 104))

    def _get_formation_emblem(self, combo_id: str) -> pygame.Surface:
        cached = self._formation_icon_cache.get(combo_id)
        if cached is not None:
            return cached
        from game.graphics.vfx import _bake_floor_formation_surface, _bake_outer_domain_surface
        from game.systems.combo_chains import ULTIMATE_MAP

        spec = ULTIMATE_MAP[combo_id]
        sec = spec.hanzi_palette[1]
        outer = _bake_outer_domain_surface(spec.floor_style, 78, spec.accent, sec)
        inner = _bake_floor_formation_surface(spec.floor_style, 66, spec.accent, sec)
        comp = pygame.Surface(outer.get_size(), pygame.SRCALPHA)
        comp.blit(outer, (0, 0))
        comp.blit(inner, inner.get_rect(center=(comp.get_width() // 2, comp.get_height() // 2)))
        icon = pygame.transform.smoothscale(comp, (50, 50))
        self._formation_icon_cache[combo_id] = icon
        return icon

    def _draw_formation_cooldowns(self, screen: pygame.Surface, combat: CombatSystem) -> int:
        """Hiển thị ô mặt trận pháp + thời gian hồi 150s ngay dưới thanh máu khi người chơi dùng trận."""
        from game.systems.combo_chains import ULTIMATE_MAP

        self.formation_slot_rects = []
        active_cds = [(cid, cd) for cid, cd in combat.formation_cooldowns.items() if cd > 0.1 and cid in ULTIMATE_MAP]
        if not active_cds:
            return 0
        # Ưu tiên trận vừa thi triển (thời gian hồi còn lại cao nhất) hiện trước
        active_cds.sort(key=lambda item: item[1], reverse=True)

        slot_w, slot_h = 62, 78
        gap_x, gap_y = 6, 6
        start_x, start_y = 14, 140
        max_cols = 5
        bottom_y = start_y

        for idx, (cid, cd) in enumerate(active_cds[:10]):
            spec = ULTIMATE_MAP[cid]
            col_i = idx % max_cols
            row_i = idx // max_cols
            rx = start_x + col_i * (slot_w + gap_x)
            ry = start_y + row_i * (slot_h + gap_y)
            rect = pygame.Rect(rx, ry, slot_w, slot_h)
            self.formation_slot_rects.append(rect)
            bottom_y = max(bottom_y, rect.bottom)

            cd_max = max(1.0, combat.formation_cooldown_sec)
            cd_ratio = max(0.0, min(1.0, cd / cd_max))
            elapsed_since_cast = cd_max - cd
            is_running = elapsed_since_cast < max(20.0, spec.duration_sec)

            brd_col = spec.accent if is_running else BORDER_GOLD
            draw_panel(screen, rect, border_rgb=brd_col, border_w=2 if is_running else 1, radius=7, style="panel_obsidian")

            # Ô chứa mặt trận pháp (mặt tròn xoay nhẹ khi trận đang kích hoạt)
            icon_box = pygame.Rect(rect.x + 6, rect.y + 5, 50, 50)
            pygame.draw.circle(screen, (14, 16, 22), icon_box.center, 25)
            icon = self._get_formation_emblem(cid)
            if is_running:
                q_ang = int((self._hud_time * 24.0) % 360.0 // 6) * 6
                rot_icon = pygame.transform.rotate(icon, -q_ang)
                screen.blit(rot_icon, rot_icon.get_rect(center=icon_box.center))
                pygame.draw.circle(screen, spec.accent, icon_box.center, 25, 2)
            else:
                screen.blit(icon, icon_box.topleft)
                # Màn che hồi chiêu hạ dần theo tiến độ hồi 150s
                veil_h = int(icon_box.h * cd_ratio)
                if veil_h > 0:
                    veil = pygame.Surface((icon_box.w, veil_h), pygame.SRCALPHA)
                    veil.fill((10, 12, 18, 138))
                    screen.blit(veil, (icon_box.x, icon_box.bottom - veil_h))
                pygame.draw.circle(screen, BORDER_DIM, icon_box.center, 25, 1)

            # Thanh tiến độ hồi mảnh phía dưới mặt trận
            bar_r = pygame.Rect(rect.x + 6, rect.y + 57, rect.w - 12, 3)
            pygame.draw.rect(screen, (32, 36, 46), bar_r, border_radius=2)
            fill_col = spec.accent if is_running else TEXT_GOLD
            pygame.draw.rect(screen, fill_col, (bar_r.x, bar_r.y, max(2, int(bar_r.w * (1.0 - cd_ratio))), bar_r.h), border_radius=2)

            # Thời gian hồi chiêu rõ nét
            sec_left = int(cd + 0.99)
            t_lbl = self.fonts.tiny.render(f"{sec_left}s", True, spec.accent if is_running else TEXT_GOLD)
            screen.blit(t_lbl, t_lbl.get_rect(center=(rect.centerx, rect.y + 69)))

        return bottom_y

    def _draw_combo_chains_panel(
        self,
        screen: pygame.Surface,
        tracker: ComboChainTracker,
        top_y: int = 134,
        mouse_pos: tuple[int, int] = (0, 0),
        unlocked_formations: list[str] | None = None,
        dev_mode: bool = True,
        combat: CombatSystem | None = None,
    ) -> None:
        """Tab [H] chỉ khả dụng trong chế độ Dev và mặc định ẩn cho đến khi ấn H."""
        if not dev_mode or not self.show_combo_panel:
            self.combo_toggle_rect = None
            self.add_sword_rect = None
            return

        rows = tracker.get_progress_rows(include_secret=False)
        if not dev_mode and unlocked_formations is not None:
            allowed = set(unlocked_formations)
            rows = [(spec, matched) for spec, matched in rows if spec.combo_id in allowed]
        panel_h = max(94, 64 + max(1, len(rows)) * 24)
        panel = pygame.Rect(14, top_y, 370, panel_h)
        draw_panel(screen, panel, border_rgb=BORDER_JADE, border_w=1, ornate=True)
        head_txt = "10 Đại Kiếm Trận" if dev_mode else f"Kiếm Trận ({len(rows)}/10)"
        head = self.fonts.small_bold.render(head_txt, True, TEXT_GOLD)
        screen.blit(head, (panel.x + 12, panel.y + 8))

        add_btn = pygame.Rect(panel.right - 154, panel.y + 6, 74, 20)
        self.add_sword_rect = add_btn
        add_hov = add_btn.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (68, 56, 28) if add_hov else (38, 32, 20), add_btn, border_radius=5)
        pygame.draw.rect(screen, TEXT_GOLD if add_hov else BORDER_GOLD, add_btn, 1, border_radius=5)
        add_lbl = self.fonts.tiny.render("+1 Kiếm", True, TEXT_GOLD)
        screen.blit(add_lbl, add_lbl.get_rect(center=add_btn.center))

        toggle_btn = pygame.Rect(panel.right - 74, panel.y + 6, 64, 20)
        self.combo_toggle_rect = toggle_btn
        hovered = toggle_btn.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (46, 56, 76) if hovered else (24, 32, 46), toggle_btn, border_radius=5)
        pygame.draw.rect(screen, TEXT_GOLD if hovered else BORDER_JADE, toggle_btn, 1, border_radius=5)
        t_lbl = self.fonts.tiny.render("Ẩn [H]", True, TEXT_GOLD if hovered else TEXT_LIGHT)
        screen.blit(t_lbl, t_lbl.get_rect(center=toggle_btn.center))

        if tracker.active_seq and tracker.timer > 0.0:
            t_bar = pygame.Rect(panel.x + 12, panel.y + 29, panel.w - 24, 4)
            pygame.draw.rect(screen, (32, 38, 48), t_bar)
            pygame.draw.rect(screen, TEXT_JADE, (t_bar.x, t_bar.y, int(t_bar.w * min(1.0, tracker.timer / tracker.step_timeout_sec)), 4))

        y = panel.y + 38
        if not rows:
            empty_lbl = self.fonts.tiny.render("Diệt 100 quái / Boss hoặc kết ấn để mở kiếm trận!", True, TEXT_MUTED)
            screen.blit(empty_lbl, (panel.x + 12, y + 4))
        else:
            for spec, matched in rows:
                short_name = spec.title.replace(" ĐẠI TRẬN", "")
                cd_rem = combat.remaining_formation_cooldown(spec.combo_id) if combat is not None else 0.0
                if cd_rem > 0.1:
                    row_lbl = f"{short_name} (Hồi {int(cd_rem + 0.99)}s)"
                    row_col = TEXT_CRIMSON
                else:
                    row_lbl = f"{short_name} ({int(round(spec.duration_sec))}s)"
                    row_col = spec.accent if matched > 0 else TEXT_LIGHT
                title = self.fonts.tiny.render(row_lbl, True, row_col)
                screen.blit(title, (panel.x + 12, y + 2))
                pill_w = 24
                gap = 3
                total_w = len(spec.steps) * pill_w + max(0, len(spec.steps) - 1) * gap
                sx = panel.right - 12 - total_w
                for idx, step_id in enumerate(spec.steps):
                    lbl = _KEY_PILL_LABEL.get(step_id, step_id[:2])
                    done = idx < matched
                    is_next = matched > 0 and idx == matched
                    pill = pygame.Rect(sx, y, pill_w, 18)
                    bg = (42, 118, 76) if done else ((64, 52, 24) if is_next else (24, 30, 42))
                    brd = TEXT_GREEN if done else (spec.accent if (is_next or idx == 0) else BORDER_DIM)
                    pygame.draw.rect(screen, bg, pill, border_radius=4)
                    pygame.draw.rect(screen, brd, pill, 1, border_radius=4)
                    txt = self.fonts.tiny.render(lbl, True, TEXT_LIGHT if (done or is_next) else TEXT_MUTED)
                    screen.blit(txt, txt.get_rect(center=pill.center))
                    sx += pill_w + gap
                y += 24

        hint_txt = "Tuyệt Kỹ Ẩn: G×5→E ([V]) • Đủ 5 kiếm" if dev_mode else "Mở thêm trận tại mốc 100 quái & diệt Boss"
        egg_hint = self.fonts.tiny.render(hint_txt, True, TEXT_CRIMSON if dev_mode else TEXT_MUTED)
        screen.blit(egg_hint, (panel.x + 12, panel.bottom - 20))

    def _draw_stage_and_boss(
        self,
        screen: pygame.Surface,
        stage_mgr: StageManager,
        enemies: list[Enemy],
        dt: float,
        dn_ui: dict[str, pygame.Surface] | None = None,
    ) -> None:
        dn_ui = dn_ui or {}
        st = stage_mgr.current_stage
        if st.theme == "dojo":
            wave_lbl = "Võ Quán Luyện Tập"
        else:
            next_boss = min(stage_mgr.next_boss_milestone, stage_mgr.max_monsters)
            wave_lbl = f"Quái {stage_mgr.stage_kills}/{stage_mgr.max_monsters} • Boss tiếp: {next_boss}"
        pill = pygame.Rect(SCREEN_WIDTH // 2 - 245, 8, 490, 36)
        draw_header_banner(screen, pill, f"{st.name}  •  {wave_lbl}", self.fonts.small_bold, style="ice")

        boss = next((e for e in enemies if e.alive and e.is_boss), None)
        if boss is None:
            self._boss_hp_trail = None
            self._boss_id_tracked = None
            return

        bar_w, bar_h = 490, 34
        bar_rect = pygame.Rect(SCREEN_WIDTH // 2 - bar_w // 2, 48, bar_w, bar_h)
        ratio = max(0.0, min(1.0, boss.hp / max(1, boss.max_hp)))
        if self._boss_id_tracked != id(boss) or self._boss_hp_trail is None or self._boss_hp_trail < ratio:
            self._boss_id_tracked = id(boss)
            self._boss_hp_trail = ratio
        else:
            self._boss_hp_trail = max(ratio, self._boss_hp_trail - dt * 0.35)

        dn_boss = self._get_dn_bar(dn_ui, "boss_frame", "boss_fill", bar_w, bar_h)
        phase_tag = "  [CUỒNG NỘ]" if boss.phase_two else ""
        if dn_boss is not None:
            fr_s, fl_s, ax, aw = dn_boss
            screen.blit(fr_s, bar_rect.topleft)
            if self._boss_hp_trail > ratio:
                trail_w = max(1, int(aw * self._boss_hp_trail))
                pygame.draw.rect(screen, (255, 196, 105), (bar_rect.x + ax, bar_rect.y + 8, trail_w, bar_h - 16))
            if ratio > 0.0:
                fill_w = max(1, int(aw * ratio))
                screen.blit(fl_s, (bar_rect.x + ax, bar_rect.y), area=pygame.Rect(ax, 0, fill_w, bar_h))
            b_txt = self.fonts.small_bold.render(
                f"BOSS: {boss.name}{phase_tag}   ({int(boss.hp)}/{boss.max_hp})",
                True,
                TEXT_LIGHT,
            )
            screen.blit(b_txt, b_txt.get_rect(center=bar_rect.center))
        else:
            draw_panel(screen, bar_rect.inflate(18, 10), border_rgb=TEXT_CRIMSON, border_w=2, ornate=True)
            pygame.draw.rect(screen, (42, 16, 22), bar_rect, border_radius=4)
            if self._boss_hp_trail > ratio:
                pygame.draw.rect(screen, (255, 196, 105), (bar_rect.x, bar_rect.y, int(bar_w * self._boss_hp_trail), bar_rect.h), border_radius=4)
            pygame.draw.rect(screen, (224, 46, 64), (bar_rect.x, bar_rect.y, int(bar_w * ratio), bar_rect.h), border_radius=4)
            b_txt = self.fonts.small_bold.render(
                f"BOSS: {boss.name}{phase_tag}   ({int(boss.hp)}/{boss.max_hp})",
                True,
                TEXT_LIGHT,
            )
            screen.blit(b_txt, b_txt.get_rect(center=bar_rect.center))

    def _draw_npc_quest_tracker(self, screen: pygame.Surface, npcs: list, enemies: list[Enemy]) -> None:
        """Hiển thị thanh theo dõi Nhiệm Vụ NPC (hoặc gợi ý gặp NPC) gọn gàng ngay dưới thanh Ải / Boss."""
        if not npcs:
            return
        npc = npcs[0]
        boss_alive = any(e.alive and e.is_boss for e in enemies)
        y = 88 if boss_alive else 50

        quest = getattr(npc, "quest", None)
        if quest is not None and quest.completed and not quest.rewarded:
            txt = f"[HOÀN THÀNH] {quest.title} — Về gặp {npc.name} [F] nhận thưởng!"
            border = TEXT_GOLD
            col = TEXT_GOLD
        elif quest is not None and quest.accepted and not quest.completed:
            txt = f"Nhiệm vụ ({npc.name}): {quest.title}  •  {quest.progress}/{quest.target_kills}"
            border = BORDER_JADE
            col = TEXT_JADE
        elif npc.has_available_offer():
            txt = f"Kỳ ngộ NPC: {npc.name} đang chờ gần đây — lại gần nhấn [F] đối thoại!"
            border = npc.accent_color
            col = TEXT_LIGHT
        else:
            return

        w = min(560, max(360, self.fonts.tiny.size(txt)[0] + 34))
        box = pygame.Rect(SCREEN_WIDTH // 2 - w // 2, y, w, 26)
        draw_panel(screen, box, border_rgb=border, border_w=1, radius=7, style="panel_obsidian")
        draw_text_shadow(screen, txt, self.fonts.tiny, col, box.center, center=True)

    def _draw_camera_pip(self, screen: pygame.Surface, cam_snapshot: dict, auto_dodge: bool) -> None:
        box_w = PIP_WIDTH + 16
        box_h = PIP_HEIGHT + 56
        rect = pygame.Rect(SCREEN_WIDTH - box_w - 14, 10, box_w, box_h)
        draw_panel(screen, rect, border_rgb=BORDER_JADE, border_w=2, ornate=True)

        cam_surf = cam_snapshot.get("cam_surface")
        cam_ok = cam_snapshot.get("camera_available", False)
        pip_pos = (rect.x + 8, rect.y + 8)

        if cam_ok and cam_surf is not None:
            screen.blit(cam_surf, pip_pos)
            pygame.draw.rect(screen, BORDER_JADE, (*pip_pos, PIP_WIDTH, PIP_HEIGHT), 1)
        else:
            off_rect = pygame.Rect(*pip_pos, PIP_WIDTH, PIP_HEIGHT)
            pygame.draw.rect(screen, (18, 22, 30), off_rect)
            pygame.draw.rect(screen, BORDER_DIM, off_rect, 1)
            t1 = self.fonts.small_bold.render("Linh Kính Offline", True, TEXT_GOLD)
            t2 = self.fonts.tiny.render("Tổ hợp phím: G + Space + E / Q", True, TEXT_MUTED)
            screen.blit(t1, t1.get_rect(center=(off_rect.centerx, off_rect.centery - 10)))
            screen.blit(t2, t2.get_rect(center=(off_rect.centerx, off_rect.centery + 12)))

        mode = cam_snapshot.get("move_mode", MOVE_MODE_JOYSTICK)
        if auto_dodge:
            mode_lbl = "Tự Né Quái [A] • Tập Trung Ấn Tay"
        else:
            mode_lbl = ("Joystick [M]" if mode == MOVE_MODE_JOYSTICK else "Vùng Cam [M]") + " • [C] Tâm"

        debug = cam_snapshot.get("live_debug", "")
        if len(debug) > 29:
            debug = debug[:28] + "…"
        dbg_surf = self.fonts.tiny.render(debug, True, TEXT_JADE if cam_ok else TEXT_MUTED)
        hint_surf = self.fonts.tiny.render(mode_lbl, True, TEXT_GREEN if auto_dodge else TEXT_LIGHT)
        screen.blit(dbg_surf, (rect.x + 10, rect.y + PIP_HEIGHT + 13))
        screen.blit(hint_surf, (rect.x + 10, rect.y + PIP_HEIGHT + 31))

    def _draw_combo(self, screen: pygame.Surface, combat: CombatSystem) -> None:
        if combat.combo_count < 2:
            return
        rect = pygame.Rect(SCREEN_WIDTH - 196, 228, 182, 56)
        draw_panel(screen, rect, border_rgb=TEXT_GOLD, border_w=2, ornate=True)
        c_txt = self.fonts.h2.render(f"{combat.combo_count} LIÊN KÍCH!", True, TEXT_GOLD)
        screen.blit(c_txt, c_txt.get_rect(center=(rect.centerx, rect.centery - 7)))
        bar = pygame.Rect(rect.x + 18, rect.bottom - 12, rect.w - 36, 4)
        pygame.draw.rect(screen, (50, 46, 36), bar)
        pygame.draw.rect(screen, TEXT_GOLD, (bar.x, bar.y, int(bar.w * min(1.0, combat.combo_timer / 3.0)), bar.h))

    def _draw_skill_bar(
        self,
        screen: pygame.Surface,
        player: Player,
        combat: CombatSystem,
        loaded_skills: set[str],
    ) -> None:
        card_w = 194
        dash_w = 132
        gap = 10
        total_w = len(SKILL_SPECS) * card_w + dash_w + len(SKILL_SPECS) * gap
        start_x = (SCREEN_WIDTH - total_w) // 2
        y = SCREEN_HEIGHT - 92

        rarities = ("legendary", "rare", "epic", "mythic")
        for idx, spec in enumerate(SKILL_SPECS):
            rect = pygame.Rect(start_x + idx * (card_w + gap), y, card_w, 78)
            rem = combat.remaining_cooldown(spec.skill_id)
            locked_sword = spec.skill_id != "goi_kiem" and not player.swords_summoned
            border = BORDER_DIM if locked_sword else spec.accent
            ready = rem <= 0.0 and not locked_sword and player.qi >= spec.qi_cost
            draw_panel(
                screen,
                rect,
                border_rgb=border,
                border_w=2 if ready else 1,
                ornate=ready,
                style="panel_gold" if ready else "panel_obsidian",
            )

            icon_box = pygame.Rect(rect.x + 8, rect.y + 10, 38, 38)
            draw_rarity_slot(screen, icon_box, rarity="common" if locked_sword else rarities[idx % len(rarities)])
            draw_skill_icon(screen, spec.skill_id, icon_box.centerx, icon_box.centery, spec.accent, dimmed=locked_sword, size=26)

            draw_text_shadow(
                screen,
                spec.display_name,
                self.fonts.small_bold,
                TEXT_LIGHT if not locked_sword else TEXT_MUTED,
                (rect.x + 52, rect.y + 10),
            )

            key_surf = self.fonts.tiny.render(f"[{spec.hotkey_label}] • {int(spec.qi_cost)} Khí", True, spec.accent)
            screen.blit(key_surf, (rect.x + 52, rect.y + 30))

            has_tpl = spec.skill_id in loaded_skills
            tpl_col = TEXT_GREEN if has_tpl else TEXT_MUTED
            tpl_txt = f"● DTW: {spec.skill_id}" if has_tpl else f"○ {spec.skill_id} (chưa thu)"
            screen.blit(self.fonts.tiny.render(tpl_txt, True, tpl_col), (rect.x + 12, rect.y + 54))

            if rem > 0.0:
                max_cd = spec.cooldown
                if spec.skill_id == "kiem_tran":
                    max_cd = max(2.0, max_cd - player.kiem_tran_cd_reduction)
                ratio = min(1.0, rem / max(0.1, max_cd * player.cooldown_scale))
                ov_h = max(1, int((rect.h - 4) * ratio))
                screen.blit(self._cd_overlay, (rect.x + 2, rect.bottom - 2 - ov_h), (0, 0, rect.w - 4, ov_h))
                draw_text_shadow(screen, f"{rem:.1f}s", self.fonts.h2, TEXT_GOLD, rect.center, center=True)

        dash_rect = pygame.Rect(start_x + len(SKILL_SPECS) * (card_w + gap), y, dash_w, 78)
        dash_ready = player.dash_cooldown <= 0.0
        draw_panel(
            screen,
            dash_rect,
            border_rgb=BORDER_JADE if dash_ready else BORDER_DIM,
            border_w=2 if dash_ready else 1,
            ornate=dash_ready,
            style="panel_ice" if dash_ready else "panel_obsidian",
        )
        d_slot = pygame.Rect(dash_rect.x + 8, dash_rect.y + 10, 34, 34)
        draw_rarity_slot(screen, d_slot, rarity="rare" if dash_ready else "common")
        draw_skill_icon(screen, "dash", d_slot.centerx, d_slot.centery, TEXT_JADE, dimmed=not dash_ready, size=24)
        draw_text_shadow(screen, "Kinh Công", self.fonts.small_bold, TEXT_LIGHT, (dash_rect.x + 46, dash_rect.y + 10))
        screen.blit(self.fonts.tiny.render("[Shift] Lướt", True, TEXT_JADE), (dash_rect.x + 46, dash_rect.y + 30))
        if player.dash_cooldown > 0:
            screen.blit(self.fonts.small_bold.render(f"Hồi {player.dash_cooldown:.1f}s", True, TEXT_GOLD), (dash_rect.x + 12, dash_rect.y + 53))
        else:
            screen.blit(self.fonts.tiny.render("Sẵn sàng • [P] Dừng", True, TEXT_MUTED), (dash_rect.x + 12, dash_rect.y + 53))

    def _draw_minimap(
        self,
        screen: pygame.Surface,
        player: Player,
        enemies: list[Enemy],
        loot_items: list,
        stage_mgr: StageManager,
        dn_ui: dict[str, pygame.Surface] | None = None,
        npcs: list | None = None,
    ) -> None:
        """Vẽ radar tiểu bản đồ góc dưới phải bằng khung bản đồ Deep-Night."""
        if stage_mgr.current_stage.theme == "dojo":
            return
        dn_ui = dn_ui or {}
        box_w, box_h = 122, 128
        rect = pygame.Rect(SCREEN_WIDTH - box_w - 14, SCREEN_HEIGHT - box_h - 14, box_w, box_h)
        inner = rect.inflate(-18, -22)
        pygame.draw.rect(screen, (14, 18, 28, 220), inner, border_radius=8)

        radar_range = 1200.0
        half_r = min(inner.w, inner.h) * 0.45
        for it in loot_items:
            if not getattr(it, "alive", True):
                continue
            rx = int(inner.centerx + max(-1.0, min(1.0, (it.x - player.x) / radar_range)) * half_r)
            ry = int(inner.centery + max(-1.0, min(1.0, (it.y - player.y) / radar_range)) * half_r)
            pygame.draw.circle(screen, (110, 236, 175), (rx, ry), 2)

        for e in enemies:
            if not e.alive:
                continue
            rx = int(inner.centerx + max(-1.0, min(1.0, (e.x - player.x) / radar_range)) * half_r)
            ry = int(inner.centery + max(-1.0, min(1.0, (e.y - player.y) / radar_range)) * half_r)
            if e.is_boss:
                pygame.draw.circle(screen, (255, 210, 82), (rx, ry), 5)
                pygame.draw.circle(screen, (255, 68, 82), (rx, ry), 3)
            else:
                pygame.draw.circle(screen, (235, 78, 88), (rx, ry), 2)

        # Chấm NPC hình thoi vàng-ngọc trên radar để luôn dễ tìm về trả nhiệm vụ
        for npc in (npcs or []):
            rx = int(inner.centerx + max(-1.0, min(1.0, (npc.x - player.x) / radar_range)) * half_r)
            ry = int(inner.centery + max(-1.0, min(1.0, (npc.y - player.y) / radar_range)) * half_r)
            col = TEXT_GOLD if npc.has_pending_turnin() else TEXT_JADE
            pygame.draw.polygon(screen, col, [(rx, ry - 5), (rx + 5, ry), (rx, ry + 5), (rx - 5, ry)])
            pygame.draw.polygon(screen, (255, 255, 255), [(rx, ry - 2), (rx + 2, ry), (rx, ry + 2), (rx - 2, ry)])

        # Nhân vật ở trung tâm radar
        pygame.draw.circle(screen, (110, 235, 255), inner.center, 4)
        pygame.draw.circle(screen, (255, 255, 255), inner.center, 2)

        frame_raw = dn_ui.get("minimap_frame")
        if frame_raw is not None:
            key = ("minimap_frame", box_w, box_h)
            fr_s = self._dn_scaled_cache.get(key)
            if fr_s is None:
                fr_s = pygame.transform.scale(frame_raw, (box_w, box_h))
                self._dn_scaled_cache[key] = fr_s
            screen.blit(fr_s, rect.topleft)
        else:
            draw_panel(screen, inner, border_rgb=BORDER_GOLD, border_w=2, ornate=False)

    def _draw_stage_banner(self, screen: pygame.Surface, stage_mgr: StageManager) -> None:
        if stage_mgr.banner_timer <= 0.0 or not stage_mgr.banner_text:
            return
        alpha = int(245 * min(1.0, stage_mgr.banner_timer / 0.5))
        surf = self._banner_surf
        surf.fill((0, 0, 0, 0))
        pygame.draw.rect(surf, (14, 18, 26, int(alpha * 0.88)), surf.get_rect(), border_radius=12)
        pygame.draw.rect(surf, (*BORDER_GOLD, alpha), surf.get_rect(), 2, border_radius=12)
        txt = self.fonts.h2.render(stage_mgr.banner_text, True, TEXT_GOLD)
        txt.set_alpha(alpha)
        surf.blit(txt, txt.get_rect(center=(surf.get_width() // 2, surf.get_height() // 2)))
        screen.blit(surf, surf.get_rect(center=(SCREEN_WIDTH // 2, 118)))
