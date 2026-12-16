"""Nhận diện động tác tay bằng Sakoe-Chiba DTW đa đặc trưng (Pose + Góc ngón + Vận tốc)."""

from dataclasses import dataclass, field
import json
from pathlib import Path

import numpy as np

from ai_cam.config import (
    DEFAULT_SKILL_COOLDOWN_SEC,
    DEFAULT_UNLOCK_THRESHOLD,
    GLOBAL_SKILL_GAP_SEC,
    MAX_SEQ_STEPS,
    MIN_CONSECUTIVE_HITS,
    MIN_SCORE_MARGIN,
    SAKOE_CHIBA_RADIUS,
    SCALE_FACTOR,
    SKILL_COOLDOWNS,
)
from ai_cam.features import (
    SINGLE_HAND_STATIC_DIM,
    append_kinematic_velocity,
    frame_to_feature_vector,
)


def downsample_sequence(seq: np.ndarray, max_steps: int = MAX_SEQ_STEPS) -> np.ndarray:
    if len(seq) <= max_steps:
        return seq
    idx = np.linspace(0, len(seq) - 1, max_steps).astype(int)
    return seq[idx]


def fast_dtw_distance(
    seq_a: np.ndarray,
    seq_b: np.ndarray,
    band_radius: int = SAKOE_CHIBA_RADIUS,
) -> float:
    """Tính DTW có dải giới hạn Sakoe-Chiba giữ hiệu năng cao cho 60 FPS."""
    a = downsample_sequence(seq_a)
    b = downsample_sequence(seq_b)
    n, m = len(a), len(b)
    if n == 0 or m == 0:
        return float("inf")

    cost = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
    w = max(band_radius, abs(n - m) + 2)

    dp = np.full((n + 1, m + 1), np.inf, dtype=np.float64)
    dp[0, 0] = 0.0

    for i in range(1, n + 1):
        j_start = max(1, i - w)
        j_end = min(m, i + w)
        row_cost = cost[i - 1]
        prev_row = dp[i - 1]
        cur_row = dp[i]
        for j in range(j_start, j_end + 1):
            cur_row[j] = row_cost[j - 1] + min(prev_row[j], cur_row[j - 1], prev_row[j - 1])

    return float(dp[n, m] / max(n, m))


def distance_to_similarity(dist: float, scale_factor: float = SCALE_FACTOR) -> float:
    if not np.isfinite(dist):
        return 0.0
    return float(max(0.0, min(100.0, 100.0 * np.exp(-dist / scale_factor))))


@dataclass
class SkillTemplateSet:
    """Tập mẫu của một kỹ năng (đã kèm đặc trưng động học) và phân loại 1 tay / 2 tay."""

    name: str
    samples_2h: list[np.ndarray]
    samples_rh: list[np.ndarray]
    is_two_handed: bool


def load_templates(templates_dir: Path) -> dict[str, SkillTemplateSet]:
    """Đọc toàn bộ mẫu JSON trong gesture_templates/, chuẩn hóa Pose+Angles+Velocity."""
    raw_static: dict[str, list[np.ndarray]] = {}
    if not templates_dir.exists():
        return {}

    for json_path in sorted(templates_dir.rglob("*.json")):
        try:
            with json_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            gesture_name = data.get("gesture_name") or json_path.parent.name
            frames = data.get("frames", [])
            vecs = [frame_to_feature_vector(fr) for fr in frames if fr.get("hands")]
            if len(vecs) >= 5:
                arr = downsample_sequence(np.stack(vecs, axis=0))
                raw_static.setdefault(gesture_name, []).append(arr)
        except Exception as exc:
            print(f"[WARN] Bo qua file loi {json_path.name}: {exc}")

    result: dict[str, SkillTemplateSet] = {}
    for name, seq_list in raw_static.items():
        total_frames = sum(len(s) for s in seq_list)
        two_hand_frames = sum(
            int(np.sum(np.any(s[:, SINGLE_HAND_STATIC_DIM:] != 0.0, axis=1)))
            for s in seq_list
        )
        is_two_handed = (two_hand_frames / max(1, total_frames)) >= 0.35

        samples_2h = [append_kinematic_velocity(s) for s in seq_list]
        samples_rh = [append_kinematic_velocity(s[:, :SINGLE_HAND_STATIC_DIM]) for s in seq_list]

        result[name] = SkillTemplateSet(
            name=name,
            samples_2h=samples_2h,
            samples_rh=samples_rh,
            is_two_handed=is_two_handed,
        )

    return result


