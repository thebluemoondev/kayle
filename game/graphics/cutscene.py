"""Trình chiếu Hoạt Cảnh Tuyệt Kỹ 3 Hồi 60 FPS tự dựng hoàn toàn (không dùng video ngoài)."""

import math
import random
import cv2
import numpy as np
import pygame

from game.config import ASSETS_DIR, SCREEN_HEIGHT, SCREEN_WIDTH
from game.systems.combo_chains import UltimateComboSpec
from game.systems.sound import SoundManager
from game.ui.theme import TEXT_GOLD, TEXT_MUTED, ThemeFonts

CUTSCENES_DIR = ASSETS_DIR / "cutscenes"


def _make_sky_gradient(top_rgb: tuple[int, int, int], mid_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> pygame.Surface:
    arr = np.zeros((SCREEN_HEIGHT, SCREEN_WIDTH, 3), dtype=np.uint8)
    y = np.linspace(0.0, 1.0, SCREEN_HEIGHT)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    mid = np.array(mid_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    upper = np.where(y < 0.55, top + (mid - top) * (y / 0.55), mid + (bot - mid) * ((y - 0.55) / 0.45))
    arr[:] = np.clip(upper, 0, 255).astype(np.uint8)
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.surfarray.pixels3d(surf)[:] = arr.swapaxes(0, 1)
    return surf


def _make_glow_disc(radius: int, color: tuple[int, int, int], max_alpha: int = 165) -> pygame.Surface:
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for r in range(radius, 0, -6):
        alpha = int(max_alpha * ((1.0 - r / radius) ** 1.7))
        pygame.draw.circle(surf, (*color, alpha), (radius, radius), r)
    return surf


def _make_colorful_hanzi_glyph(
    font: pygame.font.Font,
    ch: str,
    palette: tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]],
) -> pygame.Surface:
    """Tạo glyph chữ Hán cỡ lớn có dải màu gradient rực rỡ + viền vàng kim + hào quang."""
    raw = font.render(ch, True, (255, 255, 255)).convert_alpha()
    w, h = raw.get_size()
    pad = 24
    cw, ch_h = w + pad * 2, h + pad * 2
    canvas = pygame.Surface((cw, ch_h), pygame.SRCALPHA)

    alpha_mask = pygame.surfarray.array_alpha(raw)  # shape (w, h)
    x_norm = np.linspace(0.0, 1.0, max(1, w), dtype=np.float32)[:, None]
    y_norm = np.linspace(0.0, 1.0, max(1, h), dtype=np.float32)[None, :]
    u = np.clip(0.72 * y_norm + 0.28 * x_norm, 0.0, 1.0)

    c1 = np.array(palette[0], dtype=np.float32)[None, None, :]
    c2 = np.array(palette[1], dtype=np.float32)[None, None, :]
    c3 = np.array(palette[2], dtype=np.float32)[None, None, :]
    grad = np.where(
        u[:, :, None] < 0.5,
        c1 + (c2 - c1) * (u[:, :, None] / 0.5),
        c2 + (c3 - c2) * ((u[:, :, None] - 0.5) / 0.5),
    )
    sheen = np.sin((x_norm - y_norm * 0.65) * math.pi) * 32.0
    grad = np.clip(grad + sheen[:, :, None], 0, 255).astype(np.uint8)

    fill_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.surfarray.pixels3d(fill_surf)[:] = grad
    pygame.surfarray.pixels_alpha(fill_surf)[:] = alpha_mask

    # Lớp hào quang màu sắc tỏa rộng bên ngoài
    aura_c2 = font.render(ch, True, palette[1]).convert_alpha()
    aura_c3 = font.render(ch, True, palette[2]).convert_alpha()
    aura_c2.set_alpha(58)
    aura_c3.set_alpha(48)
    for ox, oy in ((-8, -4), (8, 4), (-8, 4), (8, -4), (0, -9), (0, 9), (-9, 0), (9, 0)):
        canvas.blit(aura_c2 if (ox + oy) >= 0 else aura_c3, (pad + ox, pad + oy))

    # Lớp viền vàng kim rực nổi kiểu chữ màu mè
    gold_rim = font.render(ch, True, (255, 228, 128)).convert_alpha()
    gold_rim.set_alpha(235)
    for ox, oy in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, -3), (-3, 3), (3, 3)):
        canvas.blit(gold_rim, (pad + ox, pad + oy))

    # Lớp viền mực tối tách nét chữ khỏi viền vàng
    ink_rim = font.render(ch, True, (18, 10, 30)).convert_alpha()
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        canvas.blit(ink_rim, (pad + ox, pad + oy))

    canvas.blit(fill_surf, (pad, pad))
    return canvas


def _make_cloud_bank(color: tuple[int, int, int]) -> pygame.Surface:
    surf = pygame.Surface((620, 340), pygame.SRCALPHA)
    circles = [(140, 190, 110), (260, 150, 130), (390, 180, 120), (490, 220, 95), (210, 240, 100)]
    for cx, cy, cr in circles:
        pygame.draw.circle(surf, (*color, 185), (cx, cy), cr)
        pygame.draw.circle(surf, (min(255, color[0] + 45), min(255, color[1] + 40), min(255, color[2] + 35), 90), (cx - 12, cy - 18), int(cr * 0.7))
    return surf


def _make_giant_sword_surface(accent: tuple[int, int, int]) -> pygame.Surface:
    w, h = 220, 620
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2
    pygame.draw.polygon(
        surf,
        (*accent, 95),
        [(cx - 46, 56), (cx + 46, 56), (cx + 34, 430), (cx, 595), (cx - 34, 430)],
    )
    pygame.draw.polygon(
        surf,
        (78, 86, 106, 255),
        [(cx - 32, 95), (cx + 32, 95), (cx + 22, 435), (cx, 578), (cx - 22, 435)],
    )
    pygame.draw.polygon(
        surf,
        (*accent, 235),
        [(cx - 18, 102), (cx + 18, 102), (cx + 12, 432), (cx, 564), (cx - 12, 432)],
    )
    pygame.draw.polygon(
        surf,
        (255, 255, 255, 245),
        [(cx - 7, 110), (cx + 7, 110), (cx + 4, 430), (cx, 550), (cx - 4, 430)],
    )
    for ry in range(145, 415, 42):
        pygame.draw.polygon(surf, TEXT_GOLD, [(cx, ry - 10), (cx + 12, ry), (cx, ry + 10), (cx - 12, ry)], 2)
    pygame.draw.polygon(
        surf,
        (236, 192, 82, 255),
        [(cx - 88, 76), (cx + 88, 76), (cx + 62, 104), (cx - 62, 104)],
    )
    pygame.draw.rect(surf, (150, 96, 44, 255), (cx - 12, 18, 24, 60), border_radius=6)
    pygame.draw.circle(surf, (*accent, 255), (cx, 90), 14)
    pygame.draw.circle(surf, (255, 255, 255, 255), (cx, 90), 7)
    return surf


