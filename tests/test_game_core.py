"""Kiểm thử logic game, đồ họa pixel, AI cử chỉ tay và vòng lặp Pygame (headless)."""

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame

from ai_cam.features import SINGLE_HAND_STATIC_DIM, append_kinematic_velocity
from ai_cam.gesture_dtw import GestureRecognizerState, SkillTemplateSet, evaluate_live_windows
from ai_cam.movement_controller import LeftHandMovementController
from game.app import GameApp
from game.config import STAGES
from game.entities.enemy import Enemy, EnemyProjectile
from game.entities.flying_sword import SwordArsenal
from game.entities.player import Player
from game.graphics.cutscene import UltimateCutscenePlayer
from game.graphics.map_renderer import MapRenderer
from game.graphics.pixel_sprites import SpriteBank
from game.graphics.vfx import VfxManager
from game.systems.auto_pilot import AutoDodgePilot
from game.systems.combat import CombatSystem
from game.systems.combo_chains import ComboChainTracker, ULTIMATE_MAP
from game.systems.cultivation import CultivationState
from game.systems.persistence import PlayerProfile, load_profile, save_profile
from game.systems.sound import SoundManager
from game.systems.stage_manager import StageManager
from game.ui.theme import ThemeFonts


def _make_hand_obj(tip_x: float, tip_y: float, thumb_x: float = 0.2, index_x: float = 0.25) -> dict:
    lms = [{"x": 0.25, "y": 0.5, "z": 0.0} for _ in range(21)]
    lms[4] = {"x": thumb_x, "y": 0.45, "z": 0.0}
    lms[8] = {"x": index_x, "y": 0.45, "z": 0.0}
    lms[9] = {"x": 0.25, "y": 0.45, "z": 0.0}
    lms[12] = {"x": tip_x, "y": tip_y, "z": 0.0}
    return {"handedness": "Right", "score": 0.99, "landmarks": lms}


class TestGameCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.screen = pygame.display.set_mode((1280, 720))
        cls.fonts = ThemeFonts()
        cls.sprites = SpriteBank()

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_persistence_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "profile.json"
            prof = PlayerProfile(
                move_mode="zone",
                dtw_threshold=68.0,
                sound_enabled=False,
                highest_stage=3,
                max_monsters_per_map=500,
            )
            save_profile(prof, p)
            loaded = load_profile(p)
            self.assertEqual(loaded.move_mode, "zone")
            self.assertAlmostEqual(loaded.dtw_threshold, 68.0)
            self.assertFalse(loaded.sound_enabled)
            self.assertEqual(loaded.highest_stage, 3)
            self.assertEqual(loaded.max_monsters_per_map, 500)

            p2 = Path(tmp) / "clamped.json"
            save_profile(PlayerProfile(max_monsters_per_map=1900), p2)
            self.assertEqual(load_profile(p2).max_monsters_per_map, 1000)
            save_profile(PlayerProfile(max_monsters_per_map=20), p2)
            self.assertEqual(load_profile(p2).max_monsters_per_map, 100)

    def test_sword_summon_and_combat_flow(self) -> None:
        cult = CultivationState()
        player = Player(250.0, 360.0, cult)
        arsenal = SwordArsenal()
        combat = CombatSystem()
        vfx = VfxManager(self.fonts.small_bold, self.fonts.h2)
        sound = SoundManager(enabled=False)
        enemies = [Enemy("dummy", 880.0, 360.0)]

        # Mặc định kiếm ẩn
        self.assertFalse(player.swords_summoned)
        ok, _ = combat.try_cast_skill("vay_kiem_don", player, arsenal, enemies, vfx, sound, infinite_qi=True)
        self.assertFalse(ok)

        # Gọi kiếm -> mặc định đủ 4 thanh kiếm
        ok, _ = combat.try_cast_skill("goi_kiem", player, arsenal, enemies, vfx, sound, infinite_qi=True)
        self.assertTrue(ok)
        self.assertTrue(player.swords_summoned)
        self.assertEqual(len(arsenal.swords), 4)

        # Vẩy kiếm đơn -> tự truy kích & đánh trúng Mộc Nhân
        ok, _ = combat.try_cast_skill("vay_kiem_don", player, arsenal, enemies, vfx, sound, infinite_qi=True)
        self.assertTrue(ok)
        for i in range(60):
            combat.update(1 / 60, i / 60, player, arsenal, enemies, [], vfx, sound)
        self.assertGreaterEqual(combat.dojo_dummy_hits, 1)

        # Hồi chiêu chặn spam ngay lập tức
        ok_spam, _ = combat.try_cast_skill("goi_kiem", player, arsenal, enemies, vfx, sound, infinite_qi=True)
        self.assertFalse(ok_spam)

        # Vạn kiếm & Hộ thể
        ok_kt, _ = combat.try_cast_skill("kiem_tran", player, arsenal, enemies, vfx, sound, infinite_qi=True)
        self.assertTrue(ok_kt)
        ok_ht, _ = combat.try_cast_skill("ho_the", player, arsenal, enemies, vfx, sound, infinite_qi=True)
        self.assertTrue(ok_ht)
        self.assertGreater(player.guard_timer, 0.0)

    def test_cultivation_and_third_sword(self) -> None:
        cult = CultivationState()
        player = Player(300.0, 360.0, cult)
        arsenal = SwordArsenal()
        broke = cult.add_essence(120)
        self.assertTrue(broke)
        self.assertEqual(cult.current_realm.name, "Trúc Cơ")
        cult.acquire_art("thien_cuong")
        arsenal.ensure_third_sword(cult.has_art("thien_cuong"), player)
        self.assertGreaterEqual(len(arsenal.swords), 4)

    def test_stage_progression_and_maps(self) -> None:
        mgr = StageManager()
        renderer = MapRenderer()
        for idx, st in enumerate(STAGES):
            enemies = mgr.start_stage(idx, max_monsters=100)
            self.assertTrue(len(enemies) > 0)
            renderer.prepare_theme(st.theme)
            cam_x, cam_y = (0.0, 0.0) if st.theme == "dojo" else (2400.0, -1800.0)
            renderer.draw(self.screen, st.theme, 1 / 60, 0.2, cam_x=cam_x, cam_y=cam_y)
            props = renderer.get_visible_props(st.theme, cam_x, cam_y)
            self.assertGreaterEqual(len(props), 6)
            renderer.draw_weather_and_glows(self.screen, st.theme, 1 / 60, 0.2, props, (-int(cam_x), -int(cam_y)))
            if idx > 0:
                boss_seen = False
                guard = 0
                while guard < 40:
                    guard += 1
                    killed = len(enemies)
                    for e in enemies:
                        e.alive = False
                    new_e, won = mgr.update(1 / 60, enemies, killed_now=killed)
                    if any(e.is_boss for e in new_e):
                        boss_seen = True
                    if won:
                        break
                    enemies = new_e
                self.assertTrue(boss_seen)
                self.assertTrue(mgr.stage_cleared)

        # Kiểm tra map 200 quái: ra Boss Cấp 1 tại 100 quái, Boss Cấp 2 mạnh hơn tại 200 quái
        enemies2 = mgr.start_stage(1, max_monsters=200)
        bosses: list[Enemy] = []
        guard = 0
        while guard < 60:
            guard += 1
            killed = len(enemies2)
            for e in enemies2:
                e.alive = False
            new_e, won = mgr.update(1 / 60, enemies2, killed_now=killed)
            bosses.extend(e for e in new_e if e.is_boss)
            if won:
                break
            enemies2 = new_e
        self.assertEqual(len(bosses), 2)
        self.assertEqual(bosses[0].boss_tier, 1)
        self.assertEqual(bosses[1].boss_tier, 2)
        self.assertGreaterEqual(bosses[0].max_hp, 1800)  # Máu Boss cân bằng hợp lý (2200–4600 base)
        self.assertLessEqual(bosses[0].max_hp, 4500)
        self.assertGreater(bosses[1].max_hp, bosses[0].max_hp)
        self.assertGreaterEqual(mgr.power_mult, 0.92)
        self.assertGreater(bosses[1].damage, bosses[0].damage)

    def test_ai_cam_movement_and_dtw_guard(self) -> None:
        ctrl = LeftHandMovementController()
        st0 = ctrl.update(_make_hand_obj(0.25, 0.50), 1.0)
        self.assertTrue(st0.active)
        self.assertAlmostEqual(st0.move_x, 0.0)

        st1 = ctrl.update(_make_hand_obj(0.36, 0.50), 1.05)
        self.assertGreater(st1.move_x, 0.1)

        # Kiểm tra giữ quán tính mượt khi mất tay thoáng qua < 0.18s
        st_coast = ctrl.update(None, 1.12)
        self.assertGreater(st_coast.move_x, 0.05)
        st_lost = ctrl.update(None, 1.50)
        self.assertEqual(st_lost.move_x, 0.0)

        # Kiểm tra DTW tách bạch 1 tay / 2 tay và streak
        seq_1h = np.ones((12, SINGLE_HAND_STATIC_DIM * 2), dtype=np.float32) * 0.2
        tpl = SkillTemplateSet(
            name="vay_kiem_don",
            samples_2h=[append_kinematic_velocity(seq_1h)],
            samples_rh=[append_kinematic_velocity(seq_1h[:, :SINGLE_HAND_STATIC_DIM])],
            is_two_handed=False,
        )
        best, score, scores = evaluate_live_windows(None, np.ones((12, SINGLE_HAND_STATIC_DIM), dtype=np.float32) * 0.1, {"vay_kiem_don": tpl})
        self.assertEqual(best, "vay_kiem_don")
        self.assertGreater(score, 50.0)

        rec = GestureRecognizerState(threshold=60.0, min_consecutive_hits=2)
        self.assertFalse(rec.try_trigger("vay_kiem_don", 80.0, 1.0, scores))
        self.assertTrue(rec.try_trigger("vay_kiem_don", 80.0, 1.2, scores))
        # Kiểm tra SoundManager tổng hợp thuần NumPy (không dùng file tải ngoài)
        snd = SoundManager(enabled=True)
        if snd._available:
            for key in (
                "summon", "slash", "hit", "rain", "shield", "dash", "hurt", "breakthrough", "click",
                "ultimate_epic", "ultimate_impact", "lightning_strike", "lightning_arc",
                "formation_unfurl", "formation_hanzi_hit", "formation_fire", "formation_ice",
                "formation_thunder", "formation_sword", "formation_holy", "formation_pulse",
                "formation_taiji", "formation_phoenix", "formation_frost", "formation_big_dipper",
                "formation_dragon", "formation_tiger", "formation_vajra", "formation_blood",
                "formation_galaxy", "formation_nine_palaces",
            ):
                self.assertIn(key, snd._sounds)

        # Kiểm tra VFX mới (rings, pillars, bagua, rain, hitstop)
        vfx = VfxManager(self.fonts.small_bold, self.fonts.h2)
        vfx.spawn_ring(640, 360, 10, 120, (92, 235, 245))
        vfx.spawn_pillar(640, 360, (185, 130, 255))
        vfx.spawn_bagua(640, 360)
        vfx.spawn_rain_sword(640, 360, (185, 130, 255), delay=0.05)
        vfx.trigger_hitstop(0.03)
        vfx.update(1 / 60)
        vfx.draw_ground_layer(self.screen, (0, 0))
        vfx.draw_top_layer(self.screen, (0, 0))

        self.assertGreater(rec.remaining_cooldown("vay_kiem_don", 1.25), 0.0)

    def test_game_app_state_transitions_and_render(self) -> None:
        app = GameApp()
        try:
            # Mặc định khi vào game sẽ mở màn cốt truyện Kayle (STORY_INTRO) 4 chương
            self.assertEqual(app.state, "STORY_INTRO")
            snap, _, loaded, _, _ = app._read_cam_snapshot()
            for ch_idx in range(4):
                self.assertEqual(app.story_intro.chapter_idx, ch_idx)
                app.story_intro.update(8.0)
                app.backdrop.draw(app.screen, 1 / 60, 0.5 + ch_idx)
                app.story_intro.draw(app.screen, app.sprites.portrait, (0, 0), 0.5 + ch_idx)
                app._handle_keydown(pygame.K_SPACE, snap)
            self.assertEqual(app.state, "MAIN_MENU")

            # Từ Menu chính bấm nút "Cốt Truyện" sẽ mở lại từ Chương I, bấm Esc để bỏ qua về Menu
            app.main_menu.draw(
                app.screen, app.sprites.portrait, app.profile,
                snap["camera_available"], len(loaded), (0, 0), 0.5, dev_mode=False,
            )
            self.assertIn("story", app.main_menu.buttons)
            app._handle_mouse_click(app.main_menu.buttons["story"].center, loaded)
            self.assertEqual(app.state, "STORY_INTRO")
            self.assertEqual(app.story_intro.chapter_idx, 0)
            app._handle_keydown(pygame.K_ESCAPE, snap)
            self.assertEqual(app.state, "MAIN_MENU")

            # Kiểm tra render các màn hình & chuyển trạng thái bằng click / phím
            for state_name in ("MAIN_MENU", "DOJO", "COMBAT", "TANG_KINH_CAC", "CODEX", "SETTINGS", "PAUSED"):
                if state_name == "DOJO":
                    app._start_dojo()
                elif state_name == "COMBAT":
                    app._start_combat_run(1)
                else:
                    app.state = state_name

                snap, queued, loaded, meta, rec_st = app._read_cam_snapshot()
                if app.state in ("DOJO", "COMBAT"):
                    app._update_gameplay(1 / 60, 0.5, snap, queued)
                    app.map_renderer.draw(app.screen, app.stage_mgr.current_stage.theme, 1 / 60, 0.5)
                    # Mặc định ở chế độ Người Chơi: tab [H] luôn ẩn & ấn H không mở
                    app.dev_mode = False
                    app.hud.draw(
                        app.screen,
                        app.player,
                        app.combat,
                        app.stage_mgr,
                        app.enemies,
                        snap,
                        loaded,
                        combo_tracker=app.combo_tracker,
                        sprites=app.sprites,
                        loot_items=app.loot_items,
                        unlocked_formations=app.profile.unlocked_formations,
                        dev_mode=False,
                    )
                    self.assertFalse(app.hud.show_combo_panel)
                    self.assertIsNone(app.hud.add_sword_rect)
                    app._handle_keydown(pygame.K_h, snap)
                    self.assertFalse(app.hud.show_combo_panel)

                    # Ở chế độ Dev: mặc định cũng ẩn, chỉ khi ấn H mới hiện tab + nút +1 Kiếm
                    app.dev_mode = True
                    app.hud.draw(
                        app.screen,
                        app.player,
                        app.combat,
                        app.stage_mgr,
                        app.enemies,
                        snap,
                        loaded,
                        combo_tracker=app.combo_tracker,
                        sprites=app.sprites,
                        loot_items=app.loot_items,
                        dev_mode=True,
                    )
                    self.assertFalse(app.hud.show_combo_panel)
                    self.assertIsNone(app.hud.add_sword_rect)

                    app._handle_keydown(pygame.K_h, snap)
                    self.assertTrue(app.hud.show_combo_panel)
                    app.hud.draw(
                        app.screen,
                        app.player,
                        app.combat,
                        app.stage_mgr,
                        app.enemies,
                        snap,
                        loaded,
                        combo_tracker=app.combo_tracker,
                        sprites=app.sprites,
                        loot_items=app.loot_items,
                        dev_mode=True,
                    )
                    self.assertIsNotNone(app.hud.add_sword_rect)
                    old_add_pos = app.hud.add_sword_rect.center
                    cnt_before = len(app.arsenal.swords)
                    app._handle_mouse_click(old_add_pos, loaded)
                    self.assertEqual(len(app.arsenal.swords), cnt_before + 1)

                    app._handle_mouse_click(app.hud.combo_toggle_rect.center, loaded)
                    self.assertFalse(app.hud.show_combo_panel)
                    self.assertIsNone(app.hud.add_sword_rect)
                    app._handle_mouse_click(old_add_pos, loaded)
                    self.assertEqual(len(app.arsenal.swords), cnt_before + 1)
                    app.dev_mode = False
                elif app.state == "MAIN_MENU":
                    # Mặc định là giao diện Người Chơi (chọn ải 1->4, chọn số quái, Bí Kíp, không có nút Dev)
                    self.assertFalse(app.dev_mode)
                    app.main_menu.draw(
                        app.screen,
                        app.sprites.portrait,
                        app.profile,
                        snap["camera_available"],
                        len(loaded),
                        (0, 0),
                        0.5,
                        dev_mode=False,
                        unseen_formations=app.unseen_formations,
                    )
                    self.assertEqual(set(app.main_menu.stage_rects.keys()), {1, 2, 3, 4})
                    self.assertNotIn("lab", app.main_menu.buttons)
                    self.assertNotIn("dojo", app.main_menu.buttons)
                    # Chọn Ải 4 trực tiếp ở giao diện Người Chơi
                    act_st4 = app.main_menu.handle_click(app.main_menu.stage_rects[4].center, app.profile, dev_mode=False)
                    self.assertEqual(act_st4, "select_stage_4")
                    self.assertEqual(app.main_menu.selected_stage, 4)

                    # Ấn Shift+D ẩn để chuyển sang giao diện Dev (đầy đủ Võ Quán & Tàng Kinh Các)
                    app._handle_keydown(pygame.K_d, snap, mods=pygame.KMOD_SHIFT)
                    self.assertTrue(app.dev_mode)
                    app.main_menu.draw(
                        app.screen,
                        app.sprites.portrait,
                        app.profile,
                        snap["camera_available"],
                        len(loaded),
                        (0, 0),
                        0.5,
                        dev_mode=True,
                    )
                    self.assertIn("lab", app.main_menu.buttons)
                    self.assertIn("dojo", app.main_menu.buttons)

                    # Ấn Shift+D lần nữa để quay lại giao diện Người Chơi
                    app._handle_keydown(pygame.K_d, snap, mods=pygame.KMOD_SHIFT)
                    self.assertFalse(app.dev_mode)

                    # Kiểm tra mở khóa kiếm trận mới -> hiện thông báo FormationUnlockToast (khôi phục profile sau test)
                    saved_unlocked = list(app.profile.unlocked_formations)
                    app.profile.unlocked_formations = []
                    self.assertTrue(app._unlock_formation("bat_quai_luong_nghi"))
                    self.assertFalse(app._unlock_formation("bat_quai_luong_nghi"))
                    self.assertTrue(app.unlock_toast.has_active())
                    app.unlock_toast.update(0.25)
                    app.unlock_toast.draw(app.screen)
                    app.codex_view.draw(app.screen, loaded, (0, 0), unlocked_formations=app.profile.unlocked_formations, dev_mode=False)
                    self.assertIsNone(app.codex_view.lab_rect)
                    app.profile.unlocked_formations = saved_unlocked
                    save_profile(app.profile)
                elif app.state == "TANG_KINH_CAC":
                    app.tang_kinh_cac.draw(app.screen, snap, meta, app.profile.dtw_threshold, rec_st[0], rec_st[1], (0, 0))
                elif app.state == "CODEX":
                    app.codex_view.draw(app.screen, loaded, (0, 0), unlocked_formations=app.profile.unlocked_formations, dev_mode=True)
                    self.assertIsNotNone(app.codex_view.lab_rect)
                elif app.state == "SETTINGS":
                    app.settings_view.draw(app.screen, app.profile, (0, 0), dev_mode=False)
                    app.settings_view.draw(app.screen, app.profile, (0, 0), dev_mode=True)
                elif app.state == "PAUSED":
                    app.modal.draw(app.screen, "paused", "Tạm dừng", "Test", (0, 0))
        finally:
            app.worker.stop()

    def test_auto_dodge_combo_chains_and_cutscenes(self) -> None:
        # 1. Auto-dodge né đạn & né Boss
        pilot = AutoDodgePilot()
        cult = CultivationState()
        player = Player(640.0, 360.0, cult)
        projs = [EnemyProjectile(x=540.0, y=360.0, vx=280.0, vy=0.0, damage=15, radius=6, color=(255, 80, 90))]
        mx, my, _ = pilot.compute_move(0.1, player, [], projs, is_dojo=False)
        self.assertGreater(abs(mx) + abs(my), 0.1)

        # 2. Combo Chain Tracker: Đã gỡ Thanh Liên / Cửu Tiêu / Vô Cực; chỉ còn Nhất Kiếm Đoạt Thiên Địa + 10 Đại Kiếm Trận Sàn (>= 4 bước, >= 20s)
        from game.systems.combo_chains import FLOOR_FORMATION_IDS, ULTIMATE_COMBOS

        for removed_id in ("thanh_lien_kiem_vuc", "cuu_tieu_than_loi", "vo_cuc_kiem_dao"):
            self.assertNotIn(removed_id, ULTIMATE_MAP)
        self.assertEqual(len(ULTIMATE_COMBOS), 11)
        self.assertEqual(len(FLOOR_FORMATION_IDS), 10)
        for spec in ULTIMATE_COMBOS:
            self.assertGreaterEqual(len(spec.steps), 4, f"{spec.combo_id} must have >= 4 steps")

        tracker = ComboChainTracker(step_timeout_sec=5.5)
        # Xác minh toàn bộ 11 chiêu thức đều kích hoạt đúng chuỗi, không đè/xung đột hậu tố
        for spec in ULTIMATE_COMBOS:
            tr = ComboChainTracker(step_timeout_sec=5.5)
            got = None
            for idx_s, step_id in enumerate(spec.steps):
                res = tr.register_skill(step_id)
                if idx_s < len(spec.steps) - 1:
                    self.assertIsNone(res, f"{spec.combo_id} triggered early at step {idx_s}: {res}")
                else:
                    got = res
            self.assertIsNotNone(got, f"{spec.combo_id} failed to trigger")
            self.assertEqual(got.combo_id, spec.combo_id)

        # Kiểm tra thi triển & vẽ trực tiếp cả 10 Đại Kiếm Trận Sàn (không cutscene, quy mô >= 430px, tồn tại >= 20s)
        combat_f = CombatSystem()
        arsenal_f = SwordArsenal()
        vfx_f = VfxManager(self.fonts.small_bold, self.fonts.h2)
        snd_f = SoundManager(enabled=False)
        for cid in FLOOR_FORMATION_IDS:
            spec = ULTIMATE_MAP[cid]
            self.assertFalse(spec.has_cutscene)
            self.assertTrue(bool(spec.floor_style))
            self.assertGreaterEqual(spec.duration_sec, 20.0)
            self.assertGreaterEqual(spec.radius, 430.0)
            e_dummy = Enemy("bandit", player.x + 80.0, player.y + 10.0, hp_scale=10.0)
            combat_f.execute_ultimate_payload(spec, player, [e_dummy], [], vfx_f, snd_f)
            self.assertAlmostEqual(combat_f.remaining_formation_cooldown(cid), 150.0, delta=0.1)
            self.assertIsNotNone(vfx_f._formation_banner)
            self.assertTrue(vfx_f._formation_banner.active)
            self.assertEqual(vfx_f._formation_banner.combo.combo_id, cid)
            matched_ff = [ff for ff in vfx_f.floor_formations if ff.style == spec.floor_style]
            self.assertTrue(bool(matched_ff))
            self.assertGreaterEqual(matched_ff[0].max_life, 20.0)
            self.assertGreaterEqual(matched_ff[0].radius, 430.0)
            self.assertGreaterEqual(len(vfx_f.formation_eruptions), 7)
            self.assertGreaterEqual(len(vfx_f.formation_projectiles), 8)
            vfx_f.update(0.24, follow_pos=(player.x, player.y + 14.0))
            vfx_f.draw_ground_layer(self.screen, (0, 0))
            vfx_f.draw_top_layer(self.screen, (0, 0))
            # Di chuyển nhân vật -> trận pháp & bóng sàn phải đi theo để nhân vật luôn ở tâm trận
            player.x += 180.0
            player.y -= 95.0
            combat_f.update(0.45, 1.0, player, arsenal_f, [e_dummy], [], vfx_f, snd_f)
            vfx_f.update(0.60, follow_pos=(player.x, player.y + 14.0))
            self.assertAlmostEqual(matched_ff[0].x, player.x, places=2)
            self.assertAlmostEqual(matched_ff[0].y, player.y + 14.0, places=2)
            self.assertLess(combat_f.remaining_formation_cooldown(cid), 150.0)
            # Đang hồi chiêu 150s -> gọi lại cùng đại trận sẽ bị chặn, không tạo thêm trận mới
            cnt_ff_before = len(vfx_f.floor_formations)
            combat_f.execute_ultimate_payload(spec, player, [e_dummy], [], vfx_f, snd_f)
            self.assertEqual(len(vfx_f.floor_formations), cnt_ff_before)
            vfx_f.draw_ground_layer(self.screen, (0, 0))
            vfx_f.draw_top_layer(self.screen, (0, 0))
            vfx_f.clear()
            player.x, player.y = 640.0, 360.0

        # Kiểm tra KHÔNG cho phép 2 Đại Kiếm Trận xuất hiện cùng lúc (trận thứ 2 bị chặn & không mất hồi chiêu)
        combat_single = CombatSystem()
        vfx_single = VfxManager(self.fonts.small_bold, self.fonts.h2)
        spec_a = ULTIMATE_MAP["chu_tuoc_phan_thien"]
        spec_b = ULTIMATE_MAP["huyen_bang_cuu_u"]
        combat_single.execute_ultimate_payload(spec_a, player, [], [], vfx_single, snd_f)
        self.assertEqual(len(vfx_single.floor_formations), 1)
        combat_single.execute_ultimate_payload(spec_b, player, [], [], vfx_single, snd_f)
        self.assertEqual(len(vfx_single.floor_formations), 1)
        self.assertEqual(vfx_single.floor_formations[0].style, spec_a.floor_style)
        self.assertAlmostEqual(combat_single.remaining_formation_cooldown(spec_b.combo_id), 0.0)

        # Kiểm tra HUD hiển thị ô mặt trận pháp & thời gian hồi ngay dưới thanh máu
        from game.ui.hud import GameHUD

        hud_f = GameHUD(self.fonts)
        mgr_f = StageManager()
        mgr_f.start_stage(1, max_monsters=100)
        hud_f.draw(
            self.screen,
            player,
            combat_f,
            mgr_f,
            [],
            {"move_x": 0.0, "move_y": 0.0, "move_mode": "joystick", "cam_surface": None, "live_debug": "", "camera_available": False},
            set(),
            dt=1 / 60,
        )
        self.assertGreaterEqual(len(hud_f.formation_slot_rects), 1)
        self.assertLess(hud_f.formation_slot_rects[0].y, 200)

        snd = SoundManager(enabled=True)
        if snd._available:
            for cid_v in FLOOR_FORMATION_IDS:
                self.assertIn(cid_v, snd._voice_sounds, f"Missing voice file for {cid_v}")
            for fam in ("fire", "ice", "sword", "holy"):
                self.assertIn(fam, snd._formation_bgm_tracks)
            snd.play_music("combat")
            snd.play_formation_cast("phoenix", combo_id="chu_tuoc_phan_thien")
            self.assertTrue(snd._formation_bgm_active)
            self.assertTrue(snd._voice_channel.get_busy())
            self.assertTrue(snd._form_sfx_channel.get_busy())
            snd.update(2.0, has_active_formation=True)
            self.assertTrue(snd._formation_bgm_active)
            snd.update(0.1, has_active_formation=False)
            self.assertFalse(snd._formation_bgm_active)
            snd.stop_music()

        # 3. Cutscene Player: Duy nhất Nhất Kiếm Đoạt Thiên Địa dùng hoạt ảnh video Full HD
        cs = UltimateCutscenePlayer(self.fonts)
        cid = "nhat_kiem_doat_thien_dia"
        if snd._available:
            self.assertIn(cid, snd._voice_sounds)
        spec = ULTIMATE_MAP[cid]
        self.assertTrue(bool(spec.hanzi_title.strip()))
        cs.start(spec, snd, portrait=self.sprites.portrait)
        self.assertTrue(cs.active)
        self.assertFalse(cs._bgm_started)
        self.assertIsNotNone(cs._cap)
        self.assertGreaterEqual(cs.duration, 14.0)
        self.assertEqual(cs._current_frame_surf.get_size(), (1280, 720))
        # Trong 1.85s đầu: màn đen + từng chữ Hán lớn đa sắc hiện theo đúng nhịp đọc (BGM chưa bật)
        cs.update(0.10, snd)
        self.assertEqual(cs._revealed_count, 0)
        cs.update(0.45, snd)
        self.assertGreaterEqual(cs._revealed_count, 2)
        cs.draw(self.screen, self.sprites.portrait)
        self.assertFalse(cs._bgm_started)
        cs.update(0.95, snd)
        self.assertEqual(cs._revealed_count, len([c for c in spec.hanzi_title if c.strip()]))
        cs.draw(self.screen, self.sprites.portrait)
        self.assertFalse(cs._bgm_started)
        # Sau khi qua màn đen (> 1.85s): vào hoạt ảnh + bật BGM khớp với video
        cs.update(0.60, snd)
        cs.draw(self.screen, self.sprites.portrait)
        self.assertTrue(cs._bgm_started)
        cs.update(2.2, snd)
        cs.draw(self.screen, self.sprites.portrait)
        cs.stop(snd)

        # Kiểm tra Combo Ẩn Easter Egg 6 bước (G -> G -> G -> G -> G -> E): Nhất Kiếm Đoạt Thiên Địa
        for _ in range(5):
            self.assertIsNone(tracker.register_skill("goi_kiem"))
        egg = tracker.register_skill("kiem_tran")
        self.assertIsNotNone(egg)
        self.assertEqual(egg.combo_id, "nhat_kiem_doat_thien_dia")
        self.assertTrue(egg.is_secret)

        # 4. GameApp End-to-End: Bấm nhanh G x5 -> E (theo docs/easter_egg.txt) -> Nhất Kiếm Đoạt Thiên Địa -> Đại Kiếm cắm đất & phóng sét toàn map
        app = GameApp()
        try:
            app._start_dojo()
            for _ in range(5):
                app._cast_from_input("goi_kiem", from_keyboard=True)
            app._cast_from_input("kiem_tran", from_keyboard=True)
            self.assertEqual(app.state, "ULTIMATE_CUTSCENE")
            self.assertEqual(app.cutscene.combo.combo_id, "nhat_kiem_doat_thien_dia")
            app.cutscene.update(6.0, app.sound)
            app.cutscene.draw(app.screen, app.sprites.portrait)
            app._finish_ultimate_cutscene()
            self.assertEqual(app.state, "DOJO")
            self.assertGreaterEqual(len(app.vfx.planted_swords), 1)
            self.assertFalse(app.vfx.planted_swords[0].landed)
            # Sau khi rơi xuống đất + phóng đợt sét xanh dương, vàng, tím liên tục
            seen_bolt_colors = set()
            for _ in range(55):
                app._update_gameplay(1 / 60, 1.0, {"move_x": 0.0, "move_y": 0.0, "move_active": False, "move_mode": "joystick", "cam_surface": None, "lab_surface": None, "live_debug": "", "last_skill_scores": {}, "camera_available": False}, [])
                for lb in app.vfx.lightning_bolts:
                    seen_bolt_colors.add(lb.color)
            self.assertTrue(app.vfx.planted_swords[0].landed)
            self.assertGreaterEqual(len(app.vfx.floor_shadows), 1)
            self.assertEqual(len(seen_bolt_colors), 3)
            app.vfx.draw_ground_layer(app.screen, (0, 0))
            app.vfx.draw_top_layer(app.screen, (0, 0))
            self.assertGreaterEqual(app.combat.dojo_dummy_hits, 2)

            # 5. End-to-End 10 Đại Kiếm Trận: E -> Q -> E -> Q -> Màn đen chữ Hán ×3 + tiếng gọi tên (intro_only, không video) -> hiện Đại Trận!
            app.vfx.clear()
            app.combat.formation_cooldowns.clear()
            app.combo_tracker.reset()
            for step_id in ("kiem_tran", "ho_the", "kiem_tran", "ho_the"):
                app.combat.cooldowns.clear()
                app._cast_from_input(step_id, from_keyboard=True)
            self.assertEqual(app.state, "ULTIMATE_CUTSCENE")
            self.assertTrue(app.cutscene.intro_only)
            self.assertEqual(app.cutscene.anim_duration, 0.0)
            self.assertEqual(app.cutscene.combo.combo_id, "bat_quai_luong_nghi")
            done_intro = app.cutscene.update(1.05, app.sound)
            self.assertFalse(done_intro)
            app.cutscene.draw(app.screen, app.sprites.portrait)
            done_intro2 = app.cutscene.update(0.95, app.sound)
            self.assertTrue(done_intro2)
            app._finish_ultimate_cutscene()
            self.assertEqual(app.state, "DOJO")
            self.assertEqual(len(app.vfx.floor_formations), 1)
            self.assertEqual(app.vfx.floor_formations[0].style, "taiji")
            if app.sound._available:
                self.assertTrue(app.sound._formation_bgm_active)
        finally:
            app.sound.stop_music()
            app.worker.stop()

    def test_stage_scaling_and_100_kill_blessings(self) -> None:
        from game.systems.combat import KILL_BLESSINGS, apply_kill_blessing, roll_kill_blessings

        # 1. Trước khi diệt đủ 100 quái, sức mạnh & tốc độ quái giữ nguyên
        mgr = StageManager()
        enemies_w1 = mgr.start_stage(1, max_monsters=300)
        self.assertEqual(mgr.max_monsters, 300)
        p1, s1 = mgr.power_mult, mgr.speed_mult
        killed_w1 = len(enemies_w1)
        for e in enemies_w1:
            e.alive = False
        enemies_w2, won = mgr.update(1 / 60, enemies_w1, killed_now=killed_w1)
        self.assertFalse(won)
        self.assertAlmostEqual(mgr.power_mult, p1)
        self.assertAlmostEqual(mgr.speed_mult, s1)

        # Sau khi diệt đủ 100 quái, quái mới tăng 6-12% sức mạnh & tốc độ tăng nhẹ
        rem = 100 - killed_w1
        enemies_100, won2 = mgr.update(1 / 60, enemies_w2, killed_now=rem)
        self.assertFalse(won2)
        self.assertGreaterEqual(mgr.power_mult, p1 * 1.059)
        self.assertLessEqual(mgr.power_mult, p1 * 1.121)
        self.assertGreater(mgr.speed_mult, s1)
        self.assertTrue(any(e.is_boss for e in enemies_100))

        # Tốc độ tiếp cận của quái tăng nhanh dần theo thời gian đuổi
        mob = enemies_w2[0]
        base_x = mob.x
        cult = CultivationState()
        pl = Player(100.0, mob.y, cult)
        vfx = VfxManager(self.fonts.small_bold, self.fonts.h2)
        for _ in range(15):
            mob.update(1 / 30, pl, [], vfx)
        self.assertGreater(mob.chase_time, 0.3)

        # 2. Diệt 100 quái chọn ngẫu nhiên 1 trong 3 trong 5 hiệu ứng
        self.assertEqual(len(KILL_BLESSINGS), 5)
        rolled = roll_kill_blessings(3)
        self.assertEqual(len(rolled), 3)
        self.assertEqual(len({c.art_id for c in rolled}), 3)

        arsenal = SwordArsenal()
        combat = CombatSystem()
        sound = SoundManager(enabled=False)
        for _ in range(100):
            dummy_mob = Enemy("bandit", 500.0, 360.0)
            combat._register_hit(pl, dummy_mob, killed=True, vfx=vfx)
        self.assertEqual(combat.pending_blessing_triggers, 1)
        self.assertEqual(combat.next_blessing_kills, 200)

        # Áp dụng cả 5 hiệu ứng
        dmg0 = pl.bonus_damage_mult
        spd0 = pl.move_speed
        apply_kill_blessing("dmg_up", pl, arsenal, vfx)
        apply_kill_blessing("speed_up", pl, arsenal, vfx)
        apply_kill_blessing("max_swords_up", pl, arsenal, vfx)
        apply_kill_blessing("kiem_tran_cd_down", pl, arsenal, vfx)
        apply_kill_blessing("immortal_shield", pl, arsenal, vfx)
        self.assertGreater(pl.bonus_damage_mult, dmg0)
        self.assertGreater(pl.move_speed, spd0)
        self.assertEqual(len(arsenal.swords), 5)
        self.assertEqual(pl.kiem_tran_cd_reduction, 1.0)
        self.assertEqual(pl.immortal_charges, 1)

        # Kiểm tra Nhất Kiếm Đoạt Thiên Địa trong COMBAT yêu cầu đủ 5 thanh kiếm
        from game.systems.combat import apply_kill_blessing as _akb
        app = GameApp()
        try:
            app._start_combat_run(1)
            self.assertEqual(len(app.arsenal.swords), 4)
            for _ in range(5):
                app._cast_from_input("goi_kiem", from_keyboard=True)
            app._cast_from_input("kiem_tran", from_keyboard=True)
            self.assertEqual(app.state, "COMBAT")  # chưa đủ 5 kiếm nên bị chặn
            self.assertGreaterEqual(len(app.sprites.enemies), 17)
            self.assertIn("hp_frame", app.sprites.dn_ui)
            self.assertIn("boss_frame", app.sprites.dn_ui)
            self.assertIn("potion_hp", app.sprites.dn_items)

            from game.entities.loot import LootItem, apply_loot_pickup
            drop = LootItem("potion_hp", app.player.x + 10.0, app.player.y)
            app.player.hp = 50.0
            self.assertTrue(drop.update(1 / 60, app.player))
            apply_loot_pickup(drop, app.player, app.combat, app.vfx, app.sound)
            self.assertGreater(app.player.hp, 50.0)

            app._handle_keydown(pygame.K_v, {"move_x": 0.0, "move_y": 0.0})
            self.assertEqual(app.state, "COMBAT")

            _akb("max_swords_up", app.player, app.arsenal, app.vfx)
            self.assertEqual(len(app.arsenal.swords), 5)
            # Kiểm tra bản đồ chiến đấu vô hạn: nhân vật đi xa khỏi khung 1280x720 vẫn không bị chặn tường
            app.player.x = 3200.0
            app.player.y = -2100.0
            app._update_gameplay(1 / 60, 0.5, {"move_x": 1.0, "move_y": -0.5, "move_active": True, "move_mode": "joystick", "cam_surface": None, "lab_surface": None, "live_debug": "", "last_skill_scores": {}, "camera_available": False}, [])
            self.assertGreater(app.player.x, 3000.0)
            self.assertLess(app.player.y, -2000.0)

            self.assertGreaterEqual(len(app.sprites.enemies), 17)
            self.assertIn("hp_frame", app.sprites.dn_ui)
            self.assertIn("boss_frame", app.sprites.dn_ui)
            self.assertIn("potion_hp", app.sprites.dn_items)

            from game.entities.loot import LootItem, apply_loot_pickup
            drop = LootItem("potion_hp", app.player.x + 10.0, app.player.y)
            app.player.hp = 50.0
            self.assertTrue(drop.update(1 / 60, app.player))
            apply_loot_pickup(drop, app.player, app.combat, app.vfx, app.sound)
            self.assertGreater(app.player.hp, 50.0)

            app._handle_keydown(pygame.K_v, {"move_x": 0.0, "move_y": 0.0})
            self.assertEqual(app.state, "ULTIMATE_CUTSCENE")
            app.cutscene.stop(app.sound)
        finally:
            app.sound.stop_music()
            app.worker.stop()

        # Kiểm tra hiệu ứng kiem_tran giảm 1s CD (10s -> 9s)
        pl.swords_summoned = True
        ok_kt, _ = combat.try_cast_skill("kiem_tran", pl, arsenal, [Enemy("bandit", 400.0, 360.0)], vfx, sound, infinite_qi=True)
        self.assertTrue(ok_kt)
        self.assertAlmostEqual(combat.remaining_cooldown("kiem_tran"), 9.0, places=2)

        # Kiểm tra bất tử 1 lần chặn sát thương chí tử
        pl.hp = 10.0
        pl.take_damage(9999.0, vfx)
        self.assertGreater(pl.hp, 10.0)
        self.assertEqual(pl.immortal_charges, 0)
        self.assertGreater(pl.iframe_timer, 2.0)

    def test_ranged_mobs_boss_skills_and_multi_target_slash(self) -> None:
        from game.entities.enemy import ENEMY_STATS

        cult = CultivationState()
        player = Player(400.0, 360.0, cult)
        vfx = VfxManager(self.fonts.small_bold, self.fonts.h2)
        sound = SoundManager(enabled=False)

        # 1. Kiểm tra 4 loại quái bắn xa mới tồn tại, có sprite và bắn đạn được
        for kind in ("bamboo_archer", "dark_mage", "frost_archer", "blood_warlock"):
            self.assertIn(kind, ENEMY_STATS)
            self.assertTrue(ENEMY_STATS[kind]["ranged"])
            self.assertIn(kind, self.sprites.enemies)
            mob = Enemy(kind, player.x + 260.0, player.y)
            mob.attack_cd = 0.0
            projs: list[EnemyProjectile] = []
            mob.update(1 / 30, player, projs, vfx)
            self.assertGreaterEqual(len(projs), 1, f"{kind} did not fire projectile")
            mob.draw(self.screen, self.sprites, (0, 0))

        # 2. Kiểm tra 6 chiêu thức Boss (bao gồm 3 chiêu mới) + render cảnh báo & hiệu ứng
        boss = Enemy("boss_blood", player.x + 220.0, player.y, hp_scale=1.0)
        boss.hp = boss.max_hp * 0.45  # Kích hoạt pha 2
        for special_kind in ("dash", "ring", "burst", "spiral_storm", "lightning_judgment", "sword_rain_barrage"):
            boss.telegraph_mode = special_kind
            boss.telegraph_timer = 0.45
            boss.telegraph_targets = [(player.x + 40.0, player.y - 30.0), (player.x - 40.0, player.y + 30.0)]
            boss.draw(self.screen, self.sprites, (0, 0))
            projs_b: list[EnemyProjectile] = []
            boss._execute_special(1.0, 0.0, player, projs_b, vfx)
            self.assertGreaterEqual(len(projs_b), 4, f"Boss skill {special_kind} produced too few projectiles")
        vfx.update(0.2)
        vfx.draw_ground_layer(self.screen, (0, 0))
        vfx.draw_top_layer(self.screen, (0, 0))

        # 3. Nhiều kiếm hơn -> 1 lần trảm (vay_kiem_don) phóng nhiều kiếm nhắm nhiều mục tiêu khác nhau
        arsenal = SwordArsenal()
        combat = CombatSystem()
        player.swords_summoned = True
        arsenal.ensure_sword_count(6, player)
        self.assertEqual(len(arsenal.swords), 6)
        targets = [
            Enemy("bandit", player.x + 150.0 + idx * 45.0, player.y + (idx - 2.5) * 40.0, hp_scale=5.0)
            for idx in range(6)
        ]
        ok, _ = combat.try_cast_skill("vay_kiem_don", player, arsenal, targets, vfx, sound, infinite_qi=True)
        self.assertTrue(ok)
        striking = [sw for sw in arsenal.swords if sw.state == "STRIKE"]
        self.assertEqual(len(striking), 6)
        distinct_targets = {id(sw.target_enemy) for sw in striking if sw.target_enemy is not None}
        self.assertEqual(len(distinct_targets), 6)
        for i in range(45):
            combat.update(1 / 60, i / 60, player, arsenal, targets, [], vfx, sound)
        damaged_count = sum(1 for e in targets if e.hp < e.max_hp)
        self.assertGreaterEqual(damaged_count, 4)

    def test_npc_story_dialogue_blessings_and_quests(self) -> None:
        from game.entities.npc import spawn_stage_npcs

        # 1. Mọi ải 0..4 đều có NPC cốt truyện kèm sprite & chân dung riêng
        expected_ids = {
            0: "sage_thanh_van",
            1: "sage_thanh_van",
            2: "monk_vo_tran",
            3: "spirit_bang_ngoc",
            4: "morgana_echo",
        }
        for st_id, exp_id in expected_ids.items():
            npcs = spawn_stage_npcs(st_id)
            self.assertEqual(len(npcs), 1)
            self.assertEqual(npcs[0].npc_id, exp_id)
            self.assertIn(exp_id, self.sprites.npcs)
            self.assertIn(exp_id, self.sprites.npc_portraits)

        # 2. Chạy luồng tương tác [F] -> nhận phúc chúc -> nhận nhiệm vụ -> diệt quái -> trả thưởng NPC
        app = GameApp()
        try:
            saved_unlocked = list(app.profile.unlocked_formations)
            app._start_combat_run(4)  # Stage 4: Morgana — Tàn Ảnh Song Sinh
            self.assertEqual(len(app.npcs), 1)
            morgana = app.npcs[0]
            self.assertEqual(morgana.npc_id, "morgana_echo")

            # Di chuyển Kayle lại gần Morgana & ấn [F] mở hộp thoại NPC
            app.player.x = morgana.x - 40.0
            app.player.y = morgana.y + 10.0
            snap, _, loaded, _, _ = app._read_cam_snapshot()
            morgana.update(0.2, app.player)
            morgana.draw(app.screen, app.sprites, (0, 0), app.fonts, player_near=True)
            app._handle_keydown(pygame.K_f, snap)
            self.assertEqual(app.state, "NPC_DIALOGUE")
            self.assertIs(app.active_npc, morgana)

            app.npc_dialogue.draw(app.screen, morgana, app.sprites, (0, 0), 1.0)
            self.assertGreaterEqual(len(app.npc_dialogue.choice_rects), 3)

            # Chọn phím [1] nhận phúc chúc Hắc Quang Song Dực (+28% sát thương & +1 kiếm)
            old_dmg = app.player.bonus_damage_mult
            old_max_sw = app.player.max_swords_limit
            app._handle_keydown(pygame.K_1, snap)
            self.assertEqual(app.state, "COMBAT")
            self.assertTrue(morgana.blessing_claimed)
            self.assertGreater(app.player.bonus_damage_mult, old_dmg)
            self.assertEqual(app.player.max_swords_limit, old_max_sw + 1)

            # Mở lại hội thoại -> nhận nhiệm vụ Phá Huyết Tế Đàn (phím [1] sau khi đã nhận phúc chúc)
            app._handle_keydown(pygame.K_f, snap)
            self.assertEqual(app.state, "NPC_DIALOGUE")
            app._handle_keydown(pygame.K_1, snap)
            self.assertIsNotNone(morgana.quest)
            self.assertTrue(morgana.quest.accepted)

            # Tiến độ nhiệm vụ hoàn thành khi diệt đủ quái -> HUD hiển thị + về trả thưởng
            done_now = morgana.on_enemy_killed(morgana.quest.target_kills)
            self.assertTrue(done_now)
            self.assertTrue(morgana.has_pending_turnin())
            app.hud.draw(
                app.screen, app.player, app.combat, app.stage_mgr, app.enemies,
                snap, loaded, sprites=app.sprites, npcs=app.npcs,
            )

            app._handle_keydown(pygame.K_f, snap)
            app.npc_dialogue.draw(app.screen, morgana, app.sprites, (0, 0), 2.0)
            sw_before_claim = app.player.max_swords_limit
            app._handle_keydown(pygame.K_1, snap)
            self.assertTrue(morgana.quest.rewarded)
            self.assertEqual(app.player.max_swords_limit, sw_before_claim + 2)

            app.profile.unlocked_formations = saved_unlocked
            save_profile(app.profile)
        finally:
            app.worker.stop()

    def test_hub_town_living_story_and_equipment_cosmetics(self) -> None:
        from game.systems.equipment import COSMETIC_CATALOG, GEAR_CATALOG, compute_equipment_totals

        app = GameApp()
        saved_profile_state = (
            app.profile.story_chapter,
            app.profile.spirit_stones,
            list(app.profile.owned_gear),
            dict(app.profile.equipped_gear),
            list(app.profile.owned_cosmetics),
            app.profile.equipped_cosmetic,
        )
        try:
            # 1. Đã nạp bộ icon & slot Deep-Night UXUI cho Trang Bị & Ngoại Trang + đủ 5 NPC
            self.assertGreaterEqual(len(app.sprites.dn_gear), 40)
            self.assertIn("artisan_van_nghe", app.sprites.npcs)
            self.assertGreaterEqual(len(GEAR_CATALOG), 18)
            self.assertEqual(len(COSMETIC_CATALOG), 4)

            # 2. Từ Menu bấm nút chơi ("combat") KHÔNG vào map quái ngay mà vào Thánh Đàn (HUB_TOWN) có 5 NPC!
            snap, _, loaded, _, _ = app._read_cam_snapshot()
            app.state = "MAIN_MENU"
            app.main_menu.draw(app.screen, app.sprites.portrait, app.profile, True, len(loaded), (0, 0), 0.5, dev_mode=False)
            self.assertIn("equipment", app.main_menu.buttons)
            app._handle_mouse_click(app.main_menu.buttons["combat"].center, loaded)
            self.assertEqual(app.state, "HUB_TOWN")
            self.assertEqual(len(app.npcs), 5)
            self.assertEqual(len(app.enemies), 0)
            self.assertIsNotNone(app.story_director.current)
            app._update_hub_town(1 / 60, snap)
            app._draw_hub_town(1 / 60, 1.0, (0, 0))

            # 3. Nói chuyện với Tiên Nữ Vân Nghê trong Thánh Đàn -> mở Tàng Bảo Các (Trang Bị & Ngoại Trang)
            artisan = next(n for n in app.npcs if n.npc_id == "artisan_van_nghe")
            app._open_npc_dialogue(artisan)
            self.assertEqual(app.state, "NPC_DIALOGUE")
            app.npc_dialogue.draw(app.screen, artisan, app.sprites, (0, 0), 1.2)
            app._handle_keydown(pygame.K_1, snap)
            self.assertEqual(app.state, "EQUIPMENT")

            # Mua & trang bị Vũ Khí Thần Phẩm + Ngoại Trang Song Dực Nhật Thực
            app.profile.spirit_stones = 1200
            app.equipment_view.active_tab = "gear"
            app.equipment_view.selected_item_id = "sw_holy"
            app._handle_equipment_action()
            self.assertIn("sw_holy", app.profile.owned_gear)
            self.assertEqual(app.profile.equipped_gear["weapon"], "sw_holy")
            app.equipment_view.draw(app.screen, app.profile, app.sprites, (0, 0), 1.5)

            app.equipment_view.active_tab = "cosmetic"
            app.equipment_view.selected_skin_id = "kayle_morgana_eclipse"
            app._handle_equipment_action()
            self.assertEqual(app.profile.equipped_cosmetic, "kayle_morgana_eclipse")
            app.equipment_view.draw(app.screen, app.profile, app.sprites, (0, 0), 1.8)

            totals = compute_equipment_totals(app.profile.equipped_gear, app.profile.equipped_cosmetic)
            self.assertGreaterEqual(totals.extra_swords, 1)
            self.assertEqual(totals.cosmetic.skin_id, "kayle_morgana_eclipse")

            # 4. Từ Thánh Đàn nói chuyện với Lão Kiếm Sư -> xuất sơn Ải 1 (mang đủ chỉ số trang bị & ngoại trang + cốt truyện sống)
            app._handle_keydown(pygame.K_ESCAPE, snap)
            self.assertEqual(app.state, "HUB_TOWN")
            sage = next(n for n in app.npcs if n.npc_id == "sage_thanh_van")
            app._open_npc_dialogue(sage)
            app._handle_keydown(pygame.K_1, snap)
            self.assertEqual(app.state, "COMBAT")
            self.assertGreaterEqual(app.player.max_swords_limit, 5)
            self.assertEqual(app.player.cosmetic_tint_rgb, totals.cosmetic.tint_rgb)
            self.assertIsNotNone(app.story_director.current)
            app.story_director.trigger_mid_stage(1)
            app.story_director.trigger_boss_spawn(1, "Hắc Phong Đao Khách")
            app.story_director.trigger_stage_clear(1, "+150 Linh Thạch")
            app.story_director.draw(app.screen, app.sprites)
        finally:
            (
                app.profile.story_chapter,
                app.profile.spirit_stones,
                app.profile.owned_gear,
                app.profile.equipped_gear,
                app.profile.owned_cosmetics,
                app.profile.equipped_cosmetic,
            ) = saved_profile_state
            save_profile(app.profile)
            app.worker.stop()


if __name__ == "__main__":
    unittest.main()
