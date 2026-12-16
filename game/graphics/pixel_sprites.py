"""Bộ sinh Sprite 2D Pixel Art Kiếm Hiệp (Nhân vật, Tam Kiếm, Quái vật, 4 Đại Boss)."""

from pathlib import Path
import numpy as np
from PIL import Image
import pygame

from game.config import ASSETS_DIR


def _grid_to_surface(
    rows: list[str],
    palette: dict[str, tuple[int, int, int, int]],
    scale: int = 3,
    outline_color: tuple[int, int, int, int] = (18, 16, 22, 255),
) -> pygame.Surface:
    """Chuyển bản vẽ ASCII pixel thành Pygame Surface có viền 1px sắc nét."""
    h = len(rows)
    w = max(len(r) for r in rows)
    arr = np.zeros((h + 2, w + 2, 4), dtype=np.uint8)

    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in palette:
                arr[y + 1, x + 1] = palette[ch]

    # Tạo viền pixel 1px xung quanh vùng không trong suốt
    if outline_color[3] > 0:
        alpha_mask = arr[:, :, 3] > 0
        padded = np.pad(alpha_mask, 1, mode="constant", constant_values=False)
        neighbor = (
            padded[:-2, 1:-1]
            | padded[2:, 1:-1]
            | padded[1:-1, :-2]
            | padded[1:-1, 2:]
        )
        outline_mask = neighbor & (~alpha_mask)
        arr[outline_mask] = outline_color

    surf = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    pygame.surfarray.pixels3d(surf)[:] = arr[:, :, :3].swapaxes(0, 1)
    pygame.surfarray.pixels_alpha(surf)[:] = arr[:, :, 3].swapaxes(0, 1)
    return pygame.transform.scale(surf, ((w + 2) * scale, (h + 2) * scale))


def _flip_x(surf: pygame.Surface) -> pygame.Surface:
    return pygame.transform.flip(surf, True, False)


# --- Kiếm Khách (Player 16x18 -> 54x60px ở scale=3) ---
_PLAYER_PALETTE = {
    "H": (28, 30, 42, 255),      # Tóc đen ánh lam
    "B": (70, 210, 220, 255),    # Băng trán ngọc bích
    "S": (244, 214, 184, 255),   # Da mặt
    "E": (22, 24, 34, 255),      # Mắt
    "W": (232, 238, 244, 255),   # Áo bào trắng
    "C": (182, 204, 220, 255),   # Bóng áo lam nhạt
    "R": (46, 128, 152, 255),    # Thắt lưng / cổ áo thanh lam
    "G": (240, 196, 86, 255),    # Khóa đai vàng
    "P": (36, 44, 58, 255),      # Quần & ủng
}

_PLAYER_FRAMES_RAW = [
    [
        "......HHHH......",
        ".....HHHHHH.....",
        "....HBBBBBBH....",
        "....HSSSSSSH....",
        "....HSESSESH....",
        ".....SSSSSS.....",
        "....RRWWWRR.....",
        "...CWWWWWWWWC...",
        "..CCWWWGWWWWCC..",
        "..C.WWWRRWWW.C..",
        "....WWWWWWWW....",
        "....CWWWWWWC....",
        "....CCWWWWCC....",
        ".....PP..PP.....",
        ".....PP..PP.....",
        "....PPP..PPP....",
    ],
    [
        "................",
        "......HHHH......",
        ".....HHHHHH.....",
        "....HBBBBBBH....",
        "....HSSSSSSH....",
        "....HSESSESH....",
        ".....SSSSSS.....",
        "....RRWWWRR.....",
        "...CWWWWWWWWC...",
        "..CCWWWGWWWWCC..",
        "..C.WWWRRWWW.C..",
        "....WWWWWWWW....",
        "....CWWWWWWC....",
        "....PP....PP....",
        "...PPP....PP....",
        "..........PPP...",
    ],
    [
        "......HHHH......",
        ".....HHHHHH.....",
        "....HBBBBBBH....",
        "....HSSSSSSH....",
        "....HSESSESH....",
        ".....SSSSSS.....",
        "....RRWWWRR.....",
        "...CWWWWWWWWC...",
        "..CCWWWGWWWWCC..",
        "..C.WWWRRWWW.C..",
        "....WWWWWWWW....",
        "....CWWWWWWC....",
        "....CCWWWWCC....",
        ".....PP..PP.....",
        ".....PP..PP.....",
        "....PPP..PPP....",
    ],
    [
        "................",
        "......HHHH......",
        ".....HHHHHH.....",
        "....HBBBBBBH....",
        "....HSSSSSSH....",
        "....HSESSESH....",
        ".....SSSSSS.....",
        "....RRWWWRR.....",
        "...CWWWWWWWWC...",
        "..CCWWWGWWWWCC..",
        "..C.WWWRRWWW.C..",
        "....WWWWWWWW....",
        "....CWWWWWWC....",
        "....PP....PP....",
        "....PP....PPP...",
        "...PPP..........",
    ],
]


