"""Sinh gạch nền, tường và tiểu cảnh pixel art bằng NumPy cho 5 khu vực."""

import numpy as np
import pygame

from game.config import TILE_SIZE


def _array_to_surface(arr: np.ndarray, alpha: bool = False) -> pygame.Surface:
    if alpha:
        surf = pygame.Surface((arr.shape[1], arr.shape[0]), pygame.SRCALPHA)
        pygame.surfarray.pixels3d(surf)[:] = arr[:, :, :3].swapaxes(0, 1)
        pygame.surfarray.pixels_alpha(surf)[:] = arr[:, :, 3].swapaxes(0, 1)
        return surf
    surf = pygame.Surface((arr.shape[1], arr.shape[0]))
    pygame.surfarray.pixels3d(surf)[:] = arr[:, :, :3].swapaxes(0, 1)
    return surf


def make_stone_tile(
    base_rgb: tuple[int, int, int],
    seam_rgb: tuple[int, int, int],
    highlight_rgb: tuple[int, int, int],
    seed: int = 0,
    moss_rgb: tuple[int, int, int] | None = None,
) -> pygame.Surface:
    """Sinh ô gạch nền Thủy Mặc (sắc mực loang + thớ giấy xuyến + mạch đá cổ) phóng 32x32."""
    rng = np.random.default_rng(seed)
    grid = np.zeros((16, 16, 3), dtype=np.uint8)
    grid[:, :] = base_rgb

    # Thớ giấy xuyến & loang mực nhẹ tự nhiên theo chiều ngang/chéo
    yy, xx = np.mgrid[0:16, 0:16]
    wash = (np.sin((xx + seed * 3) * 0.45) * np.cos((yy + seed * 2) * 0.42) * 5.0).astype(np.int16)
    noise = rng.integers(-4, 5, size=(16, 16, 1))
    grid = np.clip(grid.astype(np.int16) + wash[:, :, None] + noise, 0, 255).astype(np.uint8)

    # Nét cọ mạch đá thủy mặc mảnh, không gắt
    grid[0, :] = seam_rgb
    grid[:, 0] = seam_rgb
    if seed % 2 == 0:
        grid[8, 1:15] = seam_rgb
        grid[8:, 8] = seam_rgb
    else:
        grid[7, 1:15] = seam_rgb
        grid[:7, 10] = seam_rgb

    # Viền sáng sương mờ trên trái
    grid[1, 1:14] = highlight_rgb
    grid[1:14, 1] = highlight_rgb

    # Chấm mực rêu / tuyết / chu sa loang nhẹ
    if moss_rgb is not None and (seed % 3 == 0):
        for _ in range(rng.integers(3, 7)):
            rx, ry = int(rng.integers(2, 14)), int(rng.integers(2, 14))
            grid[ry, rx] = moss_rgb

    small = _array_to_surface(grid)
    return pygame.transform.scale(small, (TILE_SIZE, TILE_SIZE))


