"""Kết xuất bản đồ 2D Pixel Kiếm Hiệp vô hạn theo Chunk + tiểu cảnh giàu chi tiết + ánh sáng HD-2D."""

from collections import OrderedDict
from dataclasses import dataclass
import math
import random
import pygame

from game.config import (
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TILE_SIZE,
)
from game.graphics.tilesets import (
    get_theme_tiles,
    make_bamboo_prop,
    make_brazier_prop,
    make_lantern_sprite,
    make_pillar_prop,
    make_rock_prop,
    make_shrub_prop,
    make_stele_prop,
    make_sword_relic_prop,
    make_tree_prop,
    make_wall_tile,
    make_weapon_rack_prop,
)

CHUNK_TILES = 8
CHUNK_PX = CHUNK_TILES * TILE_SIZE  # 256x256
MAX_CACHED_CHUNKS = 96


@dataclass(frozen=True)
class SceneryProp:
    """Một vật thể cảnh quan có tọa độ chân (foot_y) để Y-sort với nhân vật."""

    x: float
    y: float  # Tâm chân chạm đất (foot_y)
    surf: pygame.Surface
    glow_color: tuple[int, int, int] | None = None
    glow_offset_y: float = -22.0


def _make_radial_glow(radius: int, color: tuple[int, int, int], max_alpha: int = 85) -> pygame.Surface:
    import numpy as np
    size = radius * 2
    yy, xx = np.mgrid[0:size, 0:size]
    dist = np.hypot(xx - radius + 0.5, yy - radius + 0.5)
    falloff = np.clip(1.0 - dist / max(1, radius), 0.0, 1.0) ** 2.4
    strength = (max_alpha / 255.0) * falloff
    rgb = np.zeros((size, size, 3), dtype=np.uint8)
    for c_idx in range(3):
        rgb[:, :, c_idx] = np.clip(color[c_idx] * strength, 0, 255).astype(np.uint8)
    surf = pygame.Surface((size, size))
    pygame.surfarray.pixels3d(surf)[:] = rgb.swapaxes(0, 1)
    return surf


