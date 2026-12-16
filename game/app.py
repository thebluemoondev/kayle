"""Vòng lặp chính Pygame & State Machine của game Ngự Kiếm Giang Hồ."""

import math
import time
import pygame

from ai_cam.camera_worker import CameraGestureWorker
from ai_cam.config import MOVE_MODE_JOYSTICK, MOVE_MODE_ZONE
from game.config import FPS, GAME_TITLE, SCREEN_HEIGHT, SCREEN_WIDTH, STAGES
from game.entities.enemy import Enemy, EnemyProjectile
from game.entities.flying_sword import SwordArsenal
from game.entities.loot import LootItem, apply_loot_pickup, spawn_loot_drops
from game.entities.npc import StoryNpc, apply_npc_choice, spawn_hub_npcs, spawn_stage_npcs
from game.entities.player import Player
from game.graphics.cutscene import UltimateCutscenePlayer
from game.graphics.map_renderer import MapRenderer
from game.graphics.pixel_sprites import SpriteBank
from game.graphics.vfx import VfxManager
from game.systems.auto_pilot import AutoDodgePilot
from game.systems.combat import CombatSystem, apply_kill_blessing, roll_kill_blessings
from game.systems.combo_chains import ComboChainTracker, FLOOR_FORMATION_IDS, ULTIMATE_MAP
from game.systems.cultivation import CultivationState, MindArtCard
from game.systems.equipment import (
    COSMETIC_MAP,
    GEAR_MAP,
    STAGE_CLEAR_GEAR_REWARDS,
    compute_equipment_totals,
)
from game.systems.persistence import PlayerProfile, clamp_max_monsters, load_profile, save_profile
from game.systems.sound import SoundManager
from game.systems.stage_manager import StageManager
from game.systems.story_director import CHAPTER_TITLES, StoryDirector
from game.ui.equipment_view import EquipmentView
from game.ui.hud import GameHUD
from game.ui.menu import (
    BreakthroughView,
    CodexView,
    FormationUnlockToast,
    MainMenuView,
    MenuBackdrop,
    ModalOverlay,
    NpcDialogueView,
    SettingsView,
    StoryIntroView,
)
from game.ui.theme import (
    BORDER_GOLD,
    BORDER_JADE,
    TEXT_GOLD,
    TEXT_JADE,
    TEXT_LIGHT,
    TEXT_MUTED,
    ThemeFonts,
    draw_button,
    draw_header_banner,
    draw_panel,
    draw_text_shadow,
)
from game.ui.training_overlay import DojoOverlay, TangKinhCacView


