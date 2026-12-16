"""Điều khiển tay trái theo đầu ngón giữa (landmark 12) với bù tỷ lệ 16:9, One-Euro Filter và Joystick thông minh."""

from dataclasses import dataclass
import math

from ai_cam.config import (
    ANCHOR_FOLLOW_RATIO,
    ANCHOR_LOST_GRACE_SEC,
    CAM_ASPECT_RATIO,
    JOYSTICK_DEADZONE,
    JOYSTICK_MAX_RADIUS,
    MOVE_COAST_GRACE_SEC,
    MOVE_MODE_JOYSTICK,
    MOVE_MODE_ZONE,
    ONE_EURO_BETA,
    ONE_EURO_D_CUTOFF,
    ONE_EURO_MIN_CUTOFF,
    PINCH_RECENTER_DIST,
    ZONE_CENTER,
    ZONE_DEADZONE,
    ZONE_MAX_RADIUS,
)


def _smoothing_factor(dt: float, cutoff: float) -> float:
    r = 2.0 * math.pi * cutoff * max(dt, 1e-4)
    return r / (r + 1.0)


class OneEuroFilter1D:
    """Bộ lọc One-Euro: lọc nhiễu cực mượt khi đứng yên và phản hồi tức thì khi đổi hướng nhanh."""

    def __init__(
        self,
        min_cutoff: float = ONE_EURO_MIN_CUTOFF,
        beta: float = ONE_EURO_BETA,
        d_cutoff: float = ONE_EURO_D_CUTOFF,
    ):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev: float | None = None
        self._dx_prev: float = 0.0
        self._t_prev: float | None = None

    def reset(self) -> None:
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None

    def filter(self, x: float, t: float) -> float:
        if self._t_prev is None or self._x_prev is None:
            self._x_prev = x
            self._t_prev = t
            self._dx_prev = 0.0
            return x

        dt = max(1e-4, t - self._t_prev)
        dx = (x - self._x_prev) / dt
        a_d = _smoothing_factor(dt, self.d_cutoff)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev

        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = _smoothing_factor(dt, cutoff)
        x_hat = a * x + (1.0 - a) * self._x_prev

        self._x_prev = x_hat
        self._dx_prev = dx_hat
        self._t_prev = t
        return x_hat


class OneEuroFilter2D:
    def __init__(self):
        self._fx = OneEuroFilter1D()
        self._fy = OneEuroFilter1D()

    def reset(self) -> None:
        self._fx.reset()
        self._fy.reset()

    def filter(self, x: float, y: float, t: float) -> tuple[float, float]:
        return self._fx.filter(x, t), self._fy.filter(y, t)


@dataclass
class MovementState:
    """Trạng thái vector di chuyển và thông số vẽ gizmo lên khung hình camera."""

    move_x: float = 0.0
    move_y: float = 0.0
    magnitude: float = 0.0
    active: bool = False
    mode: str = MOVE_MODE_JOYSTICK
    anchor: tuple[float, float] | None = None
    current_pos: tuple[float, float] | None = None
    deadzone_radius: float = JOYSTICK_DEADZONE
    max_radius: float = JOYSTICK_MAX_RADIUS
    pinch_recentering: bool = False