def _make_sword_sprite(
    blade_light: tuple[int, int, int],
    blade_mid: tuple[int, int, int],
    guard_rgb: tuple[int, int, int],
    gem_rgb: tuple[int, int, int],
    scale: int = 3,
) -> pygame.Surface:
    """Sinh phi kiếm chỉ về hướng phải (0 độ) để xoay mượt theo góc bay."""
    rows = [
        "........G............",
        ".......GG............",
        "..HHHGGGGLLLLLLLLLL..",
        "..HHMMGGMMMMMMMMMMML.",
        "..HHHGGGGLLLLLLLLLL..",
        ".......GG............",
        "........G............",
    ]
    pal = {
        "L": (*blade_light, 255),
        "M": (*blade_mid, 255),
        "G": (*guard_rgb, 255),
        "H": (*gem_rgb, 255),
    }
    return _grid_to_surface(rows, pal, scale=scale, outline_color=(16, 20, 28, 255))


# --- Quái vật ---
_MONSTER_SPECS = {
    "dummy": {
        "scale": 3,
        "pal": {
            "W": (168, 118, 72, 255),
            "D": (118, 76, 44, 255),
            "R": (196, 62, 58, 255),
            "B": (228, 186, 120, 255),
        },
        "frames": [
            [
                "......WWWW......",
                ".....WBBBBW.....",
                ".....WWWWWW.....",
                "......DDDD......",
                "..WWWWWWWWWWWW..",
                "..DDDDWWWWDDDD..",
                ".....WRRRRW.....",
                ".....WWWWWW.....",
                ".....DDDDDD.....",
                "......WWWW......",
                "......DDDD......",
                "......DDDD......",
                "....BBBBBBBB....",
            ],
            [
                "......WWWW......",
                ".....WBBBBW.....",
                ".....WWWWWW.....",
                "......DDDD......",
                "..WWWWWWWWWWWW..",
                "..DDDDWWWWDDDD..",
                ".....WRRRRW.....",
                ".....WWWWWW.....",
                ".....DDDDDD.....",
                "......WWWW......",
                "......DDDD......",
                "......DDDD......",
                "....BBBBBBBB....",
            ],
        ],
    },
    "bandit": {
        "scale": 3,
        "pal": {
            "H": (44, 34, 32, 255),
            "R": (182, 54, 48, 255),
            "S": (222, 182, 146, 255),
            "C": (82, 68, 56, 255),
            "D": (52, 42, 36, 255),
            "B": (196, 204, 214, 255),
        },
        "frames": [
            [
                ".....HHHHHH.....",
                "....HRRRRRRH....",
                "....HSSSSSSH....",
                "....HSHSSHSH....",
                ".....SSSSSS.....",
                "....CCCCCCCC....",
                "...CCCDDDDCCCB..",
                "...CC.CCCC.CCBB.",
                "......CCCC..BB..",
                ".....CC..CC.....",
                ".....DD..DD.....",
                "....DDD..DDD....",
            ],
            [
                "................",
                ".....HHHHHH.....",
                "....HRRRRRRH....",
                "....HSSSSSSH....",
                "....HSHSSHSH....",
                ".....SSSSSS.....",
                "....CCCCCCCC....",
                "...CCCDDDDCCCB..",
                "...CC.CCCC.CCBB.",
                "......CCCC..BB..",
                "....CC....CC....",
                "...DDD....DDD...",
            ],
        ],
    },
    "wolf": {
        "scale": 3,
        "pal": {
            "F": (106, 114, 132, 255),
            "D": (66, 72, 86, 255),
            "L": (166, 174, 192, 255),
            "E": (255, 92, 74, 255),
        },
        "frames": [
            [
                "..........FF..FF.",
                ".........FFFFFFF.",
                "..FF....FFFFEFFF.",
                ".FFFF..FFFFFFFFL.",
                "FFFFFFFFFFFFF....",
                ".DDDDFFFFFFFD....",
                "..FF....FF..FF...",
                "..FF....FF..FF...",
                ".DD........DD....",
            ],
            [
                "..........FF..FF.",
                ".........FFFFFFF.",
                "..FF....FFFFEFFF.",
                ".FFFF..FFFFFFFFL.",
                "FFFFFFFFFFFFF....",
                ".DDDDFFFFFFFD....",
                ".FF......FF...FF.",
                ".DD......DD...DD.",
                ".................",
            ],
        ],
    },
    "cultist": {
        "scale": 3,
        "pal": {
            "P": (96, 52, 138, 255),
            "D": (54, 28, 84, 255),
            "G": (212, 168, 76, 255),
            "E": (235, 110, 255, 255),
            "S": (182, 172, 188, 255),
        },
        "frames": [
            [
                "......PPPP......",
                ".....PPPPPP.....",
                "....PPDDDDPP....",
                "....PDEEEEDP....",
                ".....DSSSSSD....",
                "....PPPPPPPP....",
                "...PPPGDDGPPP...",
                "...PP.PPPP.PP...",
                ".....PPPPPP.....",
                "....PPDDDDPP....",
                "....DD....DD....",
            ],
            [
                "................",
                "......PPPP......",
                ".....PPPPPP.....",
                "....PPDDDDPP....",
                "....PDEEEEDP....",
                ".....DSSSSSD....",
                "....PPPPPPPP....",
                "...PPPGDDGPPP...",
                "...PP.PPPP.PP...",
                ".....PPPPPP.....",
                "....PPDDDDPP....",
            ],
        ],
    },
    "ice_spirit": {
        "scale": 3,
        "pal": {
            "C": (118, 224, 248, 255),
            "W": (214, 248, 255, 255),
            "B": (58, 138, 192, 255),
            "E": (255, 255, 255, 255),
        },
        "frames": [
            [
                "......CCCC......",
                "....CCWWWWCC....",
                "...CCWCCCCWCC...",
                "...CCCECCCECC...",
                "....CCCCCCCC....",
                "..CCBBBBBBBBCC..",
                "...CCWWWWWWCC...",
                "....CCBBBBCC....",
                ".....CC..CC.....",
                "......C..C......",
            ],
            [
                "................",
                "......CCCC......",
                "....CCWWWWCC....",
                "...CCWCCCCWCC...",
                "...CCCECCCECC...",
                "....CCCCCCCC....",
                "..CCBBBBBBBBCC..",
                "...CCWWWWWWCC...",
                "....CCBBBBCC....",
                ".....CC..CC.....",
            ],
        ],
    },
    "blood_golem": {
        "scale": 3,
        "pal": {
            "R": (162, 34, 46, 255),
            "D": (86, 22, 30, 255),
            "G": (245, 118, 72, 255),
            "S": (122, 92, 98, 255),
        },
        "frames": [
            [
                ".....RRRRRR.....",
                "....RRGGGGGR....",
                "...RRDRRRRDRR...",
                "..SSRRRRRRRRSS..",
                ".SSSRRRRRRRRSSS.",
                ".SS.DRRGGGRRD.SS",
                "....RRRRRRRR....",
                "....DDRRRRDR....",
                "...RRR....RRR...",
                "...DDD....DDD...",
            ],
            [
                "................",
                ".....RRRRRR.....",
                "....RRGGGGGR....",
                "...RRDRRRRDRR...",
                "..SSRRRRRRRRSS..",
                ".SSSRRRRRRRRSSS.",
                ".SS.DRRGGGRRD.SS",
                "....RRRRRRRR....",
                "...RRR....RRR...",
                "..DDD......DDD..",
            ],
        ],
    },
}