class GameApp:
    """Điều phối toàn bộ vòng lặp game, camera AI, chiến đấu và giao diện."""

    def __init__(self) -> None:
        pygame.mixer.pre_init(44100, -16, 2, 1024)
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(GAME_TITLE)
        self.clock = pygame.time.Clock()

        self.profile: PlayerProfile = load_profile()
        self.fonts = ThemeFonts()
        self.sprites = SpriteBank()
        self.map_renderer = MapRenderer()
        self.vfx = VfxManager(self.fonts.small_bold, self.fonts.h2, fonts=self.fonts)
        self.sound = SoundManager(enabled=self.profile.sound_enabled)

        self.worker = CameraGestureWorker(move_mode=self.profile.move_mode)
        self.worker.set_threshold(self.profile.dtw_threshold)
        self.worker.start()

        self.backdrop = MenuBackdrop()
        self.story_intro = StoryIntroView(self.fonts)
        self.main_menu = MainMenuView(self.fonts)
        self.main_menu.selected_stage = max(1, min(4, self.profile.highest_stage))
        self.breakthrough_view = BreakthroughView(self.fonts)
        self.codex_view = CodexView(self.fonts)
        self.settings_view = SettingsView(self.fonts)
        self.equipment_view = EquipmentView(self.fonts)
        self.story_director = StoryDirector(self.fonts)
        self.modal = ModalOverlay(self.fonts)
        self.npc_dialogue = NpcDialogueView(self.fonts)
        self.unlock_toast = FormationUnlockToast(self.fonts)
        self.hud = GameHUD(self.fonts)
        self.dojo_overlay = DojoOverlay(self.fonts)
        self.tang_kinh_cac = TangKinhCacView(self.fonts)

        self.state = "STORY_INTRO"
        self.play_mode = "HUB_TOWN"  # "HUB_TOWN" | "DOJO" | "COMBAT"
        self._equip_return_state: str = "MAIN_MENU"
        self._codex_return_state: str = "MAIN_MENU"
        self.hub_portal_pos: tuple[float, float] = (640.0, 126.0)
        self.hub_quick_buttons: dict[str, pygame.Rect] = {}
        self.pending_hub_shield: int = 0
        self.hub_gift_claimed: bool = False
        self.dev_mode: bool = False  # Mặc định giao diện Người Chơi; Shift+D (ẩn) để đổi sang Dev
        self.unseen_formations: int = 0
        self.running = True

        self.cultivation = CultivationState()
        self.player = Player(260.0, 360.0, self.cultivation)
        self.arsenal = SwordArsenal()
        self.combat = CombatSystem()
        self.auto_pilot = AutoDodgePilot()
        self.combo_tracker = ComboChainTracker()
        self.cutscene = UltimateCutscenePlayer(self.fonts)
        self.stage_mgr = StageManager()
        self.enemies: list[Enemy] = []
        self.npcs: list[StoryNpc] = []
        self.active_npc: StoryNpc | None = None
        self.projectiles: list[EnemyProjectile] = []
        self.loot_items: list[LootItem] = []
        self.candidate_cards: list[MindArtCard] = []
        self.cam_x: float = 0.0
        self.cam_y: float = 0.0
        self.sound.play_music("menu")

    def _read_cam_snapshot(self) -> tuple[dict, list[tuple[str, float]], set[str], list[tuple[str, int, bool]], tuple[str, str]]:
        with self.worker.lock:
            snap = {
                "move_x": self.worker.move_state.move_x,
                "move_y": self.worker.move_state.move_y,
                "move_active": self.worker.move_state.active,
                "move_mode": self.worker.move_state.mode,
                "cam_surface": self.worker.cam_surface,
                "lab_surface": self.worker.lab_surface,
                "live_debug": self.worker.live_debug,
                "last_skill_scores": dict(self.worker.last_skill_scores),
                "camera_available": self.worker.camera_available,
            }
            queued_skills = list(self.worker.skill_queue)
            self.worker.skill_queue.clear()
        loaded = set(self.worker.get_loaded_skill_names())
        meta = self.worker.get_template_metadata()
        rec_status = self.worker.get_recording_status()
        return snap, queued_skills, loaded, meta, rec_status

    def _apply_player_equipment(self, consume_hub_shield: bool = False) -> None:
        totals = compute_equipment_totals(self.profile.equipped_gear, self.profile.equipped_cosmetic)
        self.player.apply_equipment_totals(totals)
        if self.pending_hub_shield > 0:
            self.player.immortal_charges += self.pending_hub_shield
            if consume_hub_shield:
                self.pending_hub_shield = 0
        if self.player.swords_summoned:
            self.arsenal.ensure_sword_count(self.player.max_swords_limit, self.player)

    def _open_equipment(self, return_state: str, tab: str = "gear") -> None:
        self._equip_return_state = return_state
        self.equipment_view.active_tab = tab
        self.state = "EQUIPMENT"

    def _start_hub_town(self) -> None:
        """Vào Thánh Đàn Thanh Vân (Hub an toàn với 5 NPC cốt truyện, Tàng Bảo Các & Cổng Xuất Sơn)."""
        self.play_mode = "HUB_TOWN"
        self.state = "HUB_TOWN"
        self.cultivation = CultivationState()
        self.player = Player(640.0, 392.0, self.cultivation)
        self.player.bounded_arena = True
        self._apply_player_equipment(consume_hub_shield=False)
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.arsenal = SwordArsenal()
        self.combat.reset_for_run()
        self.combo_tracker.reset()
        self.hud.hide_combo_panel()
        self.vfx.clear()
        self.enemies = []
        self.projectiles = []
        self.loot_items = []
        self.npcs = spawn_hub_npcs(self.profile.story_chapter, self.main_menu.selected_stage)
        self.active_npc = None
        self.map_renderer.prepare_theme("dojo")
        self.worker.skill_queue.clear()
        self.sound.play_music("menu")
        self.story_director.trigger_hub_arrival(self.profile.story_chapter)

    def _start_dojo(self) -> None:
        self.play_mode = "DOJO"
        self.state = "DOJO"
        self.cultivation = CultivationState()
        self.player = Player(250.0, 360.0, self.cultivation)
        self.player.bounded_arena = True
        self._apply_player_equipment(consume_hub_shield=False)
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.arsenal = SwordArsenal()
        self.combat.reset_for_run()
        self.combat.reset_dojo_progress()
        self.combo_tracker.reset()
        self.auto_pilot.reset()
        self.hud.hide_combo_panel()
        self.vfx.clear()
        self.projectiles.clear()
        self.loot_items.clear()
        self.enemies = self.stage_mgr.start_stage(0)
        self.npcs = spawn_stage_npcs(0)
        self.active_npc = None
        self.story_director.clear()
        self.map_renderer.prepare_theme(self.stage_mgr.current_stage.theme)
        self.worker.skill_queue.clear()
        self.sound.play_music("dojo")

    def _start_combat_run(self, start_stage_idx: int) -> None:
        self.play_mode = "COMBAT"
        self.state = "COMBAT"
        self.main_menu.selected_stage = max(1, min(4, start_stage_idx))
        self.cultivation = CultivationState()
        self.player = Player(0.0, 0.0, self.cultivation)
        self.player.bounded_arena = False
        self._apply_player_equipment(consume_hub_shield=True)
        self.cam_x = self.player.x - SCREEN_WIDTH * 0.5
        self.cam_y = self.player.y - SCREEN_HEIGHT * 0.5
        self.arsenal = SwordArsenal()
        self.combat.reset_for_run()
        self.combo_tracker.reset()
        self.auto_pilot.reset()
        self.hud.hide_combo_panel()
        self.vfx.clear()
        self.projectiles.clear()
        self.loot_items.clear()
        self.enemies = self.stage_mgr.start_stage(
            start_stage_idx,
            max_monsters=self.profile.max_monsters_per_map,
            player_pos=(self.player.x, self.player.y),
        )
        self.npcs = spawn_stage_npcs(start_stage_idx, anchor=(self.player.x, self.player.y))
        self.active_npc = None
        self.map_renderer.prepare_theme(self.stage_mgr.current_stage.theme)
        self.worker.skill_queue.clear()
        self.sound.play_music("combat")
        self.story_director.trigger_stage_start(start_stage_idx)

    def _enter_stage(self, stage_idx: int, keep_scaling: bool = True) -> None:
        self.state = "COMBAT"
        self.main_menu.selected_stage = max(1, min(4, stage_idx))
        self.player.bounded_arena = False
        self.player.x = 0.0
        self.player.y = 0.0
        self.cam_x = self.player.x - SCREEN_WIDTH * 0.5
        self.cam_y = self.player.y - SCREEN_HEIGHT * 0.5
        self.projectiles.clear()
        self.loot_items.clear()
        self.vfx.clear()
        self.enemies = self.stage_mgr.start_stage(
            stage_idx,
            keep_scaling=keep_scaling,
            max_monsters=self.profile.max_monsters_per_map,
            player_pos=(self.player.x, self.player.y),
        )
        self.npcs = spawn_stage_npcs(stage_idx, anchor=(self.player.x, self.player.y))
        self.active_npc = None
        self.map_renderer.prepare_theme(self.stage_mgr.current_stage.theme)
        self.sound.play_music("combat")
        self.story_director.trigger_stage_start(stage_idx)
        if self.player.swords_summoned:
            self.arsenal.ensure_sword_count(self.player.max_swords_limit, self.player)
            self.arsenal.summon_all(self.player, self.vfx)

    def _apply_kill_blessing(self, blessing_id: str) -> None:
        apply_kill_blessing(blessing_id, self.player, self.arsenal, self.vfx)
        self.sound.play("breakthrough")
        self.state = self.play_mode

    def _apply_mind_art(self, art_id: str) -> None:
        self._apply_kill_blessing(art_id)

    def _find_nearby_npc(self) -> StoryNpc | None:
        candidates = [npc for npc in self.npcs if npc.can_interact(self.player)]
        if not candidates:
            return None
        return min(candidates, key=lambda n: n.distance_to(self.player))

    def _open_npc_dialogue(self, npc: StoryNpc) -> None:
        npc.talked_once = True
        self.active_npc = npc
        self.state = "NPC_DIALOGUE"
        self.sound.play("click")

    def _handle_equipment_action(self) -> None:
        """Mua/Rèn hoặc mặc Trang Bị / Ngoại Trang đang chọn và cập nhật ngay lên Thiên Dực Kayle."""
        if self.equipment_view.active_tab == "gear":
            item = GEAR_MAP.get(self.equipment_view.selected_item_id)
            if item is None:
                return
            if item.item_id not in self.profile.owned_gear:
                if self.profile.spirit_stones < item.cost:
                    self.sound.play("click")
                    self.equipment_view.set_feedback(f"Chưa đủ Linh Thạch! Cần {item.cost} (hiện có {self.profile.spirit_stones}).")
                    return
                self.profile.spirit_stones -= item.cost
                self.profile.owned_gear.append(item.item_id)
                self.profile.equipped_gear[item.slot] = item.item_id
                save_profile(self.profile)
                self._apply_player_equipment(consume_hub_shield=False)
                self.sound.play("breakthrough")
                self.equipment_view.set_feedback(f"Đã rèn & trang bị: {item.name}!")
            else:
                self.profile.equipped_gear[item.slot] = item.item_id
                save_profile(self.profile)
                self._apply_player_equipment(consume_hub_shield=False)
                self.sound.play("click")
                self.equipment_view.set_feedback(f"Đã mặc: {item.name} ({item.stat_summary()})")
        else:
            skin = COSMETIC_MAP.get(self.equipment_view.selected_skin_id)
            if skin is None:
                return
            if skin.skin_id not in self.profile.owned_cosmetics:
                if self.profile.spirit_stones < skin.cost:
                    self.sound.play("click")
                    self.equipment_view.set_feedback(f"Chưa đủ Linh Thạch! Cần {skin.cost} để mở ngoại trang.")
                    return
                self.profile.spirit_stones -= skin.cost
                self.profile.owned_cosmetics.append(skin.skin_id)
                self.profile.equipped_cosmetic = skin.skin_id
                save_profile(self.profile)
                self._apply_player_equipment(consume_hub_shield=False)
                self.sound.play("breakthrough")
                self.equipment_view.set_feedback(f"Đã mở & khoác Ngoại Trang: {skin.name}!")
            else:
                self.profile.equipped_cosmetic = skin.skin_id
                save_profile(self.profile)
                self._apply_player_equipment(consume_hub_shield=False)
                self.sound.play("click")
                self.equipment_view.set_feedback(f"Đã đổi Ngoại Trang: {skin.name}!")

    def _handle_npc_choice(self, choice_id: str) -> None:
        npc = self.active_npc
        if npc is None:
            self.state = self.play_mode
            return
        choice = next((c for c in npc.get_active_choices() if c.choice_id == choice_id), None)
        if choice is None or choice.reward_kind == "close":
            self.sound.play("click")
            self.active_npc = None
            self.state = self.play_mode
            return

        kind = choice.reward_kind
        # Các hành động đặc biệt của 5 NPC trong Thánh Đàn (HUB_TOWN)
        if kind.startswith("start_stage_"):
            st_idx = max(1, min(4, int(kind.split("_")[-1])))
            self.sound.play("breakthrough")
            self.active_npc = None
            self._start_combat_run(st_idx)
            return
        if kind == "open_equipment":
            self.sound.play("click")
            self.active_npc = None
            self._open_equipment(self.play_mode, tab="gear")
            return
        if kind == "open_cosmetics":
            self.sound.play("click")
            self.active_npc = None
            self._open_equipment(self.play_mode, tab="cosmetic")
            return
        if kind == "open_codex":
            self.sound.play("click")
            self.active_npc = None
            self._codex_return_state = self.play_mode
            self.unseen_formations = 0
            self.state = "CODEX"
            return
        if kind == "hub_shield_blessing":
            self.pending_hub_shield = min(2, self.pending_hub_shield + 1)
            self.player.immortal_charges += 1
            npc.blessing_claimed = True
            self.sound.play("breakthrough")
            self.vfx.spawn_ring(self.player.x, self.player.y, 12.0, 110.0, TEXT_GOLD, duration=0.45, width=3)
            self.vfx.spawn_text(self.player.x, self.player.y - 68, "Phật Quang Gia Trì: +1 Khiên Bất Tử cho trận tới!", TEXT_GOLD, big=True)
            self.active_npc = None
            self.state = self.play_mode
            return
        if kind == "hub_gift_stones":
            if not self.hub_gift_claimed:
                self.hub_gift_claimed = True
                self.profile.spirit_stones += 80
                save_profile(self.profile)
                self.vfx.spawn_text(self.player.x, self.player.y - 68, "Tiên Nữ Vân Nghê tặng +80 Linh Thạch!", TEXT_GOLD, big=True)
            npc.blessing_claimed = True
            self.sound.play("breakthrough")
            self.active_npc = None
            self.state = self.play_mode
            return

        # Hành động NPC trong bản đồ chiến đấu (phúc chúc / nhận & trả nhiệm vụ)
        was_turnin = kind == "claim_quest" and npc.has_pending_turnin()
        apply_npc_choice(
            npc,
            choice,
            self.player,
            self.arsenal,
            self.vfx,
            unlock_formation_cb=self._unlock_next_formation,
        )
        if was_turnin:
            bonus_lt = 120 + self.stage_mgr.stage_idx * 30
            self.profile.spirit_stones += bonus_lt
            save_profile(self.profile)
            self.vfx.spawn_text(self.player.x, self.player.y - 114, f"+{bonus_lt} Linh Thạch thưởng nhiệm vụ!", TEXT_JADE, big=True)
        self.sound.play("breakthrough" if kind != "accept_quest" else "click")
        self.active_npc = None
        self.state = self.play_mode

    def _save_run_records(self, victory: bool = False) -> None:
        self.profile.best_realm_idx = max(self.profile.best_realm_idx, self.cultivation.realm_idx)
        self.profile.total_kills += self.combat.session_kills
        self.combat.session_kills = 0
        self.profile.best_combo = max(self.profile.best_combo, self.combat.best_combo)
        if victory:
            self.profile.highest_stage = max(self.profile.highest_stage, len(STAGES) - 1)
        save_profile(self.profile)

    def _keyboard_move_vector(self) -> tuple[float, float]:
        keys = pygame.key.get_pressed()
        kx = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        ky = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])
        mag = math.hypot(kx, ky)
        if mag > 1.0:
            kx /= mag
            ky /= mag
        return kx, ky

    def _cast_from_input(self, skill_id: str, from_keyboard: bool = False) -> None:
        if self.state not in ("DOJO", "COMBAT"):
            return
        infinite_qi = self.state == "DOJO"
        ok, _ = self.combat.try_cast_skill(
            skill_id,
            self.player,
            self.arsenal,
            self.enemies,
            self.vfx,
            self.sound,
            infinite_qi=infinite_qi,
        )
        if not ok and self.player.swords_summoned and (
            (from_keyboard and skill_id == "goi_kiem") or self.combo_tracker.would_advance(skill_id)
        ):
            # Cho phép tụ ấn liên tiếp (G×5 hoặc chuỗi 4–5 ấn Kiếm Trận Sàn) không bị khựng hồi chiêu
            ok = True
            self.sound.play("click")
            self.vfx.spawn_ring(self.player.x, self.player.y, 8.0, 42.0, (192, 112, 255), duration=0.22, width=2)
        if ok:
            ult = self.combo_tracker.register_skill(skill_id)
            if ult is not None:
                if (
                    ult.combo_id == "nhat_kiem_doat_thien_dia"
                    and self.state != "DOJO"
                    and len(self.arsenal.swords) < 5
                ):
                    self.vfx.spawn_text(
                        self.player.x,
                        self.player.y - 44,
                        f"Cần đủ 5 thanh kiếm! ({len(self.arsenal.swords)}/5)",
                        (255, 190, 96),
                    )
                    self.sound.play("click")
                elif ult.has_cutscene:
                    self._trigger_ultimate_cutscene(ult)
                else:
                    # 10 Đại Kiếm Trận Sàn: không cho 2 trận xuất hiện cùng lúc; mỗi trận hồi 150s
                    if self.vfx.floor_formations:
                        active_rem = max(ff.life for ff in self.vfx.floor_formations)
                        self.vfx.spawn_text(
                            self.player.x,
                            self.player.y - 54,
                            f"Đang duy trì Đại Trận (còn {int(math.ceil(active_rem))}s)!",
                            (255, 214, 128),
                        )
                        self.sound.play("click")
                    else:
                        rem_cd = self.combat.remaining_formation_cooldown(ult.combo_id)
                        if rem_cd > 0.0:
                            self.vfx.spawn_text(
                                self.player.x,
                                self.player.y - 54,
                                f"{ult.title} đang hồi ({int(math.ceil(rem_cd))}s)!",
                                (242, 168, 128),
                            )
                            self.sound.play("click")
                        else:
                            self._unlock_formation(ult.combo_id)
                            # Màn đen chữ Hán ×3 + tiếng gọi tên Trung Quốc (không hoạt họa video) -> xong lập tức bung Đại Trận!
                            self._trigger_ultimate_cutscene(ult)

    def _unlock_formation(self, combo_id: str) -> bool:
        """Mở khóa 1 Đại Kiếm Trận mới vào hồ sơ & hiện thông báo nổi bật."""
        if combo_id not in FLOOR_FORMATION_IDS or combo_id in self.profile.unlocked_formations:
            return False
        self.profile.unlocked_formations.append(combo_id)
        self.unseen_formations += 1
        save_profile(self.profile)
        self.unlock_toast.push(combo_id)
        self.sound.play("breakthrough")
        if self.state in ("DOJO", "COMBAT"):
            spec = ULTIMATE_MAP[combo_id]
            self.vfx.spawn_text(self.player.x, self.player.y - 96, f"MỞ KHÓA: {spec.title}!", (255, 224, 112), big=True)
        return True

    def _unlock_next_formation(self) -> str | None:
        """Mở khóa tuần tự Đại Kiếm Trận kế tiếp chưa có trong Bí Kíp (khi đạt mốc 100 quái hoặc qua ải)."""
        for cid in FLOOR_FORMATION_IDS:
            if cid not in self.profile.unlocked_formations:
                self._unlock_formation(cid)
                return cid
        return None

    def _trigger_ultimate_cutscene(self, ult) -> None:
        self.cutscene.start(ult, self.sound, portrait=self.sprites.portrait)
        self.state = "ULTIMATE_CUTSCENE"

    def _finish_ultimate_cutscene(self) -> None:
        combo = self.cutscene.combo
        is_floor_intro = combo is not None and (not combo.has_cutscene) and bool(combo.floor_style)
        self.cutscene.stop(self.sound, resume_music=(not is_floor_intro))
        self.state = self.play_mode
        if combo is not None:
            self.combat.execute_ultimate_payload(
                combo,
                self.player,
                self.enemies,
                self.projectiles,
                self.vfx,
                self.sound,
                skip_banner_and_voice=is_floor_intro,
            )

    def _handle_events(self, cam_snap: dict, loaded_skills: set[str]) -> None:
        mouse_pos = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.KEYDOWN:
                self._handle_keydown(event.key, cam_snap, mods=event.mod)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_mouse_click(mouse_pos, loaded_skills)

    def _handle_keydown(self, key: int, cam_snap: dict, mods: int | None = None) -> None:
        eff_mods = pygame.key.get_mods() if mods is None else mods
        # Tổ hợp phím ẩn Shift + D: chuyển đổi giữa giao diện Người Chơi và giao diện Dev (không hiển thị ra UI)
        if key == pygame.K_d and (eff_mods & pygame.KMOD_SHIFT) and self.state in ("MAIN_MENU", "CODEX", "SETTINGS", "TANG_KINH_CAC"):
            self.dev_mode = not self.dev_mode
            self.sound.play("click")
            if not self.dev_mode:
                self.hud.hide_combo_panel()
                if self.state == "TANG_KINH_CAC":
                    self.state = "MAIN_MENU"
            return

        if key == pygame.K_c:
            self.worker.reset_anchor()
            if self.state in ("DOJO", "COMBAT"):
                self.vfx.spawn_text(self.player.x, self.player.y - 36, "Đã đặt lại tâm tay trái", (110, 235, 245))
            return
        if key == pygame.K_m:
            new_mode = self.worker.toggle_move_mode()
            self.profile.move_mode = new_mode
            save_profile(self.profile)
            if self.state in ("DOJO", "COMBAT"):
                lbl = "Joystick Động" if new_mode == MOVE_MODE_JOYSTICK else "Vùng Màn Hình"
                self.vfx.spawn_text(self.player.x, self.player.y - 36, f"Chế độ: {lbl}", (255, 210, 95))
            return

        if key == pygame.K_a and self.state in ("DOJO", "COMBAT"):
            self.profile.auto_dodge = not self.profile.auto_dodge
            save_profile(self.profile)
            lbl = "Tự Né Quái: BẬT" if self.profile.auto_dodge else "Tự Né Quái: TẮT (Tay Trái)"
            self.vfx.spawn_text(self.player.x, self.player.y - 36, lbl, (112, 236, 154))
            return

        if self.state == "ULTIMATE_CUTSCENE":
            if key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                self._finish_ultimate_cutscene()
            return

        if self.state == "STORY_INTRO":
            if key == pygame.K_ESCAPE:
                self.sound.play("click")
                self.state = "MAIN_MENU"
            elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_RIGHT):
                self.sound.play("click")
                if self.story_intro.advance():
                    self.state = "MAIN_MENU"
            return

        if self.state == "MAIN_MENU":
            if key == pygame.K_ESCAPE:
                self.running = False
            elif key == pygame.K_RETURN:
                self._start_hub_town()
            elif key == pygame.K_i:
                self._open_equipment("MAIN_MENU", tab="gear")
            return

        if self.state == "EQUIPMENT":
            if key == pygame.K_ESCAPE:
                self.sound.play("click")
                self.state = self._equip_return_state
            return

        if self.state == "HUB_TOWN":
            if key == pygame.K_ESCAPE:
                self.sound.play("click")
                self.state = "MAIN_MENU"
            elif key == pygame.K_i:
                self.sound.play("click")
                self._open_equipment("HUB_TOWN", tab="gear")
            elif key == pygame.K_b:
                self.sound.play("click")
                self._codex_return_state = "HUB_TOWN"
                self.unseen_formations = 0
                self.state = "CODEX"
            elif key == pygame.K_RETURN:
                self.sound.play("breakthrough")
                self._start_combat_run(self.main_menu.selected_stage)
            elif key == pygame.K_f:
                near_npc = self._find_nearby_npc()
                if near_npc is not None:
                    self._open_npc_dialogue(near_npc)
                elif math.hypot(self.player.x - self.hub_portal_pos[0], self.player.y - self.hub_portal_pos[1]) <= 135.0:
                    self.sound.play("breakthrough")
                    self._start_combat_run(self.main_menu.selected_stage)
                else:
                    self.vfx.spawn_text(self.player.x, self.player.y - 44, "Lại gần NPC [F] hoặc lên Cổng Ánh Sáng để xuất sơn!", TEXT_JADE)
            return

        if self.state in ("CODEX", "SETTINGS", "TANG_KINH_CAC"):
            if key == pygame.K_ESCAPE:
                self.sound.play("click")
                self.state = self._codex_return_state if self.state == "CODEX" else "MAIN_MENU"
            return

        if self.state in ("BREAKTHROUGH_CHOICE", "KILL_BLESSING_CHOICE"):
            if key in (pygame.K_1, pygame.K_KP1) and len(self.candidate_cards) >= 1:
                self._apply_kill_blessing(self.candidate_cards[0].art_id)
            elif key in (pygame.K_2, pygame.K_KP2) and len(self.candidate_cards) >= 2:
                self._apply_kill_blessing(self.candidate_cards[1].art_id)
            elif key in (pygame.K_3, pygame.K_KP3) and len(self.candidate_cards) >= 3:
                self._apply_kill_blessing(self.candidate_cards[2].art_id)
            return

        if self.state == "NPC_DIALOGUE":
            if key == pygame.K_ESCAPE:
                self.sound.play("click")
                self.active_npc = None
                self.state = self.play_mode
            elif self.active_npc is not None:
                choices = self.active_npc.get_active_choices()
                num_map = {
                    pygame.K_1: 0, pygame.K_KP1: 0,
                    pygame.K_2: 1, pygame.K_KP2: 1,
                    pygame.K_3: 2, pygame.K_KP3: 2,
                    pygame.K_4: 3, pygame.K_KP4: 3,
                }
                if key in num_map and num_map[key] < len(choices):
                    self._handle_npc_choice(choices[num_map[key]].choice_id)
            return

        if self.state == "PAUSED":
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.state = self.play_mode
            return

        if self.state in ("DOJO", "COMBAT"):
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.state = "PAUSED"
                return
            if key in (pygame.K_h, pygame.K_TAB) and self.dev_mode:
                self.sound.play("click")
                self.hud.toggle_combo_panel()
                return
            if key == pygame.K_f:
                near_npc = self._find_nearby_npc()
                if near_npc is not None:
                    self._open_npc_dialogue(near_npc)
                elif self.npcs:
                    self.vfx.spawn_text(self.player.x, self.player.y - 44, f"Hãy lại gần {self.npcs[0].name} để đối thoại!", (140, 232, 212))
                return
            if key in (pygame.K_g, pygame.K_1):
                self._cast_from_input("goi_kiem", from_keyboard=True)
            elif key in (pygame.K_SPACE, pygame.K_j):
                self._cast_from_input("vay_kiem_don", from_keyboard=True)
            elif key in (pygame.K_e, pygame.K_2):
                self._cast_from_input("kiem_tran", from_keyboard=True)
            elif key in (pygame.K_q, pygame.K_3):
                self._cast_from_input("ho_the", from_keyboard=True)
            elif key == pygame.K_v:
                if self.state == "DOJO":
                    self._trigger_ultimate_cutscene(ULTIMATE_MAP["nhat_kiem_doat_thien_dia"])
                elif not self.player.swords_summoned:
                    self.vfx.spawn_text(self.player.x, self.player.y - 44, "Hãy Gọi Kiếm [G] trước!", (255, 190, 96))
                elif len(self.arsenal.swords) < 5:
                    self.vfx.spawn_text(
                        self.player.x,
                        self.player.y - 44,
                        f"Cần đủ 5 thanh kiếm! ({len(self.arsenal.swords)}/5)",
                        (255, 190, 96),
                    )
                else:
                    self._trigger_ultimate_cutscene(ULTIMATE_MAP["nhat_kiem_doat_thien_dia"])
            elif key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                kx, ky = self._keyboard_move_vector()
                mx = kx if abs(kx) > 0.05 or abs(ky) > 0.05 else cam_snap["move_x"]
                my = ky if abs(kx) > 0.05 or abs(ky) > 0.05 else cam_snap["move_y"]
                if self.player.try_dash(mx, my, self.vfx):
                    self.sound.play("dash")

    def _handle_mouse_click(self, pos: tuple[int, int], loaded_skills: set[str]) -> None:
        if self.state == "ULTIMATE_CUTSCENE":
            self._finish_ultimate_cutscene()
            return

        if self.state == "NPC_DIALOGUE":
            cid = self.npc_dialogue.handle_click(pos)
            if cid is not None:
                self._handle_npc_choice(cid)
            return

        if self.state == "EQUIPMENT":
            act = self.equipment_view.handle_click(pos, self.profile)
            if act == "back":
                self.sound.play("click")
                self.state = self._equip_return_state
            elif act == "action_equip_or_buy":
                self._handle_equipment_action()
            elif act:
                self.sound.play("click")
            return

        if self.state == "HUB_TOWN":
            for bkey, rect in self.hub_quick_buttons.items():
                if rect.collidepoint(pos):
                    self.sound.play("click")
                    if bkey == "equip":
                        self._open_equipment("HUB_TOWN", tab="gear")
                    elif bkey == "cosmetic":
                        self._open_equipment("HUB_TOWN", tab="cosmetic")
                    elif bkey == "codex":
                        self._codex_return_state = "HUB_TOWN"
                        self.unseen_formations = 0
                        self.state = "CODEX"
                    elif bkey == "depart":
                        self._start_combat_run(self.main_menu.selected_stage)
                    elif bkey == "menu":
                        self.state = "MAIN_MENU"
                    return
            # Click vào Cổng Ánh Sáng Xuất Sơn
            if math.hypot(pos[0] - self.hub_portal_pos[0], pos[1] - self.hub_portal_pos[1]) <= 68.0:
                self.sound.play("breakthrough")
                self._start_combat_run(self.main_menu.selected_stage)
                return
            for npc in self.npcs:
                if npc.hit_test_screen(pos):
                    self._open_npc_dialogue(npc)
                    return
            return

        if self.state in ("DOJO", "COMBAT"):
            for npc in self.npcs:
                if npc.hit_test_screen(pos) and npc.distance_to(self.player) <= 340.0:
                    self._open_npc_dialogue(npc)
                    return

        if self.state in ("DOJO", "COMBAT") and self.dev_mode:
            hud_act = self.hud.handle_click_action(pos)
            if hud_act == "toggle_combo":
                self.sound.play("click")
                return
            if hud_act == "add_sword":
                apply_kill_blessing("max_swords_up", self.player, self.arsenal, self.vfx)
                self.sound.play("breakthrough")
                return

        if self.state == "STORY_INTRO":
            act = self.story_intro.handle_click(pos)
            self.sound.play("click")
            if act == "skip" or self.story_intro.advance():
                self.state = "MAIN_MENU"
            return

        if self.state == "MAIN_MENU":
            act = self.main_menu.handle_click(pos, self.profile, dev_mode=self.dev_mode)
            if act:
                self.sound.play("click")
            if act == "combat":
                self._start_hub_town()
            elif act == "equipment":
                self._open_equipment("MAIN_MENU", tab="gear")
            elif act == "max_monsters_minus":
                self.profile.max_monsters_per_map = clamp_max_monsters(self.profile.max_monsters_per_map - 100)
                save_profile(self.profile)
            elif act == "max_monsters_plus":
                self.profile.max_monsters_per_map = clamp_max_monsters(self.profile.max_monsters_per_map + 100)
                save_profile(self.profile)
            elif act == "dojo" and self.dev_mode:
                self._start_dojo()
            elif act == "lab" and self.dev_mode:
                self.state = "TANG_KINH_CAC"
            elif act == "codex":
                self._codex_return_state = "MAIN_MENU"
                self.unseen_formations = 0
                self.state = "CODEX"
            elif act == "story":
                self.story_intro.reset()
                self.state = "STORY_INTRO"
            elif act == "settings":
                self.state = "SETTINGS"
            elif act == "quit":
                self.running = False
            return

        if self.state == "CODEX":
            act = self.codex_view.handle_click(pos)
            if act == "back":
                self.sound.play("click")
                self.state = self._codex_return_state
            elif act == "lab":
                self.sound.play("click")
                self.state = "TANG_KINH_CAC"
            return

        if self.state == "SETTINGS":
            act = self.settings_view.handle_click(pos)
            if not act:
                return
            self.sound.play("click")
            if act == "mode_joystick":
                self.profile.move_mode = MOVE_MODE_JOYSTICK
                self.worker.set_move_mode(MOVE_MODE_JOYSTICK)
            elif act == "mode_zone":
                self.profile.move_mode = MOVE_MODE_ZONE
                self.worker.set_move_mode(MOVE_MODE_ZONE)
            elif act == "thresh_minus":
                self.profile.dtw_threshold = max(45.0, self.profile.dtw_threshold - 2.0)
                self.worker.set_threshold(self.profile.dtw_threshold)
            elif act == "thresh_plus":
                self.profile.dtw_threshold = min(90.0, self.profile.dtw_threshold + 2.0)
                self.worker.set_threshold(self.profile.dtw_threshold)
            elif act == "toggle_sound":
                self.profile.sound_enabled = not self.profile.sound_enabled
                self.sound.set_enabled(self.profile.sound_enabled)
            elif act == "toggle_auto_dodge":
                self.profile.auto_dodge = not self.profile.auto_dodge
            elif act == "max_monsters_minus":
                self.profile.max_monsters_per_map = clamp_max_monsters(self.profile.max_monsters_per_map - 100)
            elif act == "max_monsters_plus":
                self.profile.max_monsters_per_map = clamp_max_monsters(self.profile.max_monsters_per_map + 100)
            elif act == "back":
                save_profile(self.profile)
                self.state = "MAIN_MENU"
                return
            save_profile(self.profile)
            return

        if self.state == "TANG_KINH_CAC":
            act = self.tang_kinh_cac.handle_click(pos)
            if not act:
                return
            self.sound.play("click")
            if act == "thresh_minus":
                self.profile.dtw_threshold = max(45.0, self.profile.dtw_threshold - 2.0)
                self.worker.set_threshold(self.profile.dtw_threshold)
                save_profile(self.profile)
            elif act == "thresh_plus":
                self.profile.dtw_threshold = min(90.0, self.profile.dtw_threshold + 2.0)
                self.worker.set_threshold(self.profile.dtw_threshold)
                save_profile(self.profile)
            elif act == "record":
                self.worker.start_in_game_recording(self.tang_kinh_cac.selected_skill)
            elif act == "reload":
                self.worker.reload_templates()
            elif act == "back":
                self.state = "MAIN_MENU"
            return

        if self.state == "DOJO":
            act = self.dojo_overlay.handle_click(pos)
            if act == "menu":
                self.sound.play("click")
                self.sound.play_music("menu")
                self.state = "MAIN_MENU"
            elif act == "start_combat":
                self.sound.play("click")
                self._start_combat_run(1)
            return

        if self.state in ("BREAKTHROUGH_CHOICE", "KILL_BLESSING_CHOICE"):
            chosen = self.breakthrough_view.handle_click(pos)
            if chosen:
                self._apply_kill_blessing(chosen)
            return

        if self.state in ("PAUSED", "VICTORY", "GAME_OVER"):
            act = self.modal.handle_click(pos)
            if not act:
                return
            self.sound.play("click")
            if act == "resume":
                self.state = self.play_mode
            elif act == "hub":
                self._save_run_records(victory=False)
                self._start_hub_town()
            elif act == "restart":
                if self.play_mode == "DOJO":
                    self._start_dojo()
                else:
                    self._start_combat_run(self.stage_mgr.stage_idx if self.state == "PAUSED" else 1)
            elif act == "menu":
                self._save_run_records(victory=False)
                self.sound.play_music("menu")
                self.state = "MAIN_MENU"

    def _update_gameplay(self, dt: float, time_sec: float, cam_snap: dict, queued_skills: list[tuple[str, float]]) -> None:
        self.combo_tracker.update(dt)

        # Nhận chiêu từ DTW Camera Worker (đi qua _cast_from_input để nối tổ hợp Tuyệt Kỹ!)
        for skill_name, _score in queued_skills:
            self._cast_from_input(skill_name)
            if self.state == "ULTIMATE_CUTSCENE":
                return

        # Di chuyển: ưu tiên phím thủ công -> Tự Né Quái (Auto-Pilot) -> Tay trái Camera
        kx, ky = self._keyboard_move_vector()
        if abs(kx) > 0.02 or abs(ky) > 0.02:
            mx, my = kx, ky
        elif self.profile.auto_dodge:
            mx, my, should_dash = self.auto_pilot.compute_move(
                dt,
                self.player,
                self.enemies,
                self.projectiles,
                is_dojo=(self.state == "DOJO"),
            )
            if should_dash and self.player.try_dash(mx, my, self.vfx):
                self.sound.play("dash")
        else:
            mx, my = cam_snap["move_x"], cam_snap["move_y"]

        if self.vfx.hitstop_timer > 0.0:
            self.vfx.update(dt, follow_pos=(self.player.x, self.player.y + 14.0))
            return

        prev_x, prev_y = self.player.x, self.player.y
        self.player.update(dt, mx, my, self.sprites, self.vfx, infinite_qi=(self.state == "DOJO"))
        if self.state == "DOJO":
            self.combat.dojo_moved_dist += math.hypot(self.player.x - prev_x, self.player.y - prev_y)
            self.cam_x = 0.0
            self.cam_y = 0.0
        else:
            target_cx = self.player.x - SCREEN_WIDTH * 0.5
            target_cy = self.player.y - SCREEN_HEIGHT * 0.5
            blend = min(1.0, dt * 11.0)
            self.cam_x += (target_cx - self.cam_x) * blend
            self.cam_y += (target_cy - self.cam_y) * blend

        for npc in self.npcs:
            npc.update(dt, self.player)

        for enemy in self.enemies:
            enemy.update(dt, self.player, self.projectiles, self.vfx)

        for proj in self.projectiles:
            proj.update(dt)

        self.combat.update(dt, time_sec, self.player, self.arsenal, self.enemies, self.projectiles, self.vfx, self.sound)
        self.vfx.update(dt, follow_pos=(self.player.x, self.player.y + 14.0))

        dead_foes = [e for e in self.enemies if (not e.alive) and (not e.is_dummy)]
        killed_now = len(dead_foes)
        if killed_now > 0:
            stones_gain = sum(60 if foe.is_boss else 2 for foe in dead_foes)
            self.profile.spirit_stones += stones_gain
            if self.stage_mgr.stage_kills + killed_now >= 25:
                self.story_director.trigger_mid_stage(self.stage_mgr.stage_idx)
            for npc in self.npcs:
                if npc.on_enemy_killed(killed_now):
                    self.sound.play("breakthrough")
                    self.vfx.trigger_flash((255, 224, 120), alpha=85)
                    self.vfx.spawn_text(
                        self.player.x,
                        self.player.y - 92,
                        f"HOÀN THÀNH NHIỆM VỤ! Về gặp {npc.name} [F]!",
                        (255, 224, 112),
                        big=True,
                    )
        for foe in dead_foes:
            spawn_loot_drops(foe.x, foe.y, foe.is_boss, self.loot_items)
        self.enemies = [e for e in self.enemies if e.alive or e.is_dummy]
        self.projectiles = [p for p in self.projectiles if p.alive]

        for item in self.loot_items:
            if item.update(dt, self.player):
                apply_loot_pickup(item, self.player, self.combat, self.vfx, self.sound)
        self.loot_items = [it for it in self.loot_items if it.alive]

        if self.state == "COMBAT":
            if self.player.hp <= 0.0:
                self._save_run_records(victory=False)
                self.state = "GAME_OVER"
                return

            new_enemies, stage_won = self.stage_mgr.update(
                dt,
                self.enemies,
                killed_now=killed_now,
                player_pos=(self.player.x, self.player.y),
            )
            if new_enemies:
                self.enemies.extend(new_enemies)
                boss_new = next((e for e in new_enemies if e.is_boss), None)
                if boss_new is not None:
                    self.sound.play_music("boss")
                    self.story_director.trigger_boss_spawn(self.stage_mgr.stage_idx, boss_new.name)

            if self.combat.pending_blessing_triggers > 0:
                self.combat.pending_blessing_triggers -= 1
                self._unlock_next_formation()
                self.candidate_cards = roll_kill_blessings(3)
                self.sound.play("breakthrough")
                self.vfx.trigger_flash((255, 224, 120), alpha=110)
                self.state = "KILL_BLESSING_CHOICE"
                return

            if stage_won:
                cleared_idx = self.stage_mgr.stage_idx
                self._unlock_next_formation()
                self.sound.play("breakthrough")
                self.vfx.trigger_flash((255, 220, 120), alpha=105)
                # Tiến triển cốt truyện sống + Thưởng Linh Thạch + Mở Trang Bị / Ngoại Trang đặc trưng ải!
                self.profile.story_chapter = max(self.profile.story_chapter, min(5, cleared_idx + 1))
                self.profile.spirit_stones += 150 * max(1, cleared_idx)
                reward_notes: list[str] = [f"+{150 * max(1, cleared_idx)} Linh Thạch"]
                gear_id, skin_id = STAGE_CLEAR_GEAR_REWARDS.get(cleared_idx, ("", ""))
                if gear_id and gear_id in GEAR_MAP and gear_id not in self.profile.owned_gear:
                    self.profile.owned_gear.append(gear_id)
                    reward_notes.append(f"Mở {GEAR_MAP[gear_id].name}")
                if skin_id and skin_id in COSMETIC_MAP and skin_id not in self.profile.owned_cosmetics:
                    self.profile.owned_cosmetics.append(skin_id)
                    reward_notes.append(f"Ngoại trang {COSMETIC_MAP[skin_id].name}")
                self.story_director.trigger_stage_clear(cleared_idx, " • ".join(reward_notes))

                next_stage = cleared_idx + 1
                if next_stage >= len(STAGES):
                    self._save_run_records(victory=True)
                    self.state = "VICTORY"
                else:
                    self.player.heal(self.player.max_hp * 0.35)
                    self.profile.highest_stage = max(self.profile.highest_stage, next_stage)
                    self._save_run_records(victory=False)
                    self._enter_stage(next_stage)

    def _update_hub_town(self, dt: float, cam_snap: dict) -> None:
        kx, ky = self._keyboard_move_vector()
        mx = kx if abs(kx) > 0.02 or abs(ky) > 0.02 else cam_snap["move_x"]
        my = ky if abs(kx) > 0.02 or abs(ky) > 0.02 else cam_snap["move_y"]
        self.player.update(dt, mx, my, self.sprites, self.vfx, infinite_qi=True)
        for npc in self.npcs:
            npc.update(dt, self.player)
        self.vfx.update(dt, follow_pos=(self.player.x, self.player.y + 14.0))

    def _draw_hub_town(self, dt: float, time_sec: float, mouse_pos: tuple[int, int]) -> None:
        """Kết xuất Làng Thánh Đàn Thanh Vân — sảnh hội tụ 5 NPC cốt truyện, Cổng Xuất Sơn & thanh truy cập nhanh."""
        self.map_renderer.draw(self.screen, "dojo", dt, time_sec, (0, 0), cam_x=0.0, cam_y=0.0)
        self.vfx.draw_ground_layer(self.screen, (0, 0))

        # Cổng Ánh Sáng Xuất Sơn ở phía Bắc sân Thánh Đàn
        px, py = int(self.hub_portal_pos[0]), int(self.hub_portal_pos[1])
        pulse = 0.5 + 0.5 * math.sin(time_sec * 3.4)
        p_near = math.hypot(self.player.x - px, self.player.y - py) <= 135.0
        for r, col, w in (
            (int(58 + pulse * 8), TEXT_GOLD, 3),
            (44, TEXT_JADE, 2),
            (28, (214, 152, 255), 2),
        ):
            pygame.draw.circle(self.screen, col, (px, py), r, w)
        pygame.draw.circle(self.screen, (28, 48, 62), (px, py), 24)
        st_name = STAGES[self.main_menu.selected_stage].name
        portal_lbl = f"CỔNG XUẤT SƠN — ẢI {self.main_menu.selected_stage}: {st_name}"
        pw = max(290, self.fonts.tiny.size(portal_lbl)[0] + 24)
        pbox = pygame.Rect(px - pw // 2, py - 68, pw, 22)
        pygame.draw.rect(self.screen, (14, 18, 28), pbox, border_radius=6)
        pygame.draw.rect(self.screen, TEXT_GOLD if p_near else BORDER_JADE, pbox, 1, border_radius=6)
        draw_text_shadow(self.screen, portal_lbl, self.fonts.tiny, TEXT_GOLD, pbox.center, center=True)
        if p_near:
            draw_text_shadow(self.screen, "[F] hoặc [Enter] — Khởi hành xuất sơn!", self.fonts.tiny, TEXT_JADE, (px, py + 46), center=True)

        # Kết xuất Y-sort 5 NPC + Thiên Dực Kayle
        queue: list[tuple[float, int, object]] = []
        for npc in self.npcs:
            queue.append((npc.y + 22.0, 3, npc))
        queue.append((self.player.y + self.player.radius * 0.85, 2, self.player))
        queue.sort(key=lambda item: (item[0], item[1]))
        for _, kind, obj in queue:
            if kind == 3:
                obj.draw(self.screen, self.sprites, (0, 0), self.fonts, player_near=obj.can_interact(self.player))
            else:
                obj.draw(self.screen, self.sprites, (0, 0))

        self.vfx.draw_top_layer(self.screen, (0, 0))
        for npc in self.npcs:
            npc.draw_overlay(self.screen, (0, 0), self.fonts, player_near=npc.can_interact(self.player))

        # Thanh tiêu đề Cốt truyện Chương hiện tại & Linh Thạch phía trên
        ch_title, ch_desc = CHAPTER_TITLES.get(self.profile.story_chapter, CHAPTER_TITLES[1])
        hdr = pygame.Rect(16, 12, 470, 50)
        draw_panel(self.screen, hdr, border_rgb=BORDER_GOLD, border_w=2, radius=10, ornate=True, style="panel_obsidian")
        draw_text_shadow(self.screen, f"THÁNH ĐÀN THANH VÂN  •  {ch_title}", self.fonts.tiny, TEXT_GOLD, (hdr.x + 14, hdr.y + 8))
        draw_text_shadow(self.screen, ch_desc, self.fonts.tiny, TEXT_LIGHT, (hdr.x + 14, hdr.y + 27))

        stat_pill = pygame.Rect(SCREEN_WIDTH - 344, 12, 328, 50)
        draw_panel(self.screen, stat_pill, border_rgb=BORDER_JADE, border_w=2, radius=10, style="panel_obsidian")
        totals = compute_equipment_totals(self.profile.equipped_gear, self.profile.equipped_cosmetic)
        draw_text_shadow(
            self.screen,
            f"Linh Thạch: {self.profile.spirit_stones}   •   Kiếm: {self.player.max_swords_limit}   •   HP: {self.player.max_hp}",
            self.fonts.tiny,
            TEXT_GOLD,
            (stat_pill.x + 14, stat_pill.y + 9),
        )
        draw_text_shadow(
            self.screen,
            f"Ngoại trang: {totals.cosmetic.name} (+{int(round(totals.dmg_pct * 100))}% Công)",
            self.fonts.tiny,
            totals.cosmetic.aura_rgb,
            (stat_pill.x + 14, stat_pill.y + 28),
        )

        # Thanh nút truy cập nhanh ở đáy Thánh Đàn
        bar_y = SCREEN_HEIGHT - 56
        self.hub_quick_buttons.clear()
        specs = [
            ("equip", "Trang Bị [I]", 176, BORDER_GOLD),
            ("cosmetic", "Ngoại Trang", 162, (214, 128, 255)),
            ("codex", f"Bí Kíp ({len(self.profile.unlocked_formations)}/10) [B]", 206, BORDER_JADE),
            ("depart", f"Xuất Sơn Ải {self.main_menu.selected_stage} [Enter]", 246, (255, 134, 88)),
            ("menu", "Menu [Esc]", 136, TEXT_MUTED),
        ]
        total_w = sum(s[2] for s in specs) + 12 * (len(specs) - 1)
        bx = SCREEN_WIDTH // 2 - total_w // 2
        for bkey, blbl, bw, bacc in specs:
            rect = pygame.Rect(bx, bar_y, bw, 42)
            self.hub_quick_buttons[bkey] = rect
            draw_button(self.screen, rect, blbl, self.fonts.small_bold, mouse_pos, accent=bacc, active=(bkey == "depart"))
            bx += bw + 12

        if self.state == "HUB_TOWN":
            self.story_director.draw(self.screen, self.sprites, bottom_y=bar_y - 10)

    def run(self) -> None:
        start_t = time.monotonic()
        try:
            while self.running:
                dt = min(0.05, self.clock.tick(FPS) / 1000.0)
                time_sec = time.monotonic() - start_t
                mouse_pos = pygame.mouse.get_pos()

                cam_snap, queued_skills, loaded_skills, tpl_meta, rec_status = self._read_cam_snapshot()
                self._handle_events(cam_snap, loaded_skills)
                if not self.running:
                    break

                if self.state == "STORY_INTRO":
                    self.story_intro.update(dt)
                elif self.state == "EQUIPMENT":
                    self.equipment_view.update(dt)
                elif self.state == "HUB_TOWN":
                    self._update_hub_town(dt, cam_snap)
                    self.story_director.update(dt)
                elif self.state in ("DOJO", "COMBAT"):
                    self._update_gameplay(dt, time_sec, cam_snap, queued_skills)
                    self.story_director.update(dt)
                elif self.state == "ULTIMATE_CUTSCENE":
                    if self.cutscene.update(dt, self.sound):
                        self._finish_ultimate_cutscene()

                self.unlock_toast.update(dt)

                # Kết xuất khung hình
                if self.state in ("STORY_INTRO", "MAIN_MENU", "CODEX", "SETTINGS", "TANG_KINH_CAC", "EQUIPMENT"):
                    self.backdrop.draw(self.screen, dt, time_sec)
                    if self.state == "STORY_INTRO":
                        self.story_intro.draw(self.screen, self.sprites.portrait, mouse_pos, time_sec)
                    elif self.state == "EQUIPMENT":
                        self.equipment_view.draw(self.screen, self.profile, self.sprites, mouse_pos, time_sec)
                    elif self.state == "MAIN_MENU":
                        self.main_menu.draw(
                            self.screen,
                            self.sprites.portrait,
                            self.profile,
                            cam_snap["camera_available"],
                            len(loaded_skills),
                            mouse_pos,
                            time_sec,
                            dev_mode=self.dev_mode,
                            unseen_formations=self.unseen_formations,
                        )
                    elif self.state == "CODEX":
                        self.codex_view.draw(
                            self.screen,
                            loaded_skills,
                            mouse_pos,
                            unlocked_formations=self.profile.unlocked_formations,
                            dev_mode=self.dev_mode,
                        )
                    elif self.state == "SETTINGS":
                        self.settings_view.draw(self.screen, self.profile, mouse_pos, dev_mode=self.dev_mode)
                    elif self.state == "TANG_KINH_CAC":
                        self.tang_kinh_cac.draw(
                            self.screen,
                            cam_snap,
                            tpl_meta,
                            self.profile.dtw_threshold,
                            rec_status[0],
                            rec_status[1],
                            mouse_pos,
                        )
                elif self.state == "HUB_TOWN" or (self.state == "NPC_DIALOGUE" and self.play_mode == "HUB_TOWN"):
                    self._draw_hub_town(dt, time_sec, mouse_pos)
                    if self.state == "NPC_DIALOGUE" and self.active_npc is not None:
                        self.npc_dialogue.draw(self.screen, self.active_npc, self.sprites, mouse_pos, time_sec)
                else:
                    shake = self.vfx.get_shake_offset()
                    theme = self.stage_mgr.current_stage.theme
                    cam_x = 0.0 if theme == "dojo" else self.cam_x
                    cam_y = 0.0 if theme == "dojo" else self.cam_y
                    offset = (shake[0] - int(round(cam_x)), shake[1] - int(round(cam_y)))

                    self.map_renderer.draw(self.screen, theme, dt, time_sec, shake, cam_x=cam_x, cam_y=cam_y)
                    self.vfx.draw_ground_layer(self.screen, offset)
                    for item in self.loot_items:
                        item.draw(self.screen, self.sprites, offset)

                    visible_props = self.map_renderer.get_visible_props(theme, cam_x, cam_y)
                    render_queue: list[tuple[float, int, object]] = []
                    for prop in visible_props:
                        render_queue.append((prop.y, 0, prop))
                    for npc in self.npcs:
                        render_queue.append((npc.y + 22.0, 3, npc))
                    for enemy in self.enemies:
                        if enemy.alive:
                            render_queue.append((enemy.y + enemy.radius * 0.85, 1, enemy))
                    render_queue.append((self.player.y + self.player.radius * 0.85, 2, self.player))
                    render_queue.sort(key=lambda item: (item[0], item[1]))
                    for _, kind, obj in render_queue:
                        if kind == 0:
                            self.map_renderer.draw_prop(self.screen, obj, offset)
                        elif kind == 3:
                            obj.draw(self.screen, self.sprites, offset, self.fonts, player_near=obj.can_interact(self.player))
                        else:
                            obj.draw(self.screen, self.sprites, offset)

                    self.arsenal.draw(self.screen, self.player, self.sprites, offset)
                    for proj in self.projectiles:
                        proj.draw(self.screen, offset)

                    self.map_renderer.draw_weather_and_glows(self.screen, theme, dt, time_sec, visible_props, offset, shake)
                    self.vfx.draw_top_layer(self.screen, offset)
                    for npc in self.npcs:
                        npc.draw_overlay(self.screen, offset, self.fonts, player_near=npc.can_interact(self.player))
                    self.hud.draw(
                        self.screen,
                        self.player,
                        self.combat,
                        self.stage_mgr,
                        self.enemies,
                        cam_snap,
                        loaded_skills,
                        combo_tracker=self.combo_tracker,
                        auto_dodge=self.profile.auto_dodge,
                        dt=dt,
                        mouse_pos=mouse_pos,
                        sprites=self.sprites,
                        loot_items=self.loot_items,
                        unlocked_formations=self.profile.unlocked_formations,
                        dev_mode=self.dev_mode,
                        npcs=self.npcs,
                    )

                    if self.state == "DOJO":
                        self.dojo_overlay.draw(self.screen, self.combat, mouse_pos, ultimate_count=self.combo_tracker.completed_ultimates)
                    elif self.state == "COMBAT":
                        self.story_director.draw(self.screen, self.sprites)
                    elif self.state == "NPC_DIALOGUE" and self.active_npc is not None:
                        self.npc_dialogue.draw(self.screen, self.active_npc, self.sprites, mouse_pos, time_sec)
                    elif self.state == "ULTIMATE_CUTSCENE":
                        self.cutscene.draw(self.screen, self.sprites.portrait)
                    elif self.state in ("BREAKTHROUGH_CHOICE", "KILL_BLESSING_CHOICE"):
                        self.breakthrough_view.draw(
                            self.screen,
                            self.candidate_cards,
                            self.stage_mgr.current_stage.name,
                            mouse_pos,
                            kills=self.combat.session_kills,
                        )
                    elif self.state == "PAUSED":
                        self.modal.draw(
                            self.screen,
                            "paused",
                            f"Đang tại {self.stage_mgr.current_stage.name}",
                            f"Thanh tẩy: {self.combat.session_kills} quái  •  Liên kích cao nhất: {self.combat.best_combo}",
                            mouse_pos,
                        )
                    elif self.state == "VICTORY":
                        self.modal.draw(
                            self.screen,
                            "victory",
                            "Bạn đã quét sạch Huyết Ma Tế Đàn, bình định giang hồ!",
                            f"Tổng quái thanh tẩy: {self.profile.total_kills}  •  Kỷ lục liên kích: {self.profile.best_combo}",
                            mouse_pos,
                        )
                    elif self.state == "GAME_OVER":
                        self.modal.draw(
                            self.screen,
                            "gameover",
                            f"Gục ngã tại {self.stage_mgr.current_stage.name}",
                            f"Thanh tẩy: {self.combat.session_kills} quái  •  Liên kích: {self.combat.best_combo}",
                            mouse_pos,
                        )

                self.unlock_toast.draw(self.screen)
                pygame.display.flip()
        finally:
            self.sound.stop_music()
            self.worker.stop()
            pygame.quit()


def run() -> None:
    app = GameApp()
    app.run()
