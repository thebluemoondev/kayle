"""Vật phẩm rơi ra từ quái và Boss trên bản đồ vô hạn (tận dụng icon từ Deep-Night UI Kit)."""

from dataclasses import dataclass
import math
import random
import pygame

from game.graphics.pixel_sprites import SpriteBank
from game.graphics.vfx import VfxManager


ITEM_SPECS: dict[str, tuple[str, tuple[int, int, int]]] = {
    "potion_hp": ("Hồi Huyết Đan", (255, 92, 108)),
    "potion_qi": ("Thanh Linh Dịch", (96, 208, 255)),
    "gem_power": ("Linh Ngọc +Công", (255, 198, 86)),
    "scroll_cd": ("Cuộn Giảm Hồi Chiêu", (188, 132, 255)),
    "coin_essence": ("Linh Thạch +Tinh Hoa", (255, 224, 110)),
}


@dataclass
class LootItem:
    """Vật phẩm rơi trên bản đồ với hiệu ứng phát sáng và tự hút về người chơi."""

    kind: str
    x: float
    y: float
    life: float = 28.0
    bob_phase: float = 0.0
    alive: bool = True

    def update(self, dt: float, player) -> bool:
        if not self.alive:
            return False
        self.life -= dt
        self.bob_phase += dt * 4.5
        if self.life <= 0.0:
            self.alive = False
            return False

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)
        if dist < 118.0 and dist > 1e-4:
            pull = 440.0 * dt
            self.x += (dx / dist) * min(pull, dist)
            self.y += (dy / dist) * min(pull, dist)
            dist = math.hypot(player.x - self.x, player.y - self.y)
        return dist <= 32.0

    def draw(self, screen: pygame.Surface, sprites: SpriteBank, offset: tuple[int, int]) -> None:
        if not self.alive:
            return
        ox, oy = offset
        bob = math.sin(self.bob_phase) * 3.5
        px = int(self.x) + ox
        py = int(self.y + bob) + oy

        _, col = ITEM_SPECS.get(self.kind, ("Vật Phẩm", (255, 220, 120)))
        pygame.draw.ellipse(screen, (10, 12, 16, 115), (px - 11, int(self.y) + oy + 8, 22, 7))
        pygame.draw.circle(screen, (*col, 85), (px, py), 15, 2)

        icon = getattr(sprites, "dn_items", {}).get(self.kind)
        if icon is not None:
            screen.blit(icon, icon.get_rect(center=(px, py)))
        else:
            pygame.draw.circle(screen, col, (px, py), 8)
            pygame.draw.circle(screen, (255, 255, 255), (px, py), 4)


def spawn_loot_drops(x: float, y: float, is_boss: bool, items: list[LootItem]) -> None:
    """Sinh vật phẩm khi hạ quái hoặc Boss."""
    if is_boss:
        choices = ("potion_hp", "gem_power", "scroll_cd")
        for idx, k in enumerate(choices):
            ang = idx * (math.tau / len(choices)) + random.uniform(-0.3, 0.3)
            items.append(LootItem(k, x + math.cos(ang) * 26.0, y + math.sin(ang) * 20.0, bob_phase=random.uniform(0.0, 6.2)))
    elif random.random() < 0.24:
        k = random.choices(
            ("coin_essence", "potion_hp", "potion_qi", "gem_power", "scroll_cd"),
            weights=(34, 24, 18, 12, 12),
            k=1,
        )[0]
        items.append(
            LootItem(
                k,
                x + random.uniform(-16.0, 16.0),
                y + random.uniform(-12.0, 12.0),
                bob_phase=random.uniform(0.0, 6.2),
            )
        )
    if len(items) > 30:
        del items[: len(items) - 30]


def apply_loot_pickup(item: LootItem, player, combat, vfx: VfxManager, sound) -> None:
    """Áp dụng hiệu ứng khi người chơi nhặt vật phẩm."""
    label, col = ITEM_SPECS.get(item.kind, ("Vật Phẩm", (255, 220, 120)))
    if item.kind == "potion_hp":
        healed = int(round(player.max_hp * 0.22))
        player.heal(healed)
        vfx.spawn_text(player.x, player.y - 42, f"+{healed} HP ({label})", col)
        sound.play("click")
    elif item.kind == "potion_qi":
        player.qi = min(player.max_qi, player.qi + 45.0)
        for sid in list(combat.cooldowns.keys()):
            combat.cooldowns[sid] = max(0.0, combat.cooldowns[sid] - 1.0)
        vfx.spawn_text(player.x, player.y - 42, f"+45 Linh Khí ({label})", col)
        sound.play("click")
    elif item.kind == "gem_power":
        player.bonus_damage_mult = min(3.0, player.bonus_damage_mult + 0.05)
        player.cultivation.add_essence(20)
        vfx.spawn_text(player.x, player.y - 42, "+5% Công & +20 Tinh Hoa", col, big=True)
        sound.play("breakthrough")
    elif item.kind == "scroll_cd":
        for sid in list(combat.cooldowns.keys()):
            combat.cooldowns[sid] = max(0.0, combat.cooldowns[sid] - 2.2)
        vfx.spawn_text(player.x, player.y - 42, "Giảm 2.2s Hồi Chiêu!", col)
        sound.play("click")
    else:
        player.cultivation.add_essence(25)
        vfx.spawn_text(player.x, player.y - 42, "+25 Tinh Hoa", col)
        sound.play("click")
    item.alive = False
