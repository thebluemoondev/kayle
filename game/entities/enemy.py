"""Quái vật, Mộc Nhân luyện tập, Đạn ma pháp và AI 4 Đại Boss Kiếm Hiệp."""

from dataclasses import dataclass
import math
import random
import pygame

from game.config import ARENA_BOTTOM, ARENA_LEFT, ARENA_RIGHT, ARENA_TOP
from game.graphics.pixel_sprites import SpriteBank
from game.graphics.vfx import VfxManager


ENEMY_STATS = {
    "dummy": {"name": "Mộc Nhân", "hp": 120, "speed": 0.0, "damage": 0, "radius": 20, "essence": 15, "ranged": False, "boss": False},
    "bandit": {"name": "Sơn Tặc Goblin", "hp": 36, "speed": 90.0, "damage": 6, "radius": 17, "essence": 18, "ranged": False, "boss": False},
    "orc_raider": {"name": "Orc Cuồng Chiến", "hp": 46, "speed": 82.0, "damage": 7, "radius": 19, "essence": 22, "ranged": False, "boss": False},
    "wolf": {"name": "Ma Sói Đêm Đen", "hp": 28, "speed": 125.0, "damage": 5, "radius": 17, "essence": 16, "ranged": False, "boss": False},
    "skeleton_warrior": {"name": "Lính Xương Kiếm Khiên", "hp": 38, "speed": 88.0, "damage": 6, "radius": 17, "essence": 18, "ranged": False, "boss": False},
    "cultist": {"name": "Pháp Sư Xương (Lich)", "hp": 42, "speed": 62.0, "damage": 8, "radius": 17, "essence": 24, "ranged": True, "boss": False},
    "ice_spirit": {"name": "Tiểu Quỷ Băng", "hp": 52, "speed": 74.0, "damage": 10, "radius": 18, "essence": 28, "ranged": True, "boss": False},
    "frost_spider": {"name": "Nhện Băng Tuyết", "hp": 38, "speed": 110.0, "damage": 6, "radius": 18, "essence": 20, "ranged": False, "boss": False},
    "blood_golem": {"name": "Ác Quỷ Gác Ngục", "hp": 90, "speed": 64.0, "damage": 12, "radius": 22, "essence": 36, "ranged": False, "boss": False},
    "crimson_imp": {"name": "Tiểu Quỷ Đỏ", "hp": 46, "speed": 78.0, "damage": 9, "radius": 17, "essence": 24, "ranged": True, "boss": False},
    "bamboo_archer": {"name": "Cung Thủ Trúc Lâm", "hp": 38, "speed": 78.0, "damage": 8, "radius": 17, "essence": 22, "ranged": True, "boss": False},
    "dark_mage": {"name": "Hắc Y Yêu Sư", "hp": 50, "speed": 68.0, "damage": 10, "radius": 18, "essence": 28, "ranged": True, "boss": False},
    "frost_archer": {"name": "Băng Tiễn Xạ Thủ", "hp": 48, "speed": 80.0, "damage": 10, "radius": 17, "essence": 28, "ranged": True, "boss": False},
    "blood_warlock": {"name": "Huyết Chú Tà Sư", "hp": 58, "speed": 72.0, "damage": 12, "radius": 18, "essence": 32, "ranged": True, "boss": False},
    "boss_blade": {"name": "Nhân Ngưu Mê Cung", "hp": 2200, "speed": 116.0, "damage": 19, "radius": 29, "essence": 120, "ranged": False, "boss": True},
    "boss_monk": {"name": "Hắc Pháp Sư Ngọn Lửa", "hp": 2800, "speed": 104.0, "damage": 21, "radius": 29, "essence": 150, "ranged": True, "boss": True},
    "boss_ice": {"name": "Bạch Ngọc Băng Golem", "hp": 3400, "speed": 110.0, "damage": 24, "radius": 30, "essence": 180, "ranged": True, "boss": True},
    "boss_blood": {"name": "Quỷ Vương Đầu Lâu", "hp": 4600, "speed": 122.0, "damage": 28, "radius": 33, "essence": 260, "ranged": True, "boss": True},
    "boss_reaper": {"name": "Tử Thần Lưỡi Hái", "hp": 2600, "speed": 114.0, "damage": 21, "radius": 29, "essence": 165, "ranged": True, "boss": True},
    "boss_angel": {"name": "Thiên Thần Sa Ngã", "hp": 3200, "speed": 118.0, "damage": 23, "radius": 30, "essence": 195, "ranged": True, "boss": True},
    "boss_hell": {"name": "Hỏa Ngục Cự Ma", "hp": 4000, "speed": 116.0, "damage": 26, "radius": 31, "essence": 230, "ranged": True, "boss": True},
}


