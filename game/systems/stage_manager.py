"""Quản lý ải, làn quái (wave), triệu hồi Mộc Nhân Võ Quán và Boss cuối ải."""

import math
import random

from game.config import ARENA_BOTTOM, ARENA_LEFT, ARENA_RIGHT, ARENA_TOP, STAGES, StageConfig
from game.entities.enemy import Enemy


class StageManager:
    """Điều khiển tiến trình quái theo giới hạn max_monsters và Boss mỗi 100 quái."""

    def __init__(self) -> None:
        self.stage_idx: int = 0
        self.wave_idx: int = 1
        self.stage_clear_timer: float = 0.0
        self.stage_cleared: bool = False
        self.banner_text: str = ""
        self.banner_timer: float = 0.0
        self.power_mult: float = 1.0
        self.speed_mult: float = 1.0
        self.max_monsters: int = 300
        self.mobs_spawned: int = 0
        self.stage_kills: int = 0
        self.next_power_milestone: int = 100
        self.next_boss_milestone: int = 100
        self.boss_spawn_count: int = 0

    @property
    def current_stage(self) -> StageConfig:
        return STAGES[self.stage_idx]

    def start_stage(
        self,
        stage_idx: int,
        keep_scaling: bool = False,
        max_monsters: int = 300,
        player_pos: tuple[float, float] = (640.0, 360.0),
    ) -> list[Enemy]:
        self.stage_idx = max(0, min(len(STAGES) - 1, stage_idx))
        self.wave_idx = 1
        self.stage_cleared = False
        self.stage_clear_timer = 0.0
        self.max_monsters = max(100, min(1000, int(max_monsters)))
        self.mobs_spawned = 0
        self.stage_kills = 0
        self.next_power_milestone = 100
        self.next_boss_milestone = 100
        self.boss_spawn_count = 0

        if not keep_scaling:
            step = max(0, self.stage_idx - 1)
            # Tăng độ khó hiện nay thêm +20% (0.78 -> 0.936, 0.85 -> 1.02)
            self.power_mult = 0.78 * 1.20 * (1.08 ** step)
            self.speed_mult = min(1.75, 0.85 * 1.20 * (1.04 ** step))
        else:
            self.power_mult = min(2.9, self.power_mult * random.uniform(1.06, 1.12))
            self.speed_mult = min(1.85, self.speed_mult * random.uniform(1.03, 1.06))
        st = self.current_stage
        initial = self._spawn_wave(player_pos[0], player_pos[1])
        if st.theme != "dojo":
            self.banner_text = f"{st.name} — Bản đồ vô hạn • {self.max_monsters} quái"
        else:
            self.banner_text = f"{st.name} — {st.subtitle}"
        self.banner_timer = 2.8
        return initial

    def _random_spawn_pos(self, px: float = 640.0, py: float = 360.0) -> tuple[float, float]:
        if self.current_stage.theme == "dojo":
            return ARENA_RIGHT - 80, ARENA_TOP + 80
        # Sinh quái xung quanh tầm nhìn người chơi trên bản đồ vô hạn
        ang = random.uniform(0.0, math.tau)
        dist = random.uniform(520.0, 740.0)
        return px + math.cos(ang) * dist, py + math.sin(ang) * dist * 0.72

    def _spawn_wave(self, px: float = 640.0, py: float = 360.0) -> list[Enemy]:
        st = self.current_stage
        if st.theme == "dojo":
            return [
                Enemy("dummy", 880.0, 250.0, custom_name="Mộc Nhân Giáp", bounded_arena=True),
                Enemy("dummy", 960.0, 360.0, custom_name="Mộc Nhân Ất", bounded_arena=True),
                Enemy("dummy", 880.0, 470.0, custom_name="Mộc Nhân Bính", bounded_arena=True),
            ]

        remaining = max(0, self.max_monsters - self.mobs_spawned)
        if remaining <= 0:
            return []

        pool_by_theme = {
            "bamboo": ["bamboo_archer", "bamboo_archer", "cultist", "bandit", "wolf", "orc_raider"],
            "temple": ["dark_mage", "cultist", "bamboo_archer", "blood_warlock", "skeleton_warrior", "orc_raider"],
            "ice": ["frost_archer", "ice_spirit", "dark_mage", "frost_archer", "frost_spider", "wolf"],
            "blood": ["blood_warlock", "crimson_imp", "frost_archer", "dark_mage", "blood_golem", "frost_spider"],
        }
        pool = pool_by_theme.get(st.theme, ["bandit", "wolf"])

        batch_size = min(remaining, max(5, st.base_enemies - 2 + min(8, (self.wave_idx - 1))))
        enemies: list[Enemy] = []
        for _ in range(batch_size):
            kind = random.choice(pool)
            sx, sy = self._random_spawn_pos(px, py)
            enemies.append(
                Enemy(
                    kind,
                    sx,
                    sy,
                    hp_scale=self.power_mult,
                    speed_scale=self.speed_mult,
                    dmg_scale=max(0.90, (0.80 + (self.power_mult - 0.936) * 0.35) * 1.20),
                    bounded_arena=False,
                )
            )
        self.mobs_spawned += len(enemies)

        self.banner_text = (
            f"{st.name} — Đợt {self.wave_idx}  •  Diệt {min(self.stage_kills, self.max_monsters)}/{self.max_monsters}  •  Quái x{self.power_mult:.2f}"
        )
        self.banner_timer = 2.2
        return enemies

    def _spawn_milestone_boss(self, tier: int, px: float = 640.0, py: float = 360.0) -> Enemy:
        from game.entities.enemy import ENEMY_STATS

        st = self.current_stage
        boss_rotation = ("boss_reaper", "boss_angel", "boss_hell", "boss_blade", "boss_monk", "boss_ice", "boss_blood")
        if tier == 1 and st.boss_kind:
            boss_kind = st.boss_kind
            base_name = ENEMY_STATS[boss_kind]["name"]
        else:
            boss_kind = boss_rotation[(tier - 2) % len(boss_rotation)]
            base_name = ENEMY_STATS[boss_kind]["name"]
        boss_name = base_name if tier == 1 else f"{base_name} [Cấp {tier}]"

        bx, by = self._random_spawn_pos(px, py)
        hp_scale = max(0.90, self.power_mult * 0.80) * (1.0 + (tier - 1) * 0.30)
        speed_scale = min(1.85, self.speed_mult * (1.0 + (tier - 1) * 0.05))
        dmg_scale = max(0.96, (0.85 + (self.power_mult - 0.936) * 0.30) * 1.20) * (1.0 + (tier - 1) * 0.14)
        boss = Enemy(
            boss_kind,
            bx,
            by,
            hp_scale=hp_scale,
            speed_scale=speed_scale,
            dmg_scale=dmg_scale,
            custom_name=boss_name,
            boss_tier=tier,
            bounded_arena=False,
        )
        self.banner_text = f"BOSS CẤP {tier} XUẤT HIỆN: {boss_name}!"
        self.banner_timer = 3.2
        return boss

    def update(
        self,
        dt: float,
        enemies: list[Enemy],
        killed_now: int = 0,
        player_pos: tuple[float, float] = (640.0, 360.0),
    ) -> tuple[list[Enemy], bool]:
        """Cập nhật tiến trình diệt quái, gọi Boss mỗi 100 con và thắng ải khi đạt max_monsters."""
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)

        st = self.current_stage
        if st.theme == "dojo":
            return [], False

        px, py = player_pos
        if killed_now > 0:
            self.stage_kills += killed_now

        # Quái bị bỏ lại quá xa trên bản đồ vô hạn sẽ tự dịch chuyển lại gần viền màn hình
        for e in enemies:
            if e.alive and math.hypot(e.x - px, e.y - py) > 1350.0:
                e.x, e.y = self._random_spawn_pos(px, py)

        # Quái chỉ tăng sức mạnh (+6–12%) và tốc độ nhẹ sau mỗi 100 quái bị hạ
        power_upgraded = False
        while self.stage_kills >= self.next_power_milestone:
            self.power_mult *= random.uniform(1.06, 1.12)
            self.speed_mult = min(1.65, self.speed_mult * random.uniform(1.03, 1.06))
            self.next_power_milestone += 100
            power_upgraded = True

        spawned: list[Enemy] = []
        while self.stage_kills >= self.next_boss_milestone and self.next_boss_milestone <= self.max_monsters:
            self.boss_spawn_count += 1
            spawned.append(self._spawn_milestone_boss(self.boss_spawn_count, px, py))
            self.next_boss_milestone += 100

        living = [e for e in enemies if e.alive]
        living_mobs = [e for e in living if not e.is_boss]
        if self.mobs_spawned < self.max_monsters and len(living_mobs) <= 3:
            self.wave_idx += 1
            spawned.extend(self._spawn_wave(px, py))

        if spawned:
            if power_upgraded and not any(e.is_boss for e in spawned):
                self.banner_text = f"Đạt mốc {self.next_power_milestone - 100} quái — Quái x{self.power_mult:.2f} sức mạnh!"
                self.banner_timer = 2.6
            return spawned, False

        if (
            not self.stage_cleared
            and not living
            and self.mobs_spawned >= self.max_monsters
            and self.stage_kills >= self.max_monsters
            and self.next_boss_milestone > self.max_monsters
        ):
            self.stage_cleared = True
            return [], True

        return [], False
