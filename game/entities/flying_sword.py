"""Thực thể Phi Kiếm: ẩn mặc định, lơ lửng sau lưng sau khi gọi kiếm, phóng tự truy kích với vệt lụa."""

from collections import deque
import math
import pygame

from game.config import SWORD_BASE_DAMAGE, SWORD_ORBIT_DIST, SWORD_RETURN_SPEED, SWORD_SPEED
from game.graphics.pixel_sprites import SpriteBank
from game.graphics.vfx import VfxManager


SWORD_COLORS = {
    "thanh_suong": (132, 228, 255),
    "kim_o": (255, 214, 96),
    "tu_dien": (196, 118, 255),
}


class FlyingSword:
    """Một thanh Phi Kiếm điều khiển bằng tâm pháp."""

    def __init__(self, sword_key: str, slot_index: int) -> None:
        self.sword_key = sword_key
        self.slot_index = slot_index
        self.color = SWORD_COLORS.get(sword_key, (120, 235, 255))

        self.x = 0.0
        self.y = 0.0
        self.angle_deg = 0.0
        self.state = "ORBIT_BACK"  # ORBIT_BACK | STRIKE | RETURN
        self.target_enemy = None
        self.vx = 0.0
        self.vy = 0.0
        self.strike_timer = 0.0
        self.hit_ids: set[int] = set()
        self.pierce = False
        self.trail: deque[tuple[float, float]] = deque(maxlen=14)

    def snap_to_back(self, player_x: float, player_y: float, facing_right: bool, total_swords: int) -> None:
        tx, ty, ang = self._orbit_slot_pose(player_x, player_y, facing_right, total_swords, 0.0)
        self.x = tx
        self.y = ty
        self.angle_deg = ang
        self.state = "ORBIT_BACK"
        self.target_enemy = None
        self.trail.clear()

    def _orbit_slot_pose(
        self,
        player_x: float,
        player_y: float,
        facing_right: bool,
        total_swords: int,
        time_sec: float,
    ) -> tuple[float, float, float]:
        back_sign = -1.0 if facing_right else 1.0
        spread = (self.slot_index - (total_swords - 1) * 0.5)
        hover = math.sin(time_sec * 3.8 + self.slot_index * 1.4) * 5.0
        step_y = 13.0 if total_swords > 3 else 18.0
        tx = player_x + back_sign * (SWORD_ORBIT_DIST + abs(spread) * 6.0)
        ty = player_y - 10.0 + spread * step_y + hover
        ang = 65.0 + spread * 14.0 if facing_right else 115.0 - spread * 14.0
        return tx, ty, ang

    def launch(self, target_enemy, fallback_dir: tuple[float, float], pierce: bool = False) -> None:
        self.state = "STRIKE"
        self.target_enemy = target_enemy
        self.hit_ids.clear()
        self.pierce = pierce
        if target_enemy is not None:
            dx = target_enemy.x - self.x
            dy = target_enemy.y - self.y
            dist = max(1e-5, math.hypot(dx, dy))
            self.strike_timer = max(0.85, dist / SWORD_SPEED + 0.45)
        else:
            dx, dy = fallback_dir
            dist = max(1e-5, math.hypot(dx, dy))
            self.strike_timer = 0.55
        self.vx = (dx / dist) * SWORD_SPEED
        self.vy = (dy / dist) * SWORD_SPEED
        self.angle_deg = -math.degrees(math.atan2(self.vy, self.vx))

    def update(
        self,
        dt: float,
        time_sec: float,
        player,
        total_swords: int,
        enemies: list,
        vfx: VfxManager,
        speed_mult: float = 1.0,
    ) -> list:
        """Cập nhật quỹ đạo phi kiếm; trả về danh sách quái vừa bị chém trúng."""
        hit_enemies = []
        self.trail.append((self.x, self.y))

        # Hộ thể kiếm thuẫn: tất cả phi kiếm đang ở sau lưng xoay thành vòng bảo vệ quanh người chơi
        if player.guard_timer > 0.0 and self.state == "ORBIT_BACK":
            guard_ang = time_sec * 6.2 + self.slot_index * (math.tau / max(1, total_swords))
            gx = player.x + math.cos(guard_ang) * 44.0
            gy = player.y + math.sin(guard_ang) * 44.0
            self.x += (gx - self.x) * min(1.0, 18.0 * dt)
            self.y += (gy - self.y) * min(1.0, 18.0 * dt)
            self.angle_deg = -math.degrees(guard_ang + math.pi * 0.5)
            return hit_enemies

        if self.state == "ORBIT_BACK":
            tx, ty, ang = self._orbit_slot_pose(
                player.x, player.y, player.facing_right, total_swords, time_sec
            )
            self.x += (tx - self.x) * min(1.0, 12.0 * dt)
            self.y += (ty - self.y) * min(1.0, 12.0 * dt)
            self.angle_deg += (ang - self.angle_deg) * min(1.0, 12.0 * dt)
            return hit_enemies

        if self.state == "STRIKE":
            self.strike_timer -= dt
            spd = SWORD_SPEED * speed_mult
            # Tự truy kích mục tiêu còn sống (hoặc chuyển sang mục tiêu gần nhất nếu mục tiêu cũ chết)
            if self.target_enemy is None or not self.target_enemy.alive:
                living = [e for e in enemies if e.alive and id(e) not in self.hit_ids]
                if living:
                    self.target_enemy = min(living, key=lambda e: (e.x - self.x) ** 2 + (e.y - self.y) ** 2)
                else:
                    self.target_enemy = None

            if self.target_enemy is not None:
                dx = self.target_enemy.x - self.x
                dy = self.target_enemy.y - self.y
                dist = max(1e-5, math.hypot(dx, dy))
                desired_vx = (dx / dist) * spd
                desired_vy = (dy / dist) * spd
                steer = min(1.0, 14.0 * dt)
                self.vx += (desired_vx - self.vx) * steer
                self.vy += (desired_vy - self.vy) * steer
                cur_spd = max(1e-5, math.hypot(self.vx, self.vy))
                self.vx = (self.vx / cur_spd) * spd
                self.vy = (self.vy / cur_spd) * spd

            self.x += self.vx * dt
            self.y += self.vy * dt
            self.angle_deg = -math.degrees(math.atan2(self.vy, self.vx))

            # Kiểm tra va chạm với kẻ địch
            for enemy in enemies:
                if not enemy.alive or id(enemy) in self.hit_ids:
                    continue
                if math.hypot(enemy.x - self.x, enemy.y - self.y) <= (enemy.radius + 22.0):
                    self.hit_ids.add(id(enemy))
                    hit_enemies.append(enemy)
                    slash_ang = math.atan2(self.vy, self.vx)
                    vfx.spawn_slash(enemy.x, enemy.y, slash_ang, (255, 218, 106), radius=68.0, thickness=14)
                    vfx.spawn_slash(enemy.x, enemy.y, slash_ang + 1.15, (196, 118, 255), radius=54.0, thickness=9)
                    vfx.spawn_ring(enemy.x, enemy.y, 10.0, 64.0, (255, 220, 112), duration=0.24, width=5)
                    vfx.spawn_ring(enemy.x, enemy.y, 6.0, 46.0, self.color, duration=0.20, width=3)
                    vfx.spawn_tri_color_burst(enemy.x, enemy.y, count=16, speed=255.0)
                    vfx.trigger_hitstop(0.022)
                    vfx.trigger_shake(0.10, 5.2)
                    if not self.pierce:
                        self.state = "RETURN"
                        break

            if self.strike_timer <= 0.0:
                self.state = "RETURN"

        elif self.state == "RETURN":
            tx, ty, _ = self._orbit_slot_pose(
                player.x, player.y, player.facing_right, total_swords, time_sec
            )
            dx = tx - self.x
            dy = ty - self.y
            dist = math.hypot(dx, dy)
            if dist <= 22.0:
                self.state = "ORBIT_BACK"
                self.target_enemy = None
                return hit_enemies
            rspd = SWORD_RETURN_SPEED * speed_mult
            self.vx = (dx / dist) * rspd
            self.vy = (dy / dist) * rspd
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.angle_deg = -math.degrees(math.atan2(self.vy, self.vx))

        return hit_enemies

    _ROT_CACHE: dict[tuple[str, int, int], pygame.Surface] = {}

    @classmethod
    def _get_rotated_sword(cls, sword_key: str, base_img: pygame.Surface, angle_deg: float) -> pygame.Surface:
        q_deg = int(round((angle_deg % 360.0) / 3.0)) % 120
        key = (sword_key, id(base_img), q_deg)
        surf = cls._ROT_CACHE.get(key)
        if surf is not None:
            return surf
        if len(cls._ROT_CACHE) > 420:
            cls._ROT_CACHE.clear()
        surf = pygame.transform.rotate(base_img, q_deg * 3.0)
        cls._ROT_CACHE[key] = surf
        return surf

    def draw(self, screen: pygame.Surface, sprites: SpriteBank, offset: tuple[int, int]) -> None:
        ox, oy = offset
        # Vệt lụa kiếm khí dạng đa giác thuôn nhọn mượt mà (Ribbon Trail 2 lớp)
        if len(self.trail) >= 2 and (self.state != "ORBIT_BACK" or len(self.trail) > 4):
            pts = list(self.trail)
            n = len(pts)
            is_strike = self.state == "STRIKE"
            max_w = 13.0 if is_strike else 6.0
            left_edge: list[tuple[float, float]] = []
            right_edge: list[tuple[float, float]] = []
            core_l: list[tuple[float, float]] = []
            core_r: list[tuple[float, float]] = []
            for i in range(n):
                ratio = i / max(1, n - 1)
                x0, y0 = pts[i][0] + ox, pts[i][1] + oy
                if i < n - 1:
                    dx = pts[i + 1][0] - pts[i][0]
                    dy = pts[i + 1][1] - pts[i][1]
                else:
                    dx = pts[i][0] - pts[i - 1][0]
                    dy = pts[i][1] - pts[i - 1][1]
                d = max(1e-4, math.hypot(dx, dy))
                nx, ny = -dy / d, dx / d
                hw = max(0.8, 0.5 * max_w * (ratio ** 1.35))
                left_edge.append((x0 + nx * hw, y0 + ny * hw))
                right_edge.append((x0 - nx * hw, y0 - ny * hw))
                if is_strike and ratio >= 0.35:
                    chw = max(0.6, hw * 0.42)
                    core_l.append((x0 + nx * chw, y0 + ny * chw))
                    core_r.append((x0 - nx * chw, y0 - ny * chw))

            poly = left_edge + list(reversed(right_edge))
            if len(poly) >= 3:
                pygame.draw.polygon(screen, self.color, poly)
            if len(core_l) >= 2:
                c_poly = core_l + list(reversed(core_r))
                pygame.draw.polygon(screen, (255, 250, 232), c_poly)

        base_img = sprites.swords[self.sword_key]
        rotated = self._get_rotated_sword(self.sword_key, base_img, self.angle_deg)
        cx, cy = int(self.x) + ox, int(self.y) + oy
        if self.state == "STRIKE":
            pygame.draw.circle(screen, (255, 224, 128), (cx, cy), 14, 2)
        screen.blit(rotated, rotated.get_rect(center=(cx, cy)))