@dataclass
class EnemyProjectile:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    radius: float
    color: tuple[int, int, int]
    life: float = 3.2
    alive: bool = True
    bounded: bool = True

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        if self.life <= 0:
            self.alive = False
        elif self.bounded and (
            self.x < ARENA_LEFT - 20
            or self.x > ARENA_RIGHT + 20
            or self.y < ARENA_TOP - 20
            or self.y > ARENA_BOTTOM + 20
        ):
            self.alive = False

    def draw(self, screen: pygame.Surface, offset: tuple[int, int]) -> None:
        ox, oy = offset
        px, py = int(self.x) + ox, int(self.y) + oy
        pygame.draw.circle(screen, self.color, (px, py), int(self.radius))
        pygame.draw.circle(screen, (255, 255, 255), (px, py), max(2, int(self.radius * 0.45)))


class Enemy:
    """Quái thường, Mộc nhân và 4 Đại Boss."""

    def __init__(
        self,
        kind: str,
        x: float,
        y: float,
        hp_scale: float = 1.0,
        speed_scale: float = 1.0,
        dmg_scale: float = 1.0,
        custom_name: str | None = None,
        boss_tier: int = 1,
        bounded_arena: bool = True,
    ) -> None:
        spec = ENEMY_STATS[kind]
        self.kind = kind
        self.name = custom_name or spec["name"]
        self.is_boss = bool(spec["boss"])
        self.boss_tier = max(1, int(boss_tier))
        self.bounded_arena = bounded_arena
        self.is_dummy = kind == "dummy"
        self.is_ranged = bool(spec["ranged"])

        self.x = x
        self.y = y
        self.radius = float(spec["radius"])
        self.max_hp = int(round(spec["hp"] * hp_scale))
        self.hp = float(self.max_hp)
        self.speed = float(spec["speed"]) * speed_scale
        self.damage = float(spec["damage"]) * dmg_scale
        self.essence_reward = int(spec["essence"])

        self.alive = True
        self.facing_right = True
        self.hit_flash = 0.0
        self.chill_timer = 0.0
        self.knock_vx = 0.0
        self.knock_vy = 0.0
        self.anim_time = random.uniform(0.0, 2.0)
        self.chase_time = 0.0

        self.attack_cd = random.uniform(0.9, 1.9)
        self.telegraph_timer = 0.0
        self.telegraph_mode = ""  # "dash" | "ring" | "burst" | "spiral_storm" | "lightning_judgment" | "sword_rain_barrage"
        self.telegraph_dir = (1.0, 0.0)
        self.telegraph_targets: list[tuple[float, float]] = []
        self.boss_dash_timer = 0.0
        self._last_player_pos: tuple[float, float] | None = None
        self._player_vel: tuple[float, float] = (0.0, 0.0)
        self.phase_two = False

    def take_damage(self, amount: float, knock_dx: float, knock_dy: float, vfx: VfxManager, is_crit: bool = False) -> bool:
        """Nhận sát thương; trả về True nếu bị hạ gục (với dummy thì reset HP)."""
        if not self.alive:
            return False
        dmg = max(1, int(round(amount)))
        self.hp -= dmg
        self.hit_flash = 0.12
        knock_mag = 120.0 if not self.is_boss else 35.0
        if not self.is_dummy:
            self.knock_vx += knock_dx * knock_mag
            self.knock_vy += knock_dy * knock_mag

        col = (255, 225, 80) if is_crit else (255, 255, 255)
        label = f"{dmg}!" if is_crit else f"{dmg}"
        vfx.spawn_text(self.x, self.y - self.radius, label, col, big=is_crit)

        enrage_ratio = min(0.70, 0.45 + (self.boss_tier - 1) * 0.05)
        if self.is_boss and not self.phase_two and self.hp <= self.max_hp * enrage_ratio:
            self.phase_two = True
            vfx.spawn_text(self.x, self.y - self.radius - 20, "CUỒNG NỘ!", (255, 95, 105), big=True)
            vfx.spawn_burst(self.x, self.y, (255, 85, 95), count=22, speed=220.0)

        if self.hp <= 0:
            if self.is_dummy:
                self.hp = float(self.max_hp)
                vfx.spawn_text(self.x, self.y - 42, "MỘC NHÂN TÁI TẠO", (230, 195, 105))
                return True
            self.alive = False
            vfx.spawn_burst(self.x, self.y, (255, 165, 90) if not self.is_boss else (255, 90, 110), count=18 if self.is_boss else 10, speed=210.0)
            return True
        return False

    def update(self, dt: float, player, projectiles: list[EnemyProjectile], vfx: VfxManager) -> None:
        if not self.alive:
            return
        self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.chill_timer > 0.0:
            self.chill_timer = max(0.0, self.chill_timer - dt)
        self.anim_time += dt * 5.0

        # Đẩy lùi
        if abs(self.knock_vx) > 2.0 or abs(self.knock_vy) > 2.0:
            self.x += self.knock_vx * dt
            self.y += self.knock_vy * dt
            self.knock_vx *= 0.84
            self.knock_vy *= 0.84

        if self.is_dummy:
            return

        dx = player.x - self.x
        dy = player.y - self.y
        dist = max(1e-5, math.hypot(dx, dy))
        nx, ny = dx / dist, dy / dist
        if abs(dx) > 4.0:
            self.facing_right = dx > 0

        # Theo dõi hướng di chuyển của người chơi để Boss đón đầu chính xác hơn
        if self.is_boss and dt > 1e-4:
            if self._last_player_pos is not None:
                pvx = (player.x - self._last_player_pos[0]) / dt
                pvy = (player.y - self._last_player_pos[1]) / dt
                self._player_vel = (self._player_vel[0] * 0.55 + pvx * 0.45, self._player_vel[1] * 0.55 + pvy * 0.45)
            self._last_player_pos = (player.x, player.y)

        # Boss đang lướt chém tốc độ cao (gây sát thương trực tiếp nếu áp sát trúng người)
        if self.boss_dash_timer > 0.0:
            self.boss_dash_timer -= dt
            dash_spd = (580.0 if self.phase_two else 490.0) * (1.0 + (self.boss_tier - 1) * 0.06)
            self.x += self.telegraph_dir[0] * dash_spd * dt
            self.y += self.telegraph_dir[1] * dash_spd * dt
            self._clamp_arena()
            if math.hypot(player.x - self.x, player.y - self.y) <= self.radius + player.radius + 16.0:
                player.take_damage(self.damage * 1.25, vfx)
            return

        # Boss / Quái đang tụ chiêu cảnh báo đỏ (tiếp tục bám góc đón đầu người chơi đến gần lúc phóng)
        if self.telegraph_timer > 0.0:
            self.telegraph_timer -= dt
            if self.is_boss and self.telegraph_timer > 0.14 and self.telegraph_mode in ("dash", "burst"):
                lead_t = 0.24 if self.telegraph_mode == "dash" else 0.30
                lx = player.x + self._player_vel[0] * lead_t - self.x
                ly = player.y + self._player_vel[1] * lead_t - self.y
                ld = max(1e-5, math.hypot(lx, ly))
                self.telegraph_dir = (lx / ld, ly / ld)
            if self.telegraph_timer <= 0.0:
                self._execute_special(nx, ny, player, projectiles, vfx)
            return

        # Tốc độ tiếp cận tăng nhẹ dần khi đuổi theo người chơi
        self.chase_time += dt
        approach_ramp = min(1.28, 1.0 + self.chase_time * 0.06)
        boss_tier_chase = (1.0 + (self.boss_tier - 1) * 0.04) if self.is_boss else 1.0
        chill_mult = 0.45 if self.chill_timer > 0.0 else 1.0
        spd = self.speed * (1.16 if self.phase_two else 1.0) * approach_ramp * boss_tier_chase * chill_mult
        if self.is_ranged:
            if dist > 260.0:
                self.x += nx * spd * dt
                self.y += ny * spd * dt
            elif dist < 155.0:
                self.x -= nx * spd * 0.75 * dt
                self.y -= ny * spd * 0.75 * dt
        else:
            if dist > self.radius + player.radius - 2:
                self.x += nx * spd * dt
                self.y += ny * spd * dt

        self._clamp_arena()

        # Tấn công từ xa hoặc tuyệt kỹ 6 chiêu của Boss
        self.attack_cd -= dt
        if self.attack_cd <= 0.0:
            if self.is_boss:
                windup_mult = max(0.58, 0.86 - (self.boss_tier - 1) * 0.05)
                cd_mult = max(0.56, 1.0 - (self.boss_tier - 1) * 0.06)
                self.telegraph_targets = []
                pvx, pvy = self._player_vel
                roll = random.random()
                if roll < 0.24 and dist < 460.0:
                    self.telegraph_mode = "dash"
                    self.telegraph_dir = (nx, ny)
                    self.telegraph_timer = 0.46 * windup_mult
                elif roll < 0.40:
                    self.telegraph_mode = "ring"
                    self.telegraph_timer = 0.48 * windup_mult
                elif roll < 0.58:
                    self.telegraph_mode = "burst"
                    self.telegraph_dir = (nx, ny)
                    self.telegraph_timer = 0.44 * windup_mult
                elif roll < 0.72:
                    self.telegraph_mode = "spiral_storm"
                    self.telegraph_timer = 0.54 * windup_mult
                elif roll < 0.87:
                    self.telegraph_mode = "lightning_judgment"
                    strike_n = 6 if self.phase_two else 5
                    # 2 điểm khóa trực tiếp vào người chơi & vị trí đón đầu di chuyển
                    self.telegraph_targets = [
                        (player.x, player.y),
                        (player.x + pvx * 0.42, player.y + pvy * 0.42),
                    ]
                    for _ in range(strike_n - 2):
                        ang_t = random.uniform(0.0, math.tau)
                        rad_t = random.uniform(55.0, 165.0)
                        self.telegraph_targets.append((player.x + math.cos(ang_t) * rad_t, player.y + math.sin(ang_t) * rad_t))
                    self.telegraph_timer = 0.58 * windup_mult
                else:
                    self.telegraph_mode = "sword_rain_barrage"
                    self.telegraph_dir = (nx, ny)
                    self.telegraph_targets = [
                        (player.x, player.y),
                        (player.x + pvx * 0.36, player.y + pvy * 0.36),
                    ] + [
                        (player.x + random.uniform(-145.0, 145.0), player.y + random.uniform(-115.0, 115.0))
                        for _ in range(5 if self.phase_two else 3)
                    ]
                    self.telegraph_timer = 0.52 * windup_mult
                self.attack_cd = (1.35 if self.phase_two else 1.85) * cd_mult
            elif self.is_ranged and dist < 500.0:
                base_ang = math.atan2(ny, nx)
                if self.kind == "bamboo_archer":
                    # Cung thủ bắn tên ngọc tốc độ nhanh
                    projectiles.append(
                        EnemyProjectile(self.x, self.y, math.cos(base_ang) * 265.0, math.sin(base_ang) * 265.0, self.damage, 5.5, (118, 238, 168), bounded=self.bounded_arena)
                    )
                    self.attack_cd = 2.15
                elif self.kind == "dark_mage":
                    # Hắc Y Yêu Sư bắn 2 tia tà quang chéo
                    for off in (-0.15, 0.15):
                        a = base_ang + off
                        projectiles.append(
                            EnemyProjectile(self.x, self.y, math.cos(a) * 230.0, math.sin(a) * 230.0, self.damage * 0.88, 6.0, (196, 118, 255), bounded=self.bounded_arena)
                        )
                    self.attack_cd = 2.45
                elif self.kind == "frost_archer":
                    # Băng Tiễn Xạ Thủ bắn 2 mũi băng tiễn tốc độ cao
                    for off in (-0.09, 0.09):
                        a = base_ang + off
                        projectiles.append(
                            EnemyProjectile(self.x, self.y, math.cos(a) * 278.0, math.sin(a) * 278.0, self.damage * 0.85, 5.5, (112, 236, 255), bounded=self.bounded_arena)
                        )
                    self.attack_cd = 2.10
                elif self.kind == "blood_warlock":
                    # Huyết Chú Tà Sư bắn quạt 3 tia huyết đạn
                    for off in (-0.22, 0.0, 0.22):
                        a = base_ang + off
                        projectiles.append(
                            EnemyProjectile(self.x, self.y, math.cos(a) * 238.0, math.sin(a) * 238.0, self.damage * 0.82, 6.0, (246, 78, 86), bounded=self.bounded_arena)
                        )
                    self.attack_cd = 2.55
                else:
                    col = (195, 110, 255) if self.kind == "cultist" else ((255, 92, 92) if self.kind == "crimson_imp" else (115, 232, 255))
                    projectiles.append(
                        EnemyProjectile(self.x, self.y, nx * 235.0, ny * 235.0, self.damage, 6.0, col, bounded=self.bounded_arena)
                    )
                    self.attack_cd = 2.40

    def _execute_special(self, nx: float, ny: float, player, projectiles: list[EnemyProjectile], vfx: VfxManager) -> None:
        col = {
            "boss_blade": (255, 110, 82),
            "boss_monk": (210, 125, 255),
            "boss_ice": (115, 235, 255),
            "boss_blood": (255, 78, 92),
            "boss_reaper": (168, 125, 255),
            "boss_angel": (255, 215, 125),
            "boss_hell": (255, 98, 62),
        }.get(self.kind, (255, 120, 100))

        proj_spd_mult = min(1.65, 1.32 + (self.boss_tier - 1) * 0.08)
        if self.telegraph_mode == "dash":
            self.boss_dash_timer = 0.34
            vfx.spawn_slash(self.x, self.y, math.atan2(self.telegraph_dir[1], self.telegraph_dir[0]), col, radius=84.0, thickness=12)
            vfx.spawn_ring(self.x, self.y, 14.0, 135.0, col, duration=0.34, width=5)
            extra_ring = min(12, 8 + (self.boss_tier - 1) * 2)
            for i in range(extra_ring):
                ang = i * (math.tau / extra_ring)
                projectiles.append(
                    EnemyProjectile(self.x, self.y, math.cos(ang) * 225.0 * proj_spd_mult, math.sin(ang) * 225.0 * proj_spd_mult, self.damage * 0.85, 7.5, col, bounded=self.bounded_arena)
                )
        elif self.telegraph_mode == "ring":
            count = (16 if self.phase_two else 12) + min(8, (self.boss_tier - 1) * 2)
            for i in range(count):
                ang = i * (math.tau / count)
                projectiles.append(
                    EnemyProjectile(self.x, self.y, math.cos(ang) * 235.0 * proj_spd_mult, math.sin(ang) * 235.0 * proj_spd_mult, self.damage * 0.92, 8.0, col, bounded=self.bounded_arena)
                )
            vfx.spawn_ring(self.x, self.y, 16.0, 195.0, col, duration=0.40, width=6)
            vfx.spawn_burst(self.x, self.y, col, count=20, speed=210.0)
        elif self.telegraph_mode == "burst":
            base_ang = math.atan2(self.telegraph_dir[1], self.telegraph_dir[0])
            half_count = min(4, (3 if self.phase_two else 2) + ((self.boss_tier - 1) // 2))
            for i in range(-half_count, half_count + 1):
                ang = base_ang + i * 0.12
                projectiles.append(
                    EnemyProjectile(self.x, self.y, math.cos(ang) * 305.0 * proj_spd_mult, math.sin(ang) * 305.0 * proj_spd_mult, self.damage * 0.96, 8.0, col, bounded=self.bounded_arena)
                )
            vfx.spawn_slash(self.x, self.y, base_ang, col, radius=74.0, thickness=10)
            vfx.spawn_burst(self.x, self.y, col, count=14, speed=190.0)
        elif self.telegraph_mode == "spiral_storm":
            # Ma Luân Xoáy Bão: 2 tầng vòng đạn xen kẽ tốc độ + Bát Quái Ma Trận quanh Boss
            vfx.spawn_bagua(self.x, self.y, radius=175.0, color=col)
            vfx.spawn_ring(self.x, self.y, 18.0, 255.0, col, duration=0.46, width=7)
            vfx.spawn_ring(self.x, self.y, 12.0, 175.0, (255, 224, 128), duration=0.38, width=4)
            vfx.trigger_shake(0.18, 6.0)
            n_arm = 12 if self.phase_two else 10
            for layer_i, (spd_l, ang_off) in enumerate(((205.0, 0.0), (285.0, math.pi / n_arm))):
                for i in range(n_arm):
                    ang = ang_off + i * (math.tau / n_arm)
                    projectiles.append(
                        EnemyProjectile(self.x, self.y, math.cos(ang) * spd_l * proj_spd_mult, math.sin(ang) * spd_l * proj_spd_mult, self.damage * 0.92, 8.5 if layer_i == 0 else 7.0, col, bounded=self.bounded_arena)
                    )
        elif self.telegraph_mode == "lightning_judgment":
            # Thiên Ma Lôi Phạt: Giáng cột thiên lôi xuống các điểm đánh dấu + sát thương trực tiếp nếu trúng người + nổ mảnh đạn
            targets = self.telegraph_targets or [(player.x, player.y)]
            vfx.trigger_shake(0.24, 8.5)
            hit_player_once = False
            for tx, ty in targets:
                vfx.spawn_pillar(tx, ty + 14, col, width=48.0, height=390.0, duration=0.48)
                vfx.spawn_lightning_bolt(tx + random.uniform(-30, 30), ty - 340, tx, ty, color=col, width=10, duration=0.28, secondary_color=(255, 218, 108))
                vfx.spawn_ring(tx, ty, 10.0, 128.0, col, duration=0.38, width=5)
                vfx.spawn_burst(tx, ty, col, count=14, speed=210.0)
                if not hit_player_once and math.hypot(player.x - tx, player.y - ty) <= 64.0 + player.radius:
                    player.take_damage(self.damage * 1.15, vfx)
                    hit_player_once = True
                for k in range(4):
                    a = k * (math.pi / 2) + math.pi / 4
                    projectiles.append(
                        EnemyProjectile(tx, ty, math.cos(a) * 230.0 * proj_spd_mult, math.sin(a) * 230.0 * proj_spd_mult, self.damage * 0.88, 7.5, col, bounded=self.bounded_arena)
                    )
        elif self.telegraph_mode == "sword_rain_barrage":
            # Huyết Kiếm Loạn Vũ: Mưa kiếm hắc ám quanh người chơi + sát thương trực tiếp + 4 luồng kiếm đạn chữ thập
            vfx.trigger_shake(0.22, 7.5)
            vfx.spawn_ring(self.x, self.y, 16.0, 220.0, col, duration=0.42, width=6)
            hit_player_once = False
            for idx_t, (tx, ty) in enumerate(self.telegraph_targets):
                vfx.spawn_rain_sword(tx, ty, col, delay=idx_t * 0.04)
                if not hit_player_once and math.hypot(player.x - tx, player.y - ty) <= 56.0 + player.radius:
                    player.take_damage(self.damage * 1.05, vfx)
                    hit_player_once = True
                ang_p = math.atan2(player.y - ty, player.x - tx)
                projectiles.append(
                    EnemyProjectile(tx, ty, math.cos(ang_p) * 255.0 * proj_spd_mult, math.sin(ang_p) * 255.0 * proj_spd_mult, self.damage * 0.88, 7.5, col, bounded=self.bounded_arena)
                )
            base_ang = math.atan2(ny, nx)
            for arm in range(4):
                a = base_ang + arm * (math.pi / 2)
                for spd_m in (225.0, 285.0, 345.0):
                    projectiles.append(
                        EnemyProjectile(self.x, self.y, math.cos(a) * spd_m * proj_spd_mult, math.sin(a) * spd_m * proj_spd_mult, self.damage * 0.92, 7.5, (255, 214, 112), bounded=self.bounded_arena)
                    )
        self.telegraph_targets = []

    def _clamp_arena(self) -> None:
        if not self.bounded_arena:
            return
        self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
        self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))

    def draw(self, screen: pygame.Surface, sprites: SpriteBank, offset: tuple[int, int]) -> None:
        if not self.alive:
            return
        ox, oy = offset
        px, py = int(self.x) + ox, int(self.y) + oy

        # Hào quang cuồng nộ & cảnh báo đỏ chi tiết trước khi Boss tung 6 tuyệt kỹ
        if self.is_boss and self.phase_two:
            p_r = int(self.radius + 14 + 4 * math.sin(self.anim_time * 3.0))
            pygame.draw.circle(screen, (218, 52, 68), (px, py), p_r, 2)
        if self.telegraph_timer > 0.0:
            if self.telegraph_mode == "dash":
                end_x = px + int(self.telegraph_dir[0] * 210)
                end_y = py + int(self.telegraph_dir[1] * 210)
                pygame.draw.line(screen, (255, 75, 85), (px, py), (end_x, end_y), 4)
                pygame.draw.circle(screen, (255, 210, 110), (end_x, end_y), 10, 2)
            elif self.telegraph_mode in ("lightning_judgment", "sword_rain_barrage"):
                pygame.draw.circle(screen, (255, 82, 92), (px, py), int(self.radius + 20), 3)
                for tx, ty in self.telegraph_targets:
                    tsx, tsy = int(tx) + ox, int(ty) + oy
                    r_mark = 46 if self.telegraph_mode == "lightning_judgment" else 34
                    pygame.draw.circle(screen, (255, 72, 86), (tsx, tsy), r_mark, 2)
                    pygame.draw.line(screen, (255, 216, 110), (tsx - 12, tsy), (tsx + 12, tsy), 2)
                    pygame.draw.line(screen, (255, 216, 110), (tsx, tsy - 12), (tsx, tsy + 12), 2)
            elif self.telegraph_mode == "spiral_storm":
                pygame.draw.circle(screen, (206, 98, 255), (px, py), int(self.radius + 26), 3)
                pygame.draw.circle(screen, (255, 218, 110), (px, py), int(self.radius + 14), 2)
            else:
                pygame.draw.circle(screen, (255, 75, 85), (px, py), int(self.radius + 18), 3)

        # Bóng chân
        sh_w = int(self.radius * 2.1)
        shadow = pygame.Surface((sh_w, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (10, 10, 14, 115), (0, 0, sh_w, 12))
        screen.blit(shadow, shadow.get_rect(center=(px, py + int(self.radius * 0.9))))

        frames = sprites.enemies[self.kind]["right" if self.facing_right else "left"]
        spr = frames[int(self.anim_time * (1.35 if self.kind != "dummy" else 1.0)) % len(frames)]
        anchor_rect = (
            spr.get_rect(center=(px, py))
            if self.is_dummy
            else spr.get_rect(midbottom=(px, py + int(self.radius * 0.92)))
        )
        if self.hit_flash > 0.0:
            white = spr.copy()
            white.fill((210, 210, 210, 0), special_flags=pygame.BLEND_RGB_ADD)
            screen.blit(white, anchor_rect)
        else:
            screen.blit(spr, anchor_rect)

        # Thanh máu nhỏ Deep-Night trên đầu quái thường & Mộc Nhân
        if not self.is_boss and (self.hp < self.max_hp or self.is_dummy):
            ratio = max(0.0, min(1.0, self.hp / max(1, self.max_hp)))
            dn_ui = getattr(sprites, "dn_ui", {})
            mob_frame = dn_ui.get("mob_frame")
            mob_fill = dn_ui.get("mob_fill")
            if mob_frame is not None and mob_fill is not None:
                bw, bh = 54, 10
                bar_top = anchor_rect.top - 10
                bar_left = px - bw // 2
                fr_s = pygame.transform.scale(mob_frame, (bw, bh))
                fl_s = pygame.transform.scale(mob_fill, (bw, bh))
                fill_w = max(1, int((bw - 8) * ratio))
                screen.blit(fr_s, (bar_left, bar_top))
                if ratio > 0.0:
                    screen.blit(fl_s, (bar_left + 4, bar_top), area=pygame.Rect(4, 0, fill_w, bh))
            else:
                bw = 42
                bh = 5
                bx = px - bw // 2
                by = anchor_rect.top - 8
                pygame.draw.rect(screen, (24, 20, 26), (bx - 1, by - 1, bw + 2, bh + 2))
                col = (225, 185, 88) if self.is_dummy else (228, 72, 78)
                pygame.draw.rect(screen, col, (bx, by, int(bw * ratio), bh))