def make_wood_floor_tile(seed: int = 0) -> pygame.Surface:
    """Ô sàn Võ Quán Thủy Mặc (giấy xuyến cổ ngả trầm & nét mực tàu)."""
    rng = np.random.default_rng(seed + 101)
    grid = np.zeros((16, 16, 3), dtype=np.uint8)
    base = np.array([72, 68, 60], dtype=np.int16)
    grid[:, :] = base
    for y in range(16):
        plank_shift = ((y // 4 + seed) % 3 - 1) * 4
        grid[y, :] = np.clip(base + plank_shift + rng.integers(-3, 4, size=(16, 3)), 0, 255)
    seam = (44, 42, 38)
    grid[0, :] = seam
    grid[4, :] = seam
    grid[8, :] = seam
    grid[12, :] = seam
    joint_x = (seed * 5 + 3) % 14 + 1
    grid[:4, joint_x] = seam
    grid[8:12, (joint_x + 7) % 14 + 1] = seam
    return pygame.transform.scale(_array_to_surface(grid), (TILE_SIZE, TILE_SIZE))


def make_wall_tile(top_rgb: tuple[int, int, int], front_rgb: tuple[int, int, int], trim_rgb: tuple[int, int, int]) -> pygame.Surface:
    """Tường đá/gỗ bao quanh đấu trường."""
    grid = np.zeros((16, 16, 3), dtype=np.uint8)
    grid[:6, :] = top_rgb
    grid[6, :] = trim_rgb
    grid[7:, :] = front_rgb
    grid[7:, 0] = trim_rgb
    grid[11, :] = trim_rgb
    grid[7:11, 8] = trim_rgb
    grid[12:, 4] = trim_rgb
    grid[12:, 12] = trim_rgb
    return pygame.transform.scale(_array_to_surface(grid), (TILE_SIZE, TILE_SIZE))


def make_lantern_sprite(glow_rgb: tuple[int, int, int]) -> pygame.Surface:
    """Đèn lồng / hỏa đỉnh pixel 16x24."""
    arr = np.zeros((24, 16, 4), dtype=np.uint8)
    # Cột gỗ / chân đế
    arr[2:22, 7:9] = (48, 36, 32, 255)
    arr[20:23, 5:11] = (64, 48, 42, 255)
    # Mái đèn
    arr[3:5, 4:12] = (32, 28, 36, 255)
    arr[1:3, 6:10] = (54, 44, 48, 255)
    # Lồng phát sáng
    arr[5:12, 5:11] = (*glow_rgb, 255)
    arr[6:11, 6:10] = (
        min(255, glow_rgb[0] + 55),
        min(255, glow_rgb[1] + 55),
        min(255, glow_rgb[2] + 55),
        255,
    )
    arr[12:13, 5:11] = (38, 30, 34, 255)
    return pygame.transform.scale(_array_to_surface(arr, alpha=True), (32, 48))


def make_bamboo_prop(seed: int = 0) -> pygame.Surface:
    """Bụi trúc thủy mặc (thân mực tàu pha ngọc loang + lá trúc chấm mực)."""
    arr = np.zeros((32, 16, 4), dtype=np.uint8)
    cols = [4, 7, 11] if seed % 2 == 0 else [3, 8, 12]
    for idx, x in enumerate(cols):
        y_top = 2 + idx * 2
        arr[y_top:31, x : x + 2] = (34, 48, 44, 255)
        arr[y_top:31, x] = (72, 102, 92, 255)
        for node_y in range(y_top + 4, 30, 6):
            arr[node_y, x : x + 2] = (18, 24, 24, 255)
            arr[node_y - 1 : node_y + 1, max(0, x - 2) : x] = (92, 124, 110, 255)
            if x + 3 < 16:
                arr[node_y - 2 : node_y, x + 2 : x + 4] = (54, 78, 70, 255)
    return pygame.transform.scale(_array_to_surface(arr, alpha=True), (32, 64))


def _add_ground_shadow(surf: pygame.Surface, width_ratio: float = 0.78, height: int = 10) -> pygame.Surface:
    """Vẽ bóng mực loang mềm dưới chân tiểu cảnh."""
    w, h = surf.get_size()
    out = pygame.Surface((w, h + 4), pygame.SRCALPHA)
    sh_w = max(8, int(w * width_ratio))
    pygame.draw.ellipse(out, (10, 12, 14, 125), ((w - sh_w) // 2, h - height + 2, sh_w, height))
    out.blit(surf, (0, 0))
    return out


def make_rock_prop(theme: str, seed: int = 0) -> pygame.Surface:
    """Tảng đá thủy mặc (nét mực đậm, vờn sáng giấy xuyến & chấm rêu/tuyết/chu sa)."""
    pal = {
        "dojo": ((64, 62, 58), (118, 114, 106), (30, 30, 28), (168, 62, 54)),
        "bamboo": ((56, 66, 62), (108, 122, 116), (26, 32, 30), (96, 134, 114)),
        "temple": ((62, 58, 56), (114, 108, 102), (28, 26, 26), (186, 72, 58)),
        "ice": ((82, 98, 108), (168, 188, 198), (38, 48, 56), (222, 232, 236)),
        "blood": ((46, 38, 40), (88, 74, 76), (20, 16, 18), (192, 54, 52)),
    }.get(theme, ((60, 62, 62), (112, 114, 112), (28, 30, 30), (140, 140, 132)))

    rng = np.random.default_rng(seed + 41)
    arr = np.zeros((14, 18, 4), dtype=np.uint8)
    for y in range(4, 13):
        span = 7 - abs(y - 9)
        left = max(1, 9 - span - (seed % 2))
        right = min(17, 9 + span + ((seed + 1) % 2))
        for x in range(left, right):
            col = pal[1] if y <= 6 or x <= left + 1 else (pal[2] if y >= 11 else pal[0])
            arr[y, x] = (*col, 255)
    # Rêu / tuyết / mạch dung nham bám trên đỉnh đá
    for _ in range(5):
        rx = int(rng.integers(5, 13))
        ry = int(rng.integers(4, 8))
        if arr[ry, rx, 3] > 0:
            arr[ry, rx] = (*pal[3], 255)
    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (48, 36)), width_ratio=0.85, height=9)


def make_shrub_prop(theme: str, seed: int = 0) -> pygame.Surface:
    """Bụi cỏ, hoa đào rơi, cụm băng nhỏ hoặc gai huyết tinh."""
    arr = np.zeros((14, 16, 4), dtype=np.uint8)
    if theme == "ice":
        cols = [(110, 212, 246, 255), (185, 242, 255, 255), (68, 138, 178, 255)]
        spikes = [(4, 6), (7, 3), (10, 5), (12, 8)] if seed % 2 == 0 else [(3, 7), (6, 4), (9, 2), (12, 6)]
        for bx, top_y in spikes:
            for y in range(top_y, 13):
                arr[y, bx] = cols[1] if y < top_y + 3 else cols[0]
                if bx + 1 < 16 and y > top_y + 1:
                    arr[y, bx + 1] = cols[2]
    elif theme == "blood":
        cols = [(178, 42, 58, 255), (245, 92, 96, 255), (86, 24, 34, 255)]
        spikes = [(4, 5), (8, 3), (11, 6)]
        for bx, top_y in spikes:
            for y in range(top_y, 13):
                arr[y, bx] = cols[1] if y == top_y else cols[0]
                if bx + 1 < 16 and y > top_y + 1:
                    arr[y, bx + 1] = cols[2]
    else:
        dark = (38, 86, 46, 255) if theme != "temple" else (48, 82, 58, 255)
        bright = (74, 158, 82, 255) if theme != "temple" else (84, 136, 92, 255)
        flower = (244, 148, 174, 255) if theme == "bamboo" else (196, 162, 244, 255)
        for bx, h_len in ((3, 5), (6, 7), (9, 6), (12, 5)):
            for step in range(h_len):
                y = 12 - step
                arr[y, bx] = bright if step >= h_len - 2 else dark
            if seed % 2 == 0 and h_len >= 6:
                arr[12 - h_len, bx] = flower
    return pygame.transform.scale(_array_to_surface(arr, alpha=True), (36, 30))


def make_tree_prop(theme: str, seed: int = 0) -> pygame.Surface:
    """Cây cổ thụ, cụm trúc lớn, tùng tuyết hoặc cây ma giới pixel art."""
    arr = np.zeros((32, 24, 4), dtype=np.uint8)
    rng = np.random.default_rng(seed + 77)

    if theme == "bamboo":
        # Khóm trúc thủy mặc: thân mực đậm – xám ngọc, lá chấm mực & điểm hoa đào chu sa
        for idx, x in enumerate((6, 10, 14, 17)):
            top_y = 3 + (idx % 2) * 3
            arr[top_y:30, x : x + 2] = (32, 46, 42, 255)
            arr[top_y:30, x] = (74, 102, 92, 255)
            for ny in range(top_y + 4, 29, 5):
                arr[ny, x : x + 2] = (16, 22, 22, 255)
        for _ in range(42):
            lx = int(rng.integers(2, 22))
            ly = int(rng.integers(2, 16))
            arr[ly, lx] = (96, 128, 114, 255) if ly < 9 else (40, 56, 50, 255)
        if seed % 3 == 0:
            for lx, ly in ((5, 6), (17, 8), (11, 4)):
                arr[ly, lx] = (206, 72, 68, 255)

    elif theme == "ice":
        # Cây tùng thủy mặc phủ sương tuyết trắng xám
        arr[22:30, 10:14] = (36, 36, 38, 255)
        for tier_y, half_w in ((5, 4), (10, 6), (15, 8), (20, 9)):
            for dy in range(5):
                w = max(1, half_w - (4 - dy))
                y = tier_y + dy
                arr[y, 12 - w : 12 + w] = (36, 48, 56, 255)
                if dy <= 1:
                    arr[y, 12 - w : 12 + w] = (212, 224, 230, 255)

    elif theme == "blood":
        # Cổ tùng mực đen điểm tán lá chu sa đỏ thẫm (thủy mặc huyết ấn)
        arr[15:30, 10:14] = (22, 18, 20, 255)
        arr[17:30, 11:13] = (44, 30, 32, 255)
        for y in range(6, 18):
            for x in range(4, 20):
                if ((x - 12) ** 2) * 0.7 + ((y - 11) ** 2) <= 34 + rng.integers(-6, 7):
                    arr[y, x] = (118, 30, 34, 255) if y > 10 else (194, 58, 54, 255)

    else:
        # Cổ thụ thủy mặc tán hoa mai đỏ / mực trầm (temple / dojo)
        arr[16:30, 10:14] = (38, 34, 32, 255)
        arr[16:30, 10] = (68, 62, 56, 255)
        leaf_main = (52, 54, 62, 255) if theme == "temple" else (146, 58, 60, 255)
        leaf_hi = (108, 108, 116, 255) if theme == "temple" else (216, 98, 92, 255)
        for y in range(4, 18):
            for x in range(3, 21):
                if ((x - 12) ** 2) * 0.65 + ((y - 10) ** 2) <= 40 + rng.integers(-6, 7):
                    arr[y, x] = leaf_hi if y < 9 else leaf_main

    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (64, 86)), width_ratio=0.72, height=12)