class UltimateCutscenePlayer:
    """Chiếu hoạt cảnh Tuyệt Kỹ 3 Hồi 60 FPS tự dựng bằng Pygame & NumPy."""

    def __init__(self, fonts: ThemeFonts) -> None:
        self.fonts = fonts
        self.active: bool = False
        self.combo: UltimateComboSpec | None = None
        self.elapsed: float = 0.0
        self.intro_duration: float = 1.85
        self.anim_duration: float = 3.65
        self.duration: float = self.intro_duration + self.anim_duration
        self._bgm_started: bool = False
        self._cap: cv2.VideoCapture | None = None
        self._video_fps: float = 30.0
        self._video_frames: int = 0
        self._last_frame_idx: int = -1
        self._current_frame_surf: pygame.Surface | None = None
        self._audio_channel: pygame.mixer.Channel | None = None
        self._impact_sound_played: bool = False

        self._sky_cache: dict[str, pygame.Surface] = {}
        self._glow_cache: dict[str, pygame.Surface] = {}
        self._sword_cache: dict[str, pygame.Surface] = {}
        self._hanzi_glyph_cache: dict[str, list[pygame.Surface]] = {}
        self._intro_sparks: list[dict] = []
        self._revealed_count: int = 0
        self.intro_only: bool = False
        self._formation_intro: FormationHanziBanner | None = None
        self._cloud_left: pygame.Surface | None = None
        self._cloud_right: pygame.Surface | None = None
        self._portrait_ascend: pygame.Surface | None = None
        self._portrait_closeup: pygame.Surface | None = None
        self._flash_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        self._rocks: list[dict] = []
        self._bolts: list[list[tuple[int, int]]] = []
        self._speed_lines: list[tuple[float, float, float]] = []

    def _ensure_cached_assets(self, combo: UltimateComboSpec, portrait: pygame.Surface) -> None:
        cid = combo.combo_id
        if cid not in self._sky_cache:
            themes = {
                "nhat_kiem_doat_thien_dia": ((22, 18, 44), (72, 46, 86), (138, 102, 58)),
            }
            self._sky_cache[cid] = _make_sky_gradient(*themes.get(cid, ((20, 18, 36), (62, 44, 78), (110, 82, 56))))
            self._glow_cache[cid] = _make_glow_disc(260, combo.accent, max_alpha=165)
            self._sword_cache[cid] = _make_giant_sword_surface(combo.accent)

        if self._cloud_left is None:
            self._cloud_left = _make_cloud_bank((68, 56, 82))
            self._cloud_right = pygame.transform.flip(self._cloud_left, True, False)
        if cid not in self._hanzi_glyph_cache:
            self._hanzi_glyph_cache[cid] = self._build_colossal_hanzi_glyphs(combo)
            self._portrait_ascend = pygame.transform.scale(portrait, (280, 330))
            self._portrait_closeup = pygame.transform.scale(portrait, (420, 496))

    def _build_colossal_hanzi_glyphs(self, combo: UltimateComboSpec) -> list[pygame.Surface]:
        """Tạo chữ Hán cỡ khổng lồ ×3 (cao ~460px, rộng ~246px) gần che kín toàn màn 1280x720."""
        chars = [c for c in combo.hanzi_title if c.strip()]
        big_glyphs: list[pygame.Surface] = []
        for ch in chars:
            raw_g = _make_colorful_hanzi_glyph(self.fonts.hanzi_big, ch, combo.hanzi_palette)
            bbox = raw_g.get_bounding_rect()
            if bbox.w > 4 and bbox.h > 4:
                crop_rect = bbox.inflate(16, 16).clip(raw_g.get_rect())
                tight = raw_g.subsurface(crop_rect).copy()
            else:
                tight = raw_g
            tw, th = tight.get_size()
            aspect = th / max(1.0, float(tw))
            if aspect < 0.48:
                # Nét ngang như chữ "一": phóng ngang cực lớn, giữ độ dày sắc bén không bị kéo vuông
                target_w = 238
                target_h = max(92, min(152, int(th * (target_w / max(1, tw)) * 1.45)))
            else:
                target_w = 246
                target_h = 468
            big_glyphs.append(pygame.transform.smoothscale(tight, (target_w, target_h)))
        return big_glyphs

    def start(self, combo: UltimateComboSpec, sound: SoundManager, portrait: pygame.Surface | None = None) -> None:
        self.stop(sound)
        self.combo = combo
        self.active = True
        self.elapsed = 0.0
        self.intro_only = not combo.has_cutscene
        chars = [c for c in combo.hanzi_title if c.strip()]
        self.intro_duration = 1.92 if (self.intro_only and len(chars) >= 6) else 1.85
        self.anim_duration = 0.0 if self.intro_only else 3.65
        self.duration = self.intro_duration + self.anim_duration
        self._bgm_started = False
        self._last_frame_idx = -1
        self._current_frame_surf = None
        self._impact_sound_played = False
        self._intro_sparks = []
        self._revealed_count = 0
        if self.intro_only:
            if self._formation_intro is None:
                self._formation_intro = FormationHanziBanner(self.fonts)
            self._formation_intro.start(combo, duration=self.intro_duration)
            self._audio_channel = None
            sound.play_cutscene_voice(combo.combo_id)
            return

        if portrait is not None:
            self._ensure_cached_assets(combo, portrait)

        hd_mp4 = CUTSCENES_DIR / f"{combo.combo_id}_hd.mp4"
        pixel_mp4 = hd_mp4 if hd_mp4.exists() else (CUTSCENES_DIR / f"{combo.combo_id}_pixel.mp4")
        if pixel_mp4.exists():
            cap = cv2.VideoCapture(str(pixel_mp4))
            if cap.isOpened():
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                if fps > 1.0 and total > 15:
                    self._cap = cap
                    self._video_fps = fps
                    self._video_frames = total
                    self.anim_duration = total / fps
                    self.duration = self.intro_duration + self.anim_duration
                    self._read_frame_for_time(0.0)
                else:
                    cap.release()
            else:
                cap.release()

        rng = random.Random(combo.combo_id + str(pygame.time.get_ticks() // 250))
        self._rocks = []
        for _ in range(28):
            ang = rng.uniform(-math.pi * 0.92, -math.pi * 0.08)
            spd = rng.uniform(260.0, 680.0)
            sz = rng.randint(10, 28)
            self._rocks.append({
                "x": SCREEN_WIDTH * 0.5 + rng.uniform(-90, 90),
                "y": SCREEN_HEIGHT * 0.68 + rng.uniform(-30, 30),
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd,
                "size": sz,
                "col": rng.choice([(66, 62, 72), (92, 86, 98), (48, 44, 54)]),
            })

        self._bolts = []
        for b in range(6):
            bx = int(SCREEN_WIDTH * (0.15 + 0.14 * b))
            pts = [(bx, 0)]
            cy = 0
            while cy < SCREEN_HEIGHT - 80:
                cy += rng.randint(45, 95)
                bx += rng.randint(-55, 55)
                pts.append((bx, cy))
            self._bolts.append(pts)

        self._speed_lines = [
            (rng.uniform(0, math.tau), rng.uniform(160, 300), rng.uniform(320, 650))
            for _ in range(42)
        ]

        self._audio_channel = None
        sound.play_cutscene_voice(combo.combo_id)

    def stop(self, sound: SoundManager | None = None, resume_music: bool = True) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self._current_frame_surf = None
        if self._formation_intro is not None:
            self._formation_intro.clear()
        self.active = False
        if sound is not None and resume_music:
            sound.resume_after_cutscene(self._audio_channel)
        self._audio_channel = None

    def _read_frame_for_time(self, t: float) -> None:
        if self._cap is None:
            return
        target_idx = min(self._video_frames - 1, max(0, int(t * self._video_fps)))
        if target_idx == self._last_frame_idx and self._current_frame_surf is not None:
            return
        if target_idx < self._last_frame_idx or (target_idx - self._last_frame_idx) > 4:
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
            ok, bgr = self._cap.read()
        else:
            ok, bgr = True, None
            while self._last_frame_idx < target_idx:
                ok, bgr = self._cap.read()
                self._last_frame_idx += 1
                if not ok:
                    break
        if ok and bgr is not None:
            self._last_frame_idx = target_idx
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            if rgb.shape[1] != SCREEN_WIDTH or rgb.shape[0] != SCREEN_HEIGHT:
                rgb = cv2.resize(rgb, (SCREEN_WIDTH, SCREEN_HEIGHT), interpolation=cv2.INTER_LINEAR)
            self._current_frame_surf = pygame.image.frombuffer(rgb.tobytes(), (SCREEN_WIDTH, SCREEN_HEIGHT), "RGB")

    def _hanzi_layout(self, count: int) -> tuple[int, int, int]:
        step_x = 248 if count >= 5 else 286
        start_x = SCREEN_WIDTH // 2 - ((count - 1) * step_x) // 2
        cy = SCREEN_HEIGHT // 2
        return start_x, step_x, cy

    @staticmethod
    def _draw_intro_lightning(
        screen: pygame.Surface,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: tuple[int, int, int],
        width: int,
        rng: random.Random,
        jitter: float = 28.0,
        segments: int = 7,
    ) -> None:
        dx, dy = x2 - x1, y2 - y1
        dist = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / dist, dx / dist
        pts = [(int(x1), int(y1))]
        for s in range(1, segments):
            t = s / segments
            off = rng.uniform(-jitter, jitter)
            pts.append((int(x1 + dx * t + nx * off), int(y1 + dy * t + ny * off)))
        pts.append((int(x2), int(y2)))
        # Vầng sáng hào quang ngoài + thân tia màu + lõi trắng siêu sáng
        outer_c = (max(0, color[0] // 2), max(0, color[1] // 2), max(0, color[2] // 2))
        pygame.draw.lines(screen, outer_c, False, pts, max(4, width + 7))
        pygame.draw.lines(screen, color, False, pts, max(2, width + 3))
        pygame.draw.lines(screen, (255, 252, 240), False, pts, max(1, width // 2))
        # Điểm lóe sao điện tại khớp gãy & 2 đầu tia
        for ep in (pts[0], pts[-1]):
            sr = max(4, width + 2)
            pygame.draw.line(screen, color, (ep[0] - sr, ep[1]), (ep[0] + sr, ep[1]), 2)
            pygame.draw.line(screen, color, (ep[0], ep[1] - sr), (ep[0], ep[1] + sr), 2)
            pygame.draw.circle(screen, (255, 252, 242), ep, max(2, width // 2 + 1))
        if rng.random() < 0.72 and len(pts) >= 4:
            for _ in range(2):
                bp = pts[rng.randint(1, len(pts) - 2)]
                mx = bp[0] + int(rng.uniform(-42, 42))
                my = bp[1] + int(rng.uniform(-42, 42))
                bx = mx + int(rng.uniform(-48, 48))
                by = my + int(rng.uniform(-48, 48))
                pygame.draw.lines(screen, color, False, [bp, (mx, my), (bx, by)], max(1, width // 2 + 1))
                pygame.draw.line(screen, (255, 252, 240), bp, (mx, my), 1)

    def _spawn_intro_sparks(self, char_idx: int, count: int, palette: tuple[tuple[int, int, int], ...]) -> None:
        start_x, step_x, cy = self._hanzi_layout(count)
        cx = start_x + char_idx * step_x
        rng = random.Random(f"{char_idx}-{int(self.elapsed * 1000)}")
        for _ in range(34):
            ang = rng.uniform(0.0, math.tau)
            spd = rng.uniform(160.0, 480.0)
            self._intro_sparks.append({
                "x": float(cx + rng.uniform(-78, 78)),
                "y": float(cy + rng.uniform(-160, 160)),
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd - 35.0,
                "life": rng.uniform(0.42, 0.80),
                "max_life": 0.80,
                "size": rng.randint(4, 9),
                "col": rng.choice(palette),
            })

    def update(self, dt: float, sound: SoundManager) -> bool:
        if not self.active or self.combo is None:
            return False
        self.elapsed += dt

        if self.intro_only:
            if self._formation_intro is not None:
                newly = self._formation_intro.update(dt)
                if newly > 0:
                    sound.play("formation_hanzi_hit")
                self._revealed_count = self._formation_intro._revealed_count
            if self.elapsed >= self.duration:
                self.stop(sound, resume_music=False)
                return True
            return False

        if self.elapsed < self.intro_duration:
            chars = [c for c in self.combo.hanzi_title if c.strip()]
            timings = self.combo.hanzi_timings
            while self._revealed_count < len(chars):
                t_on = timings[self._revealed_count] if self._revealed_count < len(timings) else 0.2 + self._revealed_count * 0.24
                if self.elapsed >= t_on:
                    self._spawn_intro_sparks(self._revealed_count, len(chars), self.combo.hanzi_palette)
                    self._revealed_count += 1
                else:
                    break
            alive_sparks: list[dict] = []
            for sp in self._intro_sparks:
                sp["x"] += sp["vx"] * dt
                sp["y"] += sp["vy"] * dt
                sp["vx"] *= 0.94
                sp["vy"] *= 0.94
                sp["life"] -= dt
                if sp["life"] > 0:
                    alive_sparks.append(sp)
            self._intro_sparks = alive_sparks

        if self.elapsed >= self.intro_duration:
            if not self._bgm_started:
                self._bgm_started = True
                self._audio_channel = sound.play_cutscene_bgm(self.combo.combo_id)
            anim_t = self.elapsed - self.intro_duration
            if self._cap is not None:
                self._read_frame_for_time(anim_t)
            norm = anim_t / max(0.1, self.anim_duration)
            impact_norm = 0.78 if self._cap is not None else 0.56
            if norm >= impact_norm and not self._impact_sound_played:
                self._impact_sound_played = True
                sound.play("ultimate_impact")

            if norm >= impact_norm + 0.02:
                for r in self._rocks:
                    r["x"] += r["vx"] * dt
                    r["y"] += r["vy"] * dt
                    r["vy"] += 640.0 * dt

        if self.elapsed >= self.duration:
            self.stop(sound)
            return True
        return False

    def _draw_black_hanzi_intro(self, screen: pygame.Surface) -> None:
        if self.combo is None:
            return
        screen.fill((3, 4, 7))
        cid = self.combo.combo_id
        chars = [c for c in self.combo.hanzi_title if c.strip()]
        if cid not in self._hanzi_glyph_cache:
            self._hanzi_glyph_cache[cid] = self._build_colossal_hanzi_glyphs(self.combo)
        glyphs = self._hanzi_glyph_cache[cid]
        timings = self.combo.hanzi_timings
        palette = self.combo.hanzi_palette

        p_total = min(1.0, max(0.0, self.elapsed / max(0.1, self.intro_duration)))
        fade_out = 1.0 if p_total < 0.86 else max(0.0, (1.0 - p_total) / 0.14)

        start_x, step_x, cy = self._hanzi_layout(len(chars))
        bolt_tick = int(self.elapsed * 18.0)
        bolt_rng = random.Random(f"hanzi_bolts_{cid}_{bolt_tick}")

        # Tia thiên lôi viền trên/dưới rộng gần hết màn hình theo nhịp chữ đang đọc
        latest_x = start_x
        active_count = 0
        for idx in range(len(chars)):
            t_on = timings[idx] if idx < len(timings) else 0.2 + idx * 0.24
            if self.elapsed >= t_on:
                active_count = idx + 1
                dt_c = self.elapsed - t_on
                seg_p = min(1.0, dt_c / 0.16)
                prev_x = start_x if idx == 0 else start_x + (idx - 1) * step_x
                target_x = start_x + idx * step_x
                latest_x = int(prev_x + (target_x - prev_x) * seg_p)

        if active_count > 0:
            c_mid = palette[min(2, active_count % 3)]
            c_gold = (int(255 * fade_out), int(232 * fade_out), int(128 * fade_out))
            col_f = (int(c_mid[0] * fade_out), int(c_mid[1] * fade_out), int(c_mid[2] * fade_out))
            left_x = max(14, start_x - 126)
            right_x = min(SCREEN_WIDTH - 14, latest_x + 126)
            for line_y in (54, SCREEN_HEIGHT - 54):
                self._draw_intro_lightning(screen, left_x, line_y, right_x, line_y, col_f, 5, bolt_rng, jitter=24.0, segments=12)
                self._draw_intro_lightning(screen, left_x, line_y, right_x, line_y, c_gold, 2, bolt_rng, jitter=16.0, segments=10)

        # Vẽ từng chữ Hán cỡ đại ×3 gần che kín màn hình + tia sét rực rỡ bao quanh từng chữ
        revealed_centers: list[tuple[int, int, tuple[int, int, int]]] = []
        for idx, glyph in enumerate(glyphs):
            t_on = timings[idx] if idx < len(timings) else 0.2 + idx * 0.24
            if self.elapsed < t_on:
                continue
            dt_c = self.elapsed - t_on
            gx = start_x + idx * step_x
            gy = cy
            aura_col = palette[idx % len(palette)]
            sec_col = palette[(idx + 1) % len(palette)]
            revealed_centers.append((gx, gy, aura_col))

            if dt_c < 0.16:
                u = dt_c / 0.16
                ease = 1.0 - (1.0 - u) ** 3
                scale = 1.35 - 0.35 * ease
                c_alpha = int(255 * min(1.0, u * 1.45) * fade_out)
                ring_r = int(110 + u * 230)
                pygame.draw.circle(screen, aura_col, (gx, gy), ring_r, max(2, int(8 * (1.0 - u))))
            else:
                pulse = math.sin((dt_c * 6.5) + idx * 0.9) * 0.02
                scale = 1.0 + pulse
                c_alpha = int(255 * fade_out)

            # Đĩa hào quang khổng lồ tỏa sáng phía sau mỗi chữ
            aura_key = f"intro_aura_big_{cid}_{idx % len(palette)}"
            if aura_key not in self._glow_cache:
                self._glow_cache[aura_key] = _make_glow_disc(250, aura_col, max_alpha=92)
            aura_base = self._glow_cache[aura_key]
            aura_base.set_alpha(int(225 * fade_out))
            screen.blit(aura_base, aura_base.get_rect(center=(gx, gy)))

            # Thiên lôi đánh thẳng từ trời xuống xuyên qua chữ lúc mới hiện + tia sét nền phía sau chữ
            c1 = (int(aura_col[0] * fade_out), int(aura_col[1] * fade_out), int(aura_col[2] * fade_out))
            c2 = (int(sec_col[0] * fade_out), int(sec_col[1] * fade_out), int(sec_col[2] * fade_out))
            if dt_c < 0.28:
                self._draw_intro_lightning(screen, gx + bolt_rng.uniform(-40, 40), 0, gx + bolt_rng.uniform(-40, 40), SCREEN_HEIGHT, c1, 8, bolt_rng, jitter=48.0, segments=11)

            # 4 tia sét phóng xéo & dọc phía sau lưng chữ tạo trường lôi điện
            self._draw_intro_lightning(screen, gx - 122, gy - 255, gx + 122, gy + 255, c1, 4, bolt_rng, jitter=34.0, segments=9)
            self._draw_intro_lightning(screen, gx + 122, gy - 255, gx - 122, gy + 255, c2, 4, bolt_rng, jitter=34.0, segments=9)
            self._draw_intro_lightning(screen, gx + bolt_rng.uniform(-95, -45), 62, gx + bolt_rng.uniform(-110, -55), SCREEN_HEIGHT - 62, c2, 3, bolt_rng, jitter=28.0, segments=9)
            self._draw_intro_lightning(screen, gx + bolt_rng.uniform(45, 95), 62, gx + bolt_rng.uniform(55, 110), SCREEN_HEIGHT - 62, c1, 3, bolt_rng, jitter=28.0, segments=9)

            if abs(scale - 1.0) > 0.015:
                sw = max(16, int(glyph.get_width() * scale))
                sh = max(16, int(glyph.get_height() * scale))
                draw_surf = pygame.transform.smoothscale(glyph, (sw, sh))
            else:
                draw_surf = glyph
            draw_surf.set_alpha(max(0, min(255, c_alpha)))
            rect_g = draw_surf.get_rect(center=(gx, gy))
            screen.blit(draw_surf, rect_g)

            # 2 tia sét mảnh quấn vòng quanh rìa ngoài chữ (tránh che nét chính)
            hw = max(112.0, rect_g.w * 0.50)
            hh = max(165.0, rect_g.h * 0.48)
            ang0 = self.elapsed * 4.5 + idx * 1.2
            p_sx = gx + math.cos(ang0) * hw
            p_sy = gy + math.sin(ang0) * hh
            p_ex = gx + math.cos(ang0 + 2.3) * hw
            p_ey = gy + math.sin(ang0 + 2.3) * hh
            self._draw_intro_lightning(screen, p_sx, p_sy, p_ex, p_ey, c1, 3, bolt_rng, jitter=26.0, segments=7)
            p2_sx = gx + math.cos(ang0 + math.pi) * hw
            p2_sy = gy + math.sin(ang0 + math.pi) * hh
            p2_ex = gx + math.cos(ang0 + math.pi + 2.2) * hw
            p2_ey = gy + math.sin(ang0 + math.pi + 2.2) * hh
            self._draw_intro_lightning(screen, p2_sx, p2_sy, p2_ex, p2_ey, c2, 2, bolt_rng, jitter=24.0, segments=7)

        # Tia sét liên hoàn nối mạnh giữa các chữ Hán đã hiện
        for (x_a, y_a, col_a), (x_b, y_b, _col_b) in zip(revealed_centers, revealed_centers[1:]):
            bc = (int(col_a[0] * fade_out), int(col_a[1] * fade_out), int(col_a[2] * fade_out))
            self._draw_intro_lightning(screen, x_a + 78, y_a - 140, x_b - 78, y_b + 130, bc, 4, bolt_rng, jitter=34.0, segments=7)
            self._draw_intro_lightning(screen, x_a + 78, y_a + 140, x_b - 78, y_b - 130, (int(255 * fade_out), int(234 * fade_out), int(124 * fade_out)), 3, bolt_rng, jitter=30.0, segments=7)

        # Tia linh khí phát sáng cộng hưởng (không để chấm đen khi mờ dần)
        for sp in self._intro_sparks:
            sp_alpha = max(0.0, min(1.0, sp["life"] / sp["max_life"])) * fade_out
            if sp_alpha <= 0.04:
                continue
            r_sp = sp["size"]
            sp_surf = pygame.Surface((r_sp * 4, r_sp * 4), pygame.SRCALPHA)
            pygame.draw.circle(sp_surf, (*sp["col"], int(230 * sp_alpha)), (r_sp * 2, r_sp * 2), r_sp)
            pygame.draw.circle(sp_surf, (255, 250, 220, int(190 * sp_alpha)), (r_sp * 2, r_sp * 2), max(1, r_sp // 2))
            screen.blit(sp_surf, (int(sp["x"]) - r_sp * 2, int(sp["y"]) - r_sp * 2))

        hint = self.fonts.tiny.render("Nhấn [Space] hoặc Click để bỏ qua", True, TEXT_MUTED)
        screen.blit(hint, (SCREEN_WIDTH - hint.get_width() - 18, SCREEN_HEIGHT - 24))


    def draw(self, screen: pygame.Surface, portrait: pygame.Surface) -> None:
        if not self.active or self.combo is None:
            return
        if self.intro_only:
            if self._formation_intro is not None:
                self._formation_intro.draw(screen, solid_black=True)
            else:
                screen.fill((3, 4, 7))
            return
        if self.elapsed < self.intro_duration:
            self._draw_black_hanzi_intro(screen)
            return

        self._ensure_cached_assets(self.combo, portrait)

        t = max(0.0, self.elapsed - self.intro_duration)
        norm = min(1.0, t / max(0.1, self.anim_duration))
        cid = self.combo.combo_id
        col = self.combo.accent
        cx, cy = SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2

        has_pixel_video = self._current_frame_surf is not None
        impact_start = 1.05 if has_pixel_video else 0.54

        sx, sy = 0, 0
        if not has_pixel_video and impact_start <= norm <= min(1.0, impact_start + 0.22):
            mag = int(15 * max(0.0, 1.0 - (norm - impact_start) / 0.22))
            if mag > 0:
                sx = random.randint(-mag, mag)
                sy = random.randint(-mag, mag)

        if has_pixel_video:
            screen.blit(self._current_frame_surf, (sx, sy))
        else:
            screen.blit(self._sky_cache[cid], (0, 0))
            glow = self._glow_cache[cid]
            screen.blit(glow, glow.get_rect(center=(cx + sx, cy + sy)), special_flags=pygame.BLEND_RGBA_ADD)

            # Tia tốc độ & mây chỉ dùng cho hoạt ảnh tự dựng
            for ang, r_in, r_out in self._speed_lines:
                spin = ang + t * 0.55
                p1 = (cx + sx + int(math.cos(spin) * r_in), cy + sy + int(math.sin(spin) * r_in))
                p2 = (cx + sx + int(math.cos(spin) * r_out), cy + sy + int(math.sin(spin) * r_out))
                pygame.draw.line(screen, col, p1, p2, 1)

            cloud_sep = int(min(540, t * 230))
            if self._cloud_left and self._cloud_right:
                screen.blit(self._cloud_left, (-80 - cloud_sep + sx, 160 + sy))
                screen.blit(self._cloud_right, (SCREEN_WIDTH - 540 + cloud_sep + sx, 160 + sy))

            if (0.05 <= norm <= 0.24) or (impact_start - 0.02 <= norm <= min(1.0, impact_start + 0.16)):
                bolt_alpha = 255 if int(t * 28) % 2 == 0 else 140
                for idx, pts in enumerate(self._bolts):
                    if (idx + int(t * 15)) % 2 == 0:
                        b_col = (255, 250, 185) if bolt_alpha > 200 else col
                        shifted = [(px + sx, py + sy) for px, py in pts]
                        pygame.draw.lines(screen, b_col, False, shifted, 4 if bolt_alpha > 200 else 2)

        # --- HỒI 1 & HỒI 2: Chỉ dựng cảnh phụ cho chiêu không dùng video pixel (không có vòng vàng giữa màn hình) ---
        if norm < impact_start:
            if not has_pixel_video:
                if norm < 0.28:
                    p = min(1.0, norm / 0.24)
                    ease = 1.0 - (1.0 - p) ** 3
                    asc_y = int(SCREEN_HEIGHT + 80 - (SCREEN_HEIGHT * 0.56) * ease)
                    for side in (-1, 1):
                        for wing_i in range(3):
                            w_ang = side * (0.35 + wing_i * 0.28 + math.sin(t * 9.0) * 0.08)
                            wx = cx + sx + int(math.sin(w_ang) * (220 - wing_i * 36))
                            wy = asc_y + sy - int(math.cos(w_ang) * (145 - wing_i * 20))
                            pygame.draw.polygon(
                                screen,
                                col if wing_i % 2 == 0 else TEXT_GOLD,
                                [(cx + sx, asc_y + sy + 10), (wx, wy), (cx + sx + side * 38, asc_y + sy - 42)],
                            )
                    if self._portrait_ascend:
                        screen.blit(self._portrait_ascend, self._portrait_ascend.get_rect(center=(cx + sx, asc_y + sy)))
                else:
                    p2 = (norm - 0.28) / 0.26
                    band_h = int(230 * min(1.0, p2 * 3.5))
                    cut_rect = pygame.Rect(0, cy - band_h // 2 + sy, SCREEN_WIDTH, band_h)
                    pygame.draw.rect(screen, (14, 18, 28), cut_rect)
                    pygame.draw.line(screen, TEXT_GOLD, (0, cut_rect.top), (SCREEN_WIDTH, cut_rect.top), 3)
                    pygame.draw.line(screen, col, (0, cut_rect.bottom), (SCREEN_WIDTH, cut_rect.bottom), 3)
                    if self._portrait_closeup:
                        zoom_x = int(cx - 190 + p2 * 180)
                        clip_prev = screen.get_clip()
                        screen.set_clip(cut_rect)
                        screen.blit(self._portrait_closeup, self._portrait_closeup.get_rect(center=(zoom_x + sx, cy + 28 + sy)))
                        pygame.draw.circle(screen, TEXT_GOLD, (zoom_x + sx - 16, cy - 36 + sy), 6)
                        pygame.draw.circle(screen, (255, 255, 255), (zoom_x + sx + 18, cy - 36 + sy), 6)
                        screen.set_clip(clip_prev)

        # --- HỒI CUỐI: 1 ĐẠI KIẾM CẮM THẲNG XUỐNG VÙNG ĐẤT & TỎA SÓNG SÁT THƯƠNG TOÀN MÀN HÌNH ---
        else:
            p3 = (norm - impact_start) / max(0.05, 1.0 - impact_start)
            drop = min(1.0, p3 / 0.16)
            impact_y = int(SCREEN_HEIGHT * 0.64)
            # Cắm xuống vùng đất tại impact_y và giữ nguyên vị trí cắm đất đến hết hoạt cảnh
            sword_tip_y = int(-180 + (impact_y + 180) * (drop ** 1.65))

            if drop >= 0.85:
                beam_w = int(130 * max(0.18, 1.0 - (p3 - 0.14) * 0.85))
                pygame.draw.rect(screen, col, (cx + sx - beam_w // 2, 0, beam_w, impact_y + 10))
                pygame.draw.rect(screen, (255, 255, 255), (cx + sx - beam_w // 5, 0, max(5, beam_w // 2), impact_y + 10))

            # Vẽ bóng mờ hố nứt ngay dưới mũi Đại Kiếm đang cắm đất
            if drop >= 0.92:
                crater_r = int(min(260, 80 + (p3 - 0.14) * 420))
                pygame.draw.ellipse(screen, (14, 12, 20), (cx + sx - crater_r, impact_y + sy - crater_r // 4, crater_r * 2, crater_r // 2))
                pygame.draw.ellipse(screen, col, (cx + sx - crater_r, impact_y + sy - crater_r // 4, crater_r * 2, crater_r // 2), 2)

            # Luôn là 1 ĐẠI KIẾM duy nhất cắm thẳng xuống đất ở cuối hoạt họa
            giant = self._sword_cache[cid]
            screen.blit(giant, giant.get_rect(midbottom=(cx + sx, sword_tip_y + 42 + sy)))

            if drop >= 0.92:
                ring_p = max(0.0, p3 - 0.14)
                for mult, rw in ((1.0, 6), (0.68, 4), (0.42, 3)):
                    rr = int(ring_p * 1150 * mult)
                    if 12 < rr < 1100:
                        pygame.draw.ellipse(screen, col if rw != 4 else TEXT_GOLD, (cx + sx - rr, impact_y + sy - rr // 3, rr * 2, (rr * 2) // 3), rw)

                for r in self._rocks:
                    rx, ry, sz = int(r["x"]) + sx, int(r["y"]) + sy, r["size"]
                    poly = [(rx - sz, ry), (rx - sz // 3, ry - sz), (rx + sz, ry - sz // 4), (rx + sz // 2, ry + sz)]
                    pygame.draw.polygon(screen, r["col"], poly)
                    pygame.draw.polygon(screen, col, poly, 1)

            if impact_start + 0.03 <= norm <= impact_start + 0.10:
                flash_a = int(210 * (1.0 - (norm - (impact_start + 0.03)) / 0.07))
                self._flash_surf.fill((255, 250, 235, max(0, flash_a)))
                screen.blit(self._flash_surf, (0, 0))

        if not has_pixel_video:
            pygame.draw.rect(screen, (6, 8, 12), (0, 0, SCREEN_WIDTH, 66))
            pygame.draw.rect(screen, (6, 8, 12), (0, SCREEN_HEIGHT - 66, SCREEN_WIDTH, 66))
            pygame.draw.line(screen, col, (0, 66), (SCREEN_WIDTH, 66), 2)
            pygame.draw.line(screen, col, (0, SCREEN_HEIGHT - 66), (SCREEN_WIDTH, SCREEN_HEIGHT - 66), 2)

        hint = self.fonts.tiny.render("Nhấn [Space] hoặc Click để bỏ qua", True, TEXT_MUTED)
        screen.blit(hint, (SCREEN_WIDTH - hint.get_width() - 18, SCREEN_HEIGHT - 24))


class FormationHanziBanner:
    """Hiệu ứng hiện chữ Hán khổng lồ ×3 cho 10 Đại Kiếm Trận (cùng kiểu chiêu ẩn nhưng khác màu & hiệu ứng riêng từng trận)."""

    def __init__(self, fonts: ThemeFonts | None = None) -> None:
        self._fonts = fonts
        self.active: bool = False
        self.combo: UltimateComboSpec | None = None
        self.elapsed: float = 0.0
        self.duration: float = 1.75
        self._revealed_count: int = 0
        self._glyph_cache: dict[str, list[pygame.Surface]] = {}
        self._glow_cache: dict[tuple[str, int], pygame.Surface] = {}
        self._sparks: list[dict] = []
        self._veil: pygame.Surface | None = None

    def _get_fonts(self) -> ThemeFonts:
        if self._fonts is None:
            self._fonts = ThemeFonts()
        return self._fonts

    def clear(self) -> None:
        self.active = False
        self.combo = None
        self.elapsed = 0.0
        self._revealed_count = 0
        self._sparks.clear()

    def start(self, combo: UltimateComboSpec, duration: float = 1.85) -> None:
        self.combo = combo
        self.active = True
        self.elapsed = 0.0
        self.duration = duration
        self._revealed_count = 0
        self._sparks.clear()

    def _layout(self, count: int) -> tuple[int, int, int]:
        if count >= 6:
            step_x = 204
        elif count == 5:
            step_x = 244
        else:
            step_x = min(280, max(200, int(1060 / max(1, count))))
        total_w = max(0, count - 1) * step_x
        return (SCREEN_WIDTH - total_w) // 2, step_x, SCREEN_HEIGHT // 2 - 6

    def _get_glyphs(self, combo: UltimateComboSpec) -> list[pygame.Surface]:
        cid = combo.combo_id
        cached = self._glyph_cache.get(cid)
        if cached is not None:
            return cached
        fonts = self._get_fonts()
        chars = [c for c in combo.hanzi_title if c.strip()]
        n = len(chars)
        base_w = 200 if n >= 6 else 242
        base_h = 418 if n >= 6 else 456
        out: list[pygame.Surface] = []
        for ch in chars:
            raw_g = _make_colorful_hanzi_glyph(fonts.hanzi_big, ch, combo.hanzi_palette)
            bbox = raw_g.get_bounding_rect()
            if bbox.w > 4 and bbox.h > 4:
                crop_rect = bbox.inflate(16, 16).clip(raw_g.get_rect())
                tight = raw_g.subsurface(crop_rect).copy()
            else:
                tight = raw_g
            tw, th = tight.get_size()
            aspect = th / max(1.0, float(tw))
            if aspect < 0.48:
                target_w = base_w - 6
                target_h = max(86, min(144, int(th * (target_w / max(1, tw)) * 1.45)))
            else:
                target_w = base_w
                target_h = base_h
            out.append(pygame.transform.smoothscale(tight, (target_w, target_h)))
        self._glyph_cache[cid] = out
        return out

    def _spawn_sparks(self, gx: float, gy: float, palette: tuple[tuple[int, int, int], ...], style: str) -> None:
        rng = random.Random(f"fsp_{style}_{gx}_{self.elapsed:.3f}")
        for _ in range(28):
            ang = rng.uniform(0.0, math.tau)
            spd = rng.uniform(110.0, 440.0)
            vx = math.cos(ang) * spd
            vy = math.sin(ang) * spd
            if style in ("phoenix", "vajra"):
                vy -= rng.uniform(80.0, 220.0)
            elif style == "frost":
                vy += rng.uniform(35.0, 120.0)
            self._sparks.append({
                "x": gx + rng.uniform(-96, 96),
                "y": gy + rng.uniform(-175, 175),
                "vx": vx,
                "vy": vy,
                "col": rng.choice(palette),
                "size": rng.randint(3, 8),
                "life": rng.uniform(0.32, 0.72),
                "max_life": 0.72,
            })

    def update(self, dt: float) -> int:
        if not self.active or self.combo is None:
            return 0
        self.elapsed += dt
        chars = [c for c in self.combo.hanzi_title if c.strip()]
        timings = self.combo.hanzi_timings
        start_x, step_x, cy = self._layout(len(chars))
        newly_revealed = 0
        for idx in range(len(chars)):
            t_on = timings[idx] if idx < len(timings) else 0.14 + idx * 0.16
            if self.elapsed >= t_on and idx >= self._revealed_count:
                self._revealed_count = idx + 1
                newly_revealed += 1
                self._spawn_sparks(start_x + idx * step_x, cy, self.combo.hanzi_palette, self.combo.floor_style)

        for sp in self._sparks:
            sp["x"] += sp["vx"] * dt
            sp["y"] += sp["vy"] * dt
            sp["vx"] *= 0.93
            sp["vy"] *= 0.93
            sp["life"] -= dt
        self._sparks = [sp for sp in self._sparks if sp["life"] > 0.0]

        if self.elapsed >= self.duration:
            self.clear()
        return newly_revealed

    @staticmethod
    def _scale_col(col: tuple[int, int, int], f: float) -> tuple[int, int, int]:
        return (
            max(0, min(255, int(col[0] * f))),
            max(0, min(255, int(col[1] * f))),
            max(0, min(255, int(col[2] * f))),
        )

    def _draw_style_backdrop_and_frames(
        self,
        screen: pygame.Surface,
        style: str,
        left_x: int,
        right_x: int,
        palette: tuple[tuple[int, int, int], ...],
        fade: float,
        rng: random.Random,
    ) -> None:
        c0 = self._scale_col(palette[0], fade)
        c1 = self._scale_col(palette[1], fade)
        c2 = self._scale_col(palette[2], fade)
        white = self._scale_col((255, 250, 238), fade)
        t = self.elapsed
        span = max(80, right_x - left_x)

        if style == "taiji":
            # Dải sóng Thái Cực Âm Dương uốn lượn đối xứng trên/dưới + 8 quẻ phù văn
            for line_y, sign in ((58, 1), (SCREEN_HEIGHT - 58, -1)):
                pts_a, pts_b = [], []
                for k in range(28):
                    u = k / 27.0
                    px = int(left_x + u * span)
                    wave = math.sin(u * math.tau * 2.5 + t * 5.5) * 16.0 * sign
                    pts_a.append((px, int(line_y + wave)))
                    pts_b.append((px, int(line_y - wave)))
                pygame.draw.lines(screen, c0, False, pts_a, 5)
                pygame.draw.lines(screen, c1, False, pts_b, 3)
                pygame.draw.lines(screen, c2, False, pts_a, 2)
        elif style == "phoenix":
            # Hai luồng lửa phượng hoàng rực cháy cuộn sóng trên/dưới + tàn lửa bốc lên
            for line_y, sign in ((60, 1), (SCREEN_HEIGHT - 60, -1)):
                pts = []
                for k in range(30):
                    u = k / 29.0
                    px = int(left_x + u * span)
                    fl = (math.sin(u * 24.0 - t * 14.0) * 14.0 + rng.uniform(-7, 7)) * sign
                    pts.append((px, int(line_y + fl)))
                pygame.draw.lines(screen, c2, False, pts, 9)
                pygame.draw.lines(screen, c0, False, pts, 5)
                pygame.draw.lines(screen, c1, False, pts, 2)
                for k in range(2, len(pts) - 1, 3):
                    fx, fy = pts[k]
                    fh = rng.randint(24, 58)
                    pygame.draw.polygon(screen, c0, [(fx - 10, fy), (fx + rng.randint(-8, 8), fy - fh * sign), (fx + 10, fy)])
                    pygame.draw.polygon(screen, c1, [(fx - 5, fy), (fx, fy - int(fh * 0.65) * sign), (fx + 5, fy)])
        elif style == "frost":
            # Hai dải băng tinh rạn nứt góc cạnh + mảnh tinh thể băng tua tủa
            for line_y, sign in ((58, 1), (SCREEN_HEIGHT - 58, -1)):
                pts = [(left_x, line_y)]
                steps = 16
                for k in range(1, steps):
                    u = k / steps
                    px = int(left_x + u * span)
                    py = int(line_y + ((-1) ** k) * rng.uniform(7, 18))
                    pts.append((px, py))
                pts.append((right_x, line_y))
                pygame.draw.lines(screen, c2, False, pts, 6)
                pygame.draw.lines(screen, c0, False, pts, 3)
                pygame.draw.lines(screen, white, False, pts, 1)
                for k in range(1, len(pts) - 1, 2):
                    ix, iy = pts[k]
                    ih = rng.randint(22, 46)
                    pygame.draw.polygon(screen, c1, [(ix - 7, iy), (ix, iy + ih * sign), (ix + 7, iy)])
                    pygame.draw.polygon(screen, white, [(ix - 7, iy), (ix, iy + ih * sign), (ix + 7, iy)], 1)
        elif style == "big_dipper":
            # Dải tinh quang thiên hà + mưa sao băng chéo rực sáng
            for line_y in (56, SCREEN_HEIGHT - 56):
                pygame.draw.line(screen, c2, (left_x, line_y), (right_x, line_y), 4)
                pygame.draw.line(screen, c1, (left_x, line_y), (right_x, line_y), 2)
                for k in range(9):
                    sx = int(left_x + (k / 8.0) * span)
                    sr = 12 if k % 2 == 0 else 8
                    pygame.draw.line(screen, white, (sx - sr, line_y), (sx + sr, line_y), 2)
                    pygame.draw.line(screen, white, (sx, line_y - sr), (sx, line_y + sr), 2)
                    pygame.draw.circle(screen, c1, (sx, line_y), 4)
            for m in range(7):
                mx = int((left_x + ((m * 197 + int(t * 780)) % max(200, span))))
                my = int(75 + (m * 93) % 520)
                pygame.draw.line(screen, c0, (mx, my), (mx - 68, my - 34), 3)
                pygame.draw.line(screen, white, (mx, my), (mx - 36, my - 18), 1)
                pygame.draw.circle(screen, c1, (mx, my), 4)
        elif style == "dragon":
            # Hai luồng long khí Thanh Long uốn lượn cuộn gió dọc toàn màn hình
            for line_y, phase in ((62, 0.0), (SCREEN_HEIGHT - 62, math.pi)):
                pts = []
                for k in range(34):
                    u = k / 33.0
                    px = int(left_x + u * span)
                    py = int(line_y + math.sin(u * math.tau * 3.0 - t * 8.5 + phase) * 20.0)
                    pts.append((px, py))
                pygame.draw.lines(screen, c2, False, pts, 10)
                pygame.draw.lines(screen, c0, False, pts, 5)
                pygame.draw.lines(screen, c1, False, pts, 2)
                hx, hy = pts[-1]
                pygame.draw.circle(screen, c0, (hx, hy), 13)
                pygame.draw.circle(screen, white, (hx, hy), 6)
        elif style == "tiger":
            # 3 vết trảo kiếm Bạch Hổ sắc lạnh quét chéo toàn khung + viền kim quang sắc nét
            for line_y in (54, SCREEN_HEIGHT - 54):
                pygame.draw.line(screen, c1, (left_x, line_y), (right_x, line_y), 5)
                pygame.draw.line(screen, white, (left_x, line_y), (right_x, line_y), 2)
            for s in range(5):
                sy1 = 90 + s * 130
                sx1 = left_x + (s % 2) * 80
                sx2 = right_x - ((s + 1) % 2) * 80
                sy2 = sy1 + (95 if s % 2 == 0 else -95)
                pygame.draw.line(screen, c1, (sx1, sy1), (sx2, sy2), 4)
                pygame.draw.line(screen, white, (sx1, sy1), (sx2, sy2), 2)
        elif style == "vajra":
            # Mạn Đà La Kim Cương viền trên/dưới + chuỗi cánh sen vàng kim đối xứng
            for line_y, sign in ((58, 1), (SCREEN_HEIGHT - 58, -1)):
                pygame.draw.line(screen, c2, (left_x, line_y), (right_x, line_y), 6)
                pygame.draw.line(screen, c0, (left_x, line_y), (right_x, line_y), 3)
                pygame.draw.line(screen, c1, (left_x, line_y), (right_x, line_y), 1)
                for k in range(11):
                    px = int(left_x + (k / 10.0) * span)
                    dia = [(px, line_y - 14), (px + 12, line_y), (px, line_y + 14), (px - 12, line_y)]
                    pygame.draw.polygon(screen, c0, dia)
                    pygame.draw.polygon(screen, c1, dia, 1)
                    pygame.draw.polygon(screen, c2, [(px - 8, line_y), (px, line_y + 24 * sign), (px + 8, line_y)], 2)
        elif style == "blood":
            # Vòng trăng huyết lớn sau nền + hai đường huyết nhận răng cưa sắc bén
            mx_c, my_c = SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2
            pygame.draw.circle(screen, self._scale_col((138, 14, 34), fade), (mx_c, my_c), 295, 5)
            pygame.draw.circle(screen, c0, (mx_c, my_c), 278, 2)
            for line_y, sign in ((58, 1), (SCREEN_HEIGHT - 58, -1)):
                pygame.draw.line(screen, c1, (left_x, line_y), (right_x, line_y), 6)
                pygame.draw.line(screen, c0, (left_x, line_y), (right_x, line_y), 2)
                for k in range(1, 14):
                    bx = int(left_x + (k / 14.0) * span)
                    bh = rng.randint(18, 42)
                    pygame.draw.polygon(screen, c0, [(bx - 6, line_y), (bx + 5 * sign, line_y + bh * sign), (bx + 6, line_y)])
        elif style == "galaxy":
            # Dải Ngân Hà Hư Không với hai vòng xoáy tinh vân & tinh bụi lấp lánh
            for line_y, phase in ((58, 0.0), (SCREEN_HEIGHT - 58, 1.8)):
                pts = []
                for k in range(30):
                    u = k / 29.0
                    px = int(left_x + u * span)
                    py = int(line_y + math.sin(u * math.tau * 2.0 + t * 4.5 + phase) * 14.0)
                    pts.append((px, py))
                pygame.draw.lines(screen, c0, False, pts, 7)
                pygame.draw.lines(screen, c1, False, pts, 3)
                pygame.draw.lines(screen, c2, False, pts[::2], 1)
            for s in range(28):
                sx = rng.randint(left_x, right_x)
                sy = rng.randint(68, SCREEN_HEIGHT - 68)
                pygame.draw.circle(screen, c1 if s % 2 == 0 else c2, (sx, sy), rng.randint(2, 4))
        else:
            # Cửu Cung Vạn Kiếm: Lưới Cửu Cung 3×3 hoàng kim phủ nền + 2 thanh kiếm quang viền trên/dưới
            gx0, gy0, gw, gh = 110, 74, SCREEN_WIDTH - 220, SCREEN_HEIGHT - 148
            pygame.draw.rect(screen, self._scale_col((128, 98, 42), fade), (gx0, gy0, gw, gh), 2)
            for div in (1, 2):
                lx = gx0 + (gw * div) // 3
                ly = gy0 + (gh * div) // 3
                pygame.draw.line(screen, self._scale_col((92, 168, 152), fade), (lx, gy0), (lx, gy0 + gh), 2)
                pygame.draw.line(screen, self._scale_col((92, 168, 152), fade), (gx0, ly), (gx0 + gw, ly), 2)
            for line_y in (54, SCREEN_HEIGHT - 54):
                pygame.draw.line(screen, c0, (left_x, line_y), (right_x, line_y), 5)
                pygame.draw.line(screen, c1, (left_x, line_y), (right_x, line_y), 2)
                pygame.draw.polygon(screen, white, [(right_x, line_y - 8), (right_x + 28, line_y), (right_x, line_y + 8)])
                pygame.draw.polygon(screen, white, [(left_x, line_y - 8), (left_x - 28, line_y), (left_x, line_y + 8)])

    def _draw_style_char_fx(
        self,
        screen: pygame.Surface,
        style: str,
        gx: int,
        gy: int,
        idx: int,
        dt_c: float,
        palette: tuple[tuple[int, int, int], ...],
        fade: float,
        rng: random.Random,
        layer: str,
    ) -> None:
        c0 = self._scale_col(palette[idx % len(palette)], fade)
        c1 = self._scale_col(palette[(idx + 1) % len(palette)], fade)
        c2 = self._scale_col(palette[(idx + 2) % len(palette)], fade)
        white = self._scale_col((255, 250, 238), fade)
        t = self.elapsed

        if layer == "back":
            if style == "taiji":
                # Vòng Bát Quái + Thái Cực xoay phía sau từng chữ
                rad = 158
                pygame.draw.circle(screen, c0, (gx, gy), rad, 3)
                pygame.draw.circle(screen, c2, (gx, gy), rad - 16, 2)
                for q in range(8):
                    ang = t * 1.4 + q * math.pi / 4
                    ca, sa = math.cos(ang), math.sin(ang)
                    nx, ny = -sa * 14, ca * 14
                    bx, by = gx + ca * (rad - 8), gy + sa * (rad - 8)
                    pygame.draw.line(screen, c1, (bx - nx, by - ny), (bx + nx, by + ny), 4)
            elif style == "phoenix":
                # Cánh lửa & cột hỏa diễm bùng cao sau từng chữ
                for side in (-1, 1):
                    for k in range(3):
                        ang = -math.pi * 0.5 + side * (0.28 + k * 0.28) + math.sin(t * 9.0 + idx + k) * 0.08
                        plen = 225 - k * 24
                        tip = (gx + math.cos(ang) * plen, gy + math.sin(ang) * plen)
                        l_p = (gx + math.cos(ang - 0.14) * 95, gy + math.sin(ang - 0.14) * 95)
                        r_p = (gx + math.cos(ang + 0.14) * 95, gy + math.sin(ang + 0.14) * 95)
                        pygame.draw.polygon(screen, c0 if k % 2 == 0 else c2, [(gx, gy + 40), l_p, tip, r_p], 3)
                if dt_c < 0.30:
                    pygame.draw.line(screen, c1, (gx, SCREEN_HEIGHT), (gx, 0), 10)
                    pygame.draw.line(screen, white, (gx, SCREEN_HEIGHT), (gx, 0), 4)
            elif style == "frost":
                # Bông tuyết lục giác pha lê xoay chậm sau chữ + băng thương tỏa 6 hướng
                for i in range(6):
                    ang = t * 0.8 + i * math.pi / 3
                    ex = gx + math.cos(ang) * 195
                    ey = gy + math.sin(ang) * 195
                    pygame.draw.line(screen, c0, (gx, gy), (ex, ey), 4)
                    pygame.draw.line(screen, white, (gx, gy), (ex, ey), 1)
                    for frac in (0.48, 0.74):
                        bx, by = gx + math.cos(ang) * 195 * frac, gy + math.sin(ang) * 195 * frac
                        for s_dir in (-1, 1):
                            ba = ang + s_dir * 0.68
                            pygame.draw.line(screen, c1, (bx, by), (bx + math.cos(ba) * 38, by + math.sin(ba) * 38), 2)
                hex_p = [(gx + math.cos(t * 0.8 + i * math.pi / 3) * 126, gy + math.sin(t * 0.8 + i * math.pi / 3) * 126) for i in range(6)]
                pygame.draw.polygon(screen, c2, hex_p, 3)
            elif style == "big_dipper":
                # Ngôi sao 8 cánh thiên tinh rực sáng sau từng chữ
                for i in range(8):
                    ang = i * math.pi / 4 + t * 0.45
                    slen = 208 if i % 2 == 0 else 128
                    pygame.draw.line(screen, c1 if i % 2 == 0 else c0, (gx, gy), (gx + math.cos(ang) * slen, gy + math.sin(ang) * slen), 4 if i % 2 == 0 else 2)
                pygame.draw.circle(screen, c2, (gx, gy), 132, 2)
                pygame.draw.circle(screen, white, (gx, gy), 64, 1)
            elif style == "dragon":
                # Vòng xoáy Thanh Long ngọc bích cuộn 2 nhánh quanh chữ
                for arm in range(2):
                    pts = []
                    for k in range(22):
                        u = k / 21.0
                        ang = t * 3.8 + arm * math.pi + u * math.pi * 2.2
                        rr = 42 + u * 150
                        pts.append((gx + math.cos(ang) * rr, gy + math.sin(ang) * rr * 1.15))
                    pygame.draw.lines(screen, c0, False, pts, 6)
                    pygame.draw.lines(screen, c1, False, pts, 2)
            elif style == "tiger":
                # 4 nhát kiếm trảm chéo hình chữ X bạch kim sau chữ
                for ang in (-0.75, 0.75, -0.35, 0.35):
                    ca, sa = math.cos(ang), math.sin(ang)
                    pygame.draw.line(screen, c1, (gx - ca * 190, gy - sa * 190), (gx + ca * 190, gy + sa * 190), 5)
                    pygame.draw.line(screen, white, (gx - ca * 190, gy - sa * 190), (gx + ca * 190, gy + sa * 190), 2)
            elif style == "vajra":
                # 12 cánh sen vàng Kim Cương nở rộ + cột kim quang từ trời
                for k in range(12):
                    ang = k * math.tau / 12 + t * 0.5
                    tip = (gx + math.cos(ang) * 188, gy + math.sin(ang) * 188)
                    l_p = (gx + math.cos(ang - 0.18) * 112, gy + math.sin(ang - 0.18) * 112)
                    r_p = (gx + math.cos(ang + 0.18) * 112, gy + math.sin(ang + 0.18) * 112)
                    pygame.draw.polygon(screen, c0, [(gx, gy), l_p, tip, r_p], 2)
                pygame.draw.circle(screen, c1, (gx, gy), 146, 3)
                if dt_c < 0.30:
                    pygame.draw.line(screen, c0, (gx, 0), (gx, SCREEN_HEIGHT), 12)
                    pygame.draw.line(screen, white, (gx, 0), (gx, SCREEN_HEIGHT), 4)
            elif style == "blood":
                # Vầng huyết nguyệt lưỡi liềm & gai kiếm đỏ thẫm sau chữ
                pygame.draw.circle(screen, c0, (gx, gy), 152, 4)
                pygame.draw.circle(screen, c1, (gx + 18, gy - 12), 132, 3)
                for k in range(8):
                    ang = k * math.pi / 4 - t * 1.3
                    ca, sa = math.cos(ang), math.sin(ang)
                    nx, ny = -sa * 12, ca * 12
                    pygame.draw.polygon(
                        screen,
                        c0,
                        [(gx + ca * 110 + nx, gy + sa * 110 + ny), (gx + ca * 198, gy + sa * 198), (gx + ca * 110 - nx, gy + sa * 110 - ny)],
                        2,
                    )
            elif style == "galaxy":
                # Hố đen tinh vân 3 vòng nghiêng + tia sét hư không sau chữ
                for rx, ry, col_e in ((176, 74, c0), (144, 152, c1), (92, 186, c2)):
                    pygame.draw.ellipse(screen, col_e, (gx - rx, gy - ry, rx * 2, ry * 2), 3)
                UltimateCutscenePlayer._draw_intro_lightning(screen, gx - 115, gy - 210, gx + 115, gy + 210, c0, 3, rng, jitter=30.0, segments=8)
            else:
                # Cửu Cung Vạn Kiếm: 6 lưỡi phi kiếm vàng-ngọc phóng tỏa sau từng chữ
                for k in range(6):
                    ang = k * math.pi / 3 + t * 0.9
                    ca, sa = math.cos(ang), math.sin(ang)
                    nx, ny = -sa * 8, ca * 8
                    tip = (gx + ca * 204, gy + sa * 204)
                    base = (gx + ca * 74, gy + sa * 74)
                    pygame.draw.polygon(screen, c0, [(base[0] + nx, base[1] + ny), tip, (base[0] - nx, base[1] - ny)])
                    pygame.draw.line(screen, white, base, tip, 2)
        else:
            # Lớp tiền cảnh: điểm nhấn mảnh quanh rìa chữ để chữ luôn cực rõ
            if style == "taiji":
                for side in (-1, 1):
                    ang = t * 3.0 + idx + (0.0 if side > 0 else math.pi)
                    px, py = int(gx + math.cos(ang) * 116), int(gy + math.sin(ang) * 182)
                    pygame.draw.circle(screen, c0 if side > 0 else (18, 16, 30), (px, py), 12)
                    pygame.draw.circle(screen, c1, (px, py), 12, 2)
            elif style == "phoenix":
                UltimateCutscenePlayer._draw_intro_lightning(screen, gx - 108, gy + 185, gx + 108, gy - 195, c1, 3, rng, jitter=22.0, segments=7)
            elif style == "frost":
                for k in range(3):
                    ang = t * 2.2 + idx + k * math.tau / 3
                    px, py = int(gx + math.cos(ang) * 118), int(gy + math.sin(ang) * 184)
                    dia = [(px, py - 14), (px + 9, py), (px, py + 14), (px - 9, py)]
                    pygame.draw.polygon(screen, c1, dia)
                    pygame.draw.polygon(screen, white, dia, 1)
            elif style == "tiger":
                # Nhát chém bạo kích lóe qua cạnh chữ
                pygame.draw.line(screen, white, (gx - 120, gy + 150), (gx + 120, gy - 150), 3)
            elif style == "blood":
                pygame.draw.arc(screen, c0, (gx - 125, gy - 190, 250, 380), t * 3.0, t * 3.0 + 1.9, 5)
                pygame.draw.arc(screen, c2, (gx - 115, gy - 180, 230, 360), t * 3.0 + math.pi, t * 3.0 + math.pi + 1.8, 3)
            elif style == "galaxy":
                UltimateCutscenePlayer._draw_intro_lightning(screen, gx + 105, gy - 185, gx - 105, gy + 185, c1, 2, rng, jitter=26.0, segments=7)
            elif style == "nine_palaces":
                # 2 thanh kiếm quang lướt ngang viền chữ
                ang = t * 4.0 + idx * 1.1
                px, py = gx + math.cos(ang) * 115, gy + math.sin(ang) * 178
                tx, ty = -math.sin(ang), math.cos(ang)
                pygame.draw.line(screen, c0, (px - tx * 32, py - ty * 32), (px + tx * 34, py + ty * 34), 5)
                pygame.draw.line(screen, white, (px - tx * 24, py - ty * 24), (px + tx * 34, py + ty * 34), 2)

    def draw(self, screen: pygame.Surface, solid_black: bool = False) -> None:
        if not self.active or self.combo is None:
            return
        cid = self.combo.combo_id
        style = self.combo.floor_style or "taiji"
        palette = self.combo.hanzi_palette
        glyphs = self._get_glyphs(self.combo)
        chars = [c for c in self.combo.hanzi_title if c.strip()]
        timings = self.combo.hanzi_timings

        p_total = min(1.0, max(0.0, self.elapsed / max(0.1, self.duration)))
        fade_in = 1.0 if solid_black else min(1.0, self.elapsed / 0.14)
        fade_out = 1.0 if p_total < 0.84 else max(0.0, (1.0 - p_total) / 0.16)
        fade = fade_in * fade_out

        if solid_black:
            # Màn đen tuyền giống hệt màn mở đầu chiêu ẩn Nhất Kiếm Đoạt Thiên Địa
            screen.fill((3, 4, 7))
        else:
            if fade <= 0.02:
                return
            if self._veil is None or self._veil.get_size() != screen.get_size():
                self._veil = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            self._veil.fill((6, 8, 14, int(172 * fade)))
            screen.blit(self._veil, (0, 0))
        if fade <= 0.02:
            return

        start_x, step_x, cy = self._layout(len(chars))
        rng = random.Random(f"fban_{cid}_{int(self.elapsed * 18.0)}")

        latest_x = start_x
        active_count = 0
        for idx in range(len(chars)):
            t_on = timings[idx] if idx < len(timings) else 0.14 + idx * 0.16
            if self.elapsed >= t_on:
                active_count = idx + 1
                dt_c = self.elapsed - t_on
                seg_p = min(1.0, dt_c / 0.15)
                prev_x = start_x if idx == 0 else start_x + (idx - 1) * step_x
                target_x = start_x + idx * step_x
                latest_x = int(prev_x + (target_x - prev_x) * seg_p)

        if active_count > 0:
            left_x = max(18, start_x - 118)
            right_x = min(SCREEN_WIDTH - 18, latest_x + 118)
            self._draw_style_backdrop_and_frames(screen, style, left_x, right_x, palette, fade, rng)

        revealed_centers: list[tuple[int, int, tuple[int, int, int]]] = []
        for idx, glyph in enumerate(glyphs):
            t_on = timings[idx] if idx < len(timings) else 0.14 + idx * 0.16
            if self.elapsed < t_on:
                continue
            dt_c = self.elapsed - t_on
            gx = start_x + idx * step_x
            gy = cy
            aura_col = palette[idx % len(palette)]
            revealed_centers.append((gx, gy, aura_col))

            if dt_c < 0.16:
                u = dt_c / 0.16
                ease = 1.0 - (1.0 - u) ** 3
                scale = 1.34 - 0.34 * ease
                c_alpha = int(255 * min(1.0, u * 1.45) * fade)
                ring_r = int(95 + u * 215)
                pygame.draw.circle(screen, self._scale_col(aura_col, fade), (gx, gy), ring_r, max(2, int(7 * (1.0 - u))))
            else:
                scale = 1.0 + math.sin((dt_c * 6.0) + idx * 0.8) * 0.018
                c_alpha = int(255 * fade)

            gkey = (cid, idx % len(palette))
            aura_base = self._glow_cache.get(gkey)
            if aura_base is None:
                aura_base = _make_glow_disc(235, aura_col, max_alpha=88)
                self._glow_cache[gkey] = aura_base
            aura_base.set_alpha(int(210 * fade))
            screen.blit(aura_base, aura_base.get_rect(center=(gx, gy)))

            self._draw_style_char_fx(screen, style, gx, gy, idx, dt_c, palette, fade, rng, layer="back")

            if abs(scale - 1.0) > 0.015:
                sw = max(16, int(glyph.get_width() * scale))
                sh = max(16, int(glyph.get_height() * scale))
                draw_surf = pygame.transform.smoothscale(glyph, (sw, sh))
            else:
                draw_surf = glyph
            draw_surf.set_alpha(max(0, min(255, c_alpha)))
            screen.blit(draw_surf, draw_surf.get_rect(center=(gx, gy)))

            self._draw_style_char_fx(screen, style, gx, gy, idx, dt_c, palette, fade, rng, layer="front")

        # Đường liên kết tinh quang / hỏa diễm / băng mạch giữa các chữ đã hiện
        for (xa, ya, cola), (xb, yb, _colb) in zip(revealed_centers, revealed_centers[1:]):
            lc = self._scale_col(cola, fade)
            if style == "big_dipper":
                pygame.draw.line(screen, lc, (xa + 48, ya - 78), (xb - 48, yb + 78), 4)
                pygame.draw.line(screen, self._scale_col((255, 250, 232), fade), (xa + 48, ya - 78), (xb - 48, yb + 78), 2)
            elif style in ("phoenix", "galaxy", "taiji"):
                UltimateCutscenePlayer._draw_intro_lightning(screen, xa + 64, ya - 92, xb - 64, yb + 92, lc, 3, rng, jitter=26.0, segments=6)
            elif style in ("dragon", "vajra", "nine_palaces"):
                mid_x = (xa + xb) // 2
                mid_y = (ya + yb) // 2 + int(math.sin(self.elapsed * 7.0 + xa) * 44)
                pygame.draw.lines(screen, lc, False, [(xa + 54, ya), (mid_x, mid_y), (xb - 54, yb)], 4)
                pygame.draw.lines(screen, self._scale_col(palette[1], fade), False, [(xa + 54, ya), (mid_x, mid_y), (xb - 54, yb)], 2)
            else:
                pygame.draw.line(screen, lc, (xa + 56, ya - 50), (xb - 56, yb + 50), 3)

        # Hạt linh khí bay lấp lánh (dùng SRCALPHA để không bao giờ xuất hiện chấm tối khi mờ dần)
        for sp in self._sparks:
            sa = max(0.0, min(1.0, sp["life"] / sp["max_life"])) * fade
            if sa <= 0.08:
                continue
            r_sp = sp["size"]
            sp_surf = pygame.Surface((r_sp * 4, r_sp * 4), pygame.SRCALPHA)
            pygame.draw.circle(sp_surf, (*sp["col"], int(235 * sa)), (r_sp * 2, r_sp * 2), r_sp)
            if r_sp >= 3:
                pygame.draw.circle(sp_surf, (255, 252, 240, int(200 * sa)), (r_sp * 2, r_sp * 2), max(1, r_sp // 2))
            screen.blit(sp_surf, (int(sp["x"]) - r_sp * 2, int(sp["y"]) - r_sp * 2))

        # Thanh tên tiếng Việt tinh tế phía dưới dải chữ Hán
        fonts = self._get_fonts()
        sub_txt = fonts.h2.render(self.combo.title, True, self._scale_col(palette[0], fade))
        sub_sh = fonts.h2.render(self.combo.title, True, (10, 10, 14))
        sub_rect = sub_txt.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 92))
        screen.blit(sub_sh, (sub_rect.x + 2, sub_rect.y + 2))
        screen.blit(sub_txt, sub_rect)
        if solid_black:
            hint = fonts.tiny.render("Nhấn [Space] hoặc Click để bỏ qua", True, TEXT_MUTED)
            screen.blit(hint, (SCREEN_WIDTH - hint.get_width() - 18, SCREEN_HEIGHT - 24))

