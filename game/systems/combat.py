"""Hệ thống chiến đấu: thi triển kiếm quyết, hồi chiêu, va chạm, combo và phản đòn."""

from dataclasses import dataclass
import math
import random

from game.config import ARENA_BOTTOM, ARENA_LEFT, ARENA_RIGHT, ARENA_TOP, SWORD_BASE_DAMAGE
from game.entities.enemy import Enemy, EnemyProjectile
from game.entities.flying_sword import SwordArsenal
from game.entities.player import Player
from game.graphics.vfx import TRI_LIGHTNING_COLORS, VfxManager
from game.systems.combo_chains import UltimateComboSpec
from game.systems.skills import SKILL_MAP
from game.systems.sound import SoundManager


@dataclass(frozen=True)
class KillBlessingCard:
    """Thẻ hiệu ứng ban tặng ngẫu nhiên khi diệt mỗi 100 quái."""

    art_id: str
    title: str
    subtitle: str
    description: str
    accent: tuple[int, int, int]


KILL_BLESSINGS: list[KillBlessingCard] = [
    KillBlessingCard(
        art_id="dmg_up",
        title="Thánh Quang Trảm Kích",
        subtitle="+25% Sát Thương Toàn Bộ",
        description="Tăng 25% sát thương vĩnh viễn cho mọi Phi Kiếm và Tuyệt Kỹ.",
        accent=(255, 198, 86),
    ),
    KillBlessingCard(
        art_id="speed_up",
        title="Lăng Ba Vỗ Cánh",
        subtitle="+20% Tốc Độ Di Chuyển",
        description="Tăng 20% tốc độ bay lướt vĩnh viễn giúp né đòn & truy kích linh hoạt.",
        accent=(92, 232, 225),
    ),
    KillBlessingCard(
        art_id="max_swords_up",
        title="Thiên Kiếm Triệu Hồi",
        subtitle="+1 Kiếm Gọi Tối Đa",
        description="Tăng thêm 1 thanh Phi Kiếm gọi tối đa (lên tới 8 thanh cùng bay lượn).",
        accent=(196, 118, 255),
    ),
    KillBlessingCard(
        art_id="kiem_tran_cd_down",
        title="Tụ Trận Tốc Pháp",
        subtitle="Giảm 1s CD Kiếm Trận",
        description="Giảm vĩnh viễn 1.0 giây hồi chiêu Vạn Kiếm Quy Tông (tối thiểu 2.0s).",
        accent=(125, 195, 255),
    ),
    KillBlessingCard(
        art_id="immortal_shield",
        title="Bất Tử Hộ Mệnh",
        subtitle="Bất Tử 1 Lần",
        description="Nhận 1 lần miễn tử: đỡ đòn chí mạng, giữ 50% HP và bất tử 2.6s.",
        accent=(255, 128, 152),
    ),
]


def roll_kill_blessings(count: int = 3) -> list[KillBlessingCard]:
    return random.sample(KILL_BLESSINGS, min(count, len(KILL_BLESSINGS)))


def apply_kill_blessing(
    blessing_id: str,
    player: Player,
    arsenal: SwordArsenal,
    vfx: VfxManager,
) -> str:
    label = ""
    if blessing_id == "dmg_up":
        player.bonus_damage_mult += 0.25
        label = "+25% SÁT THƯƠNG!"
    elif blessing_id == "speed_up":
        player.bonus_speed_mult += 0.20
        label = "+20% TỐC ĐỘ BAY!"
    elif blessing_id == "max_swords_up":
        player.max_swords_limit = min(12, player.max_swords_limit + 1)
        arsenal.ensure_sword_count(player.max_swords_limit, player)
        label = f"KIẾM TỐI ĐA: {len(arsenal.swords)}!"
    elif blessing_id == "kiem_tran_cd_down":
        player.kiem_tran_cd_reduction = min(8.0, player.kiem_tran_cd_reduction + 1.0)
        label = "-1s CD KIẾM TRẬN!"
    elif blessing_id == "immortal_shield":
        player.immortal_charges += 1
        label = f"BẤT TỬ x{player.immortal_charges}!"
    if label:
        vfx.spawn_ring(player.x, player.y - 12, 16.0, 150.0, (255, 224, 120), duration=0.45, width=5)
        vfx.spawn_tri_color_burst(player.x, player.y - 12, count=24, speed=230.0)
        vfx.spawn_text(player.x, player.y - 54, label, (255, 226, 118), big=True)
    return label


