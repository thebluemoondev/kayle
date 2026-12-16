"""Hiệu ứng chiến đấu (VFX) cường độ cao: sóng xung kích, cột sáng, trận pháp Bát Quái, mưa kiếm, hitstop & rung màn."""

from dataclasses import dataclass
import math
import random
import pygame

from game.config import ASSETS_DIR


TRI_LIGHTNING_COLORS: tuple[tuple[int, int, int], ...] = (
    (70, 188, 255),   # Xanh dương điện
    (255, 222, 92),   # Vàng kim thiên lôi
    (192, 112, 255),  # Tím đế vương
)


def _draw_tapered_polyline(
    surf: pygame.Surface,
    pts: list[tuple[int, int]],
    w_start: float,
    w_end: float,
    color: tuple[int, ...],
    draw_joints: bool = True,
) -> None:
    """Vẽ tia sét to rộng ở gốc (gần kiếm) rồi thu hẹp nhọn dần về ngọn."""
    n = len(pts)
    if n < 2:
        return
    segs = n - 1
    for i in range(segs):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        t0 = i / segs
        t1 = (i + 1) / segs
        hw0 = max(0.8, 0.5 * (w_start + (w_end - w_start) * (t0 ** 0.78)))
        hw1 = max(0.8, 0.5 * (w_start + (w_end - w_start) * (t1 ** 0.78)))
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        if d < 1e-4:
            continue
        nx, ny = -dy / d, dx / d
        poly = [
            (x1 + nx * hw0, y1 + ny * hw0),
            (x2 + nx * hw1, y2 + ny * hw1),
            (x2 - nx * hw1, y2 - ny * hw1),
            (x1 - nx * hw0, y1 - ny * hw0),
        ]
        pygame.draw.polygon(surf, color, poly)
        if draw_joints and hw0 >= 2.0:
            pygame.draw.circle(surf, color, (x1, y1), int(hw0))


@dataclass
class SlashArc:
    x: float
    y: float
    angle: float
    radius: float
    color: tuple[int, int, int]
    life: float = 0.28
    max_life: float = 0.28
    thickness: int = 10


@dataclass
class ShockwaveRing:
    x: float
    y: float
    start_r: float
    end_r: float
    color: tuple[int, int, int]
    life: float = 0.34
    max_life: float = 0.34
    width: int = 5


@dataclass
class LightPillar:
    x: float
    y: float
    width: float
    height: float
    color: tuple[int, int, int]
    life: float = 0.38
    max_life: float = 0.38


@dataclass
class BaguaFormation:
    x: float
    y: float
    radius: float
    color: tuple[int, int, int]
    life: float = 1.65
    max_life: float = 1.65
    rotation: float = 0.0


@dataclass
class FloorSwordFormation:
    """10 Đại Kiếm Trận Sàn (tồn tại >= 20s): 2 tầng trận pháp xoay ngược chiều + kiếm/linh châu quay quanh, mọc trụ/gai từ đất & bắn đạn linh khí."""
    x: float
    y: float
    radius: float
    style: str
    color: tuple[int, int, int]
    secondary_color: tuple[int, int, int]
    life: float = 22.0
    max_life: float = 22.0
    rotation: float = 0.0
    outer_rotation: float = 0.0
    rot_speed: float = 0.72
    pulse_timer: float = 0.35
    pulse_interval: float = 0.85
    damage_mult: float = 1.0
    ambient_timer: float = 0.0
    erupt_timer: float = 0.18
    shot_timer: float = 0.24
    follow_player: bool = True


@dataclass
class FormationEruption:
    """Vật thể/trụ/gai/lốc/kiếm bia mọc vọt trực tiếp từ mặt sàn của 10 Đại Kiếm Trận."""
    x: float
    y: float
    style: str
    color: tuple[int, int, int]
    secondary_color: tuple[int, int, int]
    height: float = 105.0
    tilt: float = 0.0
    life: float = 2.1
    max_life: float = 2.1
    seed: float = 0.0


@dataclass
class FormationProjectile:
    """Đạn linh khí / kiếm khí / hỏa vũ / băng tiễn / phi kiếm bắn ra liên tục từ Đại Kiếm Trận và gây sát thương thật lên quái."""
    x: float
    y: float
    vx: float
    vy: float
    style: str
    color: tuple[int, int, int]
    secondary_color: tuple[int, int, int]
    damage_mult: float = 0.55
    radius: float = 14.0
    life: float = 1.85
    max_life: float = 1.85
    pierce: int = 1
    homing: float = 2.2
    curve: float = 0.0
    hit_ids: list[int] = None  # type: ignore[assignment]
    trail: list[tuple[float, float]] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.hit_ids is None:
            self.hit_ids = []
        if self.trail is None:
            self.trail = [(self.x, self.y)]


@dataclass
class RainSwordVfx:
    x: float
    y: float
    target_y: float
    speed: float
    color: tuple[int, int, int]
    delay: float = 0.0
    life: float = 0.44
    impacted: bool = False


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    size: float
    life: float
    max_life: float


@dataclass
class AfterImage:
    surf: pygame.Surface
    x: float
    y: float
    life: float = 0.24
    max_life: float = 0.24


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.90
    max_life: float = 0.90
    big: bool = False


@dataclass
class GroundShadowDecal:
    x: float
    y: float
    surf: pygame.Surface
    life: float = 7.5
    max_life: float = 7.5
    follow_player: bool = False


@dataclass
class LightningBoltVfx:
    points: list[tuple[int, int]]
    branches: list[list[tuple[int, int]]]
    color: tuple[int, int, int]
    secondary_color: tuple[int, int, int] = (255, 222, 92)
    life: float = 0.30
    max_life: float = 0.30
    width: int = 5


@dataclass
class PlantedGiantSword:
    x: float
    y: float
    color: tuple[int, int, int]
    surf: pygame.Surface
    damage_mult: float = 1.45
    life: float = 5.8
    max_life: float = 5.8
    drop_timer: float = 0.50
    drop_duration: float = 0.50
    landed: bool = False
    pulse_timer: float = 0.28
    pulse_interval: float = 0.62
    pulses_left: int = 6
    arc_timer: float = 0.0
    sfx_timer: float = 0.0
    age: float = 0.0


def _bake_planted_sword_surface(accent: tuple[int, int, int]) -> pygame.Surface:
    """Dựng sẵn sprite 1 Đại Kiếm Aetheron cắm sâu ~50% lưỡi kiếm vào trong mặt đất nứt toác."""
    w, h = 250, 360
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2
    ground_y = h - 38
    blue_c = (70, 188, 255)
    gold_c = (255, 222, 92)
    deep_purple = (86, 26, 152)
    neon_purple = (196, 98, 255)

    # 1) Nền hố nứt phía sau chỗ kiếm cắm xuống đất
    pygame.draw.ellipse(surf, (10, 6, 20, 245), (cx - 88, ground_y - 18, 176, 44))
    pygame.draw.ellipse(surf, (*neon_purple, 235), (cx - 82, ground_y - 15, 164, 36), 3)
    pygame.draw.ellipse(surf, (*blue_c, 205), (cx - 60, ground_y - 10, 120, 26), 2)
    for ang_deg, col_f in ((-155, blue_c), (-125, neon_purple), (-55, gold_c), (-25, blue_c), (20, neon_purple), (160, gold_c)):
        rad = math.radians(ang_deg)
        fx1 = cx + int(math.cos(rad) * 28)
        fy1 = ground_y + 4 + int(math.sin(rad) * 10)
        fx2 = cx + int(math.cos(rad) * 102)
        fy2 = ground_y + 4 + int(math.sin(rad) * 24)
        pygame.draw.line(surf, (*col_f, 215), (fx1, fy1), (fx2, fy2), 2)

    sword_png = ASSETS_DIR / "aetheron_sword.png"
    if sword_png.exists():
        try:
            raw_sw = pygame.image.load(str(sword_png)).convert_alpha()
            rw, rh = raw_sw.get_size()
            # Phóng lớn đầy đủ (full_h ~ 440px), rồi chỉ giữ ~62% phần trên -> ~50% phần lưỡi dưới cắm ngập sâu xuống lòng đất!
            full_h = 445
            full_w = max(96, int(rw * (full_h / max(1, rh))))
            scaled_sw = pygame.transform.smoothscale(raw_sw, (full_w, full_h))
            visible_h = min(full_h, int(full_h * 0.62))
            buried_crop = scaled_sw.subsurface(pygame.Rect(0, 0, full_w, visible_h))
            surf.blit(buried_crop, buried_crop.get_rect(midbottom=(cx, ground_y + 8)))

            # 2) Vành đất vỡ, mảnh đá nhô lên & vầng sét trước miệng hố che ngang phần lưỡi kiếm đã cắm sâu
            pygame.draw.arc(surf, (14, 10, 24, 250), (cx - 72, ground_y - 8, 144, 28), math.pi * 0.06, math.pi * 0.94, 8)
            pygame.draw.arc(surf, (*gold_c, 225), (cx - 56, ground_y - 5, 112, 22), math.pi * 0.10, math.pi * 0.90, 2)
            # Các mảnh đá hất lên che mép cắm đất của lưỡi kiếm
            rocks = [
                [(cx - 44, ground_y + 10), (cx - 26, ground_y - 6), (cx - 10, ground_y + 12)],
                [(cx + 8, ground_y + 12), (cx + 26, ground_y - 7), (cx + 46, ground_y + 10)],
                [(cx - 18, ground_y + 14), (cx - 2, ground_y - 2), (cx + 16, ground_y + 14)],
            ]
            for rpoly in rocks:
                pygame.draw.polygon(surf, (24, 18, 36, 255), rpoly)
                pygame.draw.polygon(surf, (*neon_purple, 220), rpoly, 2)
            return surf
        except Exception:
            pass

    # Fallback nếu thiếu PNG: dựng đa giác tím cũng cắm sâu 50%
    pygame.draw.polygon(
        surf,
        (*deep_purple, 95),
        [(cx - 58, 76), (cx + 58, 76), (cx + 42, ground_y), (cx - 42, ground_y)],
    )
    pygame.draw.polygon(
        surf,
        (26, 10, 48, 255),
        [(cx - 38, 86), (cx + 38, 86), (cx + 28, ground_y), (cx - 28, ground_y)],
    )
    pygame.draw.polygon(
        surf,
        (*deep_purple, 255),
        [(cx - 32, 88), (cx + 32, 88), (cx + 24, ground_y), (cx - 24, ground_y)],
    )
    pygame.draw.polygon(
        surf,
        (*neon_purple, 255),
        [(cx - 20, 92), (cx + 20, 92), (cx + 15, ground_y), (cx - 15, ground_y)],
    )
    pygame.draw.polygon(
        surf,
        (248, 232, 255, 252),
        [(cx - 6, 96), (cx + 6, 96), (cx + 5, ground_y), (cx - 5, ground_y)],
    )

    # Chuỗi phù văn vàng kim & tím rực dọc thân kiếm
    for idx, ry in enumerate(range(120, h - 44, 30)):
        r_col = gold_c if idx % 2 == 0 else (188, 130, 255)
        pts = [(cx, ry - 9), (cx + 12, ry), (cx, ry + 9), (cx - 12, ry)]
        pygame.draw.polygon(surf, (*r_col, 245), pts, 2)
        pygame.draw.circle(surf, (255, 244, 255, 255), (cx, ry), 3)

    # Hộ thủ long dực tím – vàng kim uy nghi
    pygame.draw.polygon(
        surf,
        (246, 198, 86, 255),
        [(cx - 98, 56), (cx - 54, 70), (cx + 54, 70), (cx + 98, 56), (cx + 68, 92), (cx - 68, 92)],
    )
    pygame.draw.polygon(
        surf,
        (*deep_purple, 255),
        [(cx - 68, 70), (cx + 68, 70), (cx + 46, 90), (cx - 46, 90)],
    )
    pygame.draw.circle(surf, neon_purple, (cx - 76, 68), 6)
    pygame.draw.circle(surf, neon_purple, (cx + 76, 68), 6)

    # Chuôi kiếm & bảo châu tím đỉnh kiếm
    pygame.draw.rect(surf, (68, 22, 112, 255), (cx - 11, 20, 22, 52), border_radius=6)
    for gy in range(28, 66, 9):
        pygame.draw.line(surf, (*gold_c, 225), (cx - 10, gy), (cx + 10, gy + 4), 2)
    pygame.draw.circle(surf, gold_c, (cx, 18), 14)
    pygame.draw.circle(surf, neon_purple, (cx, 18), 8)
    pygame.draw.circle(surf, neon_purple, (cx, 80), 14)
    pygame.draw.circle(surf, (255, 246, 255, 255), (cx, 80), 7)
    return surf


def _bake_floor_shadow_surface(radius: int, accent: tuple[int, int, int], style: str) -> pygame.Surface:
    """Dựng sẵn bề mặt bóng mờ & vết nứt dư âm trên sàn đấu sau Tuyệt Kỹ."""
    w = radius * 2 + 24
    h = int(radius * 1.15) + 24
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2

    # 3 lớp bóng mờ chồng lên tạo chiều sâu hố va chạm trên sàn
    for scale, alpha in ((1.0, 75), (0.78, 115), (0.48, 150)):
        rw = int(radius * scale)
        rh = int(radius * 0.54 * scale)
        pygame.draw.ellipse(surf, (8, 10, 16, alpha), (cx - rw, cy - rh, rw * 2, rh * 2))

    # Vòng ấn pháp tam sắc trên sàn
    rw = int(radius * 0.84)
    rh = int(radius * 0.45)
    pygame.draw.ellipse(surf, (*accent, 115), (cx - rw, cy - rh, rw * 2, rh * 2), 2)
    pygame.draw.ellipse(surf, (70, 188, 255, 85), (cx - int(rw * 0.68), cy - int(rh * 0.68), int(rw * 1.36), int(rh * 1.36)), 2)
    pygame.draw.ellipse(surf, (255, 222, 92, 75), (cx - int(rw * 0.42), cy - int(rh * 0.42), int(rw * 0.84), int(rh * 0.84)), 1)

    # Các vết nứt tỏa ra từ tâm hố lẫn tia sáng xanh dương, vàng, tím
    rng = random.Random(f"{style}_{radius}")
    fissures = 16 if style != "lotus" else 12
    tri_cols = ((70, 188, 255), (255, 222, 92), accent)
    for i in range(fissures):
        ang = i * (math.tau / fissures) + rng.uniform(-0.14, 0.14)
        px, py = float(cx), float(cy)
        pts = [(int(px), int(py))]
        steps = 4
        for s in range(1, steps + 1):
            step_r = (radius * 0.90 / steps)
            px += math.cos(ang + rng.uniform(-0.25, 0.25)) * step_r
            py += math.sin(ang + rng.uniform(-0.25, 0.25)) * step_r * 0.54
            pts.append((int(px), int(py)))
        f_col = tri_cols[i % 3]
        pygame.draw.lines(surf, (12, 10, 18, 210), False, pts, 3)
        pygame.draw.lines(surf, (*f_col, 145), False, pts[:3], 2)
        pygame.draw.circle(surf, (*f_col, 175), pts[min(2, len(pts) - 1)], 2)

    return surf


def _bake_outer_domain_surface(
    style: str,
    radius: int,
    color: tuple[int, int, int],
    secondary: tuple[int, int, int],
) -> pygame.Surface:
    """Dựng tầng ngoài Đại Kiếm Trận (xoay ngược chiều với lõi): đại vòng phù văn, 24 khắc kiếm & 12 ấn trụ."""
    size = radius * 2 + 44
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    r = radius
    col = (*color, 235)
    sec = (*secondary, 225)
    white = (255, 250, 236, 230)

    # Vầng khí vực bao phủ mặt sàn 3 tầng dịu sâu
    pygame.draw.circle(surf, (*color, 22), (c, c), r)
    pygame.draw.circle(surf, (*secondary, 20), (c, c), int(r * 0.94))
    pygame.draw.circle(surf, (*color, 18), (c, c), int(r * 0.86))
    pygame.draw.circle(surf, col, (c, c), r, 5)
    pygame.draw.circle(surf, white, (c, c), r - 4, 1)
    pygame.draw.circle(surf, sec, (c, c), int(r * 0.915), 3)
    pygame.draw.circle(surf, (*white[:3], 175), (c, c), int(r * 0.875), 1)
    pygame.draw.circle(surf, (*color, 185), (c, c), int(r * 0.84), 2)

    # 16 cung hoa văn mây / cánh sen uốn lượn tinh xảo quanh viền ngoài đại trận
    for i in range(16):
        ang = i * math.tau / 16
        ca, sa = math.cos(ang), math.sin(ang)
        nx, ny = -sa, ca
        bx, by = c + ca * (r - 2), c + sa * (r - 2)
        p_tip = (c + ca * (r + 14), c + sa * (r + 14))
        p_l = (bx + nx * 16, by + ny * 16)
        p_r = (bx - nx * 16, by - ny * 16)
        pygame.draw.polygon(surf, (*color, 72 if i % 2 == 0 else 48), [p_l, p_tip, p_r])
        pygame.draw.lines(surf, sec if i % 2 == 0 else white, False, [p_l, p_tip, p_r], 2 if i % 2 == 0 else 1)

    # 36 khắc ấn phù văn & ký tự hình học cổ tinh tế dọc vành đai ngoài
    for i in range(36):
        ang = i * math.tau / 36
        ca, sa = math.cos(ang), math.sin(ang)
        nx, ny = -sa, ca
        r_in = r * (0.84 if i % 3 == 0 else 0.88)
        r_out = r * (0.995 if i % 3 == 0 else 0.96)
        pygame.draw.line(surf, white if i % 9 == 0 else sec, (c + ca * r_in, c + sa * r_in), (c + ca * r_out, c + sa * r_out), 3 if i % 3 == 0 else 1)
        if i % 3 != 0:
            rm = r * 0.952
            mx, my = c + ca * rm, c + sa * rm
            if i % 2 == 0:
                pygame.draw.line(surf, (*white[:3], 185), (mx - nx * 5, my - ny * 5), (mx + nx * 5, my + ny * 5), 1)
                pygame.draw.line(surf, (*col[:3], 185), (mx - nx * 3 - ca * 3, my - ny * 3 - sa * 3), (mx + nx * 3 - ca * 3, my + ny * 3 - sa * 3), 1)
            else:
                pygame.draw.circle(surf, (*sec[:3], 210), (int(mx), int(my)), 2)

    # 4 Ấn Chương Tứ Tượng khổng lồ tại 4 hướng Đông – Tây – Nam – Bắc
    for i in range(4):
        ang = i * math.pi / 2
        ca, sa = math.cos(ang), math.sin(ang)
        mx, my = int(c + ca * r * 0.92), int(c + sa * r * 0.92)
        pygame.draw.circle(surf, (14, 12, 24, 215), (mx, my), 18)
        pygame.draw.circle(surf, col, (mx, my), 18, 3)
        pygame.draw.circle(surf, white, (mx, my), 12, 1)
        pygame.draw.line(surf, sec, (mx - 10, my), (mx + 10, my), 2)
        pygame.draw.line(surf, sec, (mx, my - 10), (mx, my + 10), 2)
        pygame.draw.circle(surf, white, (mx, my), 4)

    # 12 nút phù văn kim cương sáng quanh vành ngoài
    for i in range(12):
        ang = i * math.tau / 12
        ca, sa = math.cos(ang), math.sin(ang)
        nx, ny = -sa, ca
        px, py = c + ca * r * 0.95, c + sa * r * 0.95
        sz = 12 if i % 3 == 0 else 7
        dia = [
            (px + ca * sz, py + sa * sz),
            (px + nx * (sz * 0.65), py + ny * (sz * 0.65)),
            (px - ca * sz, py - sa * sz),
            (px - nx * (sz * 0.65), py - ny * (sz * 0.65)),
        ]
        pygame.draw.polygon(surf, (*color, 195), dia)
        pygame.draw.polygon(surf, white, dia, 1)

    # 8 cung phù văn đặc trưng vòng ngoài
    for i in range(8):
        a0 = i * math.pi / 4 + 0.08
        a1 = a0 + math.pi / 4 - 0.16
        rr = int(r * 0.95)
        pygame.draw.arc(surf, col if i % 2 == 0 else sec, (c - rr, c - rr, rr * 2, rr * 2), a0, a1, 3)

    # Họa tiết chu vi đặc thù theo ngũ hành của từng trận
    if style in ("phoenix", "blood", "tiger"):
        count = 16 if style == "tiger" else 12
        for i in range(count):
            ang = i * math.tau / count + 0.12
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny = -sa, ca
            crest = [
                (c + ca * r * 0.89 + nx * 10, c + sa * r * 0.89 + ny * 10),
                (c + ca * (r + 14), c + sa * (r + 14)),
                (c + ca * r * 0.89 - nx * 10, c + sa * r * 0.89 - ny * 10),
            ]
            pygame.draw.polygon(surf, (*color, 165), crest)
            pygame.draw.polygon(surf, white, crest, 1)
    elif style in ("frost", "big_dipper", "galaxy"):
        for i in range(12):
            ang = i * math.tau / 12 + math.pi / 12
            sx = c + math.cos(ang) * r * 0.87
            sy = c + math.sin(ang) * r * 0.87
            pygame.draw.line(surf, white, (sx - 9, sy), (sx + 9, sy), 2)
            pygame.draw.line(surf, white, (sx, sy - 9), (sx, sy + 9), 2)
            pygame.draw.circle(surf, sec, (int(sx), int(sy)), 4)
    elif style in ("taiji", "vajra", "nine_palaces", "dragon"):
        # 8 kiếm ấn nhỏ chĩa ra ngoài dọc vòng trận
        for i in range(8):
            ang = i * math.pi / 4
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny = -sa, ca
            bx, by = c + ca * r * 0.84, c + sa * r * 0.84
            tx, ty = c + ca * (r + 12), c + sa * (r + 12)
            pygame.draw.polygon(
                surf,
                (*secondary, 190),
                [(bx + nx * 6, by + ny * 6), (tx, ty), (bx - nx * 6, by - ny * 6)],
            )
            pygame.draw.line(surf, white, (bx, by), (tx, ty), 2)
    return surf


