"""Trích xuất tài nguyên nhân vật quái, Boss, thanh máu UXUI và vật phẩm từ Deep-Night-character-uxui."""

import io
import json
import pathlib
import shutil
import zipfile
from PIL import Image, ImageOps


PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
DN_ROOT = PROJECT_ROOT / "Deep-Night-character-uxui" / "output" / "deep-night"
OUT_ROOT = PROJECT_ROOT / "assets" / "deep_night"


# Ánh xạ kind trong game -> (nhóm zip 1|2, id trong manifest, chiều cao đích khi vẽ px)
ENEMY_MAPPINGS: dict[str, tuple[int, str, int]] = {
    # Quái thường & Tinh anh
    "bandit": (1, "goblin_scout", 56),
    "orc_raider": (1, "orc_berserker", 62),
    "wolf": (1, "night_werewolf", 60),
    "skeleton_warrior": (1, "skeleton_swordsman", 58),
    "cultist": (1, "skeleton_lich", 58),
    "ice_spirit": (2, "imp_blue", 58),
    "frost_spider": (2, "spider_frost", 56),
    "blood_golem": (1, "hellgate_demon", 64),
    "crimson_imp": (2, "imp_crimson", 58),
    # Các Đại Boss
    "boss_blade": (1, "labyrinth_minotaur", 94),
    "boss_monk": (2, "boss_shadow_pyromancer", 96),
    "boss_ice": (2, "boss_frost_golem", 96),
    "boss_blood": (2, "boss_demon_overlord", 118),
    "boss_reaper": (1, "skeleton_reaper", 94),
    "boss_hell": (2, "boss_hell_beast", 104),
    "boss_angel": (2, "boss_fallen_angel", 102),
}