def make_pillar_prop(theme: str) -> pygame.Surface:
    """Cột đá cổ tự, trụ băng pha lê hoặc ma trụ huyết sắc."""
    arr = np.zeros((28, 14, 4), dtype=np.uint8)
    if theme == "ice":
        # Trụ tinh thể băng nhọn
        for y in range(2, 26):
            half = max(1, min(4, (y - 1) // 2 if y < 9 else 4))
            arr[y, 7 - half : 7 + half] = (104, 202, 240, 255)
            arr[y, 7 - half : 7] = (182, 240, 255, 255)
            arr[y, 7 : 7 + half] = (62, 134, 182, 255)
        arr[25:27, 2:12] = (146, 208, 232, 255)
    elif theme == "blood":
        # Ma trụ hắc thạch khắc phù đỏ
        arr[5:25, 4:10] = (46, 30, 36, 255)
        arr[5:25, 4] = (74, 44, 52, 255)
        arr[3:6, 3:11] = (62, 36, 44, 255)
        arr[24:27, 2:12] = (54, 32, 38, 255)
        for ry in (9, 13, 17, 21):
            arr[ry, 6:8] = (232, 54, 72, 255)
    else:
        # Cột đá rêu cổ phong
        top_y = 6 if theme == "temple" else 4
        arr[top_y:25, 4:10] = (98, 94, 104, 255)
        arr[top_y:25, 4] = (132, 128, 138, 255)
        arr[top_y:top_y + 2, 3:11] = (122, 118, 128, 255)
        arr[24:27, 2:12] = (74, 70, 80, 255)
        for ry in range(top_y + 4, 23, 5):
            arr[ry, 5:9] = (70, 126, 76, 255)
    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (38, 76)), width_ratio=0.80, height=10)