def _bake_floor_formation_surface(
    style: str,
    radius: int,
    color: tuple[int, int, int],
    secondary: tuple[int, int, int],
) -> pygame.Surface:
    """Dựng tầng lõi đồ họa siêu chi tiết cho 10 Đại Kiếm Trận Sàn (xoay độc lập bên trong tầng ngoài)."""
    size = radius * 2 + 32
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    r = radius
    col = (*color, 240)
    sec = (*secondary, 232)
    white = (255, 250, 236, 240)

    # Nền hào quang đa tầng sâu + vòng kinh mạch phù văn tinh xảo bao quanh lõi
    pygame.draw.circle(surf, (*color, 44), (c, c), r)
    pygame.draw.circle(surf, (*secondary, 32), (c, c), int(r * 0.78))
    pygame.draw.circle(surf, (*color, 26), (c, c), int(r * 0.54))
    pygame.draw.circle(surf, col, (c, c), r, 4)
    pygame.draw.circle(surf, white, (c, c), r - 3, 1)
    pygame.draw.circle(surf, sec, (c, c), int(r * 0.93), 2)
    pygame.draw.circle(surf, (*white[:3], 130), (c, c), int(r * 0.87), 1)
    for dot_i in range(32):
        da = dot_i * math.tau / 32
        dx_d, dy_d = int(c + math.cos(da) * r * 0.90), int(c + math.sin(da) * r * 0.90)
        pygame.draw.circle(surf, white if dot_i % 4 == 0 else sec, (dx_d, dy_d), 3 if dot_i % 4 == 0 else 2)

    if style == "taiji":
        # 1) Bát Quái Lưỡng Nghi Đại Trận: Bát giác kép + 8 quẻ kim quang + Thái Cực âm dương đại vòng
        oct1 = [(c + math.cos(i * math.pi / 4) * r * 0.92, c + math.sin(i * math.pi / 4) * r * 0.92) for i in range(8)]
        oct2 = [(c + math.cos(i * math.pi / 4 + math.pi / 8) * r * 0.86, c + math.sin(i * math.pi / 4 + math.pi / 8) * r * 0.86) for i in range(8)]
        pygame.draw.polygon(surf, white, oct1, 3)
        pygame.draw.polygon(surf, sec, oct2, 2)
        for p in oct1:
            pygame.draw.line(surf, (*color, 130), (c, c), p, 2)
        tr = int(r * 0.56)
        pygame.draw.circle(surf, (18, 14, 38, 215), (c, c), tr)
        pygame.draw.arc(surf, (248, 246, 232, 235), (c - tr, c - tr, tr * 2, tr * 2), -math.pi / 2, math.pi / 2, tr)
        pygame.draw.circle(surf, (248, 246, 232, 240), (c, c - tr // 2), tr // 2)
        pygame.draw.circle(surf, (18, 14, 38, 240), (c, c + tr // 2), tr // 2)
        pygame.draw.circle(surf, (18, 14, 38, 250), (c, c - tr // 2), max(7, tr // 6))
        pygame.draw.circle(surf, (255, 228, 124, 250), (c, c + tr // 2), max(7, tr // 6))
        pygame.draw.circle(surf, col, (c, c), tr, 4)
        pygame.draw.circle(surf, white, (c, c), tr + 4, 1)
        for i in range(8):
            ang = i * math.pi / 4 + math.pi / 8
            tx, ty = -math.sin(ang) * 20, math.cos(ang) * 20
            for b in range(3):
                rr = r * (0.66 + b * 0.068)
                bx, by = c + math.cos(ang) * rr, c + math.sin(ang) * rr
                if (i >> b) & 1:
                    pygame.draw.line(surf, col, (bx - tx, by - ty), (bx + tx, by + ty), 4)
                else:
                    pygame.draw.line(surf, sec, (bx - tx, by - ty), (bx - tx * 0.24, by - ty * 0.24), 4)
                    pygame.draw.line(surf, sec, (bx + tx * 0.24, by + ty * 0.24), (bx + tx, by + ty), 4)
        # 4 ấn Tứ Tượng (Đông–Nam–Tây–Bắc) của La Bàn Phong Thủy Đạo Gia
        for ci, ccol in enumerate(((72, 236, 178, 220), (255, 118, 66, 220), (235, 244, 255, 220), (112, 198, 255, 220))):
            ca_c = ci * math.pi / 2
            mx_c, my_c = int(c + math.cos(ca_c) * r * 0.78), int(c + math.sin(ca_c) * r * 0.78)
            pygame.draw.circle(surf, (18, 16, 34, 220), (mx_c, my_c), 12)
            pygame.draw.circle(surf, ccol, (mx_c, my_c), 12, 2)
            pygame.draw.circle(surf, white, (mx_c, my_c), 4)

    elif style == "phoenix":
        # 2) Chu Tước Phần Thiên Đại Trận: Thái Dương 10 tia + Song Ngũ Giác Hỏa + 5 đôi lông vũ Chu Tước Phương Nam
        for s_i in range(10):
            sa = s_i * math.tau / 10
            pygame.draw.line(surf, (*secondary, 130), (c, c), (c + math.cos(sa) * r * 0.96, c + math.sin(sa) * r * 0.96), 3 if s_i % 2 == 0 else 1)
        star1 = [(c + math.cos(-math.pi / 2 + i * 2 * math.tau / 5) * r * 0.90, c + math.sin(-math.pi / 2 + i * 2 * math.tau / 5) * r * 0.90) for i in range(5)]
        star2 = [(c + math.cos(math.pi / 2 + i * 2 * math.tau / 5) * r * 0.62, c + math.sin(math.pi / 2 + i * 2 * math.tau / 5) * r * 0.62) for i in range(5)]
        pygame.draw.polygon(surf, (*color, 180), star1, 7)
        pygame.draw.polygon(surf, white, star1, 2)
        pygame.draw.polygon(surf, sec, star2, 4)
        for i in range(5):
            a = -math.pi / 2 + i * math.tau / 5
            px, py = c + math.cos(a) * r * 0.65, c + math.sin(a) * r * 0.65
            pygame.draw.circle(surf, (*secondary, 95), (int(px), int(py)), int(r * 0.23))
            pygame.draw.circle(surf, col, (int(px), int(py)), int(r * 0.23), 3)
            for spread, scale_r, wcol in ((0.30, 0.99, (*color, 145)), (0.16, 0.94, (*secondary, 190))):
                wing = [
                    (c + math.cos(a) * r * scale_r, c + math.sin(a) * r * scale_r),
                    (c + math.cos(a - spread) * r * 0.70, c + math.sin(a - spread) * r * 0.70),
                    (c + math.cos(a) * r * 0.44, c + math.sin(a) * r * 0.44),
                    (c + math.cos(a + spread) * r * 0.70, c + math.sin(a + spread) * r * 0.70),
                ]
                pygame.draw.polygon(surf, wcol, wing)
                pygame.draw.polygon(surf, white, wing, 1)
            # Đốm mắt lông phượng hoàng rực vàng trên đầu từng cánh
            ex_f, ey_f = int(c + math.cos(a) * r * 0.80), int(c + math.sin(a) * r * 0.80)
            pygame.draw.circle(surf, (255, 62, 42, 230), (ex_f, ey_f), 9)
            pygame.draw.circle(surf, (255, 236, 128, 245), (ex_f, ey_f), 4)
        pygame.draw.circle(surf, (255, 224, 118, 210), (c, c), int(r * 0.22))
        pygame.draw.circle(surf, white, (c, c), int(r * 0.12))

    elif style == "frost":
        # 3) Huyền Băng Cửu U Đại Trận: Vực sâu Cửu U huyền hắc (9 khe vực âm hàn) + Lục giác kép + 12 nhánh bông tuyết pha lê
        pygame.draw.circle(surf, (8, 16, 36, 195), (c, c), int(r * 0.89))
        for a9 in range(9):
            ang9 = a9 * math.tau / 9
            p_in9 = (c + math.cos(ang9) * r * 0.26, c + math.sin(ang9) * r * 0.26)
            p_mid9 = (c + math.cos(ang9 + 0.10) * r * 0.58, c + math.sin(ang9 + 0.10) * r * 0.58)
            p_out9 = (c + math.cos(ang9 - 0.06) * r * 0.88, c + math.sin(ang9 - 0.06) * r * 0.88)
            pygame.draw.lines(surf, (38, 122, 225, 175), False, [p_in9, p_mid9, p_out9], 4)
            pygame.draw.circle(surf, (132, 242, 255, 220), (int(p_out9[0]), int(p_out9[1])), 6)
        for rot_off, rr_f, w_l in ((-math.pi / 2, 0.91, 5), (math.pi / 2, 0.91, 5), (0.0, 0.68, 3), (math.pi / 3, 0.68, 3)):
            tri = [(c + math.cos(rot_off + i * math.tau / 3) * r * rr_f, c + math.sin(rot_off + i * math.tau / 3) * r * rr_f) for i in range(3)]
            pygame.draw.polygon(surf, col if w_l == 5 else sec, tri, w_l)
            pygame.draw.polygon(surf, white, tri, 1)
        for i in range(12):
            a = i * math.pi / 6
            long_r = 0.96 if i % 2 == 0 else 0.74
            ex, ey = c + math.cos(a) * r * long_r, c + math.sin(a) * r * long_r
            pygame.draw.line(surf, white if i % 2 == 0 else sec, (c, c), (ex, ey), 4 if i % 2 == 0 else 2)
            for frac in (0.38, 0.60, 0.78):
                if frac > long_r:
                    continue
                bx, by = c + math.cos(a) * r * frac, c + math.sin(a) * r * frac
                b_len = r * (0.19 if frac < 0.65 else 0.12)
                for side in (-1, 1):
                    ba = a + side * 0.72
                    pygame.draw.line(surf, col, (bx, by), (bx + math.cos(ba) * b_len, by + math.sin(ba) * b_len), 3 if i % 2 == 0 else 2)
        hex_in = [(c + math.cos(i * math.pi / 3) * r * 0.34, c + math.sin(i * math.pi / 3) * r * 0.34) for i in range(6)]
        pygame.draw.polygon(surf, (*secondary, 125), hex_in)
        pygame.draw.polygon(surf, white, hex_in, 3)

    elif style == "big_dipper":
        # 4) Thất Tinh Bắc Đẩu Đại Trận: Tinh Bàn Nhị Thập Bát Tú (28 tú) + 7 ngôi Bắc Đẩu (Thiên Xu -> Dao Quang)
        pygame.draw.circle(surf, (10, 18, 48, 175), (c, c), int(r * 0.90))
        pygame.draw.circle(surf, sec, (c, c), int(r * 0.72), 2)
        pygame.draw.circle(surf, col, (c, c), int(r * 0.48), 1)
        pygame.draw.ellipse(surf, (*color, 115), (c - int(r * 0.84), c - int(r * 0.44), int(r * 1.68), int(r * 0.88)), 2)
        pygame.draw.ellipse(surf, (*secondary, 105), (c - int(r * 0.44), c - int(r * 0.84), int(r * 0.88), int(r * 1.68)), 2)
        for i in range(28):
            a = i * math.tau / 28
            pygame.draw.line(surf, (*sec[:3], 150), (c + math.cos(a) * r * 0.72, c + math.sin(a) * r * 0.72), (c + math.cos(a) * r * 0.89, c + math.sin(a) * r * 0.89), 2)
            if i % 4 == 0:
                pygame.draw.circle(surf, white, (int(c + math.cos(a) * r * 0.80), int(c + math.sin(a) * r * 0.80)), 4)
        dipper_rel = [
            (-0.68, -0.26), (-0.42, -0.34), (-0.16, -0.18),
            (0.08, -0.02), (0.44, -0.16), (0.58, 0.24), (0.18, 0.32),
        ]
        pts = [(c + dx * r, c + dy * r) for dx, dy in dipper_rel]
        pygame.draw.lines(surf, (*color, 185), False, pts, 11)
        pygame.draw.lines(surf, sec, False, pts, 5)
        pygame.draw.lines(surf, white, False, pts, 2)
        pygame.draw.line(surf, sec, pts[6], pts[3], 4)
        for sx, sy in pts:
            pygame.draw.circle(surf, (*color, 120), (int(sx), int(sy)), 32)
            pygame.draw.circle(surf, sec, (int(sx), int(sy)), 20, 3)
            pygame.draw.line(surf, white, (sx - 24, sy), (sx + 24, sy), 3)
            pygame.draw.line(surf, white, (sx, sy - 24), (sx, sy + 24), 3)
            pygame.draw.line(surf, sec, (sx - 14, sy - 14), (sx + 14, sy + 14), 2)
            pygame.draw.line(surf, sec, (sx - 14, sy + 14), (sx + 14, sy - 14), 2)
            pygame.draw.circle(surf, white, (int(sx), int(sy)), 7)

    elif style == "dragon":
        # 5) Thanh Long Phá Vân Đại Trận: Tam xoáy Thanh Long có vảy rồng + 8 đám Vân Văn Như Ý (mây cát tường) + Long Châu
        for arm in range(3):
            base_ang = arm * math.tau / 3
            sp_pts = []
            for k in range(44):
                t = k / 43.0
                ang = base_ang + t * math.pi * 2.7
                rr = r * (0.10 + 0.80 * t)
                sp_pts.append((c + math.cos(ang) * rr, c + math.sin(ang) * rr))
            pygame.draw.lines(surf, (*color, 130), False, sp_pts, 18)
            pygame.draw.lines(surf, col, False, sp_pts, 8)
            pygame.draw.lines(surf, white, False, sp_pts, 2)
            # Khắc vảy rồng chữ V dọc thân xoáy Thanh Long
            for k in range(4, 41, 4):
                x0, y0 = sp_pts[k - 1]
                x1, y1 = sp_pts[k]
                d_s = max(1.0, math.hypot(x1 - x0, y1 - y0))
                tx_s, ty_s = (x1 - x0) / d_s, (y1 - y0) / d_s
                nx_s, ny_s = -ty_s, tx_s
                pygame.draw.lines(
                    surf,
                    white,
                    False,
                    [(x0 + nx_s * 10, y0 + ny_s * 10), (x1 + tx_s * 4, y1 + ty_s * 4), (x0 - nx_s * 10, y0 - ny_s * 10)],
                    2,
                )
            hx, hy = sp_pts[-1]
            pygame.draw.circle(surf, (*color, 150), (int(hx), int(hy)), 22)
            pygame.draw.circle(surf, sec, (int(hx), int(hy)), 14)
            pygame.draw.circle(surf, white, (int(hx), int(hy)), 6)
        # 8 họa tiết mây cuộn Như Ý cổ điển quanh vành
        for i in range(8):
            a = i * math.pi / 4
            cx_m, cy_m = int(c + math.cos(a) * r * 0.76), int(c + math.sin(a) * r * 0.76)
            pygame.draw.circle(surf, (*secondary, 155), (cx_m, cy_m), 15, 2)
            pygame.draw.circle(surf, (*color, 145), (cx_m + int(math.cos(a + 1.2) * 12), cy_m + int(math.sin(a + 1.2) * 12)), 9, 2)
            pygame.draw.circle(surf, (*color, 145), (cx_m + int(math.cos(a - 1.2) * 12), cy_m + int(math.sin(a - 1.2) * 12)), 9, 2)
        pygame.draw.circle(surf, (255, 236, 138, 195), (c, c), int(r * 0.16))
        pygame.draw.circle(surf, white, (c, c), int(r * 0.16), 3)

    elif style == "tiger":
        # 6) Bạch Hổ Sát Phạt Đại Trận: 24 răng cưa sát phạt + lồng kiếm bạch kim + Vương Ấn "王" trên trán Bạch Hổ Phương Tây
        for i in range(24):
            a = i * math.tau / 24
            p_in = (c + math.cos(a) * r * 0.82, c + math.sin(a) * r * 0.82)
            p_out = (c + math.cos(a + 0.06) * r * 1.0, c + math.sin(a + 0.06) * r * 1.0)
            p_mid = (c + math.cos(a + 0.12) * r * 0.82, c + math.sin(a + 0.12) * r * 0.82)
            pygame.draw.polygon(surf, (*color, 185), [p_in, p_out, p_mid])
        for i in range(4):
            a = i * math.pi / 4
            ca, sa = math.cos(a), math.sin(a)
            nx, ny = -sa, ca
            for off in (-r * 0.30, -r * 0.14, 0.0, r * 0.14, r * 0.30):
                span = math.sqrt(max(1.0, (r * 0.86) ** 2 - off * off))
                x1, y1 = c + nx * off - ca * span, c + ny * off - sa * span
                x2, y2 = c + nx * off + ca * span, c + ny * off + sa * span
                w_line = 7 if off == 0.0 else (4 if abs(off) < r * 0.2 else 2)
                pygame.draw.line(surf, (*secondary, 170), (x1, y1), (x2, y2), w_line + 4)
                pygame.draw.line(surf, white, (x1, y1), (x2, y2), w_line)
        # Vương Ấn "王" (vệt trán Bạch Hổ Phương Tây) khắc sáng rực ở tâm trận
        wr = int(r * 0.24)
        pygame.draw.circle(surf, (24, 30, 44, 210), (c, c), wr)
        pygame.draw.circle(surf, (255, 228, 132, 240), (c, c), wr, 4)
        hw = int(wr * 0.62)
        pygame.draw.line(surf, white, (c - hw, c - int(wr * 0.44)), (c + hw, c - int(wr * 0.44)), 6)
        pygame.draw.line(surf, (255, 228, 132, 250), (c - int(hw * 0.82), c), (c + int(hw * 0.82), c), 6)
        pygame.draw.line(surf, white, (c - hw, c + int(wr * 0.44)), (c + hw, c + int(wr * 0.44)), 6)
        pygame.draw.line(surf, (255, 228, 132, 250), (c, c - int(wr * 0.44)), (c, c + int(wr * 0.44)), 6)

    elif style == "vajra":
        # 7) Trấn Hồn Kim Cương Đại Trận: 24 cánh sen Mạn Đà La 2 tầng + Bánh Xe Pháp Luân 8 nan hoa (Dharmachakra) + 8 chày Kim Cương
        for tier, count, rr_tip, rr_root in ((0, 24, 0.90, 0.42), (1, 12, 0.64, 0.26)):
            for i in range(count):
                a = i * math.tau / count + (math.pi / 24 if tier == 1 else 0.0)
                tip = (c + math.cos(a) * r * rr_tip, c + math.sin(a) * r * rr_tip)
                left = (c + math.cos(a - 0.14) * r * (rr_tip * 0.68), c + math.sin(a - 0.14) * r * (rr_tip * 0.68))
                right = (c + math.cos(a + 0.14) * r * (rr_tip * 0.68), c + math.sin(a + 0.14) * r * (rr_tip * 0.68))
                root = (c + math.cos(a) * r * rr_root, c + math.sin(a) * r * rr_root)
                pygame.draw.polygon(surf, (*color, 95 if tier == 0 else 135), [root, left, tip, right])
                pygame.draw.polygon(surf, col if tier == 0 else white, [root, left, tip, right], 2)
        for i in range(8):
            a = i * math.pi / 4
            ca, sa = math.cos(a), math.sin(a)
            nx, ny = -sa, ca
            len_f = 0.94 if i % 2 == 0 else 0.74
            w_f = 18 if i % 2 == 0 else 11
            prong = [
                (c + ca * r * 0.16, c + sa * r * 0.16),
                (c + ca * r * (len_f * 0.72) + nx * w_f, c + sa * r * (len_f * 0.72) + ny * w_f),
                (c + ca * r * len_f, c + sa * r * len_f),
                (c + ca * r * (len_f * 0.72) - nx * w_f, c + sa * r * (len_f * 0.72) - ny * w_f),
            ]
            pygame.draw.polygon(surf, (*secondary, 190), prong)
            pygame.draw.polygon(surf, white, prong, 2)
        # Bánh Xe Pháp Luân 8 nan hoa (Dharmachakra) giữa tâm Mạn Đà La
        dr = int(r * 0.28)
        pygame.draw.circle(surf, (46, 32, 8, 220), (c, c), dr)
        pygame.draw.circle(surf, (255, 228, 108, 250), (c, c), dr, 5)
        pygame.draw.circle(surf, white, (c, c), int(dr * 0.78), 2)
        for si in range(8):
            sa = si * math.pi / 4
            pygame.draw.line(surf, white, (c, c), (c + math.cos(sa) * dr * 1.08, c + math.sin(sa) * dr * 1.08), 3)
            pygame.draw.circle(surf, (255, 236, 138, 250), (int(c + math.cos(sa) * dr * 1.10), int(c + math.sin(sa) * dr * 1.10)), 4)
        pygame.draw.circle(surf, (255, 240, 168, 245), (c, c), int(dr * 0.28))

    elif style == "blood":
        # 8) Huyết Sát Tu La Đại Trận: Huyết Nguyệt thực + Sao 6 cánh Lục Tí Tu La + 12 huyết kiếm + Huyết Nhãn dựng dọc
        pygame.draw.circle(surf, (44, 4, 14, 195), (c, c), int(r * 0.90))
        # Vầng Huyết Nguyệt lưỡi liềm khổng lồ in chìm trên sàn
        pygame.draw.circle(surf, (156, 14, 38, 125), (c, c), int(r * 0.78))
        pygame.draw.circle(surf, (30, 3, 10, 195), (c + int(r * 0.16), c - int(r * 0.12)), int(r * 0.64))
        for i in range(12):
            a = i * math.tau / 12
            ca, sa = math.cos(a), math.sin(a)
            nx, ny = -sa, ca
            in_r = 0.24 if i % 2 == 0 else 0.42
            spike = [
                (c + ca * r * 0.92 + nx * 18, c + sa * r * 0.92 + ny * 18),
                (c + ca * r * in_r, c + sa * r * in_r),
                (c + ca * r * 0.92 - nx * 18, c + sa * r * 0.92 - ny * 18),
            ]
            pygame.draw.polygon(surf, (*color, 175), spike)
            pygame.draw.polygon(surf, sec, spike, 2)
        for off_a, rr_p in ((-math.pi / 2, 0.84), (math.pi / 2, 0.58)):
            tri_a = [(c + math.cos(off_a + i * math.tau / 3) * r * rr_p, c + math.sin(off_a + i * math.tau / 3) * r * rr_p) for i in range(3)]
            pygame.draw.polygon(surf, (255, 118, 128, 240), tri_a, 4)
        pygame.draw.circle(surf, (255, 48, 78, 225), (c, c), int(r * 0.22))
        pygame.draw.ellipse(surf, (18, 2, 6, 255), (c - int(r * 0.05), c - int(r * 0.17), int(r * 0.10), int(r * 0.34)))
        pygame.draw.circle(surf, white, (c, c), int(r * 0.22), 3)

    elif style == "galaxy":
        # 9) Thái Hư Tinh Hà Đại Trận: 6 nhánh Ngân Hà xoắn sâu + đĩa bồi tụ nghiêng + 60 bụi sao + Hố Đen Hư Không
        pygame.draw.circle(surf, (8, 4, 24, 220), (c, c), int(r * 0.90))
        for arm in range(6):
            base_a = arm * math.pi / 3
            pts = []
            for k in range(42):
                t = k / 41.0
                ang = base_a + t * math.pi * 2.15
                rr = r * (0.16 + 0.76 * t)
                pts.append((c + math.cos(ang) * rr, c + math.sin(ang) * rr))
            pygame.draw.lines(surf, (*color, 105), False, pts, 18)
            pygame.draw.lines(surf, (*secondary, 175), False, pts, 6)
            pygame.draw.lines(surf, white, False, pts[::2], 2)
            for k in range(3, 42, 4):
                sx, sy = pts[k]
                pygame.draw.circle(surf, white, (int(sx), int(sy)), 4 if k % 8 == 0 else 2)
        pygame.draw.ellipse(surf, (*secondary, 175), (c - int(r * 0.78), c - int(r * 0.26), int(r * 1.56), int(r * 0.52)), 3)
        pygame.draw.ellipse(surf, (*color, 155), (c - int(r * 0.26), c - int(r * 0.78), int(r * 0.52), int(r * 1.56)), 2)
        pygame.draw.circle(surf, (*color, 155), (c, c), int(r * 0.28))
        pygame.draw.circle(surf, (4, 2, 12, 255), (c, c), int(r * 0.20))
        pygame.draw.circle(surf, sec, (c, c), int(r * 0.24), 5)
        pygame.draw.circle(surf, white, (c, c), int(r * 0.28), 2)

    else:
        # 10) Cửu Cung Vạn Kiếm Đại Trận (nine_palaces): Ma phương Lạc Thư chuẩn [[4,9,2],[3,5,7],[8,1,6]] (mỗi hàng/cột/chéo = 15) + 9 đài kiếm
        side = int(r * 1.26)
        half = side // 2
        left, top = c - half, c - half
        pygame.draw.rect(surf, (*color, 54), (left, top, side, side))
        pygame.draw.rect(surf, col, (left, top, side, side), 5)
        pygame.draw.rect(surf, white, (left + 5, top + 5, side - 10, side - 10), 1)
        cell = side / 3.0
        for i in (1, 2):
            lx = int(left + i * cell)
            ly = int(top + i * cell)
            pygame.draw.line(surf, sec, (lx, top), (lx, top + side), 4)
            pygame.draw.line(surf, sec, (left, ly), (left + side, ly), 4)
        # Bảng số Lạc Thư (Luoshu Magic Square) vẽ bằng các chòm sao chấm Lạc Thư chuẩn truyền thống
        luoshu = ((4, 9, 2), (3, 5, 7), (8, 1, 6))
        for gy in range(3):
            for gx in range(3):
                nx = int(left + (gx + 0.5) * cell)
                ny = int(top + (gy + 0.5) * cell)
                node_r = int(cell * 0.34)
                pygame.draw.circle(surf, (*secondary, 108), (nx, ny), node_r)
                pygame.draw.circle(surf, col, (nx, ny), node_r, 3)
                pygame.draw.circle(surf, white, (nx, ny), int(node_r * 0.72), 1)
                # Vẽ chòm chấm Lạc Thư (số lẻ màu vàng Dương, số chẵn màu ngọc Âm) quanh tâm cung
                val = luoshu[gy][gx]
                dot_c = (255, 236, 128, 250) if (val % 2 == 1) else (108, 248, 224, 245)
                dot_pts = []
                for di in range(val):
                    da = -math.pi / 2 + di * (math.tau / max(1, val))
                    dr_p = 0 if val == 1 else int(node_r * 0.52)
                    dot_pts.append((int(nx + math.cos(da) * dr_p), int(ny + math.sin(da) * dr_p)))
                if len(dot_pts) >= 2:
                    pygame.draw.lines(surf, (*dot_c[:3], 170), val >= 3, dot_pts, 2)
                for dp in dot_pts:
                    pygame.draw.circle(surf, dot_c, dp, 4)
                    pygame.draw.circle(surf, white, dp, 2)
                # Biểu tượng phi kiếm trong từng cung
                pygame.draw.polygon(
                    surf,
                    white,
                    [(nx, ny - node_r + 6), (nx + 5, ny + 4), (nx, ny + node_r - 8), (nx - 5, ny + 4)],
                )
                pygame.draw.line(surf, col, (nx - node_r // 2, ny + 5), (nx + node_r // 2, ny + 5), 3)
        for i in range(8):
            ang = i * math.pi / 4
            pygame.draw.line(
                surf,
                white if i % 2 == 1 else sec,
                (c + math.cos(ang) * r * 0.84, c + math.sin(ang) * r * 0.84),
                (c + math.cos(ang) * r, c + math.sin(ang) * r),
                4,
            )

    return surf


def _bake_inner_filigree_surface(
    style: str,
    radius: int,
    color: tuple[int, int, int],
    secondary: tuple[int, int, int],
) -> pygame.Surface:
    """Dựng tầng thứ 3 (Vòng Pháp Luân Tinh Xảo trung tâm xoay ngược tốc độ cao) tạo hiệu ứng 3 tầng lồng nhau."""
    size = radius * 2 + 24
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    r = radius
    col = (*color, 220)
    sec = (*secondary, 215)
    white = (255, 250, 236, 225)

    pygame.draw.circle(surf, col, (c, c), r, 2)
    pygame.draw.circle(surf, white, (c, c), int(r * 0.92), 1)
    pygame.draw.circle(surf, sec, (c, c), int(r * 0.76), 2)

    if style in ("taiji", "vajra", "nine_palaces"):
        for i in range(8):
            a = i * math.pi / 4
            tip = (c + math.cos(a) * r, c + math.sin(a) * r)
            l_p = (c + math.cos(a - 0.22) * r * 0.72, c + math.sin(a - 0.22) * r * 0.72)
            r_p = (c + math.cos(a + 0.22) * r * 0.72, c + math.sin(a + 0.22) * r * 0.72)
            root = (c + math.cos(a) * r * 0.50, c + math.sin(a) * r * 0.50)
            pygame.draw.polygon(surf, (*color, 65), [root, l_p, tip, r_p])
            pygame.draw.polygon(surf, white if i % 2 == 0 else sec, [root, l_p, tip, r_p], 1)
    elif style in ("frost", "big_dipper", "galaxy"):
        for off in (0.0, math.pi / 6):
            poly = [(c + math.cos(off + i * math.tau / 6) * r * 0.94, c + math.sin(off + i * math.tau / 6) * r * 0.94) for i in range(6)]
            pygame.draw.polygon(surf, sec if off == 0.0 else white, poly, 2 if off == 0.0 else 1)
        for i in range(12):
            a = i * math.pi / 6
            px, py = int(c + math.cos(a) * r * 0.84), int(c + math.sin(a) * r * 0.84)
            pygame.draw.circle(surf, white, (px, py), 3)
    else:
        for i in range(12):
            a = i * math.tau / 12
            ca, sa = math.cos(a), math.sin(a)
            nx, ny = -sa * 6, ca * 6
            b_pt = (c + ca * r * 0.74, c + sa * r * 0.74)
            t_pt = (c + ca * (r + 7), c + sa * (r + 7))
            pygame.draw.polygon(surf, (*secondary, 155), [(b_pt[0] + nx, b_pt[1] + ny), t_pt, (b_pt[0] - nx, b_pt[1] - ny)])
            pygame.draw.line(surf, white, b_pt, t_pt, 1)

    for i in range(16):
        a = i * math.tau / 16
        p1 = (c + math.cos(a) * r * 0.76, c + math.sin(a) * r * 0.76)
        p2 = (c + math.cos(a) * r * 0.92, c + math.sin(a) * r * 0.92)
        pygame.draw.line(surf, white if i % 4 == 0 else col, p1, p2, 2 if i % 4 == 0 else 1)

    return surf


class VfxManager:
    """Quản lý toàn bộ hiệu ứng hình ảnh, hitstop và rung lắc màn hình."""

    def __init__(self, font_small: pygame.font.Font, font_big: pygame.font.Font, fonts=None) -> None:
        self.font_small = font_small
        self.font_big = font_big
        self._fonts = fonts
        self._formation_banner = None
        self.slashes: list[SlashArc] = []
        self.rings: list[ShockwaveRing] = []
        self.pillars: list[LightPillar] = []
        self.formations: list[BaguaFormation] = []
        self.floor_formations: list[FloorSwordFormation] = []
        self.formation_eruptions: list[FormationEruption] = []
        self.formation_projectiles: list[FormationProjectile] = []
        self.rain_swords: list[RainSwordVfx] = []
        self.particles: list[Particle] = []
        self.afterimages: list[AfterImage] = []
        self.texts: list[FloatingText] = []
        self.floor_shadows: list[GroundShadowDecal] = []
        self.planted_swords: list[PlantedGiantSword] = []
        self.lightning_bolts: list[LightningBoltVfx] = []
        self.pending_map_pulses: list[tuple[float, float, tuple[int, int, int], float]] = []
        self.pending_formation_pulses: list[tuple[float, float, float, str, tuple[int, int, int], float]] = []
        self.pending_formation_shots: list[tuple[float, float, float, str, tuple[int, int, int], tuple[int, int, int], float]] = []
        self.pending_lightning_sfx: list[str] = []
        self._shadow_cache: dict[tuple, pygame.Surface] = {}
        self._planted_cache: dict[tuple, pygame.Surface] = {}
        self._bagua_cache: dict[tuple, pygame.Surface] = {}
        self._bagua_rot_cache: dict[tuple, pygame.Surface] = {}
        self._floor_form_cache: dict[tuple, pygame.Surface] = {}
        self._floor_form_rot_cache: dict[tuple, pygame.Surface] = {}
        self._outer_domain_cache: dict[tuple, pygame.Surface] = {}
        self._outer_domain_rot_cache: dict[tuple, pygame.Surface] = {}
        self._inner_filigree_cache: dict[tuple, pygame.Surface] = {}
        self._inner_filigree_rot_cache: dict[tuple, pygame.Surface] = {}
        self._ring_cache: dict[tuple, pygame.Surface] = {}
        self._rain_trail_cache: dict[tuple[int, int, int], pygame.Surface] = {}
        self._pillar_cache: dict[tuple[int, int, int], pygame.Surface] = {}
        self._slash_buf: pygame.Surface = pygame.Surface((220, 220), pygame.SRCALPHA)
        self._flash_surf: pygame.Surface | None = None
        self._bolt_glow_surf: pygame.Surface | None = None
        self._rain_sword_surf: pygame.Surface | None = None
        self._rain_sword_buried: pygame.Surface | None = None
        sword_png = ASSETS_DIR / "aetheron_sword.png"
        if sword_png.exists():
            try:
                raw_rain = pygame.image.load(str(sword_png)).convert_alpha()
                rw, rh = raw_rain.get_size()
                rain_h = 108
                rain_w = max(28, int(rw * (rain_h / max(1, rh))))
                self._rain_sword_surf = pygame.transform.smoothscale(raw_rain, (rain_w, rain_h))
                # Nửa trên thanh kiếm để hiển thị kiếm cắm sâu 50% xuống đất khi mưa kiếm tiếp đất
                buried_h = max(16, int(rain_h * 0.52))
                self._rain_sword_buried = self._rain_sword_surf.subsurface(pygame.Rect(0, 0, rain_w, buried_h)).copy()
            except Exception:
                self._rain_sword_surf = None
                self._rain_sword_buried = None
        self.shake_timer: float = 0.0
        self.shake_intensity: float = 0.0
        self.flash_alpha: int = 0
        self.flash_color: tuple[int, int, int] = (255, 255, 255)
        self.hitstop_timer: float = 0.0

    def clear(self) -> None:
        self.slashes.clear()
        self.rings.clear()
        self.pillars.clear()
        self.formations.clear()
        self.floor_formations.clear()
        self.formation_eruptions.clear()
        self.formation_projectiles.clear()
        self.rain_swords.clear()
        self.particles.clear()
        self.afterimages.clear()
        self.texts.clear()
        self.floor_shadows.clear()
        self.planted_swords.clear()
        self.lightning_bolts.clear()
        self.pending_map_pulses.clear()
        self.pending_formation_pulses.clear()
        self.pending_formation_shots.clear()
        self.pending_lightning_sfx.clear()
        self.shake_timer = 0.0
        self.flash_alpha = 0
        self.hitstop_timer = 0.0
        if self._formation_banner is not None:
            self._formation_banner.clear()

    def spawn_formation_hanzi_banner(self, combo) -> None:
        """Kích hoạt hiệu ứng chữ Hán khổng lồ ×3 + hiệu ứng nguyên tố riêng của Đại Kiếm Trận."""
        if self._formation_banner is None:
            from game.graphics.cutscene import FormationHanziBanner
            self._formation_banner = FormationHanziBanner(self._fonts)
        self._formation_banner.start(combo)

    def spawn_floor_formation(
        self,
        x: float,
        y: float,
        style: str,
        radius: float = 310.0,
        color: tuple[int, int, int] = (255, 224, 124),
        secondary_color: tuple[int, int, int] = (120, 220, 255),
        duration: float = 6.5,
        damage_mult: float = 1.0,
        rot_speed: float = 0.72,
        pulse_interval: float = 0.85,
    ) -> None:
        # Chỉ cho phép tối đa 1 Đại Kiếm Trận hoạt động trên sàn tại một thời điểm
        self.floor_formations = [
            FloorSwordFormation(
                x=x,
                y=y,
                radius=radius,
                style=style,
                color=color,
                secondary_color=secondary_color,
                life=duration,
                max_life=duration,
                rot_speed=rot_speed,
                pulse_timer=0.22,
                pulse_interval=pulse_interval,
                damage_mult=damage_mult,
            )
        ]

    def spawn_formation_eruption(
        self,
        x: float,
        y: float,
        style: str,
        color: tuple[int, int, int],
        secondary_color: tuple[int, int, int],
        height: float = 112.0,
        duration: float = 2.2,
        tilt: float | None = None,
    ) -> None:
        if tilt is None:
            tilt = random.uniform(-0.22, 0.22) if style in ("frost", "tiger", "blood", "phoenix") else random.uniform(-0.06, 0.06)
        self.formation_eruptions.append(
            FormationEruption(
                x=x,
                y=y,
                style=style,
                color=color,
                secondary_color=secondary_color,
                height=height,
                tilt=tilt,
                life=duration,
                max_life=duration,
                seed=random.uniform(0.0, math.tau),
            )
        )
        self.spawn_ring(x, y, 6.0, 44.0, color, duration=0.28, width=2)
        if len(self.formation_eruptions) > 48:
            self.formation_eruptions.pop(0)

    def spawn_formation_projectile(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        style: str,
        color: tuple[int, int, int],
        secondary_color: tuple[int, int, int],
        damage_mult: float = 0.55,
        radius: float = 14.0,
        life: float = 1.9,
        pierce: int = 1,
        homing: float = 2.2,
        curve: float = 0.0,
    ) -> None:
        self.formation_projectiles.append(
            FormationProjectile(
                x=x,
                y=y,
                vx=vx,
                vy=vy,
                style=style,
                color=color,
                secondary_color=secondary_color,
                damage_mult=damage_mult,
                radius=radius,
                life=life,
                max_life=life,
                pierce=pierce,
                homing=homing,
                curve=curve,
            )
        )
        if len(self.formation_projectiles) > 96:
            self.formation_projectiles.pop(0)

    def spawn_floor_shadow(
        self,
        x: float,
        y: float,
        radius: int = 230,
        color: tuple[int, int, int] = (255, 212, 94),
        style: str = "crater",
        duration: float = 7.5,
        follow_player: bool = False,
    ) -> None:
        key = (radius, color, style)
        surf = self._shadow_cache.get(key)
        if surf is None:
            surf = _bake_floor_shadow_surface(radius, color, style)
            self._shadow_cache[key] = surf
        if follow_player:
            self.floor_shadows = [sh for sh in self.floor_shadows if not sh.follow_player]
        self.floor_shadows.append(
            GroundShadowDecal(x=x, y=y, surf=surf, life=duration, max_life=duration, follow_player=follow_player)
        )
        if len(self.floor_shadows) > 6:
            self.floor_shadows.pop(0)

    def spawn_lightning_bolt(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: tuple[int, int, int] = (192, 112, 255),
        width: int = 10,
        duration: float = 0.34,
        secondary_color: tuple[int, int, int] | None = None,
    ) -> None:
        segments = 11
        dx, dy = x2 - x1, y2 - y1
        dist = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / dist, dx / dist
        pts = [(int(x1), int(y1))]
        branches: list[list[tuple[int, int]]] = []
        for i in range(1, segments):
            frac = i / segments
            jitter = random.uniform(-58.0, 58.0) * (0.68 if dist < 240 else 1.0)
            px = int(x1 + dx * frac + nx * jitter)
            py = int(y1 + dy * frac + ny * jitter)
            pts.append((px, py))
            if random.random() < 0.72:
                b_mid_x = int(px + (dx / segments) * 1.15 + random.uniform(-68, 68))
                b_mid_y = int(py + (dy / segments) * 1.15 + random.uniform(-58, 58))
                b_end_x = int(b_mid_x + (dx / segments) * 1.15 + random.uniform(-76, 76))
                b_end_y = int(b_mid_y + (dy / segments) * 1.15 + random.uniform(-66, 66))
                branches.append([(px, py), (b_mid_x, b_mid_y), (b_end_x, b_end_y)])
        pts.append((int(x2), int(y2)))
        if secondary_color is None:
            others = [c for c in TRI_LIGHTNING_COLORS if c != color]
            secondary_color = random.choice(others) if others else (255, 222, 92)
        self.lightning_bolts.append(
            LightningBoltVfx(
                points=pts,
                branches=branches,
                color=color,
                secondary_color=secondary_color,
                life=duration,
                max_life=duration,
                width=width,
            )
        )
        if len(self.lightning_bolts) > 84:
            self.lightning_bolts.pop(0)

    def spawn_full_screen_lightning(
        self,
        origin_x: float,
        origin_y: float,
        color: tuple[int, int, int] = (192, 112, 255),
        count: int = 14,
        mixed: bool = True,
    ) -> None:
        """Phóng đại lôi 3 sắc xanh dương – vàng – tím cỡ lớn rẽ nhánh tỏa khắp toàn màn hình."""
        palette = TRI_LIGHTNING_COLORS if mixed else (color,)
        for i in range(count):
            ang = i * (math.tau / count) + random.uniform(-0.18, 0.18)
            reach = random.uniform(480.0, 840.0)
            tx = origin_x + math.cos(ang) * reach
            ty = origin_y + math.sin(ang) * reach * 0.65
            c_main = palette[i % len(palette)]
            c_sec = palette[(i + 1) % len(palette)]
            sy_off = random.uniform(22.0, 95.0)
            self.spawn_lightning_bolt(origin_x, origin_y - sy_off, tx, ty, color=c_main, width=15, duration=0.38, secondary_color=c_sec)
        for j in range(max(6, count // 2)):
            sx = origin_x + random.uniform(-580.0, 580.0)
            ty = origin_y + random.uniform(-220.0, 310.0)
            c_main = palette[(j + 1) % len(palette)]
            c_sec = palette[(j + 2) % len(palette)]
            self.spawn_lightning_bolt(sx + random.uniform(-75, 75), origin_y - 420.0, sx, ty, color=c_main, width=13, duration=0.34, secondary_color=c_sec)

    def spawn_tri_color_burst(self, x: float, y: float, count: int = 24, speed: float = 260.0) -> None:
        for idx in range(count):
            col = TRI_LIGHTNING_COLORS[idx % len(TRI_LIGHTNING_COLORS)]
            self.spawn_burst(x, y, col, count=1, speed=speed)

    def spawn_planted_sword(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int] = (192, 112, 255),
        damage_mult: float = 1.45,
        pulses: int = 6,
    ) -> None:
        surf = self._planted_cache.get(color)
        if surf is None:
            surf = _bake_planted_sword_surface(color)
            self._planted_cache[color] = surf
        self.planted_swords.append(
            PlantedGiantSword(x=x, y=y, color=color, surf=surf, damage_mult=damage_mult, pulses_left=pulses)
        )
        if len(self.planted_swords) > 2:
            self.planted_swords.pop(0)

    def trigger_hitstop(self, duration: float = 0.032) -> None:
        self.hitstop_timer = max(self.hitstop_timer, duration)

    def trigger_shake(self, duration: float = 0.18, intensity: float = 7.0) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def trigger_flash(self, color: tuple[int, int, int], alpha: int = 100) -> None:
        self.flash_color = color
        self.flash_alpha = max(self.flash_alpha, alpha)

    def spawn_slash(
        self,
        x: float,
        y: float,
        angle: float,
        color: tuple[int, int, int],
        radius: float = 52.0,
        thickness: int = 10,
    ) -> None:
        self.slashes.append(SlashArc(x=x, y=y, angle=angle, radius=radius, color=color, thickness=thickness))

    def spawn_ring(
        self,
        x: float,
        y: float,
        start_r: float,
        end_r: float,
        color: tuple[int, int, int],
        duration: float = 0.34,
        width: int = 5,
    ) -> None:
        self.rings.append(
            ShockwaveRing(x=x, y=y, start_r=start_r, end_r=end_r, color=color, life=duration, max_life=duration, width=width)
        )

    def spawn_pillar(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        width: float = 28.0,
        height: float = 260.0,
        duration: float = 0.36,
    ) -> None:
        self.pillars.append(
            LightPillar(x=x, y=y, width=width, height=height, color=color, life=duration, max_life=duration)
        )

    def spawn_bagua(self, x: float, y: float, radius: float = 195.0, color: tuple[int, int, int] = (185, 130, 255)) -> None:
        self.formations.append(BaguaFormation(x=x, y=y, radius=radius, color=color))

    def spawn_rain_sword(self, tx: float, ty: float, color: tuple[int, int, int], delay: float = 0.0) -> None:
        offset_x = random.uniform(-24, 24)
        self.rain_swords.append(
            RainSwordVfx(x=tx + offset_x, y=ty - 320, target_y=ty, speed=1280.0, color=color, delay=delay)
        )

    def spawn_burst(self, x: float, y: float, color: tuple[int, int, int], count: int = 12, speed: float = 210.0) -> None:
        if len(self.particles) > 160:
            count = min(count, 4)
        for _ in range(count):
            ang = random.uniform(0.0, math.tau)
            spd = random.uniform(speed * 0.35, speed)
            life = random.uniform(0.22, 0.52)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    color=color,
                    size=random.uniform(2.8, 5.8),
                    life=life,
                    max_life=life,
                )
            )

    def spawn_footstep_wisp(self, x: float, y: float) -> None:
        self.particles.append(
            Particle(
                x=x + random.uniform(-10, 10),
                y=y,
                vx=random.uniform(-28, 28),
                vy=random.uniform(-22, 10),
                color=random.choice([(255, 224, 118), (255, 168, 72), (240, 210, 255)]),
                size=random.uniform(2.5, 4.5),
                life=0.30,
                max_life=0.30,
            )
        )

    def spawn_wing_flap(
        self,
        x: float,
        y: float,
        dir_x: float = 0.0,
        dir_y: float = 0.0,
        dash: bool = False,
    ) -> None:
        """Tạo hiệu ứng lông vũ ánh sáng vàng kim – cam – tím tung bay và luồng gió vỗ cánh khi bay."""
        count = 14 if dash else 7
        for side in (-1, 1):
            wx = x + side * random.uniform(16.0, 30.0)
            wy = y - random.uniform(2.0, 18.0)
            for _ in range(max(2, count // 2)):
                ang = random.uniform(-0.85, 0.85) + (math.pi if side < 0 else 0.0)
                spd = random.uniform(120.0, 280.0) if dash else random.uniform(55.0, 155.0)
                life = random.uniform(0.28, 0.56)
                self.particles.append(
                    Particle(
                        x=wx,
                        y=wy,
                        vx=math.cos(ang) * spd - dir_x * (70.0 if dash else 35.0),
                        vy=math.sin(ang) * spd + 35.0 - dir_y * 25.0,
                        color=random.choice([(255, 232, 118), (255, 158, 62), (255, 246, 204), (198, 138, 255)]),
                        size=random.uniform(3.0, 6.2 if dash else 4.8),
                        life=life,
                        max_life=life,
                    )
                )
        # Chỉ giữ vòng gió dịu nhẹ lúc Kinh Công, bay thường tỏa lông vũ nhẹ nhàng không vẽ vệt chém thô
        if dash:
            self.spawn_ring(x, y, 14.0, 82.0, (255, 218, 96), duration=0.24, width=3)

    def spawn_afterimage(self, surf: pygame.Surface, x: float, y: float) -> None:
        ghost = surf.copy()
        ghost.fill((255, 224, 132, 168), special_flags=pygame.BLEND_RGBA_MULT)
        self.afterimages.append(AfterImage(surf=ghost, x=x, y=y))

    def spawn_text(self, x: float, y: float, text: str, color: tuple[int, int, int], big: bool = False) -> None:
        self.texts.append(
            FloatingText(
                x=x + random.uniform(-10, 10),
                y=y - 18,
                text=text,
                color=color,
                big=big,
            )
        )

    def get_shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0:
            return (0, 0)
        mag = max(1, int(self.shake_intensity * min(1.0, self.shake_timer / 0.12)))
        return (random.randint(-mag, mag), random.randint(-mag, mag))

    def update(self, dt: float, follow_pos: tuple[float, float] | None = None) -> None:
        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_intensity = 0.0
        if self.flash_alpha > 0:
            self.flash_alpha = max(0, self.flash_alpha - int(360 * dt))
        if self._formation_banner is not None and self._formation_banner.active:
            revealed_now = self._formation_banner.update(dt)
            if revealed_now > 0:
                self.pending_lightning_sfx.append("formation_hanzi_hit")

        if follow_pos is not None:
            fx_p, fy_p = follow_pos
            for ff in self.floor_formations:
                if ff.follow_player:
                    ff.x = fx_p
                    ff.y = fy_p
            for sh in self.floor_shadows:
                if sh.follow_player:
                    sh.x = fx_p
                    sh.y = fy_p

        for s in self.slashes:
            s.life -= dt
        self.slashes = [s for s in self.slashes if s.life > 0]

        for ring in self.rings:
            ring.life -= dt
        self.rings = [r for r in self.rings if r.life > 0]

        for pil in self.pillars:
            pil.life -= dt
        self.pillars = [p for p in self.pillars if p.life > 0]

        for f in self.formations:
            f.life -= dt
            f.rotation += dt * 2.4
        self.formations = [f for f in self.formations if f.life > 0]

        for ff in self.floor_formations:
            ff.life -= dt
            ff.rotation += dt * ff.rot_speed
            ff.outer_rotation -= dt * ff.rot_speed * 0.48
            ff.ambient_timer -= dt
            if ff.ambient_timer <= 0.0:
                ff.ambient_timer = 0.065
                for _ in range(2):
                    ang = random.uniform(0.0, math.tau)
                    dist = random.uniform(ff.radius * 0.14, ff.radius * 0.98)
                    px = ff.x + math.cos(ang) * dist
                    py = ff.y + math.sin(ang) * dist * 0.86
                    pcol = ff.color if random.random() < 0.58 else ff.secondary_color
                    vx_p = -math.sin(ang) * 42.0 if ff.style in ("dragon", "galaxy") else random.uniform(-32.0, 32.0)
                    vy_p = random.uniform(18.0, 56.0) if ff.style == "frost" else random.uniform(-82.0, -24.0)
                    self.particles.append(
                        Particle(
                            x=px,
                            y=py,
                            vx=vx_p,
                            vy=vy_p,
                            color=pcol,
                            size=random.uniform(2.8, 5.8),
                            life=0.62,
                            max_life=0.62,
                        )
                    )
                if len(self.particles) > 320:
                    del self.particles[: len(self.particles) - 320]
            ff.pulse_timer -= dt
            if ff.pulse_timer <= 0.0 and ff.life > 0.15:
                ff.pulse_timer = ff.pulse_interval
                self.spawn_ring(ff.x, ff.y, ff.radius * 0.22, ff.radius * 1.06, ff.color, duration=0.50, width=5)
                self.spawn_ring(ff.x, ff.y, ff.radius * 0.12, ff.radius * 0.72, ff.secondary_color, duration=0.40, width=3)
                self.pending_formation_pulses.append((ff.x, ff.y, ff.radius, ff.style, ff.color, ff.damage_mult))

            # Mọc vật thể/trụ/gai/lốc/kiếm bia liên tục từ mặt đất trong phạm vi Đại Kiếm Trận
            ff.erupt_timer -= dt
            if ff.erupt_timer <= 0.0 and ff.life > 0.45:
                ff.erupt_timer = random.uniform(0.46, 0.68)
                ang = random.uniform(0.0, math.tau)
                dist = random.uniform(ff.radius * 0.20, ff.radius * 0.88)
                ex = ff.x + math.cos(ang) * dist
                ey = ff.y + math.sin(ang) * dist * 0.82
                self.spawn_formation_eruption(
                    ex,
                    ey,
                    style=ff.style,
                    color=ff.color,
                    secondary_color=ff.secondary_color,
                    height=random.uniform(96.0, 148.0),
                    duration=random.uniform(1.9, 2.7),
                )

            # Bắn đạn linh khí / kiếm khí liên tục ra xung quanh & truy kích quái
            ff.shot_timer -= dt
            if ff.shot_timer <= 0.0 and ff.life > 0.25:
                ff.shot_timer = 0.36 if ff.style in ("tiger", "phoenix", "nine_palaces") else 0.46
                self.pending_formation_shots.append(
                    (ff.x, ff.y, ff.radius, ff.style, ff.color, ff.secondary_color, ff.damage_mult)
                )
        self.floor_formations = [ff for ff in self.floor_formations if ff.life > 0]

        for er in self.formation_eruptions:
            er.life -= dt
            if er.life <= 0.0:
                self.spawn_burst(er.x, er.y - er.height * 0.35, er.color, count=7, speed=150.0)
        self.formation_eruptions = [er for er in self.formation_eruptions if er.life > 0]

        for fp in self.formation_projectiles:
            fp.life -= dt
            if abs(fp.curve) > 1e-4:
                ca, sa = math.cos(fp.curve * dt), math.sin(fp.curve * dt)
                fp.vx, fp.vy = fp.vx * ca - fp.vy * sa, fp.vx * sa + fp.vy * ca
            fp.x += fp.vx * dt
            fp.y += fp.vy * dt
            fp.trail.append((fp.x, fp.y))
            if len(fp.trail) > 6:
                fp.trail.pop(0)
        self.formation_projectiles = [fp for fp in self.formation_projectiles if fp.life > 0 and fp.pierce > 0]

        for r in self.rain_swords:
            if r.delay > 0.0:
                r.delay -= dt
                continue
            if not r.impacted:
                r.y += r.speed * dt
                if r.y >= r.target_y:
                    r.y = r.target_y
                    r.impacted = True
                    self.spawn_burst(r.x, r.y, r.color, count=11, speed=180.0)
                    self.spawn_ring(r.x, r.y, 6.0, 48.0, r.color, duration=0.28, width=3)
            else:
                r.life -= dt
        self.rain_swords = [r for r in self.rain_swords if r.life > 0]

        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vx *= 0.92
            p.vy *= 0.92
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]

        for a in self.afterimages:
            a.life -= dt
        self.afterimages = [a for a in self.afterimages if a.life > 0]

        for t in self.texts:
            t.y -= 42.0 * dt
            t.life -= dt
        self.texts = [t for t in self.texts if t.life > 0]

        for sh in self.floor_shadows:
            sh.life -= dt
        self.floor_shadows = [sh for sh in self.floor_shadows if sh.life > 0]

        for lb in self.lightning_bolts:
            lb.life -= dt
        self.lightning_bolts = [lb for lb in self.lightning_bolts if lb.life > 0]

        for ps in self.planted_swords:
            ps.age += dt
            if not ps.landed:
                ps.drop_timer -= dt
                if ps.drop_timer <= 0.0:
                    ps.drop_timer = 0.0
                    ps.landed = True
                    # Khoảnh khắc Đại Kiếm cắm xuống sàn: hố nứt + trận pháp + tia sét xanh dương – vàng – tím bùng nổ toàn sân!
                    self.spawn_floor_shadow(ps.x, ps.y + 10, radius=335, color=ps.color, style="thunder", duration=9.0)
                    self.spawn_bagua(ps.x, ps.y + 8, radius=245.0, color=(70, 188, 255))
                    self.spawn_ring(ps.x, ps.y, 26.0, 980.0, ps.color, duration=0.68, width=9)
                    self.spawn_ring(ps.x, ps.y, 20.0, 760.0, (70, 188, 255), duration=0.56, width=6)
                    self.spawn_ring(ps.x, ps.y, 14.0, 560.0, (255, 222, 92), duration=0.45, width=5)
                    self.spawn_full_screen_lightning(ps.x, ps.y, color=ps.color, count=14, mixed=True)
                    self.spawn_tri_color_burst(ps.x, ps.y - 26, count=42, speed=360.0)
                    self.trigger_shake(0.48, 16.0)
                    self.trigger_flash(ps.color, alpha=155)
                    self.pending_lightning_sfx.append("lightning_strike")
                continue

            ps.life -= dt
            ps.arc_timer -= dt
            ps.sfx_timer -= dt
            if ps.arc_timer <= 0.0:
                ps.arc_timer = 0.070
                c1, c2, c3 = TRI_LIGHTNING_COLORS
                palette = [c1, c2, c3]
                random.shuffle(palette)
                # 1) Đại lôi tam sắc quấn quanh thân Đại Kiếm & mặt hố nứt
                blade_y1 = ps.y - random.uniform(190.0, 330.0)
                blade_y2 = ps.y - random.uniform(8.0, 90.0)
                self.spawn_lightning_bolt(
                    ps.x + random.uniform(-26, 26),
                    blade_y1,
                    ps.x + random.uniform(-105, 105),
                    blade_y2,
                    color=palette[0],
                    width=9,
                    duration=0.20,
                    secondary_color=palette[1],
                )
                # 2) Ba tia sét lớn xanh dương – vàng – tím phóng liên tục xuyên toàn bản đồ
                for arc_i in range(3):
                    ang = random.uniform(0.0, math.tau)
                    reach = random.uniform(280.0, 740.0)
                    tx = ps.x + math.cos(ang) * reach
                    ty = ps.y + math.sin(ang) * reach * 0.68
                    c_a = palette[arc_i % 3]
                    c_b = palette[(arc_i + 1) % 3]
                    src_y = ps.y - random.uniform(55.0, 225.0)
                    self.spawn_lightning_bolt(ps.x, src_y, tx, ty, color=c_a, width=12, duration=0.25, secondary_color=c_b)
                self.spawn_tri_color_burst(ps.x + random.uniform(-55, 55), ps.y - random.uniform(10, 150), count=5, speed=210.0)
                if ps.sfx_timer <= 0.0:
                    ps.sfx_timer = 0.22
                    self.pending_lightning_sfx.append("lightning_arc")

            if ps.pulses_left > 0:
                ps.pulse_timer -= dt
                if ps.pulse_timer <= 0.0:
                    ps.pulse_timer = ps.pulse_interval
                    ps.pulses_left -= 1
                    self.spawn_ring(ps.x, ps.y, 24.0, 980.0, ps.color, duration=0.62, width=10)
                    self.spawn_ring(ps.x, ps.y, 18.0, 760.0, (70, 188, 255), duration=0.52, width=7)
                    self.spawn_ring(ps.x, ps.y, 12.0, 560.0, (255, 222, 92), duration=0.42, width=5)
                    self.spawn_full_screen_lightning(ps.x, ps.y, color=ps.color, count=14, mixed=True)
                    self.spawn_tri_color_burst(ps.x, ps.y - 30, count=27, speed=320.0)
                    self.trigger_shake(0.28, 11.5)
                    self.pending_lightning_sfx.append("lightning_strike")
                    self.pending_map_pulses.append((ps.x, ps.y, ps.color, ps.damage_mult))
        self.planted_swords = [ps for ps in self.planted_swords if ps.life > 0]

    def _get_bagua_base(self, radius: int, color: tuple[int, int, int]) -> pygame.Surface:
        key = (radius, color)
        surf = self._bagua_cache.get(key)
        if surf is not None:
            return surf
        size = radius * 2 + 24
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        col = (*color, 255)
        gold = (255, 224, 130, 255)
        pygame.draw.circle(surf, (*color, 46), (c, c), radius)
        pygame.draw.circle(surf, col, (c, c), radius, 4)
        pygame.draw.circle(surf, gold, (c, c), int(radius * 0.76), 2)
        pygame.draw.circle(surf, col, (c, c), int(radius * 0.34), 2)
        emblem_png = ASSETS_DIR / "aetheron_emblem.png"
        if emblem_png.exists():
            try:
                em = pygame.image.load(str(emblem_png)).convert_alpha()
                esize = max(36, int(radius * 0.72))
                em_s = pygame.transform.smoothscale(em, (esize, esize))
                em_s.set_alpha(150)
                surf.blit(em_s, em_s.get_rect(center=(c, c)))
            except Exception:
                pass
        for i in range(8):
            ang = i * math.pi / 4
            x1 = c + math.cos(ang) * radius * 0.34
            y1 = c + math.sin(ang) * radius * 0.34
            x2 = c + math.cos(ang) * radius
            y2 = c + math.sin(ang) * radius
            pygame.draw.line(surf, col, (x1, y1), (x2, y2), 2)
            q_ang = ang + math.pi / 8
            tx = -math.sin(q_ang) * 11
            ty = math.cos(q_ang) * 11
            for bar_i in range(3):
                rr = radius * (0.83 + bar_i * 0.045)
                bx = c + math.cos(q_ang) * rr
                by = c + math.sin(q_ang) * rr
                if (i >> bar_i) & 1:
                    pygame.draw.line(surf, gold, (bx - tx, by - ty), (bx + tx, by + ty), 2)
                else:
                    pygame.draw.line(surf, gold, (bx - tx, by - ty), (bx - tx * 0.25, by - ty * 0.25), 2)
                    pygame.draw.line(surf, gold, (bx + tx * 0.25, by + ty * 0.25), (bx + tx, by + ty), 2)
        self._bagua_cache[key] = surf
        return surf

    def draw_ground_layer(self, screen: pygame.Surface, offset: tuple[int, int]) -> None:
        """Vẽ bóng mờ trên sàn, trận pháp Bát Quái, vòng xung kích và dư ảnh dưới chân nhân vật."""
        ox, oy = offset

        for sh in self.floor_shadows:
            alpha = int(235 * min(1.0, sh.life / 1.8))
            sh.surf.set_alpha(alpha)
            screen.blit(sh.surf, sh.surf.get_rect(center=(int(sh.x) + ox, int(sh.y) + oy)))

        for ff in self.floor_formations:
            age = ff.max_life - ff.life
            fade_in = min(1.0, age * 3.8 + 0.14)
            fade_out = min(1.0, ff.life / 1.4)
            pulse = 0.90 + 0.10 * math.sin(age * 5.2)
            alpha = int(234 * fade_in * fade_out * pulse)
            if alpha <= 8:
                continue
            cx_s, cy_s = int(ff.x) + ox, int(ff.y) + oy
            rad_i = int(ff.radius)
            inner_rad = int(ff.radius * 0.84)

            # Hiệu ứng bung mở đại trận từ tâm người chơi trong 0.60s đầu (elastic scale 0.18 -> 1.05 -> 1.0)
            unfurl_scale = 1.0
            if age < 0.60:
                u = age / 0.60
                if u < 0.72:
                    t_u = u / 0.72
                    unfurl_scale = 0.18 + 0.87 * (1.0 - (1.0 - t_u) ** 3)
                else:
                    t_b = (u - 0.72) / 0.28
                    unfurl_scale = 1.05 - 0.05 * t_b

            # Tầng 1: Đại vòng phù văn ngoài xoay ngược chiều
            q_out = int(round((-math.degrees(ff.outer_rotation)) % 360.0 / 4.0)) % 90
            okey = (ff.style, rad_i, ff.color, ff.secondary_color)
            obase = self._outer_domain_cache.get(okey)
            if obase is None:
                if len(self._outer_domain_cache) > 16:
                    self._outer_domain_cache.clear()
                obase = _bake_outer_domain_surface(ff.style, rad_i, ff.color, ff.secondary_color)
                self._outer_domain_cache[okey] = obase
            orkey = (okey, q_out)
            orot = self._outer_domain_rot_cache.get(orkey)
            if orot is None:
                if len(self._outer_domain_rot_cache) > 120:
                    self._outer_domain_rot_cache.clear()
                orot = pygame.transform.rotate(obase, q_out * 4.0)
                self._outer_domain_rot_cache[orkey] = orot
            if abs(unfurl_scale - 1.0) > 0.02:
                ow, oh = max(24, int(orot.get_width() * unfurl_scale)), max(24, int(orot.get_height() * unfurl_scale))
                o_draw = pygame.transform.smoothscale(orot, (ow, oh))
            else:
                o_draw = orot
            o_draw.set_alpha(int(alpha * 0.92))
            screen.blit(o_draw, o_draw.get_rect(center=(cx_s, cy_s)))

            # Tầng 2: Lõi trận pháp siêu chi tiết xoay xuôi chiều
            q_deg = int(round((-math.degrees(ff.rotation)) % 360.0 / 4.0)) % 90
            bkey = (ff.style, inner_rad, ff.color, ff.secondary_color)
            base = self._floor_form_cache.get(bkey)
            if base is None:
                if len(self._floor_form_cache) > 16:
                    self._floor_form_cache.clear()
                base = _bake_floor_formation_surface(ff.style, inner_rad, ff.color, ff.secondary_color)
                self._floor_form_cache[bkey] = base
            rkey = (bkey, q_deg)
            rot = self._floor_form_rot_cache.get(rkey)
            if rot is None:
                if len(self._floor_form_rot_cache) > 120:
                    self._floor_form_rot_cache.clear()
                rot = pygame.transform.rotate(base, q_deg * 4.0)
                self._floor_form_rot_cache[rkey] = rot
            if abs(unfurl_scale - 1.0) > 0.02:
                rw_d, rh_d = max(24, int(rot.get_width() * unfurl_scale)), max(24, int(rot.get_height() * unfurl_scale))
                r_draw = pygame.transform.smoothscale(rot, (rw_d, rh_d))
            else:
                r_draw = rot
            r_draw.set_alpha(alpha)
            screen.blit(r_draw, r_draw.get_rect(center=(cx_s, cy_s)))

            # Tầng 3: Vòng Pháp Luân Tinh Xảo trung tâm xoay ngược nhanh (3 tầng khóa nhau cực đẹp)
            fil_rad = int(ff.radius * 0.50)
            q_fil = int(round((math.degrees(ff.rotation * 1.75)) % 360.0 / 4.0)) % 90
            fkey = (ff.style, fil_rad, ff.color, ff.secondary_color)
            fbase = self._inner_filigree_cache.get(fkey)
            if fbase is None:
                if len(self._inner_filigree_cache) > 16:
                    self._inner_filigree_cache.clear()
                fbase = _bake_inner_filigree_surface(ff.style, fil_rad, ff.color, ff.secondary_color)
                self._inner_filigree_cache[fkey] = fbase
            frkey = (fkey, q_fil)
            frot = self._inner_filigree_rot_cache.get(frkey)
            if frot is None:
                if len(self._inner_filigree_rot_cache) > 120:
                    self._inner_filigree_rot_cache.clear()
                frot = pygame.transform.rotate(fbase, q_fil * 4.0)
                self._inner_filigree_rot_cache[frkey] = frot
            if abs(unfurl_scale - 1.0) > 0.02:
                fw_d, fh_d = max(20, int(frot.get_width() * unfurl_scale)), max(20, int(frot.get_height() * unfurl_scale))
                f_draw = pygame.transform.smoothscale(frot, (fw_d, fh_d))
            else:
                f_draw = frot
            f_draw.set_alpha(int(alpha * 0.94))
            screen.blit(f_draw, f_draw.get_rect(center=(cx_s, cy_s)))

            # 12 tia linh quang khai trận phóng tỏa từ chân người chơi ra toàn vành khi vừa triệu hồi
            if age < 0.62:
                ray_u = age / 0.62
                ray_r = ff.radius * (0.20 + 0.92 * (1.0 - (1.0 - ray_u) ** 2))
                ray_w = max(1, int(5 * (1.0 - ray_u)))
                for ri in range(12):
                    ra = ff.rotation * 2.2 + ri * (math.tau / 12)
                    ex_r = int(cx_s + math.cos(ra) * ray_r)
                    ey_r = int(cy_s + math.sin(ra) * ray_r)
                    pygame.draw.line(screen, ff.color if ri % 2 == 0 else ff.secondary_color, (cx_s, cy_s), (ex_r, ey_r), ray_w + 2)
                    pygame.draw.line(screen, (255, 252, 240), (cx_s, cy_s), (ex_r, ey_r), max(1, ray_w // 2))
                    pygame.draw.circle(screen, (255, 252, 240), (ex_r, ey_r), max(2, ray_w))
                # Vòng tụ khí siết vào người chơi ở 0.28s đầu
                if age < 0.28:
                    conv_r = max(16, int(ff.radius * 0.48 * (1.0 - age / 0.28)))
                    pygame.draw.circle(screen, (255, 250, 236), (cx_s, cy_s), conv_r, 3)

            # Nhịp sóng linh khí lan từ tâm ra vành trận theo chu kỳ xung lực
            charge_p = 1.0 - max(0.0, min(1.0, ff.pulse_timer / max(0.08, ff.pulse_interval)))
            wave_r = int(ff.radius * (0.18 + 0.78 * charge_p))
            if wave_r > 18:
                pygame.draw.circle(screen, ff.secondary_color, (cx_s, cy_s), wave_r, 2)
                if charge_p > 0.65:
                    pygame.draw.circle(screen, (255, 250, 236), (cx_s, cy_s), max(8, wave_r - 8), 1)

            # Vòng thời lượng tồn tại (>= 20s) phát sáng quanh tâm trận
            rem_ratio = max(0.0, min(1.0, ff.life / max(0.1, ff.max_life)))
            arc_r = int(ff.radius * 0.28)
            arc_rect = pygame.Rect(cx_s - arc_r, cy_s - arc_r, arc_r * 2, arc_r * 2)
            pygame.draw.arc(screen, ff.color, arc_rect, math.pi / 2, math.pi / 2 + math.tau * rem_ratio, 4)
            pygame.draw.arc(screen, (255, 250, 236), arc_rect.inflate(-6, -6), math.pi / 2, math.pi / 2 + math.tau * rem_ratio, 1)

        for ring in self.rings:
            prog = 1.0 - (ring.life / ring.max_life)
            rad = int(ring.start_r + (ring.end_r - ring.start_r) * (1.0 - (1.0 - prog) ** 2))
            q_rad = max(6, (rad // 6) * 6)
            w = max(1, int(ring.width * (1.0 - prog * 0.5)))
            alpha = int(225 * (ring.life / ring.max_life))
            if alpha > 5:
                rkey = (q_rad, ring.color, w)
                rsurf = self._ring_cache.get(rkey)
                if rsurf is None:
                    if len(self._ring_cache) > 192:
                        self._ring_cache.clear()
                    size = q_rad * 2 + 12
                    rsurf = pygame.Surface((size, size), pygame.SRCALPHA)
                    pygame.draw.circle(rsurf, (*ring.color, 255), (q_rad + 6, q_rad + 6), q_rad, w)
                    pygame.draw.circle(rsurf, (255, 255, 255, 135), (q_rad + 6, q_rad + 6), max(2, q_rad - 3), 1)
                    self._ring_cache[rkey] = rsurf
                rsurf.set_alpha(alpha)
                screen.blit(rsurf, rsurf.get_rect(center=(int(ring.x) + ox, int(ring.y) + oy)))

        for f in self.formations:
            fade_in = min(1.0, (f.max_life - f.life) * 6.0 + 0.15)
            fade_out = min(1.0, f.life / 0.45)
            alpha = int(218 * fade_in * fade_out)
            rad_i = int(f.radius)
            q_deg = int(round((-math.degrees(f.rotation)) % 360.0 / 3.0)) % 120
            rkey = (rad_i, f.color, q_deg)
            rot = self._bagua_rot_cache.get(rkey)
            if rot is None:
                if len(self._bagua_rot_cache) > 180:
                    self._bagua_rot_cache.clear()
                base = self._get_bagua_base(rad_i, f.color)
                rot = pygame.transform.rotate(base, q_deg * 3.0)
                self._bagua_rot_cache[rkey] = rot
            rot.set_alpha(alpha)
            screen.blit(rot, rot.get_rect(center=(int(f.x) + ox, int(f.y) + oy)))

        for a in self.afterimages:
            alpha = int(175 * (a.life / a.max_life))
            a.surf.set_alpha(alpha)
            screen.blit(a.surf, a.surf.get_rect(center=(int(a.x) + ox, int(a.y) + oy)))

    def _draw_formation_signature_fx(
        self,
        screen: pygame.Surface,
        ff: FloorSwordFormation,
        cx_s: float,
        cy_s: float,
        age: float,
        fade: float,
    ) -> None:
        """Khắc họa 10 hiệu ứng sống đặc trưng chuẩn điển tích Đạo gia / Tứ Tượng / Phật gia / Tinh Tượng riêng cho từng trận."""
        st = ff.style
        r = ff.radius
        col = ff.color
        sec = ff.secondary_color
        white = (255, 252, 240)
        icx, icy = int(cx_s), int(cy_s)

        if st == "taiji":
            # 1) Song Ngư Âm Dương (cá Bạch Dương & cá Huyền Âm) bơi lượn uốn lượn đuổi nhau quanh tâm người chơi + 8 bài vị Bát Quái nổi
            orbit_f = r * 0.52
            for side in (0, 1):
                head_a = age * 1.95 + side * math.pi
                body_pts = []
                for k in range(14):
                    a = head_a - k * 0.14
                    wobble = math.sin(age * 9.0 - k * 0.65 + side * 2.0) * 10.0
                    rr = orbit_f + wobble
                    body_pts.append((int(cx_s + math.cos(a) * rr), int(cy_s + math.sin(a) * rr)))
                fish_col = (248, 246, 232) if side == 0 else (24, 18, 46)
                rim_col = col if side == 0 else sec
                for k in range(len(body_pts) - 1):
                    w_seg = max(2, int(14 * (1.0 - k / 14.0)))
                    pygame.draw.line(screen, rim_col, body_pts[k], body_pts[k + 1], w_seg + 4)
                    pygame.draw.line(screen, fish_col, body_pts[k], body_pts[k + 1], w_seg)
                hx, hy = body_pts[0]
                pygame.draw.circle(screen, rim_col, (hx, hy), 13)
                pygame.draw.circle(screen, fish_col, (hx, hy), 10)
                pygame.draw.circle(screen, (20, 16, 36) if side == 0 else (255, 224, 118), (hx, hy), 4)
            # 8 thẻ Bát Quái bay nổi lên trên quanh vòng giữa
            for qi in range(8):
                qa = ff.outer_rotation + qi * math.pi / 4
                qx = int(cx_s + math.cos(qa) * r * 0.72)
                qy = int(cy_s + math.sin(qa) * r * 0.72 - 14 - 6 * math.sin(age * 4.5 + qi))
                pygame.draw.rect(screen, (20, 18, 36), (qx - 11, qy - 14, 22, 28), border_radius=3)
                pygame.draw.rect(screen, col if qi % 2 == 0 else sec, (qx - 11, qy - 14, 22, 28), 2, border_radius=3)
                for b in range(3):
                    by = qy - 7 + b * 7
                    if (qi >> b) & 1:
                        pygame.draw.line(screen, white, (qx - 7, by), (qx + 7, by), 2)
                    else:
                        pygame.draw.line(screen, col, (qx - 7, by), (qx - 2, by), 2)
                        pygame.draw.line(screen, col, (qx + 2, by), (qx + 7, by), 2)

        elif st == "phoenix":
            # 2) Đôi cánh Chu Tước Phương Nam khổng lồ vỗ lửa sau lưng người chơi + lông phượng hỏa bay xoắn lên trời
            flap = math.sin(age * 5.6) * 0.24
            for side in (-1, 1):
                for plume in range(4):
                    ang = (-0.52 - plume * 0.24 + flap) if side > 0 else (math.pi + 0.52 + plume * 0.24 - flap)
                    plen = (155.0 - plume * 18.0) * fade
                    bx, by = cx_s + side * 14.0, cy_s - 22.0
                    tx = bx + math.cos(ang) * plen
                    ty = by + math.sin(ang) * plen
                    nx, ny = -math.sin(ang) * 14.0, math.cos(ang) * 14.0
                    midx, midy = (bx + tx) * 0.5 + nx * 0.6, (by + ty) * 0.5 + ny * 0.6
                    poly = [(bx, by), (midx + nx * 0.7, midy + ny * 0.7), (tx, ty), (midx - nx * 0.5, midy - ny * 0.5)]
                    pygame.draw.polygon(screen, col if plume % 2 == 0 else (255, 68, 42), poly)
                    pygame.draw.lines(screen, sec, False, [(bx, by), (tx, ty)], 3)
                    pygame.draw.circle(screen, white, (int(tx), int(ty)), 4)
            # 10 lông phượng hoàng cháy rực bay xoắn quanh vùng trận
            for fi in range(10):
                fa = age * 1.8 + fi * math.tau / 10
                fr = r * (0.42 + 0.42 * ((fi % 3) / 2.0))
                fx = cx_s + math.cos(fa) * fr
                fy = cy_s + math.sin(fa) * fr - 26.0 - 18.0 * math.sin(age * 4.0 + fi)
                pygame.draw.polygon(screen, (255, 86, 44), [(fx, fy - 16), (fx + 7, fy), (fx, fy + 10), (fx - 7, fy)])
                pygame.draw.circle(screen, sec, (int(fx), int(fy - 4)), 4)

        elif st == "frost":
            # 3) 9 Đèn U Hỏa Cửu U (ngọn lửa băng âm phủ xanh lam-chàm) + mạng rạn băng sắc lan tỏa quanh người
            for gi in range(9):
                ga = -age * 1.15 + gi * math.tau / 9
                gr = r * (0.62 + 0.12 * math.sin(age * 2.5 + gi))
                gx = int(cx_s + math.cos(ga) * gr)
                gy = int(cy_s + math.sin(ga) * gr - 22 - 12 * math.sin(age * 5.0 + gi * 1.3))
                sway = int(math.sin(age * 9.0 + gi) * 4)
                pygame.draw.circle(screen, (42, 118, 235), (gx, gy), 13, 2)
                pygame.draw.polygon(screen, (72, 196, 255), [(gx - 8, gy + 4), (gx + sway, gy - 20), (gx + 8, gy + 4), (gx, gy + 10)])
                pygame.draw.polygon(screen, white, [(gx - 4, gy + 2), (gx + sway // 2, gy - 11), (gx + 4, gy + 2)])
            # 6 đường rạn băng tinh sắc nhọn lấp lánh trên mặt sàn
            for ci in range(6):
                ca = ff.rotation * 0.6 + ci * math.pi / 3
                p1 = (int(cx_s + math.cos(ca) * 48), int(cy_s + math.sin(ca) * 48))
                p2 = (int(cx_s + math.cos(ca + 0.12) * r * 0.45), int(cy_s + math.sin(ca + 0.12) * r * 0.45))
                p3 = (int(cx_s + math.cos(ca - 0.08) * r * 0.80), int(cy_s + math.sin(ca - 0.08) * r * 0.80))
                pygame.draw.lines(screen, col, False, [p1, p2, p3], 3)
                pygame.draw.lines(screen, white, False, [p1, p2, p3], 1)

        elif st == "big_dipper":
            # 4) 7 Cột Tinh Quang giáng từ bầu trời vào đúng 7 ngôi sao Bắc Đẩu xoay + xung ánh sao chạy tuần tự Thiên Xu -> Dao Quang!
            dipper_rel = [
                (-0.68, -0.26), (-0.42, -0.34), (-0.16, -0.18),
                (0.08, -0.02), (0.44, -0.16), (0.58, 0.24), (0.18, 0.32),
            ]
            c_rot, s_rot = math.cos(ff.rotation), math.sin(ff.rotation)
            star_screen = []
            for dx, dy in dipper_rel:
                rx = (dx * c_rot - dy * s_rot) * r * 0.84
                ry = (dx * s_rot + dy * c_rot) * r * 0.84
                star_screen.append((int(cx_s + rx), int(cy_s + ry)))
            active_star = int(age * 3.8) % 7
            for idx_s, (sx, sy) in enumerate(star_screen):
                is_lit = idx_s == active_star
                beam_h = 260 if is_lit else 110
                pygame.draw.line(screen, sec if is_lit else col, (sx, sy), (sx, sy - beam_h), 6 if is_lit else 2)
                pygame.draw.line(screen, white, (sx, sy), (sx, sy - int(beam_h * 0.85)), 2 if is_lit else 1)
                sr = 22 if is_lit else 11
                pygame.draw.line(screen, white, (sx - sr, sy), (sx + sr, sy), 3 if is_lit else 2)
                pygame.draw.line(screen, white, (sx, sy - sr), (sx, sy + sr), 3 if is_lit else 2)
                pygame.draw.circle(screen, sec if is_lit else col, (sx, sy), 12 if is_lit else 6, 2)
            # Nối chòm Bắc Đẩu sáng rực theo xung sao
            pygame.draw.lines(screen, sec, False, star_screen, 4)
            pygame.draw.lines(screen, white, False, star_screen, 1)

        elif st == "dragon":
            # 5) Hình bóng THANH LONG NGỌC BÍCH sống động uốn lượn quanh đại trận đuổi theo LONG CHÂU hoàng kim!
            pearl_a = age * 2.25
            pearl_r = r * 0.64
            px_p = int(cx_s + math.cos(pearl_a) * pearl_r)
            py_p = int(cy_s + math.sin(pearl_a) * pearl_r - 18)
            pygame.draw.circle(screen, (255, 224, 96), (px_p, py_p), 16, 3)
            pygame.draw.circle(screen, (255, 240, 152), (px_p, py_p), 10)
            pygame.draw.circle(screen, white, (px_p, py_p), 5)

            drag_pts = []
            for k in range(24):
                a = pearl_a - 0.36 - k * 0.13
                wave = math.sin(age * 9.5 - k * 0.55) * 22.0
                rr = pearl_r + wave
                drag_pts.append((int(cx_s + math.cos(a) * rr), int(cy_s + math.sin(a) * rr - 14 - 8 * math.sin(k * 0.4))))
            for k in range(len(drag_pts) - 1):
                w_d = max(2, int(18 * (1.0 - k / 24.0)))
                pygame.draw.line(screen, (20, 148, 108), drag_pts[k], drag_pts[k + 1], w_d + 6)
                pygame.draw.line(screen, col, drag_pts[k], drag_pts[k + 1], w_d)
                if k % 2 == 0:
                    pygame.draw.line(screen, white, drag_pts[k], drag_pts[k + 1], max(1, w_d // 3))
            # Đầu Thanh Long (sừng rồng, râu rồng & mắt vàng rực)
            hx, hy = drag_pts[0]
            hdx, hdy = drag_pts[0][0] - drag_pts[1][0], drag_pts[0][1] - drag_pts[1][1]
            hd = max(1.0, math.hypot(hdx, hdy))
            fx_h, fy_h = hdx / hd, hdy / hd
            nx_h, ny_h = -fy_h, fx_h
            pygame.draw.circle(screen, col, (hx, hy), 15)
            pygame.draw.circle(screen, sec, (hx, hy), 15, 2)
            # 2 sừng rồng hướng ngược về sau
            for sgn in (-1, 1):
                horn = (int(hx - fx_h * 18 + nx_h * 16 * sgn), int(hy - fy_h * 18 + ny_h * 16 * sgn))
                pygame.draw.line(screen, (255, 234, 138), (hx, hy), horn, 3)
                whisk = (int(hx + fx_h * 14 + nx_h * 22 * sgn), int(hy + fy_h * 14 + ny_h * 22 * sgn))
                pygame.draw.line(screen, white, (hx, hy), whisk, 2)
            pygame.draw.circle(screen, (255, 236, 118), (int(hx + fx_h * 5 + nx_h * 5), int(hy + fy_h * 5 + ny_h * 5)), 3)
            pygame.draw.circle(screen, (255, 236, 118), (int(hx + fx_h * 5 - nx_h * 5), int(hy + fy_h * 5 - ny_h * 5)), 3)

        elif st == "tiger":
            # 6) 3 Vết Trảo Kiếm Bạch Hổ (Bạch Hổ Tam Trảo) quét sắc lạnh qua trận + cặp mắt Bạch Hổ ánh kim rực sáng!
            claw_cycle = (age * 1.45) % 1.0
            if claw_cycle < 0.55:
                prog = claw_cycle / 0.55
                c_ang = int(age * 1.45) * 1.15
                ca, sa = math.cos(c_ang), math.sin(c_ang)
                nx_t, ny_t = -sa, ca
                span = r * 0.78
                for claw_i in (-1, 0, 1):
                    off = claw_i * 34.0
                    p_start = (cx_s + nx_t * off - ca * span, cy_s + ny_t * off - sa * span)
                    p_cur = (
                        p_start[0] + ca * (span * 2.0 * min(1.0, prog * 1.45)),
                        p_start[1] + sa * (span * 2.0 * min(1.0, prog * 1.45)),
                    )
                    w_c = max(2, int(9 * (1.0 - prog * 0.7)))
                    pygame.draw.line(screen, sec, p_start, p_cur, w_c + 4)
                    pygame.draw.line(screen, white, p_start, p_cur, w_c)
            # Đôi mắt Bạch Hổ Phương Tây ánh vàng-bạc sắc bén lơ lửng phía trên nhân vật
            ey_t = int(cy_s - 66)
            for sgn in (-1, 1):
                ex_t = int(cx_s + sgn * 22)
                eye_poly = [(ex_t - 12 * sgn, ey_t - 4), (ex_t + 12 * sgn, ey_t + 2), (ex_t, ey_t + 6)]
                pygame.draw.polygon(screen, (255, 232, 132), eye_poly)
                pygame.draw.polygon(screen, white, eye_poly, 1)

        elif st == "vajra":
            # 7) Pháp Luân Kim Cương 8 nan hoa (Dharmachakra) quay rực rỡ sau lưng nhân vật + 8 vòng kinh quang bay lên!
            wr = 66
            wy_c = int(cy_s - 34)
            pygame.draw.circle(screen, col, (icx, wy_c), wr, 5)
            pygame.draw.circle(screen, white, (icx, wy_c), wr - 7, 2)
            for si in range(8):
                sa = age * 1.8 + si * math.pi / 4
                ex_v, ey_v = int(icx + math.cos(sa) * (wr + 10)), int(wy_c + math.sin(sa) * (wr + 10))
                pygame.draw.line(screen, col, (icx, wy_c), (ex_v, ey_v), 4)
                pygame.draw.line(screen, white, (icx, wy_c), (ex_v, ey_v), 1)
                pygame.draw.circle(screen, sec, (ex_v, ey_v), 5)
            # 8 vòng hoa sen & phù ấn vàng kim trôi nổi lên trên quanh đại trận
            for hi in range(8):
                ha = -age * 0.9 + hi * math.pi / 4
                hx_v = int(cx_s + math.cos(ha) * r * 0.66)
                hy_v = int(cy_s + math.sin(ha) * r * 0.66 - 24 - 16 * ((age * 0.8 + hi * 0.3) % 1.0))
                pygame.draw.ellipse(screen, col, (hx_v - 18, hy_v - 7, 36, 14), 2)
                pygame.draw.circle(screen, white, (hx_v, hy_v), 3)

        elif st == "blood":
            # 8) Nhật thực Huyết Nguyệt treo cao phía trên nhân vật + 6 xiềng xích huyết sát Tu La quất lan quanh trận!
            mr = 38
            my_b = int(cy_s - 96)
            moon_s = pygame.Surface((mr * 2 + 16, mr * 2 + 16), pygame.SRCALPHA)
            mc = mr + 8
            pygame.draw.circle(moon_s, (220, 26, 58, 175), (mc, mc), mr)
            pygame.draw.circle(moon_s, (16, 4, 10, 225), (mc + 10, mc - 5), mr - 6)
            pygame.draw.circle(moon_s, (255, 62, 92, 235), (mc, mc), mr, 3)
            pygame.draw.circle(moon_s, (*sec, 175), (mc, mc), mr + 4, 1)
            screen.blit(moon_s, (icx - mc, my_b - mc))
            # 6 sợi Huyết Xích Tu La uốn lượn đánh từ tâm ra vành
            for ci in range(6):
                ca = -age * 1.5 + ci * math.pi / 3
                ch_pts = []
                for k in range(10):
                    u = k / 9.0
                    rr = 28.0 + u * r * 0.82
                    wave = math.sin(age * 11.0 - k * 0.9 + ci) * 16.0 * u
                    nx_b, ny_b = -math.sin(ca), math.cos(ca)
                    ch_pts.append((int(cx_s + math.cos(ca) * rr + nx_b * wave), int(cy_s + math.sin(ca) * rr + ny_b * wave)))
                pygame.draw.lines(screen, (96, 8, 26), False, ch_pts, 6)
                pygame.draw.lines(screen, col, False, ch_pts, 3)
                for pt_l in ch_pts[2::2]:
                    pygame.draw.circle(screen, sec, pt_l, 4, 1)

        elif st == "galaxy":
            # 9) Song Vòng Bồi Tụ 3D nghiêng xoay quanh hố đen nhân vật + 5 hành tinh/sao chổi tí hon bay theo quỹ đạo!
            for ring_i, (rx_g, ry_g, rcol) in enumerate(((int(r * 0.78), int(r * 0.28), col), (int(r * 0.54), int(r * 0.68), sec))):
                pygame.draw.ellipse(screen, rcol, (icx - rx_g, icy - ry_g, rx_g * 2, ry_g * 2), 3 if ring_i == 0 else 2)
                for p_i in range(3):
                    pa = age * (2.1 if ring_i == 0 else -1.6) + p_i * math.tau / 3
                    px_g = int(icx + math.cos(pa) * rx_g)
                    py_g = int(icy + math.sin(pa) * ry_g)
                    p_prev = (int(icx + math.cos(pa - 0.24) * rx_g), int(icy + math.sin(pa - 0.24) * ry_g))
                    pygame.draw.line(screen, rcol, p_prev, (px_g, py_g), 4)
                    pygame.draw.circle(screen, rcol, (px_g, py_g), 8)
                    pygame.draw.circle(screen, white, (px_g, py_g), 4)
            # Chớp rạn không gian hư không quanh nhân vật
            for vi in range(4):
                va = age * 1.4 + vi * math.pi / 2
                vx1 = int(cx_s + math.cos(va) * r * 0.35)
                vy1 = int(cy_s + math.sin(va) * r * 0.35)
                pygame.draw.polygon(screen, col, [(vx1, vy1 - 18), (vx1 + 6, vy1), (vx1, vy1 + 18), (vx1 - 6, vy1)], 2)

        else:
            # 10) Cửu Cung Vạn Kiếm: Đường Vũ Bộ Lạc Thư (chạy tuần tự Cung 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 9) + 18 thanh Hoàng Kim Phi Kiếm hộ giá!
            # Tọa độ 9 cung theo thứ tự số Lạc Thư 1..9 trên lưới 3x3 xoay theo trận
            luoshu_order = [
                (0, 1), (1, -1), (-1, 0), (-1, -1), (0, 0), (1, 1), (1, 0), (-1, 1), (0, -1),
            ]
            cell_step = r * 0.42
            c_r, s_r = math.cos(ff.rotation), math.sin(ff.rotation)
            pal_pts = []
            for gx_l, gy_l in luoshu_order:
                lx, ly = gx_l * cell_step, gy_l * cell_step
                pal_pts.append((int(cx_s + lx * c_r - ly * s_r), int(cy_s + lx * s_r + ly * c_r)))
            lit_idx = int(age * 4.5) % 9
            # Tia Vũ Bộ nối từ cung trước sang cung đang sáng
            for k in range(lit_idx + 1):
                if k > 0:
                    pygame.draw.line(screen, sec if k < lit_idx else col, pal_pts[k - 1], pal_pts[k], 4 if k == lit_idx else 2)
            lx_p, ly_p = pal_pts[lit_idx]
            pygame.draw.circle(screen, col, (lx_p, ly_p), 28, 3)
            pygame.draw.line(screen, white, (lx_p, ly_p), (lx_p, ly_p - 135), 4)
            # Vòng 18 thanh phi kiếm hoàng kim – thanh ngọc lơ lửng chĩa ra ngoài quanh người chơi
            for ki in range(18):
                ka = -age * 1.4 + ki * (math.tau / 18)
                kr = 92.0 + 10.0 * math.sin(age * 5.0 + ki)
                kx = cx_s + math.cos(ka) * kr
                ky = cy_s + math.sin(ka) * kr - 14.0
                dx_k, dy_k = math.cos(ka), math.sin(ka)
                nx_k, ny_k = -dy_k, dx_k
                tip = (kx + dx_k * 24.0, ky + dy_k * 24.0)
                tail = (kx - dx_k * 12.0, ky - dy_k * 12.0)
                pygame.draw.line(screen, col if ki % 2 == 0 else sec, tail, tip, 4)
                pygame.draw.line(screen, white, tail, tip, 2)
                pygame.draw.line(screen, col, (kx - nx_k * 6, ky - ny_k * 6), (kx + nx_k * 6, ky + ny_k * 6), 2)

    def draw_top_layer(self, screen: pygame.Surface, offset: tuple[int, int]) -> None:
        """Vẽ cột sáng, kiếm quang quay quanh Đại Kiếm Trận, vệt chém, mưa kiếm, hạt và chữ sát thương lên trên."""
        ox, oy = offset

        # Vẽ kiếm quang / linh châu xoay sống động & hiệu ứng đặc trưng theo điển tích cho 10 Đại Kiếm Trận
        for ff in self.floor_formations:
            age = ff.max_life - ff.life
            fade = min(1.0, age * 3.5) * min(1.0, ff.life / 1.2)
            if fade <= 0.08:
                continue
            cx_s, cy_s = ff.x + ox, ff.y + oy
            self._draw_formation_signature_fx(screen, ff, cx_s, cy_s, age, fade)
            orbit_n = 9 if ff.style == "nine_palaces" else (7 if ff.style == "big_dipper" else (6 if ff.style in ("frost", "dragon") else 8))
            orbit_r = ff.radius * 0.93
            # Cột dải linh quang mảnh bay lên từ các trụ ấn quanh chu vi đại trận tạo chiều sâu 3D
            ribbon_n = 6
            for ri in range(ribbon_n):
                rang = ff.outer_rotation * 0.8 + ri * (math.tau / ribbon_n)
                rx_b = int(cx_s + math.cos(rang) * (ff.radius * 0.90))
                ry_b = int(cy_s + math.sin(rang) * (ff.radius * 0.90))
                shimmer = 0.55 + 0.45 * math.sin(age * 5.2 + ri * 1.3)
                rh = int((68 + 42 * shimmer) * fade)
                if rh > 12:
                    pygame.draw.line(screen, ff.color, (rx_b, ry_b), (rx_b, ry_b - rh), 4)
                    pygame.draw.line(screen, ff.secondary_color, (rx_b, ry_b - 6), (rx_b, ry_b - int(rh * 0.78)), 2)
                    pygame.draw.circle(screen, (255, 250, 236), (rx_b, ry_b - rh), 3)

            for i in range(orbit_n):
                ang = ff.rotation * 1.45 + i * (math.tau / orbit_n)
                ox_p = cx_s + math.cos(ang) * orbit_r
                oy_p = cy_s + math.sin(ang) * orbit_r
                # Tia kinh mạch mảnh nối từ tâm người chơi ra từng kiếm quang khi nạp xung lực
                if ff.pulse_timer < 0.24 or age < 0.65:
                    pygame.draw.line(screen, ff.color, (int(cx_s), int(cy_s)), (int(ox_p), int(oy_p)), 2)
                    pygame.draw.line(screen, (255, 252, 240), (int(cx_s), int(cy_s)), (int(ox_p), int(oy_p)), 1)
                # Vệt đuôi lụa cong nhiều đoạn dọc cung quỹ đạo
                trail_pts = []
                for tk in range(6):
                    ta = ang - tk * 0.055
                    trail_pts.append((int(cx_s + math.cos(ta) * orbit_r), int(cy_s + math.sin(ta) * orbit_r)))
                pygame.draw.lines(screen, ff.color, False, trail_pts, 6)
                pygame.draw.lines(screen, ff.secondary_color, False, trail_pts[:4], 3)
                pygame.draw.lines(screen, (255, 252, 240), False, trail_pts[:3], 1)
                # Hướng tiếp tuyến của kiếm quang
                tx, ty = -math.sin(ang), math.cos(ang)
                nx, ny = math.cos(ang), math.sin(ang)
                if ff.style in ("phoenix", "galaxy", "taiji"):
                    pygame.draw.circle(screen, ff.color, (int(ox_p), int(oy_p)), 13, 2)
                    pygame.draw.circle(screen, ff.color, (int(ox_p), int(oy_p)), 9)
                    pygame.draw.circle(screen, ff.secondary_color, (int(ox_p), int(oy_p)), 6)
                    pygame.draw.circle(screen, (255, 252, 244), (int(ox_p), int(oy_p)), 3)
                else:
                    tip = (ox_p + tx * 28.0, oy_p + ty * 28.0)
                    tail = (ox_p - tx * 24.0, oy_p - ty * 24.0)
                    left = (ox_p - tx * 6.0 + nx * 7.5, oy_p - ty * 6.0 + ny * 7.5)
                    right = (ox_p - tx * 6.0 - nx * 7.5, oy_p - ty * 6.0 - ny * 7.5)
                    guard_l = (ox_p - tx * 12.0 + nx * 10.0, oy_p - ty * 12.0 + ny * 10.0)
                    guard_r = (ox_p - tx * 12.0 - nx * 10.0, oy_p - ty * 12.0 - ny * 10.0)
                    pygame.draw.polygon(screen, ff.color, [tip, left, tail, right])
                    pygame.draw.line(screen, (255, 252, 244), tip, tail, 2)
                    pygame.draw.line(screen, ff.secondary_color, guard_l, guard_r, 3)
                    pygame.draw.circle(screen, (255, 252, 244), (int(ox_p - tx * 12.0), int(oy_p - ty * 12.0)), 3)

        # Vẽ 10 loại vật thể/trụ/gai/lốc/kiếm bia mọc vọt trực tiếp từ mặt đất của Đại Kiếm Trận
        for er in self.formation_eruptions:
            age = er.max_life - er.life
            pop = 1.0 - (1.0 - min(1.0, age / 0.22)) ** 3
            retract = min(1.0, er.life / 0.35)
            h_cur = er.height * pop * retract
            if h_cur < 8.0:
                continue
            bx, by = int(er.x) + ox, int(er.y) + oy
            tx = bx + int(math.sin(er.tilt) * h_cur)
            ty = by - int(math.cos(er.tilt) * h_cur)
            sway = math.sin(age * 6.5 + er.seed) * 4.0
            col = er.color
            sec = er.secondary_color
            white = (255, 252, 244)

            # Vết nứt / bệ sáng nơi vật thể mọc lên từ sàn
            base_rx = max(10, int(22 * pop * retract))
            pygame.draw.ellipse(screen, (14, 10, 22), (bx - base_rx, by - base_rx // 3, base_rx * 2, (base_rx * 2) // 3))
            pygame.draw.ellipse(screen, col, (bx - base_rx, by - base_rx // 3, base_rx * 2, (base_rx * 2) // 3), 2)

            if er.style == "frost":
                # Gai băng tinh 3 nhánh pha lê nhô sắc từ đất
                for side, s_scale, s_tilt in ((0, 1.0, er.tilt), (-1, 0.66, er.tilt - 0.34), (1, 0.62, er.tilt + 0.34)):
                    sh = h_cur * s_scale
                    stx = bx + side * 8 + int(math.sin(s_tilt) * sh)
                    sty = by - int(math.cos(s_tilt) * sh)
                    bw = max(5, int(13 * s_scale * pop))
                    poly = [(bx + side * 8 - bw, by), (stx, sty), (bx + side * 8 + bw, by)]
                    pygame.draw.polygon(screen, col, poly)
                    pygame.draw.polygon(screen, sec, [(bx + side * 8 - bw // 2, by), (stx, sty), (bx + side * 8 + bw // 3, by)])
                    pygame.draw.polygon(screen, white, poly, 1)
            elif er.style == "phoenix":
                # Cột nham thạch & lông phượng hỏa diễm bùng lên từ mặt đất
                pts_l = [(bx - 16, by), (bx - 12 + int(sway), by - int(h_cur * 0.45)), (tx + int(sway * 1.4), ty)]
                pts_r = [(tx + int(sway * 1.4), ty), (bx + 12 + int(sway), by - int(h_cur * 0.45)), (bx + 16, by)]
                pygame.draw.polygon(screen, col, pts_l + pts_r)
                inner_h = h_cur * 0.70
                itx = bx + int(math.sin(er.tilt) * inner_h) + int(sway)
                ity = by - int(math.cos(er.tilt) * inner_h)
                pygame.draw.polygon(screen, sec, [(bx - 8, by), (itx, ity), (bx + 8, by)])
                pygame.draw.line(screen, white, (bx, by - 4), (itx, ity + 6), 2)
            elif er.style == "taiji":
                # Trụ đá Bát Quái Âm Dương trồi lên kèm vòng linh khí quay quanh thân
                w_p = max(7, int(13 * pop))
                pygame.draw.polygon(screen, (26, 22, 44), [(bx - w_p, by), (tx - w_p + 2, ty + 14), (tx, ty), (tx + w_p - 2, ty + 14), (bx + w_p, by)])
                pygame.draw.polygon(screen, col, [(bx - w_p, by), (tx - w_p + 2, ty + 14), (tx, ty), (tx + w_p - 2, ty + 14), (bx + w_p, by)], 2)
                mid_x, mid_y = (bx + tx) // 2, (by + ty) // 2
                pygame.draw.ellipse(screen, sec, (mid_x - 22, mid_y - 7, 44, 14), 2)
                pygame.draw.circle(screen, white, (mid_x, mid_y - 10), 4)
                pygame.draw.circle(screen, col, (mid_x, mid_y + 10), 4)
            elif er.style == "big_dipper":
                # Kiếm bia tinh quang mọc thẳng từ sao Bắc Đẩu + hào quang sao đỉnh kiếm
                pygame.draw.polygon(screen, col, [(bx - 9, by), (tx - 6, ty + 20), (tx, ty), (tx + 6, ty + 20), (bx + 9, by)])
                pygame.draw.line(screen, white, (bx, by - 4), (tx, ty + 4), 2)
                pygame.draw.line(screen, sec, (tx - 16, ty), (tx + 16, ty), 2)
                pygame.draw.line(screen, sec, (tx, ty - 16), (tx, ty + 16), 2)
                pygame.draw.circle(screen, white, (tx, ty), 4)
            elif er.style == "dragon":
                # Lốc kiếm Thanh Long xoắn ốc bốc lên trời
                for k in range(6):
                    frac = k / 5.0
                    ry = by - int(h_cur * frac)
                    rx = bx + int(math.sin(age * 9.0 + k * 1.1 + er.seed) * (8 + 10 * frac))
                    rw = int(12 + 26 * frac)
                    rh = max(5, int(rw * 0.34))
                    pygame.draw.ellipse(screen, col if k % 2 == 0 else sec, (rx - rw, ry - rh, rw * 2, rh * 2), 3 if k < 4 else 2)
                pygame.draw.line(screen, white, (bx, by), (tx + int(sway), ty), 2)
            elif er.style == "tiger":
                # 3 lưỡi trảo kiếm Bạch Hổ sắc lạnh đâm chéo vọt lên từ mặt đất
                for side, a_off, s_h in ((-1, -0.36, 0.85), (0, 0.0, 1.05), (1, 0.36, 0.85)):
                    ang_b = er.tilt + a_off
                    sh = h_cur * s_h
                    btx = bx + side * 7 + int(math.sin(ang_b) * sh)
                    bty = by - int(math.cos(ang_b) * sh)
                    poly = [(bx + side * 7 - 5, by), (btx, bty), (bx + side * 7 + 5, by)]
                    pygame.draw.polygon(screen, sec, poly)
                    pygame.draw.line(screen, white, (bx + side * 7, by), (btx, bty), 2)
            elif er.style == "vajra":
                # Đài sen Kim Cương nở rộ dưới đất + trụ kim quang vươn cao
                for pet in (-2, -1, 0, 1, 2):
                    pa = pet * 0.34
                    px_t = bx + int(math.sin(pa) * 32 * pop)
                    py_t = by - int(math.cos(pa) * 26 * pop)
                    pygame.draw.polygon(screen, col, [(bx - 6, by), (px_t, py_t), (bx + 6, by)])
                    pygame.draw.polygon(screen, white, [(bx - 6, by), (px_t, py_t), (bx + 6, by)], 1)
                pygame.draw.polygon(screen, sec, [(bx - 7, by - 6), (tx - 10, ty + 18), (tx, ty), (tx + 10, ty + 18), (bx + 7, by - 6)])
                pygame.draw.line(screen, white, (bx, by - 8), (tx, ty + 2), 3)
            elif er.style == "blood":
                # Gai huyết kiếm & tinh thể Tu La đỏ thẫm đâm vọt từ khe máu
                for side, s_scale, s_tilt in ((0, 1.05, er.tilt), (-1, 0.72, er.tilt - 0.30), (1, 0.68, er.tilt + 0.32)):
                    sh = h_cur * s_scale
                    stx = bx + side * 9 + int(math.sin(s_tilt) * sh)
                    sty = by - int(math.cos(s_tilt) * sh)
                    bw = max(5, int(12 * s_scale * pop))
                    pygame.draw.polygon(screen, (64, 6, 18), [(bx + side * 9 - bw, by), (stx, sty), (bx + side * 9 + bw, by)])
                    pygame.draw.polygon(screen, col, [(bx + side * 9 - bw + 2, by), (stx, sty), (bx + side * 9 + bw - 2, by)], 2)
                    pygame.draw.line(screen, sec, (bx + side * 9, by - 4), (stx, sty + 4), 2)
            elif er.style == "galaxy":
                # Vết nứt không gian hư không xé dọc giữa không trung + bụi sao
                mid_y = by - int(h_cur * 0.55)
                rw = max(5, int(14 * pop * retract))
                rh = int(h_cur * 0.50)
                rift = [(bx, mid_y - rh), (bx + rw, mid_y), (bx, mid_y + rh), (bx - rw, mid_y)]
                pygame.draw.polygon(screen, (10, 4, 24), rift)
                pygame.draw.polygon(screen, col, rift, 3)
                pygame.draw.polygon(screen, sec, [(bx, mid_y - rh + 8), (bx + rw // 2, mid_y), (bx, mid_y + rh - 8), (bx - rw // 2, mid_y)], 1)
                pygame.draw.circle(screen, white, (bx, mid_y), 4)
            else:
                # Đại Kiếm Cắm Trận Cửu Cung (nine_palaces): Kiếm đài vàng-ngọc trồi thẳng lên với hộ thủ phát sáng
                pygame.draw.polygon(screen, col, [(bx - 10, by), (tx - 8, ty + 24), (tx, ty), (tx + 8, ty + 24), (bx + 10, by)])
                pygame.draw.line(screen, white, (bx, by - 4), (tx, ty + 4), 3)
                gy = by - int(h_cur * 0.24)
                pygame.draw.line(screen, sec, (bx - 22, gy), (bx + 22, gy), 4)
                pygame.draw.circle(screen, white, (bx, gy), 5)

        # Vẽ đạn linh khí / kiếm khí bắn ra liên tục từ 10 Đại Kiếm Trận
        for fp in self.formation_projectiles:
            px, py = int(fp.x) + ox, int(fp.y) + oy
            spd = max(1.0, math.hypot(fp.vx, fp.vy))
            dx, dy = fp.vx / spd, fp.vy / spd
            nx, ny = -dy, dx
            col, sec, white = fp.color, fp.secondary_color, (255, 252, 244)
            if len(fp.trail) >= 2:
                t_pts = [(int(tx_p) + ox, int(ty_p) + oy) for tx_p, ty_p in fp.trail]
                # Vệt tia 3 lớp: hào quang rộng -> lõi màu rực -> tia trắng sắc bén + đốm sao theo đuôi
                outer_c = (max(0, col[0] // 2), max(0, col[1] // 2), max(0, col[2] // 2))
                pygame.draw.lines(screen, outer_c, False, t_pts, 10)
                pygame.draw.lines(screen, col, False, t_pts, 5)
                pygame.draw.lines(screen, sec, False, t_pts[-4:], 3)
                pygame.draw.lines(screen, white, False, t_pts[-3:], 1)
                if len(t_pts) >= 3:
                    mid_p = t_pts[len(t_pts) // 2]
                    pygame.draw.circle(screen, sec, mid_p, 3)
            # Vầng hào quang & tia lóe sao 4 cánh ở mũi mỗi tia đạn linh khí
            pygame.draw.circle(screen, col, (px, py), int(fp.radius + 3), 1)
            flare_r = 12
            pygame.draw.line(screen, sec, (px - flare_r, py), (px + flare_r, py), 1)
            pygame.draw.line(screen, sec, (px, py - flare_r), (px, py + flare_r), 1)

            if fp.style == "taiji":
                # Linh châu Âm Dương xoay
                pygame.draw.circle(screen, col, (px, py), 10)
                pygame.draw.circle(screen, (22, 16, 44), (px - 3, py), 5)
                pygame.draw.circle(screen, white, (px + 3, py), 5)
                pygame.draw.circle(screen, sec, (px, py), 10, 2)
            elif fp.style == "phoenix":
                # Hỏa vũ Chu Tước hình lông lửa nhọn
                tip = (px + dx * 20, py + dy * 20)
                tail = (px - dx * 18, py - dy * 18)
                l_pt = (px - dx * 4 + nx * 9, py - dy * 4 + ny * 9)
                r_pt = (px - dx * 4 - nx * 9, py - dy * 4 - ny * 9)
                pygame.draw.polygon(screen, col, [tip, l_pt, tail, r_pt])
                pygame.draw.polygon(screen, sec, [tip, (px + nx * 4, py + ny * 4), tail, (px - nx * 4, py - ny * 4)])
                pygame.draw.circle(screen, white, (int(px + dx * 5), int(py + dy * 5)), 3)
            elif fp.style == "frost":
                # Băng tiễn pha lê 6 cạnh sắc nhọn
                tip = (px + dx * 22, py + dy * 22)
                tail = (px - dx * 16, py - dy * 16)
                l_pt = (px + nx * 7, py + ny * 7)
                r_pt = (px - nx * 7, py - ny * 7)
                pygame.draw.polygon(screen, col, [tip, l_pt, tail, r_pt])
                pygame.draw.polygon(screen, white, [tip, l_pt, tail, r_pt], 2)
            elif fp.style == "big_dipper":
                # Sao băng Bắc Đẩu 4 cánh lấp lánh
                pygame.draw.circle(screen, col, (px, py), 9)
                pygame.draw.line(screen, white, (px - 14, py), (px + 14, py), 2)
                pygame.draw.line(screen, white, (px, py - 14), (px, py + 14), 2)
                pygame.draw.circle(screen, sec, (px, py), 5)
            elif fp.style == "dragon":
                # Kiếm khí trăng lưỡi liềm Thanh Long rộng bản
                c_pts = [
                    (px + dx * 12 + nx * 20, py + dy * 12 + ny * 20),
                    (px + dx * 22, py + dy * 22),
                    (px + dx * 12 - nx * 20, py + dy * 12 - ny * 20),
                    (px + dx * 4, py + dy * 4),
                ]
                pygame.draw.polygon(screen, col, c_pts)
                pygame.draw.lines(screen, white, False, c_pts[:3], 3)
            elif fp.style == "tiger":
                # Châm trảm Bạch Hổ siêu mảnh siêu sắc
                p1 = (px + dx * 26, py + dy * 26)
                p2 = (px - dx * 24, py - dy * 24)
                pygame.draw.line(screen, sec, p1, p2, 6)
                pygame.draw.line(screen, white, p1, p2, 2)
            elif fp.style == "vajra":
                # Phù ấn Kim Cương xoay tròn
                pygame.draw.circle(screen, col, (px, py), 11, 3)
                dia = [(px, py - 10), (px + 10, py), (px, py + 10), (px - 10, py)]
                pygame.draw.polygon(screen, sec, dia)
                pygame.draw.polygon(screen, white, dia, 1)
            elif fp.style == "blood":
                # Huyết nhận Tu La gai đỏ thẫm
                tip = (px + dx * 22, py + dy * 22)
                tail = (px - dx * 16, py - dy * 16)
                l_pt = (px - dx * 6 + nx * 8, py - dy * 6 + ny * 8)
                r_pt = (px - dx * 6 - nx * 8, py - dy * 6 - ny * 8)
                pygame.draw.polygon(screen, (72, 6, 20), [tip, l_pt, tail, r_pt])
                pygame.draw.polygon(screen, col, [tip, l_pt, tail, r_pt], 2)
                pygame.draw.line(screen, sec, tail, tip, 2)
            elif fp.style == "galaxy":
                # Cầu tinh vân hư không tím lam
                pygame.draw.circle(screen, col, (px, py), 12)
                pygame.draw.circle(screen, (10, 4, 24), (px, py), 7)
                pygame.draw.circle(screen, sec, (px, py), 12, 2)
                pygame.draw.circle(screen, white, (px + 4, py - 3), 2)
            else:
                # Phi kiếm Cửu Cung bay vút sắc nét
                tip = (px + dx * 24, py + dy * 24)
                tail = (px - dx * 20, py - dy * 20)
                g_l = (px - dx * 8 + nx * 8, py - dy * 8 + ny * 8)
                g_r = (px - dx * 8 - nx * 8, py - dy * 8 - ny * 8)
                pygame.draw.polygon(screen, col, [tip, (px + nx * 4, py + ny * 4), tail, (px - nx * 4, py - ny * 4)])
                pygame.draw.line(screen, white, tail, tip, 2)
                pygame.draw.line(screen, sec, g_l, g_r, 3)

        for pil in self.pillars:
            ratio = pil.life / pil.max_life
            w = max(8, int(pil.width * (0.45 + 0.55 * ratio)))
            h = int(pil.height)
            base_pil = self._pillar_cache.get(pil.color)
            if base_pil is None:
                bw, bh = 84, 380
                base_pil = pygame.Surface((bw, bh + 20), pygame.SRCALPHA)
                cx_p = bw // 2
                pygame.draw.rect(base_pil, (*pil.color, 68), (4, 0, bw - 8, bh), border_radius=14)
                pygame.draw.rect(base_pil, (*pil.color, 155), (16, 0, bw - 32, bh), border_radius=8)
                pygame.draw.rect(base_pil, (255, 248, 224, 240), (cx_p - 10, 0, 20, bh), border_radius=5)
                pygame.draw.ellipse(base_pil, (*pil.color, 200), (4, bh - 14, bw - 8, 22), 2)
                pygame.draw.ellipse(base_pil, (255, 248, 220, 185), (14, bh - 9, bw - 28, 12))
                self._pillar_cache[pil.color] = base_pil
            scaled_p = pygame.transform.scale(base_pil, (w + 30, h + 16))
            scaled_p.set_alpha(int(255 * ratio))
            screen.blit(scaled_p, (int(pil.x) + ox - (w + 30) // 2, int(pil.y) + oy - h))

        # Vệt chém trăng lưỡi liềm quét nhanh có độ dày thuôn nhọn 2 đầu (tái sử dụng 1 buffer duy nhất)
        for s in self.slashes:
            ratio = max(0.0, min(1.0, s.life / max(1e-4, s.max_life)))
            prog = 1.0 - ratio
            sweep = 1.0 - (1.0 - min(1.0, prog * 1.45)) ** 3
            alpha = int(245 * (ratio ** 0.72))
            if alpha <= 6:
                continue
            buf = self._slash_buf
            buf.fill((0, 0, 0, 0))
            bc = buf.get_width() // 2
            rad = min(bc - 14, s.radius * (0.86 + 0.22 * sweep))
            arc_half = 1.32
            a_tail = s.angle - arc_half + arc_half * 0.45 * (prog ** 1.4)
            a_head = s.angle - arc_half + arc_half * 2.0 * sweep
            if a_head <= a_tail + 0.08:
                continue
            steps = 11
            outer_pts: list[tuple[float, float]] = []
            inner_pts: list[tuple[float, float]] = []
            core_outer: list[tuple[float, float]] = []
            core_inner: list[tuple[float, float]] = []
            max_thick = max(3.5, s.thickness * (1.25 - 0.55 * prog))
            for i in range(steps + 1):
                u = i / steps
                ang = a_tail + (a_head - a_tail) * u
                taper = math.sin(u * math.pi) ** 0.75
                th = max_thick * taper
                ca, sa = math.cos(ang), math.sin(ang)
                r_out = rad + th * 0.55
                r_in = max(2.0, rad - th * 0.85)
                outer_pts.append((bc + ca * r_out, bc + sa * r_out))
                inner_pts.append((bc + ca * r_in, bc + sa * r_in))
                cr_out = rad + th * 0.22
                cr_in = max(2.0, rad - th * 0.26)
                core_outer.append((bc + ca * cr_out, bc + sa * cr_out))
                core_inner.append((bc + ca * cr_in, bc + sa * cr_in))
            crescent = outer_pts + list(reversed(inner_pts))
            core_c = core_outer + list(reversed(core_inner))
            pygame.draw.polygon(buf, (*s.color, alpha), crescent)
            pygame.draw.polygon(buf, (255, 252, 238, min(255, int(alpha * 1.05))), core_c)
            screen.blit(buf, buf.get_rect(center=(int(s.x) + ox, int(s.y) + oy)))

        # Mưa kiếm Vạn Kiếm Quy Tông: vòng định vị mặt đất -> luồng quang đạo cache -> kiếm cắm đất 50% rồi tan biến
        for r in self.rain_swords:
            rx, ry = int(r.x) + ox, int(r.y) + oy
            ty_s = int(r.target_y) + oy
            if r.delay > 0.0:
                if r.delay <= 0.26:
                    tele_r = max(6, int(22 * (r.delay / 0.26) + 6))
                    pygame.draw.ellipse(screen, r.color, (rx - tele_r, ty_s - tele_r // 2, tele_r * 2, tele_r), 1)
                continue
            if not r.impacted:
                if self._rain_sword_surf is not None:
                    trail_surf = self._rain_trail_cache.get(r.color)
                    if trail_surf is None:
                        trail_surf = pygame.Surface((26, 112), pygame.SRCALPHA)
                        pygame.draw.rect(trail_surf, (*r.color, 58), (3, 0, 20, 102), border_radius=9)
                        pygame.draw.rect(trail_surf, (255, 226, 124, 128), (9, 10, 8, 92), border_radius=4)
                        pygame.draw.rect(trail_surf, (255, 255, 245, 175), (11, 24, 4, 78), border_radius=2)
                        self._rain_trail_cache[r.color] = trail_surf
                    screen.blit(trail_surf, (rx - 13, ry - 160))
                    screen.blit(self._rain_sword_surf, self._rain_sword_surf.get_rect(midbottom=(rx, ry)))
                else:
                    pygame.draw.line(screen, r.color, (rx, ry - 95), (rx, ry), 5)
                    pygame.draw.line(screen, (255, 250, 232), (rx, ry - 80), (rx, ry), 2)
            else:
                fade = max(0.0, min(1.0, r.life / 0.44))
                rad = int((1.0 - fade) * 46 + 10)
                pygame.draw.ellipse(screen, r.color, (rx - rad, ty_s - rad // 2, rad * 2, rad), 2)
                pygame.draw.ellipse(screen, (255, 224, 112), (rx - rad // 2, ty_s - rad // 4, rad, rad // 2), 1)
                if self._rain_sword_buried is not None:
                    self._rain_sword_buried.set_alpha(int(235 * fade))
                    screen.blit(self._rain_sword_buried, self._rain_sword_buried.get_rect(midbottom=(rx, ty_s + 2)))

        for p in self.particles:
            ratio = p.life / p.max_life
            r = max(1, int(p.size * ratio))
            pygame.draw.circle(screen, p.color, (int(p.x) + ox, int(p.y) + oy), r)

        if self.lightning_bolts:
            if self._bolt_glow_surf is None or self._bolt_glow_surf.get_size() != screen.get_size():
                self._bolt_glow_surf = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            glow_surf = self._bolt_glow_surf
            glow_surf.fill((0, 0, 0, 0))

            for lb in self.lightning_bolts:
                ratio = lb.life / lb.max_life
                scale_w = max(0.38, ratio ** 0.62)
                w_root = max(8.0, lb.width * 2.4 * scale_w)
                w_tip = max(2.6, lb.width * 0.28 * scale_w)
                aura_a = max(24, int(88 * ratio))
                pts_off = [(px + ox, py + oy) for px, py in lb.points]
                if len(pts_off) >= 2:
                    _draw_tapered_polyline(
                        glow_surf,
                        pts_off,
                        w_root + 16.0,
                        w_tip + 7.0,
                        (*lb.color, aura_a),
                    )
                    pygame.draw.circle(glow_surf, (*lb.color, min(140, aura_a + 30)), pts_off[0], int(w_root * 0.55))
                    pygame.draw.circle(glow_surf, (*lb.secondary_color, min(145, aura_a + 35)), pts_off[-1], int(w_tip + 9.0))
                for br in lb.branches:
                    br_off = [(px + ox, py + oy) for px, py in br]
                    if len(br_off) >= 2:
                        _draw_tapered_polyline(
                            glow_surf,
                            br_off,
                            max(8.0, w_root * 0.52 + 8.0),
                            max(3.5, w_tip + 4.0),
                            (*lb.secondary_color, max(20, int(aura_a * 0.82))),
                        )

            screen.blit(glow_surf, (0, 0))

            for lb in self.lightning_bolts:
                ratio = lb.life / lb.max_life
                scale_w = max(0.38, ratio ** 0.62)
                w_root = max(8.0, lb.width * 2.4 * scale_w)
                w_tip = max(2.6, lb.width * 0.28 * scale_w)
                pts_off = [(px + ox, py + oy) for px, py in lb.points]
                for br in lb.branches:
                    br_off = [(px + ox, py + oy) for px, py in br]
                    if len(br_off) >= 2:
                        _draw_tapered_polyline(screen, br_off, max(5.0, w_root * 0.44), 1.8, lb.secondary_color)
                        _draw_tapered_polyline(screen, br_off, max(2.2, w_root * 0.19), 1.0, (255, 252, 244))
                if len(pts_off) >= 2:
                    _draw_tapered_polyline(screen, pts_off, w_root, w_tip, lb.color)
                    _draw_tapered_polyline(screen, pts_off, max(3.5, w_root * 0.46), max(1.2, w_tip * 0.42), (255, 252, 248))
                    # Vòng lóe gốc tia sét & đốm điện dọc khớp gãy
                    root_pt = pts_off[0]
                    pygame.draw.circle(screen, lb.secondary_color, root_pt, max(5, int(w_root * 0.48)), 2)
                    pygame.draw.circle(screen, (255, 252, 244), root_pt, max(3, int(w_root * 0.24)))
                    for mid_pt in pts_off[2:-2:3]:
                        pygame.draw.circle(screen, (255, 252, 240), mid_pt, 3)
                    end_pt = pts_off[-1]
                    star_r = max(8, int(lb.width * scale_w * 1.45))
                    diag_r = int(star_r * 0.72)
                    pygame.draw.line(screen, lb.secondary_color, (end_pt[0] - star_r, end_pt[1]), (end_pt[0] + star_r, end_pt[1]), 3)
                    pygame.draw.line(screen, lb.secondary_color, (end_pt[0], end_pt[1] - star_r), (end_pt[0], end_pt[1] + star_r), 3)
                    pygame.draw.line(screen, lb.color, (end_pt[0] - diag_r, end_pt[1] - diag_r), (end_pt[0] + diag_r, end_pt[1] + diag_r), 2)
                    pygame.draw.line(screen, lb.color, (end_pt[0] - diag_r, end_pt[1] + diag_r), (end_pt[0] + diag_r, end_pt[1] - diag_r), 2)
                    pygame.draw.circle(screen, lb.color, end_pt, max(4, int(w_tip + 3)))
                    pygame.draw.circle(screen, (255, 255, 255), end_pt, max(2, int(w_tip * 0.75)))

        # Vẽ Đại Kiếm Tím NỔI LÊN TRÊN nền tia sét để luôn thấy rõ quá trình lao từ trời cắm thẳng xuống map
        for ps in self.planted_swords:
            alpha = int(255 * min(1.0, ps.life / 0.85))
            px, py = int(ps.x) + ox, int(ps.y) + oy
            if not ps.landed:
                prog = 1.0 - (ps.drop_timer / max(0.01, ps.drop_duration))
                drop_y = int(-420 * (1.0 - prog ** 1.75))
                # Vòng ấn nhắm điểm cắm kiếm thu gọn trên sàn + cột thiên quang tím dẫn hướng
                lock_r = max(24, int(170 * (1.0 - prog)))
                pygame.draw.ellipse(screen, (192, 112, 255), (px - lock_r, py - lock_r // 3, lock_r * 2, (lock_r * 2) // 3), 3)
                pygame.draw.ellipse(screen, (255, 222, 92), (px - lock_r // 2, py - lock_r // 6, lock_r, lock_r // 3), 2)
                beam_rect = pygame.Rect(px - 44, 0, 88, max(10, py + 12))
                beam_surf = pygame.Surface((beam_rect.w, beam_rect.h), pygame.SRCALPHA)
                pygame.draw.rect(beam_surf, (70, 188, 255, 70), (4, 0, 80, beam_rect.h))
                pygame.draw.rect(beam_surf, (*ps.color, 135), (18, 0, 52, beam_rect.h))
                pygame.draw.rect(beam_surf, (255, 240, 255, 200), (34, 0, 20, beam_rect.h))
                screen.blit(beam_surf, (beam_rect.x, 0))
            else:
                drop_y = 0
                pulse = 0.5 + 0.5 * math.sin(ps.age * 8.5)
                glow_col = TRI_LIGHTNING_COLORS[int(ps.age * 6.0) % len(TRI_LIGHTNING_COLORS)]
                halo_w = int(195 + 26 * pulse)
                halo_h = int(50 + 8 * pulse)
                halo_surf = pygame.Surface((halo_w * 2, halo_h * 2), pygame.SRCALPHA)
                pygame.draw.ellipse(halo_surf, (*glow_col, int(56 * (alpha / 255.0))), (0, 0, halo_w * 2, halo_h * 2))
                pygame.draw.ellipse(halo_surf, (255, 222, 92, int(92 * (alpha / 255.0))), (halo_w // 3, halo_h // 3, int(halo_w * 1.33), int(halo_h * 1.33)), 2)
                screen.blit(halo_surf, halo_surf.get_rect(center=(px, py + 8)))

            ps.surf.set_alpha(alpha)
            screen.blit(ps.surf, ps.surf.get_rect(midbottom=(px, py + 24 + drop_y)))

        for t in self.texts:
            font = self.font_big if t.big else self.font_small
            txt_surf = font.render(t.text, True, t.color)
            shadow = font.render(t.text, True, (12, 10, 16))
            pos = (int(t.x) + ox - txt_surf.get_width() // 2, int(t.y) + oy)
            screen.blit(shadow, (pos[0] + 2, pos[1] + 2))
            screen.blit(txt_surf, pos)

        if self._formation_banner is not None and self._formation_banner.active:
            self._formation_banner.draw(screen)

        if self.flash_alpha > 0:
            if self._flash_surf is None or self._flash_surf.get_size() != screen.get_size():
                self._flash_surf = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            self._flash_surf.fill((*self.flash_color, self.flash_alpha))
            screen.blit(self._flash_surf, (0, 0))