class LeftHandMovementController:
    """
    Điều khiển di chuyển mượt theo điểm trên cùng ngón giữa tay trái (landmark 12):
    - Bù tỷ lệ khung hình webcam (aspect_ratio = 16/9) để di chuyển ngang & dọc có cùng độ nhạy vật lý.
    - Chụm ngón cái + trỏ (pinch) hoặc phím [C] để đặt lại tâm Joystick ngay lập tức.
    - Hỗ trợ 2 chế độ: Joystick Động (tâm bám thông minh) & Vùng Màn Hình (nửa trái cam).
    """

    def __init__(self, mode: str = MOVE_MODE_JOYSTICK, aspect_ratio: float = CAM_ASPECT_RATIO):
        self.mode = mode
        self.aspect_ratio = aspect_ratio
        self._filter = OneEuroFilter2D()
        self._anchor: tuple[float, float] | None = None
        self._last_seen_time: float = 0.0
        self._vel_x: float = 0.0
        self._vel_y: float = 0.0

    def set_mode(self, mode: str) -> None:
        if mode in (MOVE_MODE_JOYSTICK, MOVE_MODE_ZONE):
            self.mode = mode
            self.reset_anchor()

    def toggle_mode(self) -> str:
        next_mode = MOVE_MODE_ZONE if self.mode == MOVE_MODE_JOYSTICK else MOVE_MODE_JOYSTICK
        self.set_mode(next_mode)
        return next_mode

    def reset_anchor(self) -> None:
        self._anchor = None
        self._filter.reset()
        self._vel_x = 0.0
        self._vel_y = 0.0

    def update(self, left_hand_obj: dict | None, now_sec: float) -> MovementState:
        if left_hand_obj is None or not left_hand_obj.get("landmarks"):
            lost_dt = now_sec - self._last_seen_time
            if lost_dt > ANCHOR_LOST_GRACE_SEC:
                self.reset_anchor()
                return MovementState(mode=self.mode)
            # Giữ quán tính mượt trong tích tắc nếu MediaPipe mất khung hình thoáng qua
            if lost_dt <= MOVE_COAST_GRACE_SEC and self._last_seen_time > 0.0:
                decay = max(0.0, 1.0 - lost_dt / MOVE_COAST_GRACE_SEC)
                cx = self._vel_x * decay
                cy = self._vel_y * decay
                mag = math.hypot(cx, cy)
                return MovementState(
                    move_x=cx,
                    move_y=cy,
                    magnitude=mag,
                    active=mag > 0.02,
                    mode=self.mode,
                    anchor=self._anchor,
                )
            self._vel_x = 0.0
            self._vel_y = 0.0
            return MovementState(mode=self.mode)

        self._last_seen_time = now_sec
        lms = left_hand_obj["landmarks"]

        # Hòa quyện đầu ngón giữa (12) + khớp gốc (9) để ổn định khi ngón hơi khép mở
        if len(lms) > 12:
            raw_x = 0.68 * lms[12]["x"] + 0.32 * lms[9]["x"]
            raw_y = 0.68 * lms[12]["y"] + 0.32 * lms[9]["y"]
        else:
            raw_x = lms[9]["x"]
            raw_y = lms[9]["y"]
        sx, sy = self._filter.filter(raw_x, raw_y, now_sec)

        # Kiểm tra cử chỉ chụm ngón cái (4) + ngón trỏ (8) để đặt lại tâm Joystick tiện lợi
        pinch_recentering = False
        if self.mode == MOVE_MODE_JOYSTICK and len(lms) > 8:
            pinch_dist = math.hypot((lms[4]["x"] - lms[8]["x"]) * self.aspect_ratio, lms[4]["y"] - lms[8]["y"])
            if pinch_dist < PINCH_RECENTER_DIST:
                self._anchor = (sx, sy)
                self._vel_x *= 0.3
                self._vel_y *= 0.3
                pinch_recentering = True

        if self.mode == MOVE_MODE_ZONE:
            anchor = ZONE_CENTER
            deadzone = ZONE_DEADZONE
            max_radius = ZONE_MAX_RADIUS
        else:
            if self._anchor is None:
                self._anchor = (sx, sy)
            deadzone = JOYSTICK_DEADZONE
            max_radius = JOYSTICK_MAX_RADIUS

            # Tính khoảng cách đẳng hướng (bù tỷ lệ aspect_ratio cho trục X)
            ax, ay = self._anchor
            dx_iso = (sx - ax) * self.aspect_ratio
            dy_iso = sy - ay
            dist_iso = math.hypot(dx_iso, dy_iso)
            follow_limit = max_radius * ANCHOR_FOLLOW_RATIO
            if dist_iso > follow_limit and dist_iso > 1e-6:
                shift = (dist_iso - follow_limit) * 0.65
                ax += ((dx_iso / dist_iso) * shift) / self.aspect_ratio
                ay += (dy_iso / dist_iso) * shift
                ax = max(0.05, min(0.55, ax))
                ay = max(0.06, min(0.92, ay))
                self._anchor = (ax, ay)
            anchor = self._anchor

        if pinch_recentering:
            return MovementState(
                move_x=0.0,
                move_y=0.0,
                magnitude=0.0,
                active=True,
                mode=self.mode,
                anchor=anchor,
                current_pos=(sx, sy),
                deadzone_radius=deadzone,
                max_radius=max_radius,
                pinch_recentering=True,
            )

        dx_iso = (sx - anchor[0]) * self.aspect_ratio
        dy_iso = sy - anchor[1]
        dist_iso = math.hypot(dx_iso, dy_iso)

        if dist_iso <= deadzone or dist_iso < 1e-6:
            target_x, target_y = 0.0, 0.0
        else:
            norm_d = min(1.0, (dist_iso - deadzone) / max(1e-5, max_radius - deadzone))
            # Đường cong smoothstep giúp di chuyển nhẹ êm và tăng tốc tuyến tính mượt mà
            strength = norm_d * norm_d * (3.0 - 2.0 * norm_d)
            target_x = (dx_iso / dist_iso) * strength
            target_y = (dy_iso / dist_iso) * strength

        # Làm mượt vận tốc đầu ra để triệt tiêu bậc thang giữa các khung hình webcam
        ema = 0.45
        self._vel_x += (target_x - self._vel_x) * ema
        self._vel_y += (target_y - self._vel_y) * ema
        if abs(self._vel_x) < 0.01:
            self._vel_x = 0.0
        if abs(self._vel_y) < 0.01:
            self._vel_y = 0.0
        out_mag = min(1.0, math.hypot(self._vel_x, self._vel_y))

        return MovementState(
            move_x=self._vel_x,
            move_y=self._vel_y,
            magnitude=out_mag,
            active=True,
            mode=self.mode,
            anchor=anchor,
            current_pos=(sx, sy),
            deadzone_radius=deadzone,
            max_radius=max_radius,
        )
