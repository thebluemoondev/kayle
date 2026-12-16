"""Thực thể nhân vật Kiếm Khách: di chuyển 2 chế độ, kinh công, gọi kiếm mặc định ẩn."""

import math
import pygame

from game.config import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    DASH_COOLDOWN,
    DASH_DURATION,
    DASH_QI_COST,
    DASH_SPEED,
    PLAYER_BASE_HP,
    PLAYER_BASE_QI,
    PLAYER_BASE_SPEED,
    PLAYER_IFRAME_SEC,
    PLAYER_QI_REGEN,
    PLAYER_RADIUS,
)
from game.graphics.pixel_sprites import SpriteBank
from game.graphics.vfx import VfxManager
from game.systems.cultivation import CultivationState


class Player:
    """Nhân vật chính Ngự Kiếm Khách."""

    def __init__(self, x: float, y: float, cultivation: CultivationState) -> None:
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.radius = PLAYER_RADIUS
        self.cultivation = cultivation

        self.facing_right = True
        self.move_dir_x = 1.0
        self.move_dir_y = 0.0
        self.moving = False
        self._step_dust_acc = 0.0
        self._wing_gust_acc = 0.0

        self.swords_summoned = False  # Mặc định kiếm ẩn cho tới khi dùng chiêu Gọi Kiếm
        self.bonus_max_hp = 0
        self.bonus_cd_mult = 1.0
        self.cosmetic_aura_rgb: tuple[int, int, int] = (255, 214, 96)
        self.cosmetic_tint_rgb: tuple[int, int, int] = (255, 255, 255)
        self._tinted_sprite_cache: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}
        self.hp = float(self.max_hp)
        self.qi = PLAYER_BASE_QI

        self.iframe_timer = 0.0
        self.dash_timer = 0.0
        self.dash_cooldown = 0.0
        self.dash_vec = (1.0, 0.0)
        self.afterimage_acc = 0.0

        self.guard_timer = 0.0
        self.guard_max_duration = 3.6
        self.guard_flash_timer = 0.0
        self.guard_hit_cooldown: dict[int, float] = {}

        # Phúc chúc diệt 100 quái & phúc chúc NPC cốt truyện
        self.bonus_damage_mult = 1.0
        self.bonus_speed_mult = 1.0
        self.max_swords_limit = 4
        self.kiem_tran_cd_reduction = 0.0
        self.immortal_charges = 0

        self.anim_time = 0.0
        self.anim_frame = 0
        self.bounded_arena = True

    @property
    def max_hp(self) -> int:
        bonus = 40 if self.cultivation.has_art("huyen_vu") else 0
        return PLAYER_BASE_HP + self.cultivation.current_realm.max_hp_bonus + bonus + self.bonus_max_hp

    @property
    def max_qi(self) -> float:
        return PLAYER_BASE_QI

    @property
    def move_speed(self) -> float:
        spd = (PLAYER_BASE_SPEED + self.cultivation.current_realm.speed_bonus) * self.bonus_speed_mult
        if self.cultivation.has_art("lang_ba"):
            spd *= 1.18
        return spd

    @property
    def cooldown_scale(self) -> float:
        base = 0.75 if self.cultivation.has_art("van_phap") else 1.0
        return max(0.45, base * self.bonus_cd_mult)

    def sync_stats_after_upgrade(self, heal_ratio: float = 0.0) -> None:
        self.hp = min(float(self.max_hp), self.hp + self.max_hp * heal_ratio)

    def apply_equipment_totals(self, totals) -> None:
        """Áp dụng chỉ số trang bị & ngoại trang (HP, Công, Tốc, Hồi chiêu, Phi kiếm, Hào quang)."""
        self.bonus_max_hp = int(totals.hp_bonus)
        self.bonus_damage_mult = 1.0 + float(totals.dmg_pct)
        self.bonus_speed_mult = 1.0 + float(totals.speed_pct)
        self.bonus_cd_mult = max(0.50, 1.0 - float(totals.cd_pct))
        self.max_swords_limit = min(10, 4 + int(totals.extra_swords))
        self.immortal_charges = max(self.immortal_charges, int(totals.immortal_bonus))
        self.cosmetic_aura_rgb = totals.cosmetic.aura_rgb
        self.cosmetic_tint_rgb = totals.cosmetic.tint_rgb
        self.hp = float(self.max_hp)

    def try_dash(self, vx: float, vy: float, vfx: VfxManager) -> bool:
        if self.dash_cooldown > 0.0 or self.dash_timer > 0.0:
            return False
        if self.qi < DASH_QI_COST:
            return False

        mag = math.hypot(vx, vy)
        if mag > 0.1:
            dx, dy = vx / mag, vy / mag
        else:
            dx, dy = (1.0 if self.facing_right else -1.0), 0.0

        self.qi -= DASH_QI_COST
        self.dash_vec = (dx, dy)
        self.dash_timer = DASH_DURATION
        cd = DASH_COOLDOWN * (0.65 if self.cultivation.has_art("lang_ba") else 1.0)
        self.dash_cooldown = cd
        self.iframe_timer = max(self.iframe_timer, DASH_DURATION + 0.08)
        vfx.spawn_ring(self.x, self.y, 8.0, 68.0, (255, 218, 96), duration=0.24, width=4)
        vfx.spawn_wing_flap(self.x, self.y - 6, dx, dy, dash=True)
        return True

    def take_damage(self, amount: float, vfx: VfxManager) -> bool:
        if self.iframe_timer > 0.0:
            return False
        dmg = amount
        if self.guard_timer > 0.0:
            dmg *= 0.25
            vfx.spawn_text(self.x, self.y - 22, "HỘ THỂ!", (115, 235, 165))
        if self.cultivation.has_art("huyen_vu"):
            dmg *= 0.80
        final_dmg = max(1, int(round(dmg)))
        if self.hp - final_dmg <= 0.0 and self.immortal_charges > 0:
            self.immortal_charges -= 1
            self.hp = float(max(1, int(self.max_hp * 0.50)))
            self.iframe_timer = 2.6
            vfx.spawn_ring(self.x, self.y - 12, 16.0, 180.0, (255, 226, 112), duration=0.55, width=6)
            vfx.spawn_ring(self.x, self.y - 12, 10.0, 120.0, (196, 118, 255), duration=0.45, width=4)
            vfx.spawn_tri_color_burst(self.x, self.y - 12, count=28, speed=260.0)
            vfx.trigger_flash((255, 232, 140), alpha=125)
            vfx.trigger_shake(0.28, 8.0)
            vfx.spawn_text(self.x, self.y - 44, "BẤT TỬ HỘ MỆNH!", (255, 232, 118), big=True)
            return True

        self.hp = max(0.0, self.hp - final_dmg)
        self.iframe_timer = PLAYER_IFRAME_SEC
        vfx.spawn_text(self.x, self.y - 10, f"-{final_dmg}", (255, 92, 96), big=True)
        vfx.spawn_burst(self.x, self.y, (255, 85, 90), count=10, speed=150.0)
        vfx.trigger_shake(0.18, 6.0)
        return True

    def heal(self, amount: float) -> None:
        self.hp = min(float(self.max_hp), self.hp + amount)

    def update(self, dt: float, move_x: float, move_y: float, sprites: SpriteBank, vfx: VfxManager, infinite_qi: bool = False) -> None:
        self.iframe_timer = max(0.0, self.iframe_timer - dt)
        self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        self.guard_timer = max(0.0, self.guard_timer - dt)
        self.guard_flash_timer = max(0.0, self.guard_flash_timer - dt)

        expired = [eid for eid, t in self.guard_hit_cooldown.items() if t - dt <= 0]
        for eid in expired:
            del self.guard_hit_cooldown[eid]
        for eid in list(self.guard_hit_cooldown):
            self.guard_hit_cooldown[eid] -= dt

        regen = PLAYER_QI_REGEN * (1.45 if self.cultivation.has_art("lang_ba") else 1.0)
        if infinite_qi:
            self.qi = self.max_qi
            self.hp = float(self.max_hp)
        else:
            self.qi = min(self.max_qi, self.qi + regen * dt)

        if self.dash_timer > 0.0:
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self.vx = self.dash_vec[0] * DASH_SPEED
            self.vy = self.dash_vec[1] * DASH_SPEED
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.afterimage_acc += dt
            if self.afterimage_acc >= 0.025:
                self.afterimage_acc = 0.0
                frame_list = sprites.player_right if self.facing_right else sprites.player_left
                vfx.spawn_afterimage(frame_list[self.anim_frame], self.x, self.y)
            self.moving = True
            self._wing_gust_acc += dt
            if self._wing_gust_acc >= 0.065:
                self._wing_gust_acc = 0.0
                vfx.spawn_wing_flap(self.x, self.y - 6, self.dash_vec[0], self.dash_vec[1], dash=True)
        else:
            mag = math.hypot(move_x, move_y)
            if mag > 0.03:
                if mag > 1.0:
                    move_x /= mag
                    move_y /= mag
                target_vx = move_x * self.move_speed
                target_vy = move_y * self.move_speed
                blend = min(1.0, 20.0 * dt)
                self.vx += (target_vx - self.vx) * blend
                self.vy += (target_vy - self.vy) * blend
                self.move_dir_x = move_x / max(mag, 1e-5)
                self.move_dir_y = move_y / max(mag, 1e-5)
                if abs(move_x) > 0.08:
                    self.facing_right = move_x > 0
                self.moving = True
            else:
                damp = max(0.0, 1.0 - min(1.0, 16.0 * dt))
                self.vx *= damp
                self.vy *= damp
                if math.hypot(self.vx, self.vy) < 8.0:
                    self.vx = 0.0
                    self.vy = 0.0
                self.moving = math.hypot(self.vx, self.vy) > 25.0

            self.x += self.vx * dt
            self.y += self.vy * dt

            if self.moving:
                self._step_dust_acc += dt
                self._wing_gust_acc += dt
                if self._step_dust_acc >= 0.11:
                    self._step_dust_acc = 0.0
                    vfx.spawn_footstep_wisp(self.x, self.y + 24)
                if self._wing_gust_acc >= 0.22:
                    self._wing_gust_acc = 0.0
                    vfx.spawn_wing_flap(self.x, self.y - 8, self.move_dir_x, self.move_dir_y, dash=False)
            else:
                self._wing_gust_acc = 0.0

        if self.bounded_arena:
            self.x = max(ARENA_LEFT + self.radius, min(ARENA_RIGHT - self.radius, self.x))
            self.y = max(ARENA_TOP + self.radius, min(ARENA_BOTTOM - self.radius, self.y))

        # Khi bay vỗ cánh nhịp nhàng nhẹ nhàng; đứng yên cánh khép thở êm
        if self.moving or self.dash_timer > 0.0:
            self.anim_time += dt * (9.0 if self.dash_timer > 0.0 else 6.2)
            active_frames = sprites.player_right if self.facing_right else sprites.player_left
        else:
            self.anim_time += dt * 2.4
            active_frames = getattr(sprites, "player_idle_right", sprites.player_right)
        self.anim_frame = int(self.anim_time) % max(1, len(active_frames))

    _SHADOW_IDLE: pygame.Surface | None = None
    _SHADOW_MOVE: pygame.Surface | None = None
    _SHIELD_ROT_CACHE: dict[tuple[int, int], pygame.Surface] = {}
    _SHIELD_RING_CACHE: dict[tuple[int, int], pygame.Surface] = {}

    @classmethod
    def _get_shadow(cls, moving: bool) -> pygame.Surface:
        if moving:
            if cls._SHADOW_MOVE is None:
                s = pygame.Surface((46, 14), pygame.SRCALPHA)
                pygame.draw.ellipse(s, (12, 10, 18, 125), (0, 0, 46, 14))
                pygame.draw.ellipse(s, (255, 212, 92, 42), (8, 3, 30, 8))
                cls._SHADOW_MOVE = s
            return cls._SHADOW_MOVE
        if cls._SHADOW_IDLE is None:
            s = pygame.Surface((46, 14), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (12, 10, 18, 125), (0, 0, 46, 14))
            pygame.draw.ellipse(s, (255, 212, 92, 20), (8, 3, 30, 8))
            cls._SHADOW_IDLE = s
        return cls._SHADOW_IDLE

    @classmethod
    def _get_cached_shield_emblem(cls, emblem: pygame.Surface, size: int, angle_deg: float) -> pygame.Surface:
        q_step = int(round((angle_deg % 360.0) / 5.0)) % 72
        key = (size, q_step)
        cached = cls._SHIELD_ROT_CACHE.get(key)
        if cached is not None:
            return cached
        if len(cls._SHIELD_ROT_CACHE) > 220:
            cls._SHIELD_ROT_CACHE.clear()
        base_key = (size, -1)
        base = cls._SHIELD_ROT_CACHE.get(base_key)
        if base is None:
            base = pygame.transform.smoothscale(emblem, (size, size))
            cls._SHIELD_ROT_CACHE[base_key] = base
        rot = pygame.transform.rotate(base, q_step * 5.0)
        cls._SHIELD_ROT_CACHE[key] = rot
        return rot

    @classmethod
    def _get_cached_shield_ring(cls, radius: int, color_idx: int) -> pygame.Surface:
        key = (radius, color_idx)
        surf = cls._SHIELD_RING_CACHE.get(key)
        if surf is not None:
            return surf
        size = radius * 2 + 12
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        if color_idx == 0:
            pygame.draw.circle(surf, (255, 224, 128, 38), (c, c), radius, 3)
            pygame.draw.circle(surf, (206, 148, 255, 34), (c, c), max(8, radius - 8), 2)
        else:
            pygame.draw.circle(surf, (255, 246, 200, 95), (c, c), radius, 4)
            pygame.draw.circle(surf, (255, 212, 96, 65), (c, c), max(8, radius - 6), 2)
        cls._SHIELD_RING_CACHE[key] = surf
        return surf

    def draw(self, screen: pygame.Surface, sprites: SpriteBank, offset: tuple[int, int]) -> None:
        ox, oy = offset
        px, py = int(self.x) + ox, int(self.y) + oy

        if self.moving or self.dash_timer > 0.0:
            frame_list = sprites.player_right if self.facing_right else sprites.player_left
        else:
            idle_r = getattr(sprites, "player_idle_right", sprites.player_right)
            idle_l = getattr(sprites, "player_idle_left", sprites.player_left)
            frame_list = idle_r if self.facing_right else idle_l

        sprite = frame_list[self.anim_frame % len(frame_list)]
        foot_y = py + 30 if sprite.get_height() >= 76 else py + 24

        # Bóng dưới chân & vòng hào quang Ngoại Trang Thiên Dực
        shadow = self._get_shadow(self.moving or self.dash_timer > 0.0)
        screen.blit(shadow, shadow.get_rect(center=(px, foot_y)))
        if self.cosmetic_tint_rgb != (255, 255, 255):
            aura_r = int(28 + 4 * math.sin(self.anim_time * 3.8))
            aura_s = pygame.Surface((aura_r * 2 + 12, aura_r + 12), pygame.SRCALPHA)
            ar = pygame.Rect(6, 6, aura_r * 2, aura_r)
            pygame.draw.ellipse(aura_s, (*self.cosmetic_aura_rgb, 56), ar)
            pygame.draw.ellipse(aura_s, (*self.cosmetic_aura_rgb, 195), ar, 2)
            screen.blit(aura_s, aura_s.get_rect(center=(px, foot_y)))

        if self.moving:
            ind_x = int(px + self.move_dir_x * 26)
            ind_y = int(foot_y + self.move_dir_y * 10)
            pygame.draw.circle(screen, (255, 222, 108), (ind_x, ind_y), 3)

        # Hộ Thuẫn tối ưu (cache xoay 72 góc + nở rộ khi bật + lóe sáng khi đỡ đòn + 3 phù văn quay ngược)
        if self.guard_timer > 0.0:
            shield_cy = foot_y - sprite.get_height() // 2 - 4
            elapsed = max(0.0, self.guard_max_duration - self.guard_timer)
            bloom = min(1.0, elapsed / 0.16)
            fade_out = min(1.0, self.guard_timer / 0.45)
            pulse = 1.0 + 0.03 * math.sin(self.anim_time * 2.4)
            flash_boost = min(1.0, self.guard_flash_timer / 0.22)

            em_size = max(96, int(round((168 * (0.72 + 0.28 * bloom) * pulse) / 8.0)) * 8)
            base_alpha = int((132 + 20 * math.sin(self.anim_time * 2.1) + 65 * flash_boost) * bloom * fade_out)
            base_alpha = max(18, min(230, base_alpha))

            emblem = getattr(sprites, "aetheron_emblem", None)
            if emblem is not None:
                em_rot = self._get_cached_shield_emblem(emblem, em_size, -self.anim_time * 18.0)
                em_rot.set_alpha(base_alpha)
                screen.blit(em_rot, em_rot.get_rect(center=(px, shield_cy)))

            ring_r = em_size // 2
            ring_surf = self._get_cached_shield_ring(ring_r, 1 if flash_boost > 0.2 else 0)
            ring_surf.set_alpha(max(20, int(240 * bloom * fade_out)))
            screen.blit(ring_surf, ring_surf.get_rect(center=(px, shield_cy)))

            # Hai cung năng lượng xoay ngược chiều + 3 phù văn hộ thể quay quanh khiên
            arc_rect = pygame.Rect(px - ring_r - 2, shield_cy - ring_r - 2, (ring_r + 2) * 2, (ring_r + 2) * 2)
            a0 = self.anim_time * 1.15
            arc_col = (255, 248, 200) if flash_boost > 0.25 else (255, 218, 110)
            pygame.draw.arc(screen, arc_col, arc_rect, a0, a0 + 1.05, 3)
            pygame.draw.arc(screen, (192, 136, 255), arc_rect, a0 + math.pi, a0 + math.pi + 1.05, 3)
            for i in range(3):
                ra = -self.anim_time * 1.45 + i * (math.tau / 3.0)
                rx = int(px + math.cos(ra) * (ring_r + 1))
                ry = int(shield_cy + math.sin(ra) * (ring_r + 1))
                pygame.draw.circle(screen, (255, 232, 138), (rx, ry), 4)
                pygame.draw.circle(screen, (255, 255, 255), (rx, ry), 2)

        # Nhấp nháy nhẹ khi i-frame
        if self.iframe_timer > 0.0 and int(self.iframe_timer * 24) % 2 == 0 and self.dash_timer <= 0.0:
            return

        # Bay lướt mượt không xoay làm vỡ nét, chỉ nhún nâng nhẹ nhàng theo nhịp vỗ cánh
        hover_lift = int(-2 - abs(math.sin(self.anim_time * 1.1)) * 3) if (self.moving or self.dash_timer > 0.0) else 0
        draw_sp = sprite
        if self.cosmetic_tint_rgb != (255, 255, 255):
            tkey = (id(sprite), self.cosmetic_tint_rgb)
            draw_sp = self._tinted_sprite_cache.get(tkey)
            if draw_sp is None:
                if len(self._tinted_sprite_cache) > 64:
                    self._tinted_sprite_cache.clear()
                draw_sp = sprite.copy()
                draw_sp.fill((*self.cosmetic_tint_rgb, 255), special_flags=pygame.BLEND_RGBA_MULT)
                self._tinted_sprite_cache[tkey] = draw_sp
        screen.blit(draw_sp, draw_sp.get_rect(midbottom=(px, foot_y + 2 + hover_lift)))