class MapRenderer:
    """Quản lý Võ Quán cố định và bản đồ vô hạn kết xuất theo Chunk + tiểu cảnh đa tầng."""

    def __init__(self) -> None:
        self._dojo_surface: pygame.Surface | None = None
        self._dojo_props: list[SceneryProp] = []
        self._chunk_cache: OrderedDict[tuple[str, int, int], tuple[pygame.Surface, list[SceneryProp]]] = OrderedDict()
        self._prop_bank: dict[str, dict[str, list[pygame.Surface]]] = {}
        self._ambient_dots: list[list[float]] = []
        self._current_theme: str = "dojo"
        self._glow_cache: dict[tuple[int, int, int], pygame.Surface] = {}
        self._vignette: pygame.Surface | None = None
        self._ink_mist: pygame.Surface | None = None

    def _theme_glow_color(self, theme: str) -> tuple[int, int, int]:
        return {
            "dojo": (236, 188, 108),
            "bamboo": (132, 206, 174),
            "temple": (218, 96, 78),
            "ice": (176, 218, 236),
            "blood": (224, 68, 66),
        }.get(theme, (224, 188, 118))

    def _theme_border_color(self, theme: str) -> tuple[int, int, int]:
        return {
            "dojo": (184, 162, 122),
            "bamboo": (118, 152, 136),
            "temple": (172, 92, 82),
            "ice": (158, 184, 198),
            "blood": (182, 62, 62),
        }.get(theme, (164, 154, 136))

    def _ensure_prop_bank(self, theme: str) -> dict[str, list[pygame.Surface]]:
        if theme in self._prop_bank:
            return self._prop_bank[theme]
        glow_rgb = self._theme_glow_color(theme)
        bank = {
            "tree": [make_tree_prop(theme, i) for i in range(4)],
            "rock": [make_rock_prop(theme, i) for i in range(3)],
            "shrub": [make_shrub_prop(theme, i) for i in range(3)],
            "pillar": [make_pillar_prop(theme)],
            "stele": [make_stele_prop(theme)],
            "brazier": [make_brazier_prop(glow_rgb)],
            "lantern": [make_lantern_sprite(glow_rgb)],
            "sword_relic": [make_sword_relic_prop(theme)],
            "bamboo_small": [make_bamboo_prop(0), make_bamboo_prop(1)],
            "rack": [make_weapon_rack_prop()],
        }
        self._prop_bank[theme] = bank
        return bank

    def prepare_theme(self, theme: str) -> None:
        self._current_theme = theme
        self._ensure_prop_bank(theme)
        if theme == "dojo" and self._dojo_surface is None:
            self._dojo_surface, self._dojo_props = self._build_dojo_surface()
        self._init_ambient_particles(theme)

    def _init_ambient_particles(self, theme: str) -> None:
        rng = random.Random(theme)
        self._ambient_dots.clear()
        count = 20 if theme == "dojo" else 42
        for _ in range(count):
            self._ambient_dots.append([
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(0, SCREEN_HEIGHT),
                rng.uniform(14.0, 38.0),
                rng.uniform(1.8, 3.8),
                rng.uniform(0.0, math.tau),
            ])

    def _build_dojo_surface(self) -> tuple[pygame.Surface, list[SceneryProp]]:
        theme = "dojo"
        surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        tiles = get_theme_tiles(theme)
        rng = random.Random(42)

        cols = (SCREEN_WIDTH + TILE_SIZE - 1) // TILE_SIZE
        rows = (SCREEN_HEIGHT + TILE_SIZE - 1) // TILE_SIZE
        for ty in range(rows):
            for tx in range(cols):
                tile = tiles[(tx * 3 + ty * 7 + rng.randint(0, 3)) % len(tiles)]
                surf.blit(tile, (tx * TILE_SIZE, ty * TILE_SIZE))

        wall_tile = make_wall_tile((66, 48, 36), (48, 34, 26), (32, 22, 16))
        for tx in range(cols):
            surf.blit(wall_tile, (tx * TILE_SIZE, 0))
            surf.blit(wall_tile, (tx * TILE_SIZE, TILE_SIZE))
            surf.blit(wall_tile, (tx * TILE_SIZE, SCREEN_HEIGHT - TILE_SIZE * 3))
            surf.blit(wall_tile, (tx * TILE_SIZE, SCREEN_HEIGHT - TILE_SIZE * 2))
            surf.blit(wall_tile, (tx * TILE_SIZE, SCREEN_HEIGHT - TILE_SIZE))
        for ty in range(2, rows - 3):
            surf.blit(wall_tile, (0, ty * TILE_SIZE))
            surf.blit(wall_tile, (SCREEN_WIDTH - TILE_SIZE, ty * TILE_SIZE))

        arena_rect = pygame.Rect(
            ARENA_LEFT - 12,
            ARENA_TOP - 12,
            ARENA_RIGHT - ARENA_LEFT + 24,
            ARENA_BOTTOM - ARENA_TOP + 24,
        )
        border_col = self._theme_border_color(theme)
        pygame.draw.rect(surf, border_col, arena_rect, 2)

        cx = (ARENA_LEFT + ARENA_RIGHT) // 2
        cy = (ARENA_TOP + ARENA_BOTTOM) // 2
        emblem_surf = pygame.Surface((260, 260), pygame.SRCALPHA)
        emblem_col = (*border_col, 42)
        pygame.draw.circle(emblem_surf, emblem_col, (130, 130), 116, 3)
        pygame.draw.circle(emblem_surf, emblem_col, (130, 130), 82, 2)
        for i in range(8):
            ang = i * math.pi / 4
            p1 = (130 + int(math.cos(ang) * 82), 130 + int(math.sin(ang) * 82))
            p2 = (130 + int(math.cos(ang) * 116), 130 + int(math.sin(ang) * 116))
            pygame.draw.line(emblem_surf, emblem_col, p1, p2, 2)
        surf.blit(emblem_surf, emblem_surf.get_rect(center=(cx, cy)))

        bank = self._ensure_prop_bank(theme)
        glow_rgb = self._theme_glow_color(theme)
        props: list[SceneryProp] = [
            SceneryProp(94, 118, bank["bamboo_small"][0]),
            SceneryProp(SCREEN_WIDTH - 94, 118, bank["bamboo_small"][1]),
            SceneryProp(94, SCREEN_HEIGHT - 126, bank["bamboo_small"][1]),
            SceneryProp(SCREEN_WIDTH - 94, SCREEN_HEIGHT - 126, bank["bamboo_small"][0]),
            SceneryProp(210, 112, bank["rack"][0]),
            SceneryProp(SCREEN_WIDTH - 210, 112, bank["rack"][0]),
            SceneryProp(410, 110, bank["brazier"][0], glow_rgb, -24.0),
            SceneryProp(SCREEN_WIDTH - 410, 110, bank["brazier"][0], glow_rgb, -24.0),
            SceneryProp(ARENA_LEFT + 26, ARENA_TOP + 22, bank["lantern"][0], glow_rgb, -28.0),
            SceneryProp(ARENA_RIGHT - 26, ARENA_TOP + 22, bank["lantern"][0], glow_rgb, -28.0),
            SceneryProp(ARENA_LEFT + 26, ARENA_BOTTOM - 8, bank["lantern"][0], glow_rgb, -28.0),
            SceneryProp(ARENA_RIGHT - 26, ARENA_BOTTOM - 8, bank["lantern"][0], glow_rgb, -28.0),
            SceneryProp(152, 116, bank["stele"][0]),
            SceneryProp(SCREEN_WIDTH - 152, 116, bank["rock"][0]),
        ]
        return surf, props

    def _paint_ground_landmark(self, surf: pygame.Surface, theme: str, rng: random.Random) -> None:
        """Vẽ hồ nước nông, mảng tuyết, vết nứt dung nham hoặc trận đồ cổ lên mặt đất Chunk."""
        cx = rng.randint(76, CHUNK_PX - 76)
        cy = rng.randint(76, CHUNK_PX - 76)
        decal = pygame.Surface((120, 90), pygame.SRCALPHA)
        if theme == "bamboo":
            # Hồ sen nhỏ xanh ngọc
            pygame.draw.ellipse(decal, (28, 72, 74, 145), (10, 16, 100, 58))
            pygame.draw.ellipse(decal, (42, 106, 104, 155), (18, 22, 84, 44))
            pygame.draw.circle(decal, (68, 152, 82, 220), (44, 42), 9)
            pygame.draw.circle(decal, (76, 164, 88, 220), (74, 48), 8)
            pygame.draw.circle(decal, (248, 154, 184, 240), (74, 46), 3)
        elif theme == "temple":
            # Trận đồ đá cổ khảm tím
            pygame.draw.circle(decal, (132, 106, 164, 65), (60, 45), 38, 2)
            pygame.draw.circle(decal, (164, 124, 214, 55), (60, 45), 24, 2)
            for i in range(6):
                a = i * math.tau / 6
                pygame.draw.line(
                    decal,
                    (156, 118, 198, 60),
                    (60 + int(math.cos(a) * 14), 45 + int(math.sin(a) * 14)),
                    (60 + int(math.cos(a) * 38), 45 + int(math.sin(a) * 38)),
                    2,
                )
        elif theme == "ice":
            # Mặt hồ đóng băng nứt ánh xanh
            pygame.draw.ellipse(decal, (124, 206, 238, 130), (10, 14, 100, 62))
            pygame.draw.ellipse(decal, (192, 244, 255, 115), (22, 22, 76, 42))
            pygame.draw.line(decal, (238, 252, 255, 160), (28, 36), (62, 46), 2)
            pygame.draw.line(decal, (238, 252, 255, 160), (62, 46), (86, 34), 2)
        else:
            # Vết nứt huyết ma & trận văn đỏ
            pygame.draw.circle(decal, (168, 32, 46, 72), (60, 45), 36, 2)
            pygame.draw.line(decal, (220, 48, 62, 135), (26, 30), (60, 46), 2)
            pygame.draw.line(decal, (220, 48, 62, 135), (60, 46), (92, 58), 2)
            pygame.draw.line(decal, (245, 92, 92, 120), (60, 46), (48, 70), 2)
        surf.blit(decal, decal.get_rect(center=(cx, cy)))

    def _bake_chunk(self, theme: str, chunk_x: int, chunk_y: int) -> tuple[pygame.Surface, list[SceneryProp]]:
        surf = pygame.Surface((CHUNK_PX, CHUNK_PX))
        tiles = get_theme_tiles(theme)
        bank = self._ensure_prop_bank(theme)
        glow_rgb = self._theme_glow_color(theme)

        seed_val = ((hash(theme) & 0xFFFF) * 1009) ^ (chunk_x * 73856093) ^ (chunk_y * 19349663)
        rng = random.Random(seed_val)

        # Màu lối mòn đá lát thủy mặc uốn lượn tự nhiên khắp thế giới
        path_col = {
            "bamboo": (116, 124, 114, 118),
            "temple": (118, 112, 104, 118),
            "ice": (174, 192, 202, 118),
            "blood": (96, 62, 64, 118),
        }.get(theme, (112, 108, 98, 110))
        path_surf = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        pygame.draw.rect(path_surf, path_col, (2, 2, TILE_SIZE - 4, TILE_SIZE - 4), border_radius=6)

        for ty in range(CHUNK_TILES):
            wy = chunk_y * CHUNK_TILES + ty
            for tx in range(CHUNK_TILES):
                wx = chunk_x * CHUNK_TILES + tx
                idx = abs((wx * 3 + wy * 7 + rng.randint(0, 3))) % len(tiles)
                surf.blit(tiles[idx], (tx * TILE_SIZE, ty * TILE_SIZE))

                # Đường mòn cổ đạo uốn lượn dọc ngang nối các vùng đất
                road_y = math.sin(wx * 0.13) * 2.6 + math.cos(wx * 0.04) * 4.0
                road_x = math.sin(wy * 0.11) * 2.6 + math.cos(wy * 0.035) * 4.0
                if abs((wy % 22) - 11 - road_y) < 1.35 or abs((wx % 26) - 13 - road_x) < 1.35:
                    surf.blit(path_surf, (tx * TILE_SIZE, ty * TILE_SIZE))

        # Vệt loang mực tàu & sương giấy xuyến mềm trên từng chunk tạo chiều sâu tranh Thủy Mặc
        wash_surf = pygame.Surface((CHUNK_PX, CHUNK_PX), pygame.SRCALPHA)
        for _ in range(3):
            wx_l = rng.randint(20, CHUNK_PX - 20)
            wy_l = rng.randint(20, CHUNK_PX - 20)
            wr = rng.randint(36, 78)
            wh = int(wr * rng.uniform(0.45, 0.72))
            is_dark = rng.random() < 0.58
            w_col = (14, 16, 18, 34) if is_dark else (218, 216, 204, 18)
            pygame.draw.ellipse(wash_surf, w_col, (wx_l - wr, wy_l - wh, wr * 2, wh * 2))
        surf.blit(wash_surf, (0, 0))

        if (chunk_x * 3 + chunk_y * 5) % 4 == 0:
            self._paint_ground_landmark(surf, theme, rng)

        # Sinh 4..7 tiểu cảnh có chiều sâu trên mỗi Chunk
        props: list[SceneryProp] = []
        base_wx = chunk_x * CHUNK_PX
        base_wy = chunk_y * CHUNK_PX
        placed_pts: list[tuple[float, float]] = []

        prop_count = rng.randint(4, 7)
        for _ in range(prop_count):
            lx = rng.uniform(28.0, CHUNK_PX - 28.0)
            ly = rng.uniform(34.0, CHUNK_PX - 16.0)
            if any(math.hypot(lx - px, ly - py) < 58.0 for px, py in placed_pts):
                continue
            placed_pts.append((lx, ly))
            wx = base_wx + lx
            wy = base_wy + ly

            roll = rng.random()
            if roll < 0.30:
                s = rng.choice(bank["tree"])
                props.append(SceneryProp(wx, wy, s))
            elif roll < 0.56:
                s = rng.choice(bank["shrub"])
                props.append(SceneryProp(wx, wy, s))
            elif roll < 0.72:
                s = rng.choice(bank["rock"])
                props.append(SceneryProp(wx, wy, s))
            elif roll < 0.82:
                s = bank["pillar"][0]
                props.append(SceneryProp(wx, wy, s))
            elif roll < 0.90:
                s = bank["stele"][0] if rng.random() < 0.6 else bank["sword_relic"][0]
                props.append(SceneryProp(wx, wy, s))
            elif roll < 0.96:
                s = bank["brazier"][0]
                props.append(SceneryProp(wx, wy, s, glow_rgb, -24.0))
            else:
                s = bank["lantern"][0]
                props.append(SceneryProp(wx, wy, s, glow_rgb, -28.0))

        return surf, props

    def _get_chunk(self, theme: str, chunk_x: int, chunk_y: int) -> tuple[pygame.Surface, list[SceneryProp]]:
        key = (theme, chunk_x, chunk_y)
        cached = self._chunk_cache.get(key)
        if cached is not None:
            self._chunk_cache.move_to_end(key)
            return cached
        built = self._bake_chunk(theme, chunk_x, chunk_y)
        self._chunk_cache[key] = built
        if len(self._chunk_cache) > MAX_CACHED_CHUNKS:
            self._chunk_cache.popitem(last=False)
        return built

    def get_visible_props(self, theme: str, cam_x: float = 0.0, cam_y: float = 0.0) -> list[SceneryProp]:
        if theme == "dojo":
            if self._dojo_surface is None:
                self.prepare_theme("dojo")
            return self._dojo_props

        min_cx = math.floor((cam_x - 80) / CHUNK_PX)
        max_cx = math.floor((cam_x + SCREEN_WIDTH + 80) / CHUNK_PX)
        min_cy = math.floor((cam_y - 80) / CHUNK_PX)
        max_cy = math.floor((cam_y + SCREEN_HEIGHT + 110) / CHUNK_PX)

        out: list[SceneryProp] = []
        for cy in range(min_cy, max_cy + 1):
            for cx in range(min_cx, max_cx + 1):
                _, cprops = self._get_chunk(theme, cx, cy)
                out.extend(cprops)
        return out

    def draw_prop(self, screen: pygame.Surface, prop: SceneryProp, offset: tuple[int, int]) -> None:
        ox, oy = offset
        px = int(prop.x) + ox
        py = int(prop.y) + oy
        screen.blit(prop.surf, prop.surf.get_rect(midbottom=(px, py)))

    def draw_prop_glows(
        self,
        screen: pygame.Surface,
        props: list[SceneryProp],
        time_sec: float,
        offset: tuple[int, int],
    ) -> None:
        ox, oy = offset
        for prop in props:
            col = prop.glow_color
            if col is None:
                continue
            sx = int(prop.x) + ox
            sy = int(prop.y + prop.glow_offset_y) + oy
            if sx < -140 or sx > SCREEN_WIDTH + 140 or sy < -140 or sy > SCREEN_HEIGHT + 140:
                continue
            pulse = 0.88 + 0.12 * math.sin(time_sec * 3.4 + prop.x * 0.04 + prop.y * 0.02)
            quant_size = int(176 * round(pulse * 12) / 12)
            cache_key = (col[0], col[1], col[2], quant_size)
            glow_surf = self._glow_cache.get(cache_key)
            if glow_surf is None:
                base_glow = self._glow_cache.get(col)
                if base_glow is None:
                    base_glow = _make_radial_glow(88, col, max_alpha=95)
                    self._glow_cache[col] = base_glow
                glow_surf = pygame.transform.scale(base_glow, (quant_size, quant_size))
                self._glow_cache[cache_key] = glow_surf
            screen.blit(
                glow_surf,
                glow_surf.get_rect(center=(sx, sy)),
                special_flags=pygame.BLEND_RGB_ADD,
            )

    def draw(
        self,
        screen: pygame.Surface,
        theme: str,
        dt: float,
        time_sec: float,
        shake_offset: tuple[int, int] = (0, 0),
        cam_x: float = 0.0,
        cam_y: float = 0.0,
    ) -> None:
        if theme != self._current_theme:
            self.prepare_theme(theme)

        if theme == "dojo":
            if self._dojo_surface is None:
                self.prepare_theme("dojo")
            screen.blit(self._dojo_surface, shake_offset)
        else:
            ox = shake_offset[0] - int(round(cam_x))
            oy = shake_offset[1] - int(round(cam_y))
            min_cx = math.floor((cam_x - 32) / CHUNK_PX)
            max_cx = math.floor((cam_x + SCREEN_WIDTH + 32) / CHUNK_PX)
            min_cy = math.floor((cam_y - 32) / CHUNK_PX)
            max_cy = math.floor((cam_y + SCREEN_HEIGHT + 32) / CHUNK_PX)
            for cy in range(min_cy, max_cy + 1):
                for cx in range(min_cx, max_cx + 1):
                    chunk_surf, _ = self._get_chunk(theme, cx, cy)
                    screen.blit(chunk_surf, (cx * CHUNK_PX + ox, cy * CHUNK_PX + oy))

            if self._vignette is None:
                vig = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                # Viền tranh thủy mặc dịu mắt: tối mực ở mép ngoài + chỉ giấy xuyến mảnh
                pygame.draw.rect(vig, (10, 12, 14, 92), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), 26)
                pygame.draw.rect(vig, (186, 180, 164, 34), (10, 10, SCREEN_WIDTH - 20, SCREEN_HEIGHT - 20), 1)
                self._vignette = vig
            screen.blit(self._vignette, (0, 0))

    def draw_weather_and_glows(
        self,
        screen: pygame.Surface,
        theme: str,
        dt: float,
        time_sec: float,
        props: list[SceneryProp],
        world_offset: tuple[int, int],
        shake_offset: tuple[int, int] = (0, 0),
    ) -> None:
        self.draw_prop_glows(screen, props, time_sec, world_offset)

        # Dải sương khói thủy mặc trôi nhẹ qua chiến trường
        if theme != "dojo":
            if self._ink_mist is None:
                m = pygame.Surface((520, 84), pygame.SRCALPHA)
                pygame.draw.ellipse(m, (212, 214, 206, 16), (0, 8, 520, 68))
                pygame.draw.ellipse(m, (236, 232, 220, 12), (80, 22, 360, 40))
                self._ink_mist = m
            mx1 = int((time_sec * 18.0) % (SCREEN_WIDTH + 520)) - 520
            mx2 = int((time_sec * 12.0 + 680.0) % (SCREEN_WIDTH + 520)) - 520
            screen.blit(self._ink_mist, (mx1, 130))
            screen.blit(self._ink_mist, (mx2, 470))

        p_col = {
            "dojo": (228, 204, 152, 110),
            "bamboo": (176, 198, 184, 125),
            "temple": (214, 118, 96, 120),
            "ice": (224, 234, 240, 155),
            "blood": (218, 72, 68, 140),
        }.get(theme, (216, 214, 204, 110))

        for dot in self._ambient_dots:
            dot[4] += dt * 1.6
            if theme == "blood":
                dot[1] -= dot[2] * dt
                dot[0] += math.sin(dot[4]) * 18.0 * dt
            else:
                dot[1] += dot[2] * dt
                dot[0] += (18.0 + math.sin(dot[4]) * 20.0) * dt
            dot[0] %= SCREEN_WIDTH
            dot[1] %= SCREEN_HEIGHT
            px = int(dot[0]) + shake_offset[0]
            py = int(dot[1]) + shake_offset[1]
            r = max(1, int(dot[3]))
            pygame.draw.circle(screen, p_col[:3], (px, py), r)
