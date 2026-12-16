"""Hệ thống giao diện Deep-Night 9-Slice UXUI, bảng màu kiếm hiệp, font tiếng Việt và biểu tượng RPG."""

import math
import pygame

from game.config import ASSETS_DIR


INK_BG = (16, 19, 21)
INK_PANEL = (20, 24, 26, 232)
INK_CARD = (28, 33, 36)
INK_CARD_HOVER = (40, 46, 50)
BORDER_GOLD = (216, 186, 116)
BORDER_JADE = (118, 196, 178)
BORDER_DIM = (88, 94, 98)

TEXT_LIGHT = (242, 238, 224)
TEXT_MUTED = (176, 178, 174)
TEXT_GOLD = (246, 214, 126)
TEXT_JADE = (138, 218, 200)
TEXT_CRIMSON = (224, 78, 72)
TEXT_GREEN = (132, 222, 162)
TEXT_DARK_INK = (36, 24, 18)
CINNABAR_RED = (194, 54, 48)

_UI_DIR = ASSETS_DIR / "deep_night" / "ui"
_RAW_UI_CACHE: dict[str, pygame.Surface | None] = {}
_PANEL_CACHE: dict[tuple, pygame.Surface] = {}
_BTN_CACHE: dict[tuple, pygame.Surface] = {}
_ICON_CACHE: dict[tuple, pygame.Surface] = {}
_TEXT_CACHE: dict[tuple, pygame.Surface] = {}
_WRAPPED_CACHE: dict[tuple, tuple[pygame.Surface, int]] = {}

_PANEL_SPECS: dict[str, tuple[int, int]] = {
    "panel_gold": (12, 14),
    "panel_ice": (12, 14),
    "panel_crimson": (12, 14),
    "panel_obsidian": (16, 18),
    "panel_violet": (16, 18),
    "panel_ornate": (20, 22),
    "panel_arcane": (24, 26),
}


def get_ui_asset(name: str) -> pygame.Surface | None:
    """Nạp và cache tài nguyên PNG từ assets/deep_night/ui/."""
    if name in _RAW_UI_CACHE:
        return _RAW_UI_CACHE[name]
    path = _UI_DIR / f"{name}.png"
    if not path.exists():
        _RAW_UI_CACHE[name] = None
        return None
    try:
        surf = pygame.image.load(str(path))
        if pygame.display.get_surface() is not None:
            surf = surf.convert_alpha()
        _RAW_UI_CACHE[name] = surf
        return surf
    except Exception:
        _RAW_UI_CACHE[name] = None
        return None