_BOSS_SPECS = {
    "boss_blade": {
        "scale": 4,
        "pal": {
            "K": (32, 30, 38, 255),
            "R": (196, 46, 52, 255),
            "G": (235, 186, 78, 255),
            "S": (222, 180, 146, 255),
            "E": (255, 90, 70, 255),
            "B": (210, 220, 232, 255),
        },
        "frames": [
            [
                "......KKKKKK......",
                ".....KRRRRRRK.....",
                "....KKSSSSSSKK....",
                "....KSESSSSESK....",
                ".....SSSSSSSS.....",
                "...KKKGGGGGGKKK...",
                "..KKKKRRRRRRKKKKB.",
                "..KK.KKKKKKKK.KKBB",
                ".....KKKKKKKK..BBB",
                "....KKKRRRRKKK.BB.",
                "....KK......KK....",
                "...KKK......KKK...",
            ],
            [
                "..................",
                "......KKKKKK......",
                ".....KRRRRRRK.....",
                "....KKSSSSSSKK....",
                "....KSESSSSESK....",
                ".....SSSSSSSS.....",
                "...KKKGGGGGGKKK...",
                "..KKKKRRRRRRKKKKB.",
                "..KK.KKKKKKKK.KKBB",
                ".....KKKKKKKK..BBB",
                "...KKK......KKK...",
                "..KKK........KKK..",
            ],
        ],
    },
    "boss_monk": {
        "scale": 4,
        "pal": {
            "P": (118, 52, 168, 255),
            "D": (54, 24, 84, 255),
            "G": (244, 198, 78, 255),
            "S": (196, 178, 206, 255),
            "E": (255, 120, 255, 255),
        },
        "frames": [
            [
                ".......GGGG.......",
                "......SSSSSS......",
                ".....SSESSEES.....",
                "......SSSSSS......",
                "....PPPPPPPPPP....",
                "...PPPGGGGGGPPP...",
                "..PP.PPDDDDPP.PP..",
                "..G..PPPPPPPP..G..",
                "....PPPPPPPPPP....",
                "....DDDDDDDDDD....",
                "....PP......PP....",
                "...DDD......DDD...",
            ],
            [
                "..................",
                ".......GGGG.......",
                "......SSSSSS......",
                ".....SSESSEES.....",
                "......SSSSSS......",
                "....PPPPPPPPPP....",
                "...PPPGGGGGGPPP...",
                "..PP.PPDDDDPP.PP..",
                "..G..PPPPPPPP..G..",
                "....PPPPPPPPPP....",
                "....PP......PP....",
                "...DDD......DDD...",
            ],
        ],
    },
    "boss_ice": {
        "scale": 4,
        "pal": {
            "C": (110, 224, 252, 255),
            "W": (232, 250, 255, 255),
            "B": (46, 118, 178, 255),
            "S": (224, 236, 248, 255),
            "E": (96, 240, 255, 255),
        },
        "frames": [
            [
                "....C..CCCC..C....",
                ".....CCCCCCCC.....",
                ".....WSSSSSSW.....",
                ".....WSEESSWE.....",
                "......SSSSSS......",
                "...BBBWWWWWWBBB...",
                "..BBBBCCCCCCBBBB..",
                "..BB.BWWWWWWB.BB..",
                ".....BBBBBBBB.....",
                "....BBBCCCCBBB....",
                "....CC......CC....",
                "....BB......BB....",
            ],
            [
                "..................",
                "....C..CCCC..C....",
                ".....CCCCCCCC.....",
                ".....WSSSSSSW.....",
                ".....WSEESSWE.....",
                "......SSSSSS......",
                "...BBBWWWWWWBBB...",
                "..BBBBCCCCCCBBBB..",
                "..BB.BWWWWWWB.BB..",
                ".....BBBBBBBB.....",
                "....CC......CC....",
                "....BB......BB....",
            ],
        ],
    },
    "boss_blood": {
        "scale": 4,
        "pal": {
            "R": (208, 36, 52, 255),
            "D": (82, 16, 26, 255),
            "G": (255, 198, 72, 255),
            "W": (244, 228, 228, 255),
            "E": (255, 235, 92, 255),
        },
        "frames": [
            [
                "...G..RRRRRR..G...",
                "....RRRRRRRRRR....",
                ".....RWWWWWWWR....",
                ".....RWEWWEWWR....",
                "......RRRRRRR.....",
                "..RRRRGGGGGGGRRRR.",
                ".RRRRDDDDDDDDDRRRR",
                ".RR..RRRRRRRRR..RR",
                "....RRRRGGGRRRR...",
                "...RRRRDDDDDRRRR..",
                "...DDD.......DDD..",
                "..RRR.........RRR.",
            ],
            [
                "..................",
                "...G..RRRRRR..G...",
                "....RRRRRRRRRR....",
                ".....RWWWWWWWR....",
                ".....RWEWWEWWR....",
                "......RRRRRRR.....",
                "..RRRRGGGGGGGRRRR.",
                ".RRRRDDDDDDDDDRRRR",
                ".RR..RRRRRRRRR..RR",
                "....RRRRGGGRRRR...",
                "...RRRRDDDDDRRRR..",
                "...DDD.......DDD..",
            ],
        ],
    },
}