def _slice_walk_frames(
    zf: zipfile.ZipFile,
    entry: dict,
    target_h: int,
) -> tuple[list[Image.Image], list[Image.Image]]:
    clips = entry.get("clips", {})
    clip = clips.get("walk") or clips.get("idle")
    fw, fh = clip["frameSize"]
    rows = clip["rows"]
    cols = min(8, int(clip["columns"]))

    im = Image.open(io.BytesIO(zf.read(clip["sheet"]))).convert("RGBA")

    has_right = "Right" in rows
    has_left = "Left" in rows
    right_row = rows.index("Right") if has_right else (rows.index("Down") if "Down" in rows else 0)
    left_row = rows.index("Left") if has_left else right_row

    def extract_row(row_idx: int, mirror: bool = False) -> list[Image.Image]:
        raw_crops: list[Image.Image] = []
        max_cw, max_ch = 1, 1
        for c in range(cols):
            box = (c * fw, row_idx * fh, (c + 1) * fw, (row_idx + 1) * fh)
            cell = im.crop(box)
            bbox = cell.getbbox()
            if bbox is None:
                continue
            trimmed = cell.crop(bbox)
            if mirror:
                trimmed = ImageOps.mirror(trimmed)
            raw_crops.append(trimmed)
            max_cw = max(max_cw, trimmed.width)
            max_ch = max(max_ch, trimmed.height)

        scale = target_h / max(1, max_ch)
        canvas_w = max(16, int(round(max_cw * scale)))
        canvas_h = max(16, target_h)
        frames: list[Image.Image] = []
        for trimmed in raw_crops:
            nw = max(1, int(round(trimmed.width * scale)))
            nh = max(1, int(round(trimmed.height * scale)))
            scaled = trimmed.resize((nw, nh), Image.NEAREST)
            canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
            canvas.alpha_composite(scaled, ((canvas_w - nw) // 2, canvas_h - nh))
            frames.append(canvas)
        return frames

    right_frames = extract_row(right_row, mirror=False)
    left_frames = extract_row(left_row, mirror=not has_left)
    return right_frames, left_frames


def main() -> None:
    if not DN_ROOT.exists():
        raise FileNotFoundError(f"Không tìm thấy thư mục: {DN_ROOT}")

    enemies_out = OUT_ROOT / "enemies"
    ui_out = OUT_ROOT / "ui"
    items_out = OUT_ROOT / "items"
    for d in (enemies_out, ui_out, items_out):
        d.mkdir(parents=True, exist_ok=True)

    z1_path = DN_ROOT / "monsters" / "deep-night-monsters-group1.zip"
    z2_path = DN_ROOT / "monsters_group2" / "deep-night-monsters-group2.zip"

    with zipfile.ZipFile(z1_path) as zf1, zipfile.ZipFile(z2_path) as zf2:
        m1 = json.loads(zf1.read("bestiary-manifest.json").decode("utf-8-sig"))
        m2 = json.loads(zf2.read("group2-manifest.json").decode("utf-8-sig"))
        by_id1 = {x["id"]: x for x in m1["monsters"]}
        by_id2 = {x["id"]: x for x in m2["monsters"]}

        summary = {}
        for kind, (group_id, src_id, target_h) in ENEMY_MAPPINGS.items():
            zf = zf1 if group_id == 1 else zf2
            entry = (by_id1 if group_id == 1 else by_id2)[src_id]
            r_frames, l_frames = _slice_walk_frames(zf, entry, target_h)
            kdir = enemies_out / kind
            kdir.mkdir(parents=True, exist_ok=True)
            for idx, fr in enumerate(r_frames):
                fr.save(kdir / f"right_{idx}.png")
            for idx, fr in enumerate(l_frames):
                fr.save(kdir / f"left_{idx}.png")
            summary[kind] = {
                "source_id": src_id,
                "name_vi": entry.get("name", kind),
                "frames": len(r_frames),
                "size": list(r_frames[0].size) if r_frames else [target_h, target_h],
            }

    (enemies_out / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    ui_src = DN_ROOT / "ui_kit" / "assets"
    ui_copies = {
        # Thanh máu, linh lực, boss & quái
        "bars/manasoul_bar_winged_frame.png": "hp_frame.png",
        "bars/manasoul_bar_winged_fill.png": "hp_fill.png",
        "bars/dragon_bar_arcane_frame.png": "qi_frame.png",
        "bars/dragon_bar_arcane_fill.png": "qi_fill.png",
        "bars/dragon_bar_boss_frame.png": "boss_frame.png",
        "bars/dragon_bar_boss_fill.png": "boss_fill.png",
        "bars/dragon_bar_gold_frame.png": "mob_frame.png",
        "bars/dragon_bar_gold_fill_hp.png": "mob_fill.png",
        # Khung 9-slice cho các panel & hộp thoại
        "panels/dragon_panel_a_arcane.png": "panel_arcane.png",
        "panels/dragon_panel_b_ornate.png": "panel_ornate.png",
        "panels/dragon_panel_c_ice.png": "panel_ice.png",
        "panels/dragon_panel_d_gold.png": "panel_gold.png",
        "panels/dragon_panel_e_crimson.png": "panel_crimson.png",
        "panels/manasoul_panel_obsidian.png": "panel_obsidian.png",
        "panels/manasoul_panel_violet.png": "panel_violet.png",
        # Nút bấm & thanh tiêu đề (header)
        "buttons/dragon_btn_a_sheet.png": "btn_dragon_a.png",
        "buttons/dragon_btn_b_sheet.png": "btn_dragon_b.png",
        "buttons/manasoul_btn_b_sheet.png": "btn_manasoul_b.png",
        "buttons/dragon_header_a.png": "header_crimson.png",
        "buttons/dragon_header_b.png": "header_ice.png",
        "buttons/manasoul_header_a.png": "header_scroll.png",
        # Khung chân dung, radar bản đồ & ô phẩm chất kỹ năng
        "slots/dragon_map_frame.png": "minimap_frame.png",
        "slots/manasoul_compass.png": "compass.png",
        "slots/manasoul_portrait_frame.png": "portrait_frame.png",
        "slots/dragon_portrait_frame.png": "dragon_portrait_frame.png",
        "slots/rarity_common.png": "slot_common.png",
        "slots/rarity_rare.png": "slot_rare.png",
        "slots/rarity_epic.png": "slot_epic.png",
        "slots/rarity_legendary.png": "slot_legendary.png",
        "slots/rarity_mythic.png": "slot_mythic.png",
        # Biểu tượng kỹ năng & thẻ phúc chúc
        "icons/dn_sword24_holy.png": "icon_goi_kiem.png",
        "icons/skill_daggers.png": "icon_vay_kiem_don.png",
        "icons/skill_vortex.png": "icon_kiem_tran.png",
        "icons/dn_shield_bulwark.png": "icon_ho_the.png",
        "icons/skill_wing.png": "icon_dash.png",
        "icons/dn_evo_sword_t5.png": "icon_dmg_up.png",
        "icons/dn_boots_winged.png": "icon_speed_up.png",
        "icons/skill_lightning.png": "icon_cd_down.png",
        "icons/dn_charm_holy.png": "icon_immortal.png",
        "icons/game_settings.png": "icon_settings.png",
        "icons/game_heart.png": "icon_heart.png",
        "icons/game_coins.png": "icon_coins.png",
    }
    for rel, dst_name in ui_copies.items():
        shutil.copy2(ui_src / rel, ui_out / dst_name)

    item_copies = {
        "icons/kyrise_potion_01a.png": "potion_hp.png",
        "icons/kyrise_potion_03b.png": "potion_qi.png",
        "icons/kyrise_gem_01c.png": "gem_power.png",
        "icons/kyrise_scroll_01a.png": "scroll_cd.png",
        "icons/kyrise_coin_03d.png": "coin_essence.png",
    }
    for rel, dst_name in item_copies.items():
        shutil.copy2(ui_src / rel, items_out / dst_name)

    gear_out = OUT_ROOT / "gear"
    gear_out.mkdir(parents=True, exist_ok=True)
    for src_file in (
        list((ui_src / "icons").glob("dn_*.png"))
        + list((ui_src / "icons").glob("skill_*.png"))
        + list((ui_src / "slots").glob("dragon_slot_*.png"))
        + list((ui_src / "slots").glob("rarity_*.png"))
    ):
        shutil.copy2(src_file, gear_out / src_file.name)
    shutil.copy2(ui_src / "slots" / "rarity_uncommon.png", ui_out / "slot_uncommon.png")

    print(f"Imported {len(summary)} enemy/boss sets, {len(ui_copies)} UI elements, {len(item_copies)} items, {len(list(gear_out.glob('*.png')))} gear icons into {OUT_ROOT}")


if __name__ == "__main__":
    main()