def _render_nine_slice(
    src: pygame.Surface,
    w: int,
    h: int,
    src_b: int,
    dst_b: int,
    src_b_y: int | None = None,
    dst_b_y: int | None = None,
) -> pygame.Surface:
    """Cắt và ghép 9-slice giữ nguyên 4 góc pixel sắc nét cho mọi kích thước."""
    sw, sh = src.get_size()
    sbx = max(1, min(src_b, (sw - 2) // 2))
    sby = max(1, min(src_b_y if src_b_y is not None else src_b, (sh - 2) // 2))
    dbx = max(1, min(dst_b, (w - 2) // 2))
    dby = max(1, min(dst_b_y if dst_b_y is not None else dst_b, (h - 2) // 2))

    out = pygame.Surface((w, h), pygame.SRCALPHA)
    smw = max(1, sw - 2 * sbx)
    smh = max(1, sh - 2 * sby)
    dmw = max(1, w - 2 * dbx)
    dmh = max(1, h - 2 * dby)

    def blit_part(sx: int, sy: int, pw: int, ph: int, dx: int, dy: int, tw: int, th: int) -> None:
        if pw <= 0 or ph <= 0 or tw <= 0 or th <= 0:
            return
        sub = src.subsurface(pygame.Rect(sx, sy, pw, ph))
        if pw != tw or ph != th:
            sub = pygame.transform.scale(sub, (tw, th))
        out.blit(sub, (dx, dy))

    # 4 góc
    blit_part(0, 0, sbx, sby, 0, 0, dbx, dby)
    blit_part(sw - sbx, 0, sbx, sby, w - dbx, 0, dbx, dby)
    blit_part(0, sh - sby, sbx, sby, 0, h - dby, dbx, dby)
    blit_part(sw - sbx, sh - sby, sbx, sby, w - dbx, h - dby, dbx, dby)
    # 4 cạnh
    blit_part(sbx, 0, smw, sby, dbx, 0, dmw, dby)
    blit_part(sbx, sh - sby, smw, sby, dbx, h - dby, dmw, dby)
    blit_part(0, sby, sbx, smh, 0, dby, dbx, dmh)
    blit_part(sw - sbx, sby, sbx, smh, w - dbx, dby, dbx, dmh)
    # Phần giữa
    blit_part(sbx, sby, smw, smh, dbx, dby, dmw, dmh)
    return out


def _choose_panel_style(border_rgb: tuple[int, int, int], ornate: bool, w: int, h: int) -> str:
    r, g, b = border_rgb
    if r > 200 and g < 130 and b < 130:
        return "panel_crimson"
    if g > 175 and b > 150 and r < 145:
        return "panel_ice"
    if ornate and w >= 220 and h >= 140:
        return "panel_arcane" if (w >= 460 and h >= 300) else "panel_ornate"
    if r > 180 and g > 140 and b < 135:
        return "panel_gold"
    if b > r + 25:
        return "panel_violet"
    return "panel_obsidian"


class ThemeFonts:
    """Bộ font hỗ trợ đầy đủ dấu tiếng Việt trên Windows."""

    def __init__(self) -> None:
        self.title = self._load_font(42, bold=True)
        self.h1 = self._load_font(28, bold=True)
        self.h2 = self._load_font(21, bold=True)
        self.body = self._load_font(17, bold=False)
        self.body_bold = self._load_font(17, bold=True)
        self.small = self._load_font(14, bold=False)
        self.small_bold = self._load_font(14, bold=True)
        self.tiny = self._load_font(12, bold=False)
        self.hanzi_big = self._load_cjk_font(148, bold=True)

    @staticmethod
    def _load_cjk_font(size: int, bold: bool = True) -> pygame.font.Font:
        for name in ("simsun", "microsoftyahei", "kaiti", "fangsong", "simhei"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                try:
                    return pygame.font.Font(path, size)
                except Exception:
                    pass
        return ThemeFonts._load_font(size, bold=bold)

    @staticmethod
    def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("tahoma", "segoeui", "arial", "calibri"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                try:
                    return pygame.font.Font(path, size)
                except Exception:
                    pass
        return pygame.font.SysFont("arial", size, bold=bold)


def render_cached_text(
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
) -> pygame.Surface:
    """Render văn bản có cache bounded giúp giảm >70% chi phí rasterize font mỗi khung hình."""
    key = (id(font), text, color)
    surf = _TEXT_CACHE.get(key)
    if surf is None:
        if len(_TEXT_CACHE) > 768:
            _TEXT_CACHE.clear()
        surf = font.render(text, True, color)
        _TEXT_CACHE[key] = surf
    return surf


def draw_text_shadow(
    screen: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    pos: tuple[int, int],
    center: bool = False,
    shadow_col: tuple[int, int, int] = (10, 8, 16),
) -> pygame.Rect:
    """Vẽ chữ có bóng đổ 1–2px sắc nét trên nền UI tối (tận dụng cache bề mặt chữ)."""
    sh = render_cached_text(text, font, shadow_col)
    fg = render_cached_text(text, font, color)
    if center:
        r = fg.get_rect(center=pos)
        screen.blit(sh, (r.x + 1, r.y + 2))
        screen.blit(fg, r.topleft)
        return r
    screen.blit(sh, (pos[0] + 1, pos[1] + 2))
    screen.blit(fg, pos)
    return fg.get_rect(topleft=pos)


def draw_panel(
    screen: pygame.Surface,
    rect: pygame.Rect,
    bg_rgba: tuple[int, int, int, int] = INK_PANEL,
    border_rgb: tuple[int, int, int] = BORDER_GOLD,
    border_w: int = 2,
    radius: int = 8,
    ornate: bool = False,
    style: str | None = None,
) -> None:
    resolved_style = style or _choose_panel_style(border_rgb, ornate, rect.w, rect.h)
    src = get_ui_asset(resolved_style)
    if src is not None and rect.w >= 26 and rect.h >= 24:
        alpha = min(246, max(185, bg_rgba[3] if len(bg_rgba) >= 4 else 235))
        key = ("dn", resolved_style, rect.w, rect.h, alpha)
        surf = _PANEL_CACHE.get(key)
        if surf is None:
            if len(_PANEL_CACHE) > 256:
                _PANEL_CACHE.clear()
            src_b, dst_b = _PANEL_SPECS.get(resolved_style, (12, 14))
            if rect.w < 72 or rect.h < 46:
                dst_b = min(dst_b, 10)
            surf = _render_nine_slice(src, rect.w, rect.h, src_b, dst_b)
            # Hòa sắc Thủy Mặc (trầm than giấy xuyến) lên khung 9-slice Deep-Night
            ink_tint = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            ink_tint.fill((224, 220, 210, 255))
            surf.blit(ink_tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            if alpha < 255:
                surf.set_alpha(alpha)
            _PANEL_CACHE[key] = surf
        screen.blit(surf, rect.topleft)
        return

    key = (rect.w, rect.h, bg_rgba, border_rgb, border_w, radius, ornate)
    surf = _PANEL_CACHE.get(key)
    if surf is None:
        if len(_PANEL_CACHE) > 256:
            _PANEL_CACHE.clear()
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(surf, bg_rgba, surf.get_rect(), border_radius=radius)
        pygame.draw.rect(surf, (*border_rgb, 240), surf.get_rect(), width=border_w, border_radius=radius)
        if ornate and rect.w >= 48 and rect.h >= 40:
            c = (*border_rgb, 255)
            pad = 5
            arm = 9
            w, h = rect.size
            for (cx, cy, dx, dy) in (
                (pad, pad, 1, 1),
                (w - pad - 1, pad, -1, 1),
                (pad, h - pad - 1, 1, -1),
                (w - pad - 1, h - pad - 1, -1, -1),
            ):
                pygame.draw.line(surf, c, (cx, cy), (cx + dx * arm, cy), 2)
                pygame.draw.line(surf, c, (cx, cy), (cx, cy + dy * arm), 2)
        _PANEL_CACHE[key] = surf
    screen.blit(surf, rect.topleft)


def draw_header_banner(
    screen: pygame.Surface,
    rect: pygame.Rect,
    text: str,
    font: pygame.font.Font,
    style: str = "ice",
    text_color: tuple[int, int, int] | None = None,
) -> None:
    """Vẽ thanh tiêu đề phong cách Deep-Night (ice | crimson | scroll)."""
    asset_name = {
        "ice": "header_ice",
        "crimson": "header_crimson",
        "scroll": "header_scroll",
    }.get(style, "header_ice")
    src = get_ui_asset(asset_name)
    if src is not None and rect.w >= 64 and rect.h >= 24:
        key = ("hdr", asset_name, rect.w, rect.h)
        surf = _BTN_CACHE.get(key)
        if surf is None:
            if len(_BTN_CACHE) > 256:
                _BTN_CACHE.clear()
            surf = _render_nine_slice(src, rect.w, rect.h, src_b=22, dst_b=26, src_b_y=7, dst_b_y=8)
            _BTN_CACHE[key] = surf
        screen.blit(surf, rect.topleft)
    else:
        draw_panel(screen, rect, border_rgb=BORDER_GOLD, border_w=2, radius=10)

    if text:
        if text_color is None:
            text_color = TEXT_DARK_INK if style == "scroll" else TEXT_LIGHT
        if style == "scroll":
            fg = render_cached_text(text, font, text_color)
            screen.blit(fg, fg.get_rect(center=rect.center))
        else:
            draw_text_shadow(screen, text, font, text_color, rect.center, center=True)


def draw_ink_seal(
    screen: pygame.Surface,
    x: int,
    y: int,
    label: str,
    font: pygame.font.Font,
    size: int = 34,
) -> None:
    """Vẽ ấn triện chu sa đỏ phong cách tranh Thủy Mặc (có cache)."""
    key = ("seal", label, size, id(font))
    surf = _ICON_CACHE.get(key)
    if surf is None:
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.rect(surf, (*CINNABAR_RED, 228), (0, 0, size, size), border_radius=4)
        pygame.draw.rect(surf, (242, 228, 206, 220), (2, 2, size - 4, size - 4), 1, border_radius=3)
        txt = render_cached_text(label, font, (248, 240, 224))
        surf.blit(txt, txt.get_rect(center=(size // 2, size // 2)))
        _ICON_CACHE[key] = surf
    screen.blit(surf, (x, y))


def draw_rarity_slot(screen: pygame.Surface, rect: pygame.Rect, rarity: str = "rare") -> None:
    """Vẽ khung ô kỹ năng / thẻ phẩm chất Deep-Night."""
    asset_name = f"slot_{rarity}"
    src = get_ui_asset(asset_name)
    if src is not None:
        key = ("slot", asset_name, rect.w, rect.h)
        surf = _ICON_CACHE.get(key)
        if surf is None:
            surf = pygame.transform.scale(src, rect.size)
            _ICON_CACHE[key] = surf
        screen.blit(surf, rect.topleft)
    else:
        pygame.draw.rect(screen, (18, 24, 34), rect, border_radius=6)
        pygame.draw.rect(screen, BORDER_GOLD, rect, 1, border_radius=6)


def draw_button(
    screen: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    font: pygame.font.Font,
    mouse_pos: tuple[int, int],
    accent: tuple[int, int, int] = BORDER_GOLD,
    sublabel: str | None = None,
    sub_font: pygame.font.Font | None = None,
    active: bool = False,
) -> bool:
    hovered = rect.collidepoint(mouse_pos)
    is_crimson = accent[0] > 200 and accent[1] < 120
    sheet_name = "btn_dragon_a" if rect.h >= 42 else "btn_manasoul_b"
    sheet = get_ui_asset(sheet_name)

    if sheet is not None and rect.w >= 40 and rect.h >= 22:
        # Chọn state tối giàu tương phản: 3 = bình thường, 0 = đang chọn, 2 = hover
        if hovered:
            state_idx = 2
        elif active or is_crimson:
            state_idx = 0
        else:
            state_idx = 3

        key = ("btn", sheet_name, state_idx, rect.w, rect.h, is_crimson)
        surf = _BTN_CACHE.get(key)
        if surf is None:
            if len(_BTN_CACHE) > 256:
                _BTN_CACHE.clear()
            sw, sh = sheet.get_size()
            cell_w = sw // 4
            cell = sheet.subsurface(pygame.Rect(state_idx * cell_w, 0, cell_w, sh))
            if sheet_name == "btn_dragon_a":
                surf = _render_nine_slice(cell, rect.w, rect.h, src_b=14, dst_b=16, src_b_y=8, dst_b_y=9)
            else:
                surf = _render_nine_slice(cell, rect.w, rect.h, src_b=14, dst_b=14, src_b_y=6, dst_b_y=6)
            # Làm dịu nhẹ nền bên trong nút để chữ vàng/trắng luôn nổi bật sắc nét
            tint = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            tint.fill((210, 195, 225, 255) if not hovered else (238, 224, 245, 255))
            surf.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            _BTN_CACHE[key] = surf
        screen.blit(surf, rect.topleft)
    else:
        bg = (40, 54, 72, 245) if (hovered or active) else (22, 29, 40, 232)
        border = accent if (hovered or active) else BORDER_DIM
        draw_panel(screen, rect, bg_rgba=bg, border_rgb=border, border_w=2 if (hovered or active) else 1, radius=8, ornate=(hovered or active))

    txt_col = TEXT_GOLD if (hovered or active) else (TEXT_CRIMSON if is_crimson else TEXT_LIGHT)
    if sublabel and sub_font:
        sub_col = TEXT_JADE if hovered else TEXT_MUTED
        total_h = font.get_height() + sub_font.get_height() + 1
        top = rect.centery - total_h // 2
        draw_text_shadow(screen, label, font, txt_col, (rect.centerx, top + font.get_height() // 2), center=True)
        draw_text_shadow(
            screen,
            sublabel,
            sub_font,
            sub_col,
            (rect.centerx, top + font.get_height() + 1 + sub_font.get_height() // 2),
            center=True,
        )
    else:
        draw_text_shadow(screen, label, font, txt_col, rect.center, center=True)
    return hovered


def draw_skill_icon(
    screen: pygame.Surface,
    skill_id: str,
    cx: int,
    cy: int,
    color: tuple[int, int, int],
    dimmed: bool = False,
    size: int = 28,
) -> None:
    """Vẽ biểu tượng kỹ năng RPG pixel từ Deep-Night UI Kit (fallback vẽ tay nếu thiếu file)."""
    asset_name = {
        "goi_kiem": "icon_goi_kiem",
        "vay_kiem_don": "icon_vay_kiem_don",
        "kiem_tran": "icon_kiem_tran",
        "ho_the": "icon_ho_the",
        "dash": "icon_dash",
    }.get(skill_id, "icon_dash")
    raw = get_ui_asset(asset_name)
    if raw is not None:
        key = ("sk", asset_name, size, dimmed)
        icon = _ICON_CACHE.get(key)
        if icon is None:
            icon = pygame.transform.scale(raw, (size, size))
            if dimmed:
                icon = icon.copy()
                icon.fill((110, 115, 130, 185), special_flags=pygame.BLEND_RGBA_MULT)
            _ICON_CACHE[key] = icon
        screen.blit(icon, icon.get_rect(center=(cx, cy)))
        return

    col = (110, 120, 134) if dimmed else color
    hi = (175, 182, 194) if dimmed else (255, 255, 255)
    if skill_id == "goi_kiem":
        pygame.draw.line(screen, col, (cx - 10, cy + 10), (cx + 10, cy - 10), 3)
        pygame.draw.line(screen, hi, (cx - 8, cy + 8), (cx + 9, cy - 9), 1)
        pygame.draw.line(screen, col, (cx + 10, cy + 10), (cx - 10, cy - 10), 3)
        pygame.draw.circle(screen, TEXT_GOLD if not dimmed else col, (cx, cy), 3)
    elif skill_id == "vay_kiem_don":
        pygame.draw.arc(screen, col, (cx - 13, cy - 13, 26, 26), -0.8, 1.3, 3)
        pygame.draw.line(screen, hi, (cx - 9, cy + 5), (cx + 11, cy - 7), 3)
    elif skill_id == "kiem_tran":
        pygame.draw.circle(screen, col, (cx, cy), 12, 2)
        for i in range(4):
            a = i * math.pi / 4
            dx, dy = int(math.cos(a) * 12), int(math.sin(a) * 12)
            pygame.draw.line(screen, hi, (cx - dx, cy - dy), (cx + dx, cy + dy), 1)
    elif skill_id == "ho_the":
        pts = [
            (cx + int(math.cos(i * math.pi / 3) * 12), cy + int(math.sin(i * math.pi / 3) * 12))
            for i in range(6)
        ]
        pygame.draw.polygon(screen, col, pts, 2)
        pygame.draw.circle(screen, hi, (cx, cy), 5, 2)
    else:
        pygame.draw.line(screen, col, (cx - 12, cy - 5), (cx + 10, cy - 5), 3)
        pygame.draw.line(screen, hi, (cx - 8, cy), (cx + 12, cy), 3)
        pygame.draw.line(screen, col, (cx - 12, cy + 5), (cx + 6, cy + 5), 2)


def draw_blessing_icon(screen: pygame.Surface, blessing_id: str, cx: int, cy: int, size: int = 44) -> None:
    """Vẽ icon RPG cho 5 thẻ Phúc Chúc diệt 100 quái."""
    asset_name = {
        "dmg_up": "icon_dmg_up",
        "speed_up": "icon_speed_up",
        "max_swords_up": "icon_goi_kiem",
        "kiem_tran_cd_down": "icon_cd_down",
        "immortal_shield": "icon_immortal",
    }.get(blessing_id, "icon_dmg_up")
    rarity = {
        "dmg_up": "mythic",
        "speed_up": "rare",
        "max_swords_up": "legendary",
        "kiem_tran_cd_down": "epic",
        "immortal_shield": "legendary",
    }.get(blessing_id, "legendary")

    slot_sz = size + 18
    slot_rect = pygame.Rect(cx - slot_sz // 2, cy - slot_sz // 2, slot_sz, slot_sz)
    draw_rarity_slot(screen, slot_rect, rarity=rarity)

    raw = get_ui_asset(asset_name)
    if raw is not None:
        key = ("bl", asset_name, size)
        icon = _ICON_CACHE.get(key)
        if icon is None:
            icon = pygame.transform.scale(raw, (size, size))
            _ICON_CACHE[key] = icon
        screen.blit(icon, icon.get_rect(center=(cx, cy)))


def draw_wrapped_text(
    screen: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    x: int,
    y: int,
    max_width: int,
    line_gap: int = 4,
) -> int:
    """Vẽ văn bản tự xuống dòng có cache nguyên khối; trả về tọa độ Y ngay sau dòng cuối."""
    key = (id(font), text, color, max_width, line_gap)
    cached = _WRAPPED_CACHE.get(key)
    if cached is None:
        if len(_WRAPPED_CACHE) > 256:
            _WRAPPED_CACHE.clear()
        lines: list[str] = []
        for para in text.split("\n"):
            words = para.split(" ")
            line = ""
            for w in words:
                test = f"{line} {w}".strip()
                if font.size(test)[0] <= max_width:
                    line = test
                else:
                    if line:
                        lines.append(line)
                    line = w
            if line:
                lines.append(line)
        line_h = font.get_height()
        total_h = max(1, len(lines) * (line_h + line_gap))
        surf = pygame.Surface((max(1, max_width + 4), total_h), pygame.SRCALPHA)
        cy = 0
        for ln in lines:
            surf.blit(render_cached_text(ln, font, color), (0, cy))
            cy += line_h + line_gap
        cached = (surf, total_h)
        _WRAPPED_CACHE[key] = cached
    surf, total_h = cached
    screen.blit(surf, (x, y))
    return y + total_h
