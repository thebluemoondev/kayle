# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec đóng gói toàn bộ game Kayle: Thiên Dực Ngự Kiếm thành 1 file .exe duy nhất."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH)

mp_datas, mp_binaries, mp_hidden = collect_all("mediapipe")

ACTIVE_VOICES = (
    "nhat_kiem_doat_thien_dia_voice.ogg",
    "bat_quai_luong_nghi_voice.ogg",
    "chu_tuoc_phan_thien_voice.ogg",
    "huyen_bang_cuu_u_voice.ogg",
    "that_tinh_bac_dau_voice.ogg",
    "thanh_long_pha_van_voice.ogg",
    "bach_ho_sat_phat_voice.ogg",
    "tran_hon_kim_cuong_voice.ogg",
    "huyet_sat_tu_la_voice.ogg",
    "thai_hu_tinh_ha_voice.ogg",
    "cuu_cung_van_kiem_voice.ogg",
)

game_datas = []
for fname in ("aetheron_emblem.png", "aetheron_sword.png", "character.png", "player_pixel.png"):
    p = ROOT / "assets" / fname
    if p.exists():
        game_datas.append((str(p), "assets"))

for folder in ("player_frames", "deep_night"):
    p = ROOT / "assets" / folder
    if p.exists():
        game_datas.append((str(p), f"assets/{folder}"))

cut_dir = ROOT / "assets" / "cutscenes"
for fname in ("nhat_kiem_doat_thien_dia_hd.mp4", "nhat_kiem_doat_thien_dia_pixel.ogg", *ACTIVE_VOICES):
    p = cut_dir / fname
    if p.exists():
        game_datas.append((str(p), "assets/cutscenes"))

task_model = ROOT / "ai_cam" / "hand_landmarker.task"
if task_model.exists():
    game_datas.append((str(task_model), "ai_cam"))

tpl_dir = ROOT / "gesture_templates"
if tpl_dir.exists():
    game_datas.append((str(tpl_dir), "gesture_templates"))

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=mp_binaries,
    datas=game_datas + mp_datas,
    hiddenimports=[
        *mp_hidden,
        "pygame",
        "pygame.sndarray",
        "pygame._sdl2",
        "pygame._sdl2.audio",
        "cv2",
        "numpy",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "edge_tts",
        "aiohttp",
        "tkinter",
        "IPython",
        "jupyter",
        "pytest",
        "scipy",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="KayleThienDucNguKiem",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "game_icon.ico"),
)