def make_stele_prop(theme: str) -> pygame.Surface:
    """Bia đá khắc cổ văn / kiếm mộ."""
    arr = np.zeros((22, 14, 4), dtype=np.uint8)
    stone = (96, 98, 108, 255) if theme != "blood" else (62, 42, 48, 255)
    hi = (134, 138, 148, 255) if theme != "blood" else (96, 62, 70, 255)
    rune = {
        "dojo": (244, 198, 96, 255),
        "bamboo": (122, 234, 148, 255),
        "temple": (196, 132, 255, 255),
        "ice": (120, 236, 255, 255),
        "blood": (255, 76, 92, 255),
    }.get(theme, (220, 200, 140, 255))

    arr[4:19, 4:10] = stone
    arr[2:4, 5:9] = stone
    arr[4:19, 4] = hi
    arr[18:21, 2:12] = (64, 62, 70, 255)
    for ry in (6, 9, 12, 15):
        arr[ry, 6:8] = rune
    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (38, 60)), width_ratio=0.82, height=9)


def make_brazier_prop(glow_rgb: tuple[int, int, int]) -> pygame.Surface:
    """Lư hương đồng / hỏa đỉnh bùng lửa."""
    arr = np.zeros((18, 14, 4), dtype=np.uint8)
    # Chân đế & vạc đồng
    arr[10:15, 3:11] = (86, 68, 52, 255)
    arr[10:14, 4:7] = (128, 102, 72, 255)
    arr[15:17, 4:6] = (64, 50, 38, 255)
    arr[15:17, 8:10] = (64, 50, 38, 255)
    # Ngọn lửa linh hỏa
    bright = (min(255, glow_rgb[0] + 70), min(255, glow_rgb[1] + 70), min(255, glow_rgb[2] + 70), 255)
    arr[5:10, 4:10] = (*glow_rgb, 255)
    arr[3:8, 6:8] = bright
    arr[2:5, 6] = (255, 255, 240, 255)
    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (38, 48)), width_ratio=0.80, height=8)