class CombatSystem:
    """Điều phối kỹ năng, sát thương, combo và va chạm trong trận."""

    def __init__(self) -> None:
        self.cooldowns: dict[str, float] = {k: 0.0 for k in SKILL_MAP}
        self.formation_cooldowns: dict[str, float] = {}
        self.formation_cooldown_sec: float = 150.0
        self.combo_count: int = 0
        self.combo_timer: float = 0.0
        self.session_kills: int = 0
        self.best_combo: int = 0
        self.next_blessing_kills: int = 100
        self.pending_blessing_triggers: int = 0

        # Thống kê riêng cho màn luyện tập Võ Quán
        self.dojo_moved_dist: float = 0.0
        self.dojo_summoned: bool = False
        self.dojo_slashed_count: int = 0
        self.dojo_dummy_hits: int = 0
        self.dojo_skill_tested: bool = False

    def reset_for_run(self) -> None:
        self.cooldowns = {k: 0.0 for k in SKILL_MAP}
        self.formation_cooldowns.clear()
        self.combo_count = 0
        self.combo_timer = 0.0
        self.session_kills = 0
        self.best_combo = 0
        self.next_blessing_kills = 100
        self.pending_blessing_triggers = 0

    def reset_dojo_progress(self) -> None:
        self.dojo_moved_dist = 0.0
        self.dojo_summoned = False
        self.dojo_slashed_count = 0
        self.dojo_dummy_hits = 0
        self.dojo_skill_tested = False

    def remaining_cooldown(self, skill_id: str) -> float:
        return max(0.0, self.cooldowns.get(skill_id, 0.0))

    def remaining_formation_cooldown(self, combo_id: str) -> float:
        return max(0.0, self.formation_cooldowns.get(combo_id, 0.0))

    def _compute_sword_damage(self, player: Player, mult: float = 1.0) -> tuple[float, bool]:
        base = SWORD_BASE_DAMAGE * player.cultivation.current_realm.damage_mult * player.bonus_damage_mult * mult
        if player.cultivation.has_art("thien_cuong"):
            base *= 1.18
        crit_chance = 0.14 + (0.20 if player.cultivation.has_art("thanh_lien") else 0.0)
        is_crit = random.random() < crit_chance
        if is_crit:
            base *= 1.65
        return base, is_crit

    def try_cast_skill(
        self,
        skill_id: str,
        player: Player,
        arsenal: SwordArsenal,
        enemies: list[Enemy],
        vfx: VfxManager,
        sound: SoundManager,
        infinite_qi: bool = False,
    ) -> tuple[bool, str]:
        spec = SKILL_MAP.get(skill_id)
        if spec is None:
            return False, ""

        if self.remaining_cooldown(skill_id) > 0.0:
            return False, f"{spec.display_name} đang hồi chiêu"

        if skill_id != "goi_kiem" and not player.swords_summoned:
            vfx.spawn_text(player.x, player.y - 38, "Hãy Gọi Kiếm (G) trước!", (255, 210, 95))
            return False, "Chưa triệu hồi phi kiếm"

        if not infinite_qi and player.qi < spec.qi_cost:
            vfx.spawn_text(player.x, player.y - 36, "Thiếu Linh Lực!", (130, 200, 255))
            return False, "Thiếu Linh Lực"

        if not infinite_qi:
            player.qi -= spec.qi_cost
        base_cd = spec.cooldown
        if skill_id == "kiem_tran":
            base_cd = max(2.0, base_cd - player.kiem_tran_cd_reduction)
        self.cooldowns[skill_id] = base_cd * player.cooldown_scale

        if skill_id == "goi_kiem":
            target_cnt = max(4, player.max_swords_limit)
            arsenal.ensure_sword_count(target_cnt, player)
            arsenal.summon_all(player, vfx)
            sound.play("summon")
            vfx.spawn_text(player.x, player.y - 40, "TRIỆU HỒI PHI KIẾM!", spec.accent, big=True)
            self.dojo_summoned = True
            return True, spec.display_name

        if skill_id == "vay_kiem_don":
            pierce = player.cultivation.has_art("thanh_lien")
            launched = arsenal.launch_multi_strike(player, enemies, pierce=pierce)
            if launched:
                sound.play("slash")
                for idx_s, sw in enumerate(launched):
                    launch_ang = -math.radians(sw.angle_deg)
                    vfx.spawn_slash(sw.x, sw.y, launch_ang, (255, 224, 118), radius=48.0, thickness=10)
                    if idx_s < 5:
                        vfx.spawn_ring(sw.x, sw.y, 8.0, 52.0, (255, 224, 118), duration=0.22, width=4)
                        vfx.spawn_slash(sw.x, sw.y, launch_ang + 0.25, (196, 128, 255), radius=34.0, thickness=6)
                        vfx.spawn_tri_color_burst(sw.x, sw.y, count=8, speed=185.0)
                self.dojo_slashed_count += 1
                return True, spec.display_name
            return False, ""

        if skill_id == "kiem_tran":
            living = [e for e in enemies if e.alive]
            if living:
                anchor = min(living, key=lambda e: (e.x - player.x) ** 2 + (e.y - player.y) ** 2)
                tx, ty = anchor.x, anchor.y
            else:
                tx = player.x + (160.0 if player.facing_right else -160.0)
                ty = player.y

            radius = 212.0
            vfx.spawn_bagua(tx, ty, radius=radius, color=spec.accent)
            vfx.spawn_pillar(tx, ty + 16, spec.accent, width=54.0, height=400.0, duration=0.48)
            vfx.spawn_ring(tx, ty, 18.0, radius + 36.0, spec.accent, duration=0.46, width=7)
            vfx.spawn_ring(tx, ty, 10.0, radius * 0.74, (255, 224, 130), duration=0.38, width=4)
            # 24 thanh kiếm giáng theo vòng xoáy hội tụ vào tâm trận pháp
            for idx in range(24):
                frac = idx / 24.0
                ang = idx * 0.92
                r = radius * (0.90 - 0.65 * (frac ** 1.15)) if idx < 22 else random.uniform(0.0, 26.0)
                col = spec.accent if idx % 3 != 0 else (255, 222, 112)
                vfx.spawn_rain_sword(
                    tx + math.cos(ang) * r,
                    ty + math.sin(ang) * r * 0.78,
                    col,
                    delay=idx * 0.022,
                )
            vfx.trigger_shake(0.32, 10.5)
            vfx.trigger_flash((175, 130, 255), alpha=80)
            vfx.trigger_hitstop(0.036)
            sound.play("rain")
            vfx.spawn_text(tx, ty - 62, "VẠN KIẾM QUY TÔNG!", spec.accent, big=True)

            mult = 2.10 * (1.35 if player.cultivation.has_art("van_phap") else 1.0)
            for enemy in living:
                if math.hypot(enemy.x - tx, enemy.y - ty) <= radius + enemy.radius:
                    dmg, is_crit = self._compute_sword_damage(player, mult=mult)
                    dx, dy = enemy.x - tx, enemy.y - ty
                    d = max(1e-5, math.hypot(dx, dy))
                    killed = enemy.take_damage(dmg, dx / d, dy / d, vfx, is_crit=is_crit)
                    self._register_hit(player, enemy, killed, vfx)
            self.dojo_skill_tested = True
            return True, spec.display_name

        if skill_id == "ho_the":
            player.guard_max_duration = 3.6
            player.guard_timer = 3.6
            player.guard_flash_timer = 0.24
            sound.play("shield")
            vfx.spawn_ring(player.x, player.y - 14, 16.0, 108.0, (255, 224, 128), duration=0.36, width=5)
            vfx.spawn_ring(player.x, player.y - 14, 10.0, 78.0, (196, 138, 255), duration=0.28, width=3)
            vfx.spawn_tri_color_burst(player.x, player.y - 14, count=20, speed=195.0)
            vfx.trigger_shake(0.12, 4.5)
            vfx.spawn_text(player.x, player.y - 52, "HỘ THỂ THUẪN!", (255, 224, 128), big=True)
            # Đẩy lùi & sát thương nhẹ quái xung quanh ngay khi bật thuẫn
            for enemy in enemies:
                if enemy.alive and not enemy.is_dummy and math.hypot(enemy.x - player.x, enemy.y - player.y) <= 125.0:
                    dx, dy = enemy.x - player.x, enemy.y - player.y
                    d = max(1e-5, math.hypot(dx, dy))
                    dmg, is_crit = self._compute_sword_damage(player, mult=0.75)
                    killed = enemy.take_damage(dmg, (dx / d) * 1.8, (dy / d) * 1.8, vfx, is_crit=is_crit)
                    self._register_hit(player, enemy, killed, vfx)
            self.dojo_skill_tested = True
            return True, spec.display_name

        return False, ""

    def execute_ultimate_payload(
        self,
        combo: UltimateComboSpec,
        player: Player,
        enemies: list[Enemy],
        projectiles: list[EnemyProjectile],
        vfx: VfxManager,
        sound: SoundManager,
        skip_banner_and_voice: bool = False,
    ) -> None:
        """Thi triển đòn hủy diệt quanh người chơi (hỗ trợ bản đồ vô hạn)."""
        cx = player.x
        cy = player.y
        living = [e for e in enemies if e.alive]

        if not combo.has_cutscene and combo.floor_style:
            if vfx.floor_formations:
                active_rem = max(ff.life for ff in vfx.floor_formations)
                vfx.spawn_text(player.x, player.y - 54, f"Đang duy trì Đại Trận (còn {int(math.ceil(active_rem))}s)!", (255, 214, 128))
                sound.play("click")
                return
            rem_cd = self.remaining_formation_cooldown(combo.combo_id)
            if rem_cd > 0.0:
                vfx.spawn_text(player.x, player.y - 54, f"{combo.title}: hồi {int(math.ceil(rem_cd))}s!", (242, 168, 128))
                sound.play("click")
                return
            vfx.trigger_shake(0.32, 10.0)
            vfx.trigger_flash(combo.accent, alpha=145)
            vfx.spawn_text(player.x, player.y - 68, f"{combo.title}!", combo.accent, big=True)
            self.formation_cooldowns[combo.combo_id] = self.formation_cooldown_sec
            self._cast_floor_formation(
                combo,
                player,
                living,
                projectiles,
                vfx,
                sound,
                skip_banner_and_voice=skip_banner_and_voice,
            )
            return

        vfx.trigger_shake(0.32, 10.0)
        if combo.combo_id != "nhat_kiem_doat_thien_dia":
            vfx.trigger_flash(combo.accent, alpha=145)
        vfx.spawn_text(player.x, player.y - 68, f"{combo.title}!", combo.accent, big=True)
        sound.play("rain")

        if combo.combo_id == "nhat_kiem_doat_thien_dia":
            # Xong hoạt ảnh: trước tiên phóng đoạn Đại Kiếm tím từ trời lao thẳng xuống cắm vào map, chạm đất mới nổ chớp & sét tam sắc toàn sân!
            purple = (192, 112, 255)
            vfx.spawn_planted_sword(cx, cy + 36, color=purple, damage_mult=1.55, pulses=6)
            vfx.spawn_bagua(cx, cy + 36, radius=210.0, color=purple)
            sound.play("ultimate_impact")
            for p in projectiles:
                p.alive = False

        for enemy in living:
            dmg, is_crit = self._compute_sword_damage(player, mult=combo.damage_mult)
            dx, dy = enemy.x - player.x, enemy.y - player.y
            d = max(1e-5, math.hypot(dx, dy))
            killed = enemy.take_damage(dmg, dx / d, dy / d, vfx, is_crit=is_crit)
            self._register_hit(player, enemy, killed, vfx)

    def _cast_floor_formation(
        self,
        combo: UltimateComboSpec,
        player: Player,
        living: list[Enemy],
        projectiles: list[EnemyProjectile],
        vfx: VfxManager,
        sound: SoundManager,
        skip_banner_and_voice: bool = False,
    ) -> None:
        """Thi triển 10 Đại Kiếm Trận Sàn (không cutscene): quy mô lớn 430–520px, tồn tại 20–26s, hiệu ứng 2 tầng & xung lực toàn diện."""
        cx, cy = player.x, player.y + 14.0
        style = combo.floor_style
        # Cấu hình bán kính, thời lượng (>= 20s), tốc độ xoay, nhịp xung & màu phụ riêng cho từng Đại Kiếm Trận
        cfg: dict[str, tuple[float, float, float, float, tuple[int, int, int]]] = {
            "taiji": (430.0, 22.0, 0.72, 0.85, (168, 132, 255)),
            "phoenix": (450.0, 20.5, 0.96, 0.78, (255, 214, 86)),
            "frost": (460.0, 23.0, -0.58, 0.85, (186, 248, 255)),
            "big_dipper": (470.0, 22.0, 0.48, 0.84, (255, 236, 146)),
            "dragon": (455.0, 22.5, 1.28, 0.78, (156, 255, 220)),
            "tiger": (445.0, 20.0, -1.18, 0.72, (188, 218, 255)),
            "vajra": (440.0, 25.0, 0.56, 0.88, (255, 244, 186)),
            "blood": (460.0, 21.0, -0.90, 0.78, (255, 136, 118)),
            "galaxy": (495.0, 24.0, 1.38, 0.80, (96, 214, 255)),
            "nine_palaces": (520.0, 26.0, 0.45, 0.82, (92, 238, 212)),
        }
        radius, dur, rot_spd, pulse_iv, sec_col = cfg.get(style, (450.0, 22.0, 0.75, 0.85, (255, 224, 124)))
        radius = max(radius, combo.radius)
        dur = max(20.0, dur, combo.duration_sec)

        vfx.trigger_shake(0.32, 10.5)
        vfx.trigger_flash(combo.accent, alpha=92)
        if not skip_banner_and_voice:
            vfx.spawn_formation_hanzi_banner(combo)
        vfx.spawn_floor_shadow(
            cx,
            cy,
            radius=int(radius * 0.94),
            color=combo.accent,
            style="lotus",
            duration=dur + 1.0,
            follow_player=True,
        )
        # Cột thiên quang triệu hồi giáng thẳng vào tâm người chơi lúc mở trận
        vfx.spawn_pillar(cx, cy + 10.0, combo.accent, width=72.0, height=540.0, duration=0.58)
        vfx.spawn_pillar(cx, cy + 10.0, sec_col, width=34.0, height=440.0, duration=0.46)
        vfx.spawn_floor_formation(
            cx,
            cy,
            style=style,
            radius=radius,
            color=combo.accent,
            secondary_color=sec_col,
            duration=dur,
            damage_mult=max(0.72, combo.damage_mult * 0.28),
            rot_speed=rot_spd,
            pulse_interval=pulse_iv,
        )
        # 3 lớp sóng khai trận đồng tâm + nổ tinh quang 2 sắc
        vfx.spawn_ring(cx, cy, 22.0, radius * 1.18, combo.accent, duration=0.58, width=8)
        vfx.spawn_ring(cx, cy, 16.0, radius * 0.86, sec_col, duration=0.48, width=5)
        vfx.spawn_ring(cx, cy, 10.0, radius * 0.54, (255, 250, 236), duration=0.38, width=3)
        vfx.spawn_burst(cx, cy, combo.accent, count=42, speed=320.0)
        vfx.spawn_burst(cx, cy, sec_col, count=24, speed=230.0)
        sound.play_formation_cast(style, combo_id=combo.combo_id, play_voice=(not skip_banner_and_voice))
        sound.play("ultimate_impact")

        # Hiệu ứng khai trận hùng tráng đặc trưng từng Đại Kiếm Trận
        if style == "taiji":
            player.heal(player.max_hp * 0.25)
            player.guard_timer = max(player.guard_timer, 5.5)
            for i in range(8):
                ang = i * math.pi / 4
                vfx.spawn_lightning_bolt(cx, cy, cx + math.cos(ang) * radius * 0.92, cy + math.sin(ang) * radius * 0.92, color=combo.accent, width=7, duration=0.30, secondary_color=sec_col)
            for p in projectiles:
                p.alive = False
        elif style == "vajra":
            player.heal(player.max_hp * 0.30)
            player.guard_timer = max(player.guard_timer, 6.0)
            for i in range(8):
                ang = i * math.pi / 4
                vfx.spawn_pillar(cx + math.cos(ang) * radius * 0.72, cy + math.sin(ang) * radius * 0.72, combo.accent, width=36.0, height=340.0, duration=0.50)
            for p in projectiles:
                p.alive = False
        elif style == "phoenix":
            for i in range(5):
                a = -math.pi / 2 + i * math.tau / 5
                px = cx + math.cos(a) * radius * 0.66
                py = cy + math.sin(a) * radius * 0.66
                vfx.spawn_pillar(px, py, combo.accent, width=48.0, height=360.0, duration=0.54)
                vfx.spawn_ring(px, py, 10.0, 140.0, sec_col, duration=0.40, width=4)
        elif style == "frost":
            for i in range(6):
                a = i * math.pi / 3
                px = cx + math.cos(a) * radius * 0.74
                py = cy + math.sin(a) * radius * 0.74
                vfx.spawn_pillar(px, py, sec_col, width=36.0, height=320.0, duration=0.48)
                vfx.spawn_lightning_bolt(cx, cy, px, py, color=combo.accent, width=7, duration=0.28, secondary_color=sec_col)
        elif style == "big_dipper":
            dipper_rel = [
                (-0.68, -0.26), (-0.42, -0.34), (-0.16, -0.18),
                (0.08, -0.02), (0.44, -0.16), (0.58, 0.24), (0.18, 0.32),
            ]
            star_pts = [(cx + dx * radius * 0.84, cy + dy * radius * 0.84) for dx, dy in dipper_rel]
            for px, py in star_pts:
                vfx.spawn_pillar(px, py, sec_col, width=38.0, height=380.0, duration=0.52)
            for p1, p2 in zip(star_pts, star_pts[1:]):
                vfx.spawn_lightning_bolt(p1[0], p1[1], p2[0], p2[1], color=combo.accent, width=8, duration=0.34, secondary_color=sec_col)
        elif style == "dragon":
            for i in range(6):
                a = i * math.pi / 3
                vfx.spawn_slash(cx + math.cos(a) * 120.0, cy + math.sin(a) * 120.0, a + 0.6, combo.accent, radius=88.0, thickness=10)
        elif style == "tiger":
            for i in range(8):
                a = i * math.pi / 4
                vfx.spawn_slash(cx + math.cos(a) * 145.0, cy + math.sin(a) * 145.0, a, combo.accent, radius=96.0, thickness=10)
        elif style == "blood":
            for i in range(8):
                a = i * math.pi / 4
                px = cx + math.cos(a) * radius * 0.70
                py = cy + math.sin(a) * radius * 0.70
                vfx.spawn_pillar(px, py, combo.accent, width=34.0, height=310.0, duration=0.46)
                vfx.spawn_slash(px, py, a + math.pi, combo.accent, radius=74.0, thickness=8)
        elif style == "galaxy":
            for i in range(6):
                a = i * math.pi / 3
                vfx.spawn_lightning_bolt(cx + math.cos(a) * radius * 0.92, cy + math.sin(a) * radius * 0.92, cx, cy, color=combo.accent, width=9, duration=0.34, secondary_color=sec_col)
        elif style == "nine_palaces":
            side = radius * 1.10
            cell = side / 3.0
            left, top = cx - side * 0.5, cy - side * 0.5
            for idx in range(36):
                gx = idx % 3
                gy = (idx // 3) % 3
                rx = left + (gx + 0.5) * cell + random.uniform(-36.0, 36.0)
                ry = top + (gy + 0.5) * cell + random.uniform(-28.0, 28.0)
                vfx.spawn_rain_sword(rx, ry, combo.accent if idx % 2 == 0 else sec_col, delay=(idx % 9) * 0.035)

        # Khai trận: mọc ngay vòng trụ/gai/lốc/kiếm bia quanh trận + phóng loạt đạn linh khí mở màn!
        open_erupt_n = 9 if style == "nine_palaces" else (7 if style == "big_dipper" else 8)
        for idx_e in range(open_erupt_n):
            ang = idx_e * (math.tau / open_erupt_n) + random.uniform(-0.10, 0.10)
            dist = radius * random.uniform(0.46, 0.80)
            vfx.spawn_formation_eruption(
                cx + math.cos(ang) * dist,
                cy + math.sin(ang) * dist * 0.84,
                style=style,
                color=combo.accent,
                secondary_color=sec_col,
                height=random.uniform(118.0, 158.0),
                duration=random.uniform(2.4, 3.2),
            )
        self._emit_formation_volley(
            cx,
            cy,
            radius,
            style,
            combo.accent,
            sec_col,
            max(0.65, combo.damage_mult * 0.20),
            living,
            vfx,
            count_override=10,
        )

        # Sát thương khai trận cực mạnh lên toàn bộ quái trong Đại Kiếm Trận
        hit_r = radius * 1.18
        blood_hits = 0
        for enemy in living:
            dx, dy = enemy.x - cx, enemy.y - cy
            d = math.hypot(dx, dy)
            if d > hit_r + enemy.radius:
                continue
            dmg, is_crit = self._compute_sword_damage(player, mult=combo.damage_mult * 0.68)
            if style == "tiger" and not is_crit:
                dmg *= 1.5
                is_crit = True
            d_safe = max(1e-5, d)
            push_dir = -0.85 if style in ("dragon", "galaxy") else (1.35 if style == "vajra" else 1.0)
            killed = enemy.take_damage(dmg, (dx / d_safe) * push_dir, (dy / d_safe) * push_dir, vfx, is_crit=is_crit)
            if style == "frost":
                enemy.chill_timer = max(enemy.chill_timer, 3.2)
                enemy.knock_vx *= 0.30
                enemy.knock_vy *= 0.30
            elif style == "blood":
                blood_hits += 1
                vfx.spawn_slash(enemy.x, enemy.y, random.uniform(0.0, math.tau), combo.accent, radius=58.0, thickness=8)
            elif style == "tiger":
                vfx.spawn_slash(enemy.x, enemy.y, random.uniform(0.0, math.tau), combo.accent, radius=68.0, thickness=9)
            self._register_hit(player, enemy, killed, vfx)
        if style == "blood" and blood_hits > 0:
            player.heal(player.max_hp * min(0.24, 0.035 * blood_hits))

    def _emit_formation_volley(
        self,
        fx: float,
        fy: float,
        frad: float,
        fstyle: str,
        fcol: tuple[int, int, int],
        fsec: tuple[int, int, int],
        fmult: float,
        enemies: list[Enemy],
        vfx: VfxManager,
        count_override: int | None = None,
    ) -> None:
        """Phóng loạt đạn linh khí / kiếm khí / băng tiễn / hỏa vũ / phi kiếm đặc trưng từ Đại Kiếm Trận."""
        # (số đạn/đợt, tốc độ, xuyên mục tiêu, độ truy kích, độ uốn cong, bán kính đạn)
        shot_cfg: dict[str, tuple[int, float, int, float, float, float]] = {
            "taiji": (2, 470.0, 2, 2.4, 1.35, 14.0),
            "phoenix": (3, 590.0, 1, 1.7, 0.0, 15.0),
            "frost": (3, 620.0, 2, 2.2, 0.0, 14.0),
            "big_dipper": (2, 660.0, 1, 3.2, 0.0, 14.0),
            "dragon": (2, 520.0, 4, 1.2, 0.65, 22.0),
            "tiger": (4, 760.0, 2, 1.4, 0.0, 13.0),
            "vajra": (2, 460.0, 3, 1.1, 0.0, 16.0),
            "blood": (3, 610.0, 1, 3.4, 0.0, 14.0),
            "galaxy": (3, 450.0, 2, 1.6, 1.75, 16.0),
            "nine_palaces": (4, 650.0, 2, 3.0, 0.0, 15.0),
        }
        cnt, spd, pierce, homing, curve, rad = shot_cfg.get(fstyle, (3, 560.0, 1, 2.0, 0.0, 14.0))
        if count_override is not None:
            cnt = count_override

        targets = [e for e in enemies if e.alive and math.hypot(e.x - fx, e.y - fy) <= frad * 1.55]
        base_ang = random.uniform(0.0, math.tau)
        for i in range(cnt):
            # Xuất phát từ điểm phù văn quanh lõi hoặc vành trận
            s_ang = base_ang + i * (math.tau / max(1, cnt))
            s_dist = frad * random.uniform(0.18, 0.62)
            sx = fx + math.cos(s_ang) * s_dist
            sy = fy + math.sin(s_ang) * s_dist * 0.85

            if targets and (i % 2 == 0 or count_override is None):
                tgt = targets[i % len(targets)]
                aim = math.atan2(tgt.y - sy, tgt.x - sx) + random.uniform(-0.14, 0.14)
            else:
                aim = s_ang

            c_sign = (1.0 if i % 2 == 0 else -1.0) * curve
            vfx.spawn_formation_projectile(
                sx,
                sy,
                math.cos(aim) * spd,
                math.sin(aim) * spd,
                style=fstyle,
                color=fcol,
                secondary_color=fsec,
                damage_mult=max(0.42, fmult * 0.72),
                radius=rad,
                life=1.95,
                pierce=pierce,
                homing=homing,
                curve=c_sign,
            )

    def _register_hit(self, player: Player, enemy: Enemy, killed: bool, vfx: VfxManager) -> None:
        self.combo_count += 1
        self.combo_timer = 3.0
        self.best_combo = max(self.best_combo, self.combo_count)
        if enemy.is_dummy:
            self.dojo_dummy_hits += 1
        if killed:
            self.session_kills += 1
            if not enemy.is_dummy:
                while self.session_kills >= self.next_blessing_kills:
                    self.next_blessing_kills += 100
                    self.pending_blessing_triggers += 1
            # Hồi nhẹ máu khi hạ Boss
            if enemy.is_boss:
                player.heal(player.max_hp * 0.25)

    def update(
        self,
        dt: float,
        time_sec: float,
        player: Player,
        arsenal: SwordArsenal,
        enemies: list[Enemy],
        projectiles: list[EnemyProjectile],
        vfx: VfxManager,
        sound: SoundManager,
    ) -> None:
        for k in list(self.cooldowns):
            if self.cooldowns[k] > 0.0:
                self.cooldowns[k] = max(0.0, self.cooldowns[k] - dt)
        for fk in list(self.formation_cooldowns):
            if self.formation_cooldowns[fk] > 0.0:
                self.formation_cooldowns[fk] = max(0.0, self.formation_cooldowns[fk] - dt)
        sound.update(dt, has_active_formation=bool(vfx.floor_formations))

        # Khóa toàn bộ Đại Kiếm Trận đang hoạt động đi theo người chơi (người luôn ở tâm trận)
        center_x, center_y = player.x, player.y + 14.0
        for ff in vfx.floor_formations:
            if ff.follow_player:
                ff.x = center_x
                ff.y = center_y
        for sh in vfx.floor_shadows:
            if sh.follow_player:
                sh.x = center_x
                sh.y = center_y

        if self.combo_timer > 0.0:
            self.combo_timer -= dt
            if self.combo_timer <= 0.0:
                self.combo_count = 0

        speed_mult = 1.22 if player.cultivation.has_art("thanh_lien") else 1.0
        sword_hits = arsenal.update(dt, time_sec, player, enemies, vfx, speed_mult=speed_mult)
        for sw, enemy in sword_hits:
            dmg, is_crit = self._compute_sword_damage(player, mult=1.0)
            cur_spd = max(1e-5, math.hypot(sw.vx, sw.vy))
            killed = enemy.take_damage(dmg, sw.vx / cur_spd, sw.vy / cur_spd, vfx, is_crit=is_crit)
            if is_crit or killed:
                vfx.trigger_hitstop(0.024)
            sound.play("hit")
            self._register_hit(player, enemy, killed, vfx)

        # Phát tiếng sấm & tia điện tách tách rõ nét sau khi cắm Đại Kiếm
        while vfx.pending_lightning_sfx:
            sound.play(vfx.pending_lightning_sfx.pop(0))

        # Xử lý các đợt sóng sét xanh dương – vàng – tím & sát thương toàn map tỏa ra từ Đại Kiếm cắm đất
        while vfx.pending_map_pulses:
            sx, sy, scol, pulse_mult = vfx.pending_map_pulses.pop(0)
            sound.play("lightning_arc")
            for idx, enemy in enumerate(enemies):
                if not enemy.alive:
                    continue
                dmg, is_crit = self._compute_sword_damage(player, mult=pulse_mult)
                dx, dy = enemy.x - sx, enemy.y - sy
                d = max(1e-5, math.hypot(dx, dy))
                killed = enemy.take_damage(dmg, dx / d, dy / d, vfx, is_crit=is_crit)
                b_col = TRI_LIGHTNING_COLORS[idx % len(TRI_LIGHTNING_COLORS)]
                b_sec = TRI_LIGHTNING_COLORS[(idx + 1) % len(TRI_LIGHTNING_COLORS)]
                vfx.spawn_lightning_bolt(sx, sy - 85, enemy.x, enemy.y, color=b_col, width=10, duration=0.28, secondary_color=b_sec)
                vfx.spawn_tri_color_burst(enemy.x, enemy.y, count=16, speed=235.0)
                self._register_hit(player, enemy, killed, vfx)

        # Xử lý xung nhịp nâng cấp của 10 Đại Kiếm Trận Sàn (luôn đi theo người chơi, tồn tại 20–26s)
        while vfx.pending_formation_pulses:
            fx, fy, frad, fstyle, fcol, fmult = vfx.pending_formation_pulses.pop(0)
            fx, fy = player.x, player.y + 14.0
            sound.play_formation_pulse(fstyle)
            in_domain = math.hypot(player.x - fx, player.y - fy) <= frad + 24.0
            if fstyle in ("taiji", "vajra"):
                for proj in projectiles:
                    if proj.alive and math.hypot(proj.x - fx, proj.y - fy) <= frad + 24.0:
                        proj.alive = False
                        vfx.spawn_burst(proj.x, proj.y, fcol, count=8, speed=150.0)
                if in_domain:
                    player.heal(player.max_hp * (0.022 if fstyle == "vajra" else 0.016))
                    player.guard_timer = max(player.guard_timer, 1.35)
            elif fstyle == "nine_palaces":
                side = frad * 1.10
                cell = side / 3.0
                left, top = fx - side * 0.5, fy - side * 0.5
                for idx in range(9):
                    gx, gy = idx % 3, idx // 3
                    rx = left + (gx + 0.5) * cell + random.uniform(-24.0, 24.0)
                    ry = top + (gy + 0.5) * cell + random.uniform(-20.0, 20.0)
                    vfx.spawn_rain_sword(rx, ry, fcol, delay=idx * 0.03)

            pulse_hits = 0
            for enemy in enemies:
                if not enemy.alive:
                    continue
                dx, dy = enemy.x - fx, enemy.y - fy
                d = math.hypot(dx, dy)
                if d > frad + enemy.radius:
                    continue
                dmg, is_crit = self._compute_sword_damage(player, mult=fmult)
                if fstyle == "tiger" and not is_crit:
                    dmg *= 1.5
                    is_crit = True
                d_safe = max(1e-5, d)
                if fstyle in ("dragon", "galaxy"):
                    pull = 0.28 if fstyle == "galaxy" else 0.18
                    enemy.x -= dx * pull
                    enemy.y -= dy * pull
                push_sign = -0.6 if fstyle in ("dragon", "galaxy") else (1.35 if fstyle == "vajra" else 1.0)
                killed = enemy.take_damage(dmg, (dx / d_safe) * push_sign, (dy / d_safe) * push_sign, vfx, is_crit=is_crit)
                if fstyle == "taiji" and pulse_hits < 4:
                    vfx.spawn_lightning_bolt(fx, fy, enemy.x, enemy.y, color=fcol, width=7, duration=0.22, secondary_color=(168, 132, 255))
                elif fstyle == "frost":
                    enemy.chill_timer = max(enemy.chill_timer, 2.6)
                    enemy.knock_vx *= 0.30
                    enemy.knock_vy *= 0.30
                    if pulse_hits < 3:
                        vfx.spawn_lightning_bolt(fx, fy, enemy.x, enemy.y, color=fcol, width=6, duration=0.20, secondary_color=(186, 248, 255))
                        vfx.spawn_ring(enemy.x, enemy.y, 8.0, 56.0, fcol, duration=0.28, width=3)
                elif fstyle == "phoenix" and pulse_hits < 3:
                    vfx.spawn_pillar(enemy.x, enemy.y + 8, fcol, width=36.0, height=260.0, duration=0.38)
                    vfx.spawn_burst(enemy.x, enemy.y, (255, 214, 86), count=10, speed=180.0)
                elif fstyle == "big_dipper" and pulse_hits < 4:
                    vfx.spawn_lightning_bolt(enemy.x, enemy.y - 290, enemy.x, enemy.y, color=fcol, width=8, duration=0.24, secondary_color=(255, 236, 146))
                    vfx.spawn_pillar(enemy.x, enemy.y + 6, (255, 236, 146), width=24.0, height=220.0, duration=0.30)
                elif fstyle == "dragon" and pulse_hits < 4:
                    vfx.spawn_slash(enemy.x, enemy.y, random.uniform(0.0, math.tau), fcol, radius=62.0, thickness=8)
                elif fstyle == "tiger" and pulse_hits < 6:
                    vfx.spawn_slash(enemy.x, enemy.y, random.uniform(0.0, math.tau), fcol, radius=62.0, thickness=8)
                elif fstyle == "blood" and pulse_hits < 4:
                    vfx.spawn_slash(enemy.x, enemy.y, random.uniform(0.0, math.tau), fcol, radius=56.0, thickness=7)
                elif fstyle == "galaxy" and pulse_hits < 4:
                    vfx.spawn_lightning_bolt(fx, fy, enemy.x, enemy.y, color=fcol, width=8, duration=0.24, secondary_color=(96, 214, 255))
                    vfx.spawn_burst(enemy.x, enemy.y, (96, 214, 255), count=10, speed=190.0)
                elif fstyle == "nine_palaces" and pulse_hits < 4:
                    vfx.spawn_lightning_bolt(fx, fy, enemy.x, enemy.y, color=fcol, width=7, duration=0.22, secondary_color=(92, 238, 212))
                if pulse_hits < 2:
                    # Mọc gai/trụ/lốc/kiếm bia vọt lên ngay dưới chân quái đang đứng trong trận!
                    vfx.spawn_formation_eruption(
                        enemy.x + random.uniform(-16.0, 16.0),
                        enemy.y + 10.0,
                        style=fstyle,
                        color=fcol,
                        secondary_color=(255, 246, 214),
                        height=random.uniform(98.0, 134.0),
                        duration=1.85,
                    )
                pulse_hits += 1
                self._register_hit(player, enemy, killed, vfx)
            if fstyle == "blood" and pulse_hits > 0:
                player.heal(player.max_hp * min(0.12, 0.025 * pulse_hits))

        # Phóng loạt đạn linh khí liên tục từ các Đại Kiếm Trận đang hoạt động (theo tâm người chơi)
        while vfx.pending_formation_shots:
            fx, fy, frad, fstyle, fcol, fsec, fmult = vfx.pending_formation_shots.pop(0)
            self._emit_formation_volley(player.x, player.y + 14.0, frad, fstyle, fcol, fsec, fmult, enemies, vfx)

        # Truy kích mục tiêu & va chạm gây sát thương thật cho đạn linh khí của Đại Kiếm Trận
        living_now = [e for e in enemies if e.alive]
        for fp in vfx.formation_projectiles:
            if fp.life <= 0.0 or fp.pierce <= 0:
                continue
            # Kim Cương / Thái Cực linh châu triệt tiêu đạn quái trên đường bay
            if fp.style in ("vajra", "taiji"):
                for eproj in projectiles:
                    if eproj.alive and math.hypot(eproj.x - fp.x, eproj.y - fp.y) <= fp.radius + eproj.radius + 10.0:
                        eproj.alive = False
                        vfx.spawn_burst(eproj.x, eproj.y, fp.color, count=5, speed=110.0)
            # Điều hướng truy kích mượt về quái gần nhất
            if fp.homing > 0.0 and living_now:
                best_e = None
                best_d = 460.0
                for e in living_now:
                    if id(e) in fp.hit_ids:
                        continue
                    ed = math.hypot(e.x - fp.x, e.y - fp.y)
                    if ed < best_d:
                        best_d = ed
                        best_e = e
                if best_e is not None and best_d > 1e-4:
                    spd = max(120.0, math.hypot(fp.vx, fp.vy))
                    tx = (best_e.x - fp.x) / best_d
                    ty = (best_e.y - fp.y) / best_d
                    blend = min(1.0, fp.homing * dt)
                    nvx = (fp.vx / spd) * (1.0 - blend) + tx * blend
                    nvy = (fp.vy / spd) * (1.0 - blend) + ty * blend
                    nlen = max(1e-5, math.hypot(nvx, nvy))
                    fp.vx = (nvx / nlen) * spd
                    fp.vy = (nvy / nlen) * spd
            # Va chạm trúng quái
            for e in living_now:
                if not e.alive or id(e) in fp.hit_ids:
                    continue
                if math.hypot(e.x - fp.x, e.y - fp.y) <= fp.radius + e.radius:
                    fp.hit_ids.append(id(e))
                    fp.pierce -= 1
                    dmg, is_crit = self._compute_sword_damage(player, mult=fp.damage_mult)
                    if fp.style == "tiger" and not is_crit:
                        dmg *= 1.5
                        is_crit = True
                    spd = max(1e-5, math.hypot(fp.vx, fp.vy))
                    killed = e.take_damage(dmg, fp.vx / spd, fp.vy / spd, vfx, is_crit=is_crit)
                    vfx.spawn_burst(fp.x, fp.y, fp.color, count=10, speed=185.0)
                    vfx.spawn_ring(fp.x, fp.y, 5.0, 44.0, fp.secondary_color, duration=0.22, width=2)
                    if fp.style == "frost":
                        e.chill_timer = max(e.chill_timer, 2.0)
                    elif fp.style in ("phoenix", "galaxy"):
                        vfx.spawn_ring(fp.x, fp.y, 6.0, 62.0, fp.secondary_color, duration=0.26, width=3)
                    elif fp.style == "blood":
                        player.heal(player.max_hp * 0.015)
                    self._register_hit(player, e, killed, vfx)
                    if fp.pierce <= 0:
                        break

        # Hộ thể kiếm thuẫn chém quái áp sát & triệt tiêu đạn
        if player.guard_timer > 0.0:
            for proj in projectiles:
                if proj.alive and math.hypot(proj.x - player.x, proj.y - player.y) <= 78.0:
                    proj.alive = False
                    player.guard_flash_timer = 0.22
                    vfx.spawn_ring(proj.x, proj.y, 6.0, 44.0, (255, 226, 128), duration=0.22, width=3)
                    vfx.spawn_burst(proj.x, proj.y, (255, 226, 128), count=7, speed=130.0)

            for enemy in enemies:
                if not enemy.alive or id(enemy) in player.guard_hit_cooldown:
                    continue
                if math.hypot(enemy.x - player.x, enemy.y - player.y) <= (74.0 + enemy.radius):
                    player.guard_hit_cooldown[id(enemy)] = 0.42
                    player.guard_flash_timer = 0.20
                    dmg, is_crit = self._compute_sword_damage(player, mult=0.65)
                    dx, dy = enemy.x - player.x, enemy.y - player.y
                    d = max(1e-5, math.hypot(dx, dy))
                    killed = enemy.take_damage(dmg, dx / d, dy / d, vfx, is_crit=is_crit)
                    sound.play("hit")
                    self._register_hit(player, enemy, killed, vfx)

        # Đạn quái chạm người chơi
        for proj in projectiles:
            if not proj.alive:
                continue
            if math.hypot(proj.x - player.x, proj.y - player.y) <= (proj.radius + player.radius):
                proj.alive = False
                if player.take_damage(proj.damage, vfx):
                    sound.play("hurt")

        # Va chạm thân quái -> người chơi
        for enemy in enemies:
            if not enemy.alive or enemy.is_dummy:
                continue
            if math.hypot(enemy.x - player.x, enemy.y - player.y) <= (enemy.radius + player.radius - 2):
                dmg = enemy.damage * (1.25 if enemy.boss_dash_timer > 0 else 1.0)
                if player.take_damage(dmg, vfx):
                    sound.play("hurt")