class SwordArsenal:
    """Quản lý bộ Phi Kiếm của người chơi (Thanh Sương, Kim Ô, và Tử Điện khi đủ Tâm Pháp)."""

    def __init__(self) -> None:
        self.swords: list[FlyingSword] = [
            FlyingSword("thanh_suong", 0),
            FlyingSword("kim_o", 1),
            FlyingSword("tu_dien", 2),
            FlyingSword("thanh_suong", 3),
        ]
        self._next_idx = 0

    def ensure_sword_count(self, target_count: int, player) -> None:
        cycle = ("thanh_suong", "kim_o", "tu_dien")
        while len(self.swords) < target_count:
            idx = len(self.swords)
            sw = FlyingSword(cycle[idx % len(cycle)], idx)
            if player.swords_summoned:
                sw.state = "ORBIT_BACK"
            self.swords.append(sw)
        total = len(self.swords)
        for sw in self.swords:
            if sw.state == "ORBIT_BACK":
                sw.snap_to_back(player.x, player.y, player.facing_right, total)

    def ensure_third_sword(self, has_thien_cuong: bool, player) -> None:
        if has_thien_cuong and len(self.swords) < 3:
            self.ensure_sword_count(3, player)

    def summon_all(self, player, vfx: VfxManager) -> None:
        player.swords_summoned = True
        total = len(self.swords)
        vfx.spawn_ring(player.x, player.y, 12.0, 110.0, (92, 235, 245), duration=0.38, width=5)
        vfx.spawn_ring(player.x, player.y, 8.0, 74.0, (255, 215, 100), duration=0.30, width=3)
        vfx.spawn_slash(player.x, player.y, -0.3, (92, 235, 245), radius=64.0, thickness=9)
        vfx.trigger_shake(0.14, 5.0)
        vfx.trigger_flash((120, 240, 245), alpha=55)
        for sw in self.swords:
            sw.snap_to_back(player.x, player.y, player.facing_right, total)
            vfx.spawn_pillar(sw.x, sw.y + 18, sw.color, width=20.0, height=190.0, duration=0.34)
            vfx.spawn_burst(sw.x, sw.y, sw.color, count=18, speed=195.0)

    def launch_multi_strike(self, player, enemies: list, pierce: bool = False) -> list[FlyingSword]:
        """Phóng đồng loạt nhiều thanh phi kiếm theo tổng số kiếm hiện có, mỗi kiếm khóa 1 mục tiêu riêng biệt."""
        if not player.swords_summoned or not self.swords:
            return []

        ready = [sw for sw in self.swords if sw.state == "ORBIT_BACK"]
        if not ready:
            # Nếu toàn bộ kiếm đang bay/quay về, lấy tối đa nửa đội hình để phản ứng tức thì
            take_n = max(1, (len(self.swords) + 1) // 2)
            ready = [self.swords[(self._next_idx + i) % len(self.swords)] for i in range(take_n)]
            self._next_idx = (self._next_idx + take_n) % len(self.swords)

        living = sorted(
            (e for e in enemies if e.alive),
            key=lambda e: (e.x - player.x) ** 2 + (e.y - player.y) ** 2,
        )
        base_dir = 0.0 if player.facing_right else math.pi
        launched: list[FlyingSword] = []
        n_launch = len(ready)
        for i, sw in enumerate(ready):
            target = living[i % len(living)] if living else None
            spread = 0.0 if n_launch == 1 else ((i / max(1, n_launch - 1)) - 0.5) * min(0.85, 0.16 * n_launch)
            ang = base_dir + spread
            fb = (math.cos(ang), math.sin(ang))
            sw.launch(target, fb, pierce=pierce)
            launched.append(sw)
        return launched

    def launch_single_strike(self, player, enemies: list, pierce: bool = False) -> FlyingSword | None:
        launched = self.launch_multi_strike(player, enemies, pierce=pierce)
        return launched[0] if launched else None

    def update(self, dt: float, time_sec: float, player, enemies: list, vfx: VfxManager, speed_mult: float = 1.0) -> list[tuple[FlyingSword, object]]:
        if not player.swords_summoned:
            return []
        hits: list[tuple[FlyingSword, object]] = []
        total = len(self.swords)
        for sw in self.swords:
            struck = sw.update(dt, time_sec, player, total, enemies, vfx, speed_mult=speed_mult)
            for enemy in struck:
                hits.append((sw, enemy))
        return hits

    def draw(self, screen: pygame.Surface, player, sprites: SpriteBank, offset: tuple[int, int]) -> None:
        if not player.swords_summoned:
            return
        for sw in self.swords:
            sw.draw(screen, sprites, offset)
