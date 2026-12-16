"""Lưu trữ và đọc hồ sơ người chơi (tiến trình cốt truyện, trang bị, ngoại trang, Linh Thạch) từ data/profile.json."""

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

from ai_cam.config import DEFAULT_UNLOCK_THRESHOLD, MOVE_MODE_JOYSTICK
from game.config import PROFILE_PATH
from game.systems.combo_chains import FLOOR_FORMATION_IDS
from game.systems.equipment import (
    COSMETIC_MAP,
    GEAR_MAP,
    STARTER_EQUIPPED_GEAR,
    STARTER_OWNED_GEAR,
)


@dataclass
class PlayerProfile:
    move_mode: str = MOVE_MODE_JOYSTICK
    dtw_threshold: float = DEFAULT_UNLOCK_THRESHOLD
    sound_enabled: bool = True
    auto_dodge: bool = True
    highest_stage: int = 1
    best_realm_idx: int = 0
    total_kills: int = 0
    best_combo: int = 0
    max_monsters_per_map: int = 300
    unlocked_formations: list[str] = field(default_factory=list)
    # Tiến trình cốt truyện sống & Trang bị / Ngoại trang
    story_chapter: int = 1  # 1..5 (5 = Đại Kết Cục sau khi hạ Huyết Ma Lão Tổ)
    spirit_stones: int = 200  # Linh Thạch để rèn/mở khóa trang bị & ngoại trang
    owned_gear: list[str] = field(default_factory=lambda: list(STARTER_OWNED_GEAR))
    equipped_gear: dict[str, str] = field(default_factory=lambda: dict(STARTER_EQUIPPED_GEAR))
    owned_cosmetics: list[str] = field(default_factory=lambda: ["kayle_golden_seraph"])
    equipped_cosmetic: str = "kayle_golden_seraph"


def clamp_max_monsters(value: int) -> int:
    """Giới hạn số quái tối đa mỗi map trong [100, 1000] với bước 100."""
    rounded = int(round(float(value) / 100.0)) * 100
    return max(100, min(1000, rounded))


def _sanitize_formations(raw_list: object) -> list[str]:
    if not isinstance(raw_list, list):
        return []
    valid = set(FLOOR_FORMATION_IDS)
    seen: set[str] = set()
    clean: list[str] = []
    for item in raw_list:
        if isinstance(item, str) and item in valid and item not in seen:
            seen.add(item)
            clean.append(item)
    return clean


def _sanitize_owned_gear(raw_list: object) -> list[str]:
    clean: list[str] = list(STARTER_OWNED_GEAR)
    seen = set(clean)
    if isinstance(raw_list, list):
        for gid in raw_list:
            if isinstance(gid, str) and gid in GEAR_MAP and gid not in seen:
                seen.add(gid)
                clean.append(gid)
    return clean


def _sanitize_equipped_gear(raw_dict: object, owned: list[str]) -> dict[str, str]:
    owned_set = set(owned)
    out: dict[str, str] = {}
    src = raw_dict if isinstance(raw_dict, dict) else STARTER_EQUIPPED_GEAR
    for slot_id, gid in src.items():
        item = GEAR_MAP.get(gid) if isinstance(gid, str) else None
        if item is not None and item.slot == slot_id and gid in owned_set:
            out[slot_id] = gid
    for slot_id, gid in STARTER_EQUIPPED_GEAR.items():
        if slot_id not in out and gid in owned_set:
            out[slot_id] = gid
    return out


def _sanitize_owned_cosmetics(raw_list: object) -> list[str]:
    clean = ["kayle_golden_seraph"]
    seen = set(clean)
    if isinstance(raw_list, list):
        for cid in raw_list:
            if isinstance(cid, str) and cid in COSMETIC_MAP and cid not in seen:
                seen.add(cid)
                clean.append(cid)
    return clean


def load_profile(path: Path = PROFILE_PATH) -> PlayerProfile:
    if not path.exists():
        profile = PlayerProfile()
        save_profile(profile, path)
        return profile
    try:
        with path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        defaults = asdict(PlayerProfile())
        merged = {k: raw.get(k, v) for k, v in defaults.items()}
        if merged["move_mode"] not in ("joystick", "zone"):
            merged["move_mode"] = MOVE_MODE_JOYSTICK
        merged["dtw_threshold"] = float(max(45.0, min(90.0, float(merged["dtw_threshold"]))))
        merged["sound_enabled"] = bool(merged["sound_enabled"])
        merged["auto_dodge"] = bool(merged["auto_dodge"])
        merged["highest_stage"] = max(1, int(merged["highest_stage"]))
        merged["best_realm_idx"] = max(0, int(merged["best_realm_idx"]))
        merged["total_kills"] = max(0, int(merged["total_kills"]))
        merged["best_combo"] = max(0, int(merged["best_combo"]))
        merged["max_monsters_per_map"] = clamp_max_monsters(int(merged["max_monsters_per_map"]))
        merged["unlocked_formations"] = _sanitize_formations(merged.get("unlocked_formations"))
        merged["story_chapter"] = max(1, min(5, int(merged.get("story_chapter", 1))))
        merged["spirit_stones"] = max(0, int(merged.get("spirit_stones", 200)))
        owned_gear = _sanitize_owned_gear(merged.get("owned_gear"))
        merged["owned_gear"] = owned_gear
        merged["equipped_gear"] = _sanitize_equipped_gear(merged.get("equipped_gear"), owned_gear)
        owned_cos = _sanitize_owned_cosmetics(merged.get("owned_cosmetics"))
        merged["owned_cosmetics"] = owned_cos
        eq_cos = merged.get("equipped_cosmetic", "kayle_golden_seraph")
        merged["equipped_cosmetic"] = eq_cos if (isinstance(eq_cos, str) and eq_cos in owned_cos) else "kayle_golden_seraph"
        return PlayerProfile(**merged)
    except Exception:
        return PlayerProfile()


def save_profile(profile: PlayerProfile, path: Path = PROFILE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(asdict(profile), f, ensure_ascii=False, indent=2)