class SpriteBank:
    """Kho cache toàn bộ sprite pixel art đã dựng sẵn."""

    def __init__(self) -> None:
        self.player_idle_right: list[pygame.Surface] = []
        self.player_idle_left: list[pygame.Surface] = []
        frames_dir = ASSETS_DIR / "player_frames"
        frame_files = [frames_dir / f"frame_{i}.png" for i in range(4)]

        if all(p.exists() for p in frame_files):
            try:
                loaded = [pygame.image.load(str(p)).convert_alpha() for p in frame_files]
                # Chuẩn hóa kích thước hài hòa với sàn đấu (nhân vật cố định tâm, cánh vỗ mượt)
                scaled: list[pygame.Surface] = []
                for s in loaded:
                    nw = max(48, int(s.get_width() * 0.72))
                    nh = max(48, int(s.get_height() * 0.72))
                    scaled.append(pygame.transform.smoothscale(s, (nw, nh)))
                # Khi đứng yên: cánh khép nhẹ và thở êm (frame 0 <-> frame 1)
                self.player_idle_right = [scaled[0], scaled[1], scaled[0], scaled[1]]
                self.player_idle_left = [_flip_x(f) for f in self.player_idle_right]
                # Khi bay: vỗ cánh nhẹ nhàng, liên tục & không giật khung (0 -> 1 -> 2 -> 3)
                self.player_right = [scaled[0], scaled[1], scaled[2], scaled[3]]
                self.player_left = [_flip_x(f) for f in self.player_right]
            except Exception:
                self.player_right = []

        if not getattr(self, "player_right", None):
            custom_player = ASSETS_DIR / "player_pixel.png"
            if custom_player.exists():
                try:
                    base_p = pygame.image.load(str(custom_player)).convert_alpha()
                    bw, bh = base_p.get_size()
                    self.player_right = []
                    for y_off in (0, -2, -4, -2):
                        frame = pygame.Surface((bw, bh + 6), pygame.SRCALPHA)
                        frame.blit(base_p, (0, 4 + y_off))
                        self.player_right.append(frame)
                except Exception:
                    self.player_right = [
                        _grid_to_surface(raw, _PLAYER_PALETTE, scale=3, outline_color=(16, 24, 32, 255))
                        for raw in _PLAYER_FRAMES_RAW
                    ]
            else:
                self.player_right = [
                    _grid_to_surface(raw, _PLAYER_PALETTE, scale=3, outline_color=(16, 24, 32, 255))
                    for raw in _PLAYER_FRAMES_RAW
                ]
            self.player_left = [_flip_x(s) for s in self.player_right]
            self.player_idle_right = list(self.player_right)
            self.player_idle_left = list(self.player_left)

        self.aetheron_emblem: pygame.Surface | None = None
        emblem_path = ASSETS_DIR / "aetheron_emblem.png"
        if emblem_path.exists():
            try:
                self.aetheron_emblem = pygame.image.load(str(emblem_path)).convert_alpha()
            except Exception:
                self.aetheron_emblem = None

        self.aetheron_sword: pygame.Surface | None = None
        sword_path = ASSETS_DIR / "aetheron_sword.png"
        if sword_path.exists():
            try:
                self.aetheron_sword = pygame.image.load(str(sword_path)).convert_alpha()
            except Exception:
                self.aetheron_sword = None

        if self.aetheron_sword is not None:
            # Xoay +90 độ để mũi kiếm hướng sang phải (+x) đúng theo góc bay của FlyingSword
            horiz = pygame.transform.rotate(self.aetheron_sword, 90)
            base_flying = pygame.transform.smoothscale(horiz, (78, 28))
            sw_ts = base_flying.copy()
            sw_ts.fill((215, 245, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
            sw_ko = base_flying.copy()
            sw_ko.fill((255, 232, 185, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.swords: dict[str, pygame.Surface] = {
                "thanh_suong": sw_ts,
                "kim_o": sw_ko,
                "tu_dien": base_flying,
            }
        else:
            self.swords = {
                "thanh_suong": _make_sword_sprite((138, 245, 255), (56, 178, 228), (235, 196, 86), (95, 255, 230), scale=2),
                "kim_o": _make_sword_sprite((255, 236, 130), (240, 165, 52), (185, 72, 58), (255, 110, 75), scale=2),
                "tu_dien": _make_sword_sprite((222, 168, 255), (146, 78, 232), (230, 210, 120), (145, 235, 255), scale=2),
            }

        self.enemies: dict[str, dict[str, list[pygame.Surface]]] = {}
        for kind, spec in {**_MONSTER_SPECS, **_BOSS_SPECS}.items():
            right_frames = [
                _grid_to_surface(f, spec["pal"], scale=spec["scale"], outline_color=(18, 14, 22, 255))
                for f in spec["frames"]
            ]
            left_frames = [_flip_x(s) for s in right_frames]
            self.enemies[kind] = {"right": right_frames, "left": left_frames}

        self.dn_ui: dict[str, pygame.Surface] = {}
        self.dn_items: dict[str, pygame.Surface] = {}
        self.dn_gear: dict[str, pygame.Surface] = {}
        self._load_deep_night_assets()
        self._register_ranged_variant_sprites()

        self.npcs: dict[str, dict[str, list[pygame.Surface]]] = {}
        self.npc_portraits: dict[str, pygame.Surface] = {}
        self._build_npc_sprites()

        self.portrait: pygame.Surface = self._ensure_menu_portrait()

    def _build_npc_sprites(self) -> None:
        """Tạo 4 bộ sprite NPC Thủy Mặc (2 frame động + chân dung lớn cho hộp thoại)."""
        npc_specs: dict[str, dict] = {
            "sage_thanh_van": {
                "accent": (110, 232, 178),
                "pal": {
                    "T": (196, 172, 108, 255),  # Nón lá trúc
                    "t": (146, 122, 68, 255),
                    "S": (244, 212, 182, 255),  # Da mặt
                    "W": (242, 246, 252, 255),  # Râu tóc bạc trắng
                    "E": (26, 30, 38, 255),
                    "J": (58, 168, 134, 255),   # Đạo bào thanh trúc
                    "j": (36, 114, 92, 255),
                    "G": (246, 206, 94, 255),   # Hồ lô vàng
                    "P": (42, 50, 62, 255),
                },
                "frames": [
                    [
                        "......TTTT......",
                        "....TTTTTTTT....",
                        "..ttttTTTTtttt..",
                        "....WSSSSSSW....",
                        "....WSESSESW....",
                        ".....SWWWWS.....",
                        "....jjWWWWjj....",
                        "...JJJWWWWJJJG..",
                        "..JJJJJWWJJJGG..",
                        "..j.JJJGGJJJ.G..",
                        "....JJJJJJJJ....",
                        "....jJJJJJJj....",
                        "....jjJJJJjj....",
                        ".....PP..PP.....",
                        "....PPP..PPP....",
                    ],
                    [
                        "................",
                        "......TTTT......",
                        "....TTTTTTTT....",
                        "..ttttTTTTtttt..",
                        "....WSSSSSSW....",
                        "....WSESSESW....",
                        ".....SWWWWS.....",
                        "....jjWWWWjj.G..",
                        "...JJJWWWWJJGG..",
                        "..JJJJJWWJJJ.G..",
                        "..j.JJJGGJJJ....",
                        "....JJJJJJJJ....",
                        "....jjJJJJjj....",
                        ".....PP..PP.....",
                        "....PPP..PPP....",
                    ],
                ],
            },
            "monk_vo_tran": {
                "accent": (246, 202, 96),
                "pal": {
                    "G": (252, 218, 108, 255),  # Phật quang & tràng hạt
                    "S": (242, 206, 172, 255),
                    "E": (28, 24, 22, 255),
                    "O": (232, 152, 48, 255),   # Áo cà sa vàng nghệ
                    "R": (196, 52, 58, 255),    # Vạt áo đỏ chu sa
                    "r": (132, 30, 38, 255),
                    "P": (56, 42, 34, 255),
                },
                "frames": [
                    [
                        "....GGGGGGGG....",
                        "...G..SSSS..G...",
                        "..G..SSSSSS..G..",
                        "..G..SESSES..G..",
                        "...G.SSSSSS.G...",
                        "....G.GGGG.G....",
                        "...RRROOOORRR...",
                        "..RRROOGGOORRR..",
                        "..r.RROOOORR.r..",
                        "....RROOOORR....",
                        "....rROOOORr....",
                        "....rROOOORr....",
                        "....rrOOOOrr....",
                        ".....PP..PP.....",
                        "....PPP..PPP....",
                    ],
                    [
                        "...GGGGGGGGGG...",
                        "..G...SSSS...G..",
                        "..G..SSSSSS..G..",
                        "..G..SESSES..G..",
                        "...G.SSSSSS.G...",
                        "....GGGGGGGG....",
                        "...RRROOOORRR...",
                        "..RRROOGGOORRR..",
                        "..r.RROOOORR.r..",
                        "....RROOOORR....",
                        "....rROOOORr....",
                        "....rrOOOOrr....",
                        "....rrOOOOrr....",
                        ".....PP..PP.....",
                        "....PPP..PPP....",
                    ],
                ],
            },
            "spirit_bang_ngoc": {
                "accent": (118, 236, 255),
                "pal": {
                    "C": (180, 250, 255, 255),  # Vương miện băng tinh
                    "H": (196, 228, 248, 255),  # Tóc bạc ánh lam
                    "S": (238, 242, 252, 255),
                    "E": (42, 168, 226, 255),   # Mắt băng lam
                    "B": (88, 212, 246, 255),   # Váy băng ngọc
                    "b": (46, 138, 194, 255),
                    "L": (224, 250, 255, 255),
                    "F": (136, 246, 255, 255),  # Tinh thể băng bay
                },
                "frames": [
                    [
                        "F.....CCCC.....F",
                        ".....HHHHHH.....",
                        "....HSSSSSSH....",
                        "....HSESSESH....",
                        "....HSSSSSSH....",
                        "...HHLLLLLLHH...",
                        "..H.BLLLLLLB.H..",
                        ".F..BBLCCLLB..F.",
                        "....BBLLLLBB....",
                        "...bBBLLLLBBb...",
                        "...bBBBBBBBBb...",
                        "..bbBBLBBLBBbb..",
                        "..b..BB..BB..b..",
                        ".....b....b.....",
                        "................",
                    ],
                    [
                        "......CCCC......",
                        ".F...HHHHHH...F.",
                        "....HSSSSSSH....",
                        "....HSESSESH....",
                        "....HSSSSSSH....",
                        "...HHLLLLLLHH...",
                        "..H.BLLLLLLB.H..",
                        "....BBLCCLLB....",
                        ".F..BBLLLLBB..F.",
                        "...bBBLLLLBBb...",
                        "...bBBBBBBBBb...",
                        "..bbBBLBBLBBbb..",
                        "..b..BB..BB..b..",
                        "................",
                        "................",
                    ],
                ],
            },
            "morgana_echo": {
                "accent": (214, 128, 255),
                "pal": {
                    "G": (244, 198, 108, 255),  # Vương miện song sinh
                    "H": (58, 30, 88, 255),     # Tóc tím đêm
                    "S": (238, 214, 228, 255),
                    "E": (226, 120, 255, 255),  # Mắt ánh tím
                    "W": (144, 58, 206, 255),   # Đôi cánh hắc dực
                    "w": (82, 28, 132, 255),
                    "P": (44, 24, 68, 255),     # Chiến bào bóng tối
                    "V": (210, 126, 255, 255),  # Hắc quang viền
                },
                "frames": [
                    [
                        "WW....GGGG....WW",
                        "WWW..HHHHHH..WWW",
                        "wWWwHSSSSSSHwWWw",
                        "wWWwHSESSESHwWWw",
                        ".wWwHSSSSSSHwWw.",
                        "..wWPPVGGVPPWw..",
                        "..wwPPVVVVPPww..",
                        "...wPPVPPVPw....",
                        "....PPPPPPPP....",
                        "...VPPPPPPPPV...",
                        "...wPPPPPPPPw...",
                        "..wwPPVVVVPPww..",
                        "..w..PP..PP..w..",
                        ".....PP..PP.....",
                        "................",
                    ],
                    [
                        "wW....GGGG....Ww",
                        "WWW..HHHHHH..WWW",
                        "WWWwHSSSSSSHwWWW",
                        "wWWwHSESSESHwWWw",
                        ".wwWHSSSSSSHwww.",
                        "..wWPPVGGVPPWw..",
                        "...wPPVVVVPPw...",
                        "....PPVPPVP.....",
                        "....PPPPPPPP....",
                        "...VPPPPPPPPV...",
                        "...wPPPPPPPPw...",
                        "..wwPPVVVVPPww..",
                        "..w..PP..PP..w..",
                        ".....PP..PP.....",
                        "................",
                    ],
                ],
            },
            "artisan_van_nghe": {
                "accent": (255, 166, 98),
                "pal": {
                    "G": (255, 216, 104, 255),  # Trâm cài kim phượng
                    "H": (44, 26, 36, 255),     # Tóc búi cổ trang
                    "S": (246, 218, 192, 255),
                    "E": (38, 24, 30, 255),
                    "R": (216, 62, 82, 255),    # Nghê thường đỏ son
                    "r": (146, 36, 54, 255),
                    "L": (252, 232, 186, 255),  # Dải lụa vàng kim
                    "J": (94, 232, 206, 255),   # Ngọc bội
                },
                "frames": [
                    [
                        ".....G.GG.G.....",
                        "....HHHHHHHH....",
                        "...HHSSSSSSHH...",
                        "...HHSESSESHH...",
                        "....HSSSSSSH....",
                        "..L..RRGGRR..L..",
                        ".LL.RRRJJRRR.LL.",
                        ".L..RRRRRRRR..L.",
                        "....rRRRRRRr....",
                        "...LrRRRRRRrL...",
                        "...rrRLLLRRrr...",
                        "..rrRRRRRRRRrr..",
                        "..r..RR..RR..r..",
                        ".....LL..LL.....",
                        "................",
                    ],
                    [
                        "....G..GG..G....",
                        "....HHHHHHHH....",
                        "...HHSSSSSSHH...",
                        "...HHSESSESHH...",
                        "....HSSSSSSH....",
                        ".L...RRGGRR...L.",
                        ".LL.RRRJJRRR.LL.",
                        "..L.RRRRRRRR.L..",
                        "....rRRRRRRr....",
                        "..L.rRRRRRRr.L..",
                        "...rrRLLLRRrr...",
                        "..rrRRRRRRRRrr..",
                        "..r..RR..RR..r..",
                        ".....LL..LL.....",
                        "................",
                    ],
                ],
            },
        }

        for npc_id, spec in npc_specs.items():
            accent = spec["accent"]
            right_frames = [
                _grid_to_surface(fr, spec["pal"], scale=3, outline_color=(16, 12, 22, 255))
                for fr in spec["frames"]
            ]
            left_frames = [_flip_x(s) for s in right_frames]
            self.npcs[npc_id] = {"right": right_frames, "left": left_frames}

            # Sinh ảnh chân dung lớn (188x216) có hào quang Thủy Mặc cho hộp thoại NPC
            pw, ph = 188, 216
            psurf = pygame.Surface((pw, ph), pygame.SRCALPHA)
            pygame.draw.circle(psurf, (*accent, 42), (pw // 2, ph // 2 - 4), 76)
            pygame.draw.circle(psurf, (*accent, 130), (pw // 2, ph // 2 - 4), 76, 2)
            pygame.draw.circle(psurf, (242, 206, 108, 120), (pw // 2, ph // 2 - 4), 62, 1)
            big_npc = pygame.transform.scale(right_frames[0], (138, 148))
            psurf.blit(big_npc, big_npc.get_rect(center=(pw // 2, ph // 2 + 12)))
            self.npc_portraits[npc_id] = psurf

    def _register_ranged_variant_sprites(self) -> None:
        """Tạo biến thể màu sắc rõ nét cho 4 loại quái bắn xa mới dựa trên sprite Deep-Night / pixel hiện có."""
        variant_specs = (
            ("bamboo_archer", "bandit", (120, 235, 165)),
            ("dark_mage", "cultist", (190, 128, 255)),
            ("frost_archer", "ice_spirit", (140, 238, 255)),
            ("blood_warlock", "crimson_imp", (255, 108, 118)),
        )
        for new_kind, base_kind, tint_rgb in variant_specs:
            if new_kind in self.enemies:
                continue
            src = self.enemies.get(base_kind) or self.enemies.get("cultist")
            if src is None:
                continue
            tinted: dict[str, list[pygame.Surface]] = {}
            for side in ("right", "left"):
                frames_out: list[pygame.Surface] = []
                for fr in src[side]:
                    cp = fr.copy()
                    cp.fill((*tint_rgb, 255), special_flags=pygame.BLEND_RGBA_MULT)
                    frames_out.append(cp)
                tinted[side] = frames_out
            self.enemies[new_kind] = tinted

    def _load_deep_night_assets(self) -> None:
        """Nạp sprite quái, Boss, thanh máu UXUI và vật phẩm từ assets/deep_night."""
        dn_dir = ASSETS_DIR / "deep_night"
        if not dn_dir.exists():
            return

        enemies_dir = dn_dir / "enemies"
        if enemies_dir.exists():
            for kind_dir in sorted(enemies_dir.iterdir()):
                if not kind_dir.is_dir():
                    continue
                r_paths = sorted(
                    kind_dir.glob("right_*.png"),
                    key=lambda p: int(p.stem.split("_")[1]),
                )
                l_paths = sorted(
                    kind_dir.glob("left_*.png"),
                    key=lambda p: int(p.stem.split("_")[1]),
                )
                if r_paths and l_paths:
                    try:
                        r_surfs = [pygame.image.load(str(p)).convert_alpha() for p in r_paths]
                        l_surfs = [pygame.image.load(str(p)).convert_alpha() for p in l_paths]
                        self.enemies[kind_dir.name] = {"right": r_surfs, "left": l_surfs}
                    except Exception:
                        pass

        ui_dir = dn_dir / "ui"
        if ui_dir.exists():
            for p in sorted(ui_dir.glob("*.png")):
                try:
                    self.dn_ui[p.stem] = pygame.image.load(str(p)).convert_alpha()
                except Exception:
                    pass

        items_dir = dn_dir / "items"
        if items_dir.exists():
            for p in sorted(items_dir.glob("*.png")):
                try:
                    raw = pygame.image.load(str(p)).convert_alpha()
                    self.dn_items[p.stem] = pygame.transform.scale(raw, (26, 26))
                except Exception:
                    pass

        gear_dir = dn_dir / "gear"
        if gear_dir.exists():
            for p in sorted(gear_dir.glob("*.png")):
                try:
                    self.dn_gear[p.stem] = pygame.image.load(str(p)).convert_alpha()
                except Exception:
                    pass

    def _ensure_menu_portrait(self) -> pygame.Surface:
        """Tạo/nạp ảnh bìa kiếm khách pixel art cho Menu chính (assets/character.png)."""
        out_path = ASSETS_DIR / "character.png"
        if out_path.exists():
            try:
                return pygame.image.load(str(out_path)).convert_alpha()
            except Exception:
                pass
        try:
            ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

        # Vẽ chân dung kiếm khách thủy mặc + 2 phi kiếm phía sau bằng Pygame rồi lưu PNG
        w, h = 220, 260
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        # Vầng trăng & hào quang thủy mặc
        pygame.draw.circle(surf, (42, 68, 86, 110), (110, 116), 88)
        pygame.draw.circle(surf, (92, 212, 216, 48), (110, 116), 96, 3)

        # Hai thanh phi kiếm chéo sau lưng
        s1 = pygame.transform.rotate(pygame.transform.scale(self.swords["thanh_suong"], (126, 42)), 52)
        s2 = pygame.transform.rotate(pygame.transform.scale(self.swords["kim_o"], (126, 42)), 128)
        surf.blit(s1, s1.get_rect(center=(80, 108)))
        surf.blit(s2, s2.get_rect(center=(142, 108)))

        # Nhân vật phóng lớn sắc nét
        hero = pygame.transform.scale(self.player_right[0], (144, 152))
        surf.blit(hero, hero.get_rect(center=(110, 152)))

        try:
            raw_bytes = pygame.image.tobytes(surf, "RGBA")
            img = Image.frombytes("RGBA", (w, h), raw_bytes)
            img.save(str(out_path))
        except Exception:
            pass
        return surf