def make_sword_relic_prop(theme: str) -> pygame.Surface:
    """Kiếm cổ cắm trên tảng đá (kiếm trủng)."""
    arr = np.zeros((24, 16, 4), dtype=np.uint8)
    # Tảng đá chân
    arr[16:22, 3:13] = (78, 84, 92, 255) if theme != "ice" else (96, 158, 198, 255)
    arr[15:18, 5:11] = (112, 118, 128, 255) if theme != "ice" else (168, 224, 248, 255)
    # Chuôi, hộ thủ & lưỡi kiếm cắm xiên nhẹ
    blade_col = (146, 226, 255, 255) if theme == "ice" else ((220, 120, 140, 255) if theme == "blood" else (210, 222, 238, 255))
    arr[2:6, 7:9] = (142, 92, 48, 255)
    arr[6, 5:11] = (224, 184, 82, 255)
    arr[7:17, 7:9] = blade_col
    arr[7:16, 7] = (245, 250, 255, 255)
    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (40, 62)), width_ratio=0.78, height=9)


def make_weapon_rack_prop() -> pygame.Surface:
    """Giá binh khí gỗ cho Võ Quán."""
    arr = np.zeros((16, 20, 4), dtype=np.uint8)
    wood = (108, 72, 44, 255)
    dark = (68, 44, 26, 255)
    arr[3:15, 2:4] = wood
    arr[3:15, 16:18] = wood
    arr[4, 2:18] = wood
    arr[10, 2:18] = dark
    arr[14, 1:5] = dark
    arr[14, 15:19] = dark
    # 3 thanh kiếm dựng trên giá
    for sx in (6, 10, 14):
        arr[1:4, sx] = (210, 174, 78, 255)
        arr[4:13, sx] = (204, 218, 232, 255)
    return _add_ground_shadow(pygame.transform.scale(_array_to_surface(arr, alpha=True), (56, 46)), width_ratio=0.86, height=9)


def get_theme_tiles(theme: str) -> list[pygame.Surface]:
    """Trả về 4 biến thể tile nền Thủy Mặc (giấy xuyến – mực loang) theo từng ải."""
    if theme == "dojo":
        return [make_wood_floor_tile(i) for i in range(4)]
    if theme == "bamboo":
        # Trúc Lâm Thủy Mặc: nền mực xám pha thanh ngọc nhạt
        return [
            make_stone_tile((54, 62, 58), (32, 38, 36), (76, 86, 80), seed=i, moss_rgb=(88, 118, 102))
            for i in range(4)
        ]
    if theme == "temple":
        # Cổ Tự Mặc Họa: nền đá tro mực pha trầm cổ & chấm chu sa
        return [
            make_stone_tile((58, 56, 54), (34, 32, 32), (82, 78, 74), seed=i + 10, moss_rgb=(128, 66, 58))
            for i in range(4)
        ]
    if theme == "ice":
        # Hàn Băng Thủy Mặc: nền bạc xám sương băng cổ phong
        return [
            make_stone_tile((72, 84, 92), (44, 54, 62), (108, 124, 134), seed=i + 20, moss_rgb=(196, 212, 220))
            for i in range(4)
        ]
    # blood: Huyết Ma Thủy Mặc — than mực sâu pha loang chu sa cổ
    return [
        make_stone_tile((46, 38, 40), (26, 20, 22), (68, 54, 56), seed=i + 30, moss_rgb=(154, 46, 48))
        for i in range(4)
    ]