def evaluate_live_windows(
    both_static: np.ndarray | None,
    rh_static: np.ndarray | None,
    templates: dict[str, SkillTemplateSet],
) -> tuple[str, float, dict[str, float]]:
    """
    Đánh giá chiêu thức tách bạch:
    - Chiêu 1 tay (như vay_kiem_don): chỉ dùng rh_static[:, :68] + vận tốc -> tay trái di chuyển không làm nhiễu.
    - Chiêu 2 tay (như goi_kiem): dùng tỷ lệ hiện diện 2 tay + điểm kết hợp Pose/Angles/Velocity.
    """
    best_skill = "NONE"
    best_score = 0.0
    skill_scores: dict[str, float] = {}

    two_hand_ratio = 0.0
    if both_static is not None and len(both_static) > 0:
        two_hand_ratio = float(np.mean(np.any(both_static[:, SINGLE_HAND_STATIC_DIM:] != 0.0, axis=1)))

    both_kin = append_kinematic_velocity(downsample_sequence(both_static)) if both_static is not None and len(both_static) >= 6 else None
    both_rh_kin = (
        append_kinematic_velocity(downsample_sequence(both_static[:, :SINGLE_HAND_STATIC_DIM]))
        if both_static is not None and len(both_static) >= 6
        else None
    )
    rh_kin = (
        append_kinematic_velocity(downsample_sequence(rh_static[:, :SINGLE_HAND_STATIC_DIM]))
        if rh_static is not None and len(rh_static) >= 6
        else None
    )

    for skill_name, tset in templates.items():
        if tset.is_two_handed:
            if both_kin is None or both_rh_kin is None or two_hand_ratio < 0.30:
                skill_scores[skill_name] = 0.0
                continue
            rh_scores = sorted(
                (distance_to_similarity(fast_dtw_distance(both_rh_kin, s)) for s in tset.samples_rh),
                reverse=True,
            )
            full_scores = sorted(
                (distance_to_similarity(fast_dtw_distance(both_kin, s)) for s in tset.samples_2h),
                reverse=True,
            )
            rh_top = float(np.mean(rh_scores[:2])) if rh_scores else 0.0
            full_top = float(np.mean(full_scores[:2])) if full_scores else 0.0
            agg = 0.65 * rh_top + 0.35 * full_top
            if two_hand_ratio >= 0.55:
                agg = min(100.0, agg + 5.0)
        else:
            if rh_kin is None:
                skill_scores[skill_name] = 0.0
                continue
            scores = sorted(
                (distance_to_similarity(fast_dtw_distance(rh_kin, s)) for s in tset.samples_rh),
                reverse=True,
            )
            agg = float(np.mean(scores[:2])) if scores else 0.0

        skill_scores[skill_name] = agg
        if agg > best_score:
            best_score = agg
            best_skill = skill_name

    return best_skill, best_score, skill_scores


@dataclass
class GestureRecognizerState:
    """Quản lý ngưỡng kích hoạt, kiểm tra độ tách biệt (margin), đếm hit liên tiếp và hồi chiêu."""

    threshold: float = DEFAULT_UNLOCK_THRESHOLD
    min_consecutive_hits: int = MIN_CONSECUTIVE_HITS
    candidate_skill: str | None = None
    consecutive_hits: int = 0
    cooldown_until_by_skill: dict[str, float] = field(default_factory=dict)
    global_ready_at: float = 0.0

    def reset_streak(self) -> None:
        self.candidate_skill = None
        self.consecutive_hits = 0

    def remaining_cooldown(self, skill_name: str, now_sec: float) -> float:
        return max(0.0, self.cooldown_until_by_skill.get(skill_name, 0.0) - now_sec)

    def try_trigger(
        self,
        best_skill: str,
        best_score: float,
        now_sec: float,
        skill_scores: dict[str, float] | None = None,
    ) -> bool:
        if best_skill == "NONE" or best_score < self.threshold:
            self.reset_streak()
            return False

        # Kiểm tra margin với chiêu cao thứ nhì để loại trừ nhiễu nhập nhằng
        if skill_scores and len(skill_scores) > 1:
            others = [v for k, v in skill_scores.items() if k != best_skill]
            second_best = max(others) if others else 0.0
            if (best_score - second_best) < MIN_SCORE_MARGIN:
                self.reset_streak()
                return False

        if now_sec < self.global_ready_at:
            return False

        if self.remaining_cooldown(best_skill, now_sec) > 0.0:
            self.reset_streak()
            return False

        if self.candidate_skill == best_skill:
            self.consecutive_hits += 1
        else:
            self.candidate_skill = best_skill
            self.consecutive_hits = 1

        if self.consecutive_hits >= self.min_consecutive_hits:
            cd = SKILL_COOLDOWNS.get(best_skill, DEFAULT_SKILL_COOLDOWN_SEC)
            self.cooldown_until_by_skill[best_skill] = now_sec + cd
            self.global_ready_at = now_sec + GLOBAL_SKILL_GAP_SEC
            self.reset_streak()
            return True

        return False
