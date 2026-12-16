"""Hệ thống thân pháp tự động né quái, né đạn và giữ vị trí chiến đấu tối ưu."""

import math

from game.config import ARENA_BOTTOM, ARENA_LEFT, ARENA_RIGHT, ARENA_TOP


class AutoDodgePilot:
    """AI thân pháp giúp nhân vật tự động di chuyển né đạn, né quái và thả diều mượt mà."""

    def __init__(self) -> None:
        self._steer_x: float = 0.0
        self._steer_y: float = 0.0
        self._orbit_sign: float = 1.0
        self._orbit_flip_timer: float = 4.5

    def reset(self) -> None:
        self._steer_x = 0.0
        self._steer_y = 0.0

    def compute_move(
        self,
        dt: float,
        player,
        enemies: list,
        projectiles: list,
        is_dojo: bool = False,
    ) -> tuple[float, float, bool]:
        """Trả về (move_x, move_y, should_auto_dash)."""
        self._orbit_flip_timer -= dt
        if self._orbit_flip_timer <= 0.0:
            self._orbit_sign *= -1.0
            self._orbit_flip_timer = 4.5

        fx = 0.0
        fy = 0.0
        should_dash = False

        # 1. Né đạn bay tới (vuông góc quỹ đạo + lùi nhẹ)
        for proj in projectiles:
            if not getattr(proj, "alive", True):
                continue
            dx = player.x - proj.x
            dy = player.y - proj.y
            dist = math.hypot(dx, dy)
            if dist > 230.0 or dist < 1e-4:
                continue
            pspd = max(1e-4, math.hypot(proj.vx, proj.vy))
            pvx, pvy = proj.vx / pspd, proj.vy / pspd
            # Độ lệch so với hướng đạn bay
            forward = dx * pvx + dy * pvy
            if forward < -15.0:
                continue
            perp = dx * (-pvy) + dy * pvx
            if abs(perp) < 75.0:
                side = 1.0 if perp >= 0.0 else -1.0
                weight = ((230.0 - dist) / 230.0) ** 1.3 * 3.8
                fx += (-pvy * side + dx / dist * 0.45) * weight
                fy += (pvx * side + dy / dist * 0.45) * weight
                if dist < 68.0 and abs(perp) < 34.0:
                    should_dash = True

        # 2. Né đòn lao đỏ của Boss & giữ khoảng cách với quái
        living = [e for e in enemies if getattr(e, "alive", True)]
        nearest = None
        nearest_dist = 1e9
        for e in living:
            dx = player.x - e.x
            dy = player.y - e.y
            dist = max(1e-4, math.hypot(dx, dy))
            if dist < nearest_dist:
                nearest_dist = dist
                nearest = e

            # Né đường lao cảnh báo của Boss
            if getattr(e, "telegraph_timer", 0.0) > 0.0 and getattr(e, "telegraph_mode", "") == "dash":
                tx, ty = e.telegraph_dir
                proj_along = dx * tx + dy * ty
                if 0.0 <= proj_along <= 240.0:
                    perp = dx * (-ty) + dy * tx
                    if abs(perp) < 88.0:
                        side = 1.0 if perp >= 0.0 else -1.0
                        fx += -ty * side * 4.2
                        fy += tx * side * 4.2
                        if e.telegraph_timer < 0.22:
                            should_dash = True

            if getattr(e, "is_dummy", False):
                # Trong Võ Quán giữ khoảng cách đẹp bên trái Mộc Nhân
                continue

            safe_r = 165.0 if getattr(e, "is_boss", False) else 135.0
            if dist < safe_r:
                push = ((safe_r - dist) / safe_r) ** 1.2 * (3.2 if e.is_boss else 2.2)
                fx += (dx / dist) * push
                fy += (dy / dist) * push
                if dist < 62.0:
                    should_dash = True

        # 3. Kiting mượt theo tiếp tuyến quanh quái gần nhất (hoặc tuần tra nhẹ trong Võ Quán)
        if is_dojo:
            target_x, target_y = 380.0, 360.0 + math.sin(self._orbit_flip_timer * 1.4) * 95.0
            dx = target_x - player.x
            dy = target_y - player.y
            d = math.hypot(dx, dy)
            if d > 18.0:
                fx += (dx / d) * 0.75
                fy += (dy / d) * 0.75
        elif nearest is not None:
            dx = player.x - nearest.x
            dy = player.y - nearest.y
            dist = max(1e-4, math.hypot(dx, dy))
            nx, ny = dx / dist, dy / dist
            # Nếu ở khoảng cách an toàn, lướt nhẹ vòng cung
            if 135.0 <= dist <= 320.0:
                fx += (-ny * self._orbit_sign) * 0.85
                fy += (nx * self._orbit_sign) * 0.85
            elif dist > 320.0:
                fx -= nx * 0.65
                fy -= ny * 0.65

        # 4. Trong Võ Quán đẩy mềm tránh kẹt góc tường đấu trường (bản đồ chiến đấu vô hạn không có tường)
        if is_dojo:
            cx = (ARENA_LEFT + ARENA_RIGHT) * 0.5
            cy = (ARENA_TOP + ARENA_BOTTOM) * 0.5
            pad = 78.0
            if player.x < ARENA_LEFT + pad:
                fx += ((ARENA_LEFT + pad - player.x) / pad) * 2.8
            elif player.x > ARENA_RIGHT - pad:
                fx -= ((player.x - (ARENA_RIGHT - pad)) / pad) * 2.8
            if player.y < ARENA_TOP + pad:
                fy += ((ARENA_TOP + pad - player.y) / pad) * 2.8
            elif player.y > ARENA_BOTTOM - pad:
                fy -= ((player.y - (ARENA_BOTTOM - pad)) / pad) * 2.8

            if abs(player.x - cx) > 360 or abs(player.y - cy) > 165:
                dc = max(1e-4, math.hypot(cx - player.x, cy - player.y))
                fx += ((cx - player.x) / dc) * 0.75
                fy += ((cy - player.y) / dc) * 0.75

        mag = math.hypot(fx, fy)
        if mag > 0.08:
            target_mx = fx / max(1.0, mag)
            target_my = fy / max(1.0, mag)
        else:
            target_mx, target_my = 0.0, 0.0

        blend = min(1.0, 10.0 * dt)
        self._steer_x += (target_mx - self._steer_x) * blend
        self._steer_y += (target_my - self._steer_y) * blend
        out_mag = math.hypot(self._steer_x, self._steer_y)
        if out_mag > 1.0:
            return self._steer_x / out_mag, self._steer_y / out_mag, should_dash
        return self._steer_x, self._steer_y, should_dash
