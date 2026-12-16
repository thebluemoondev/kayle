"""Luồng nền xử lý Camera + MediaPipe + Điều khiển đầu ngón giữa + DTW + Ghi mẫu trực tiếp trong game."""

from collections import deque
from datetime import datetime
import json
from pathlib import Path
import shutil
import threading
import time

import cv2
import numpy as np
import pygame

from ai_cam.config import (
    BUNDLED_TEMPLATES_DIR,
    CAM_FPS,
    CAM_HEIGHT,
    CAM_INDEX,
    CAM_WIDTH,
    EVAL_INTERVAL_SEC,
    HAND_CONNECTIONS,
    MIN_HAND_MOTION,
    MOVE_MODE_JOYSTICK,
    PIP_HEIGHT,
    PIP_WIDTH,
    SLIDING_WINDOW_SEC,
    TEMPLATES_DIR,
)
from ai_cam.features import compute_motion_energy, frame_to_feature_vector
from ai_cam.gesture_dtw import (
    GestureRecognizerState,
    evaluate_live_windows,
    load_templates,
)
from ai_cam.hand_tracker import HandTracker, split_user_hands
from ai_cam.movement_controller import LeftHandMovementController, MovementState


class CameraGestureWorker:
    """Chạy camera ở luồng riêng để giữ game mượt 60 FPS và hỗ trợ ghi mẫu ngay trong Pygame."""

    def __init__(self, cam_index: int = CAM_INDEX, move_mode: str = MOVE_MODE_JOYSTICK):
        self.cam_index = cam_index
        self.lock = threading.Lock()
        self.running = False
        self._thread: threading.Thread | None = None

        self._movement_ctrl = LeftHandMovementController(mode=move_mode)
        self._recognizer = GestureRecognizerState()
        self._seed_bundled_templates()
        self._templates = load_templates(TEMPLATES_DIR)
        if not self._templates and BUNDLED_TEMPLATES_DIR.exists():
            self._templates = load_templates(BUNDLED_TEMPLATES_DIR)

        self.skill_queue: deque[tuple[str, float]] = deque()
        self.move_state = MovementState(mode=move_mode)
        self.cam_surface: pygame.Surface | None = None
        self.lab_surface: pygame.Surface | None = None  # Ảnh camera lớn cho Tàng Kinh Các
        self.live_debug = "Dang khoi dong Linh Kinh..."
        self.last_skill_scores: dict[str, float] = {}
        self.camera_available = False
        self.cooldowns_snapshot: dict[str, float] = {}
        self._reload_flag = False

        # Trạng thái ghi mẫu trực tiếp trong Game
        self._rec_state = "IDLE"  # IDLE | COUNTDOWN | RECORDING
        self._rec_skill = "kiem_tran"
        self._rec_start = 0.0
        self._rec_frames: list[dict] = []
        self._rec_status = ""
        self._rec_countdown_sec = 2.0
        self._rec_duration_sec = 1.8

    @staticmethod
    def _seed_bundled_templates() -> None:
        """Khi chạy từ file .exe, sao chép bộ mẫu cử chỉ đóng gói sẵn ra cạnh .exe ở lần đầu khởi chạy."""
        if BUNDLED_TEMPLATES_DIR == TEMPLATES_DIR or not BUNDLED_TEMPLATES_DIR.exists():
            return
        if TEMPLATES_DIR.exists() and any(TEMPLATES_DIR.rglob("*.json")):
            return
        try:
            shutil.copytree(BUNDLED_TEMPLATES_DIR, TEMPLATES_DIR, dirs_exist_ok=True)
        except Exception:
            pass

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False
        if self._thread is not None:
            self._thread.join(timeout=1.5)
            self._thread = None

    def reload_templates(self) -> int:
        new_templates = load_templates(TEMPLATES_DIR)
        with self.lock:
            self._templates = new_templates
            self._reload_flag = True
            return len(new_templates)

    def get_loaded_skill_names(self) -> list[str]:
        with self.lock:
            return sorted(self._templates.keys())

    def get_template_metadata(self) -> list[tuple[str, int, bool]]:
        with self.lock:
            return [
                (k, len(v.samples_2h), v.is_two_handed)
                for k, v in sorted(self._templates.items())
            ]

    def reset_anchor(self) -> None:
        with self.lock:
            self._movement_ctrl.reset_anchor()

    def toggle_move_mode(self) -> str:
        with self.lock:
            mode = self._movement_ctrl.toggle_mode()
            self.move_state.mode = mode
            return mode

    def set_move_mode(self, mode: str) -> None:
        with self.lock:
            self._movement_ctrl.set_mode(mode)
            self.move_state.mode = self._movement_ctrl.mode

    def get_move_mode(self) -> str:
        with self.lock:
            return self._movement_ctrl.mode

    def set_threshold(self, threshold: float) -> None:
        with self.lock:
            self._recognizer.threshold = max(45.0, min(90.0, threshold))

    def get_threshold(self) -> float:
        with self.lock:
            return self._recognizer.threshold

    def start_in_game_recording(self, skill_name: str) -> bool:
        clean = "".join(c for c in skill_name.strip().lower().replace(" ", "_") if c.isalnum() or c == "_")
        if not clean:
            return False
        with self.lock:
            if not self.camera_available or self._rec_state != "IDLE":
                return False
            self._rec_skill = clean
            self._rec_state = "COUNTDOWN"
            self._rec_start = time.monotonic()
            self._rec_frames = []
            self._rec_status = f"Chuan bi ghi '{clean}'..."
            return True

    def get_recording_status(self) -> tuple[str, str]:
        with self.lock:
            return self._rec_state, self._rec_status

    def _save_recorded_sample(self, skill_name: str, frames_data: list[dict], fps_est: float) -> Path:
        gesture_dir = TEMPLATES_DIR / skill_name
        gesture_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        base_name = f"{skill_name}_{stamp}"
        json_path = gesture_dir / f"{base_name}.json"
        payload = {
            "gesture_name": skill_name,
            "video_file": f"{base_name}.mp4",
            "recorded_at": datetime.now().isoformat(),
            "duration_sec": self._rec_duration_sec,
            "estimated_fps": round(fps_est, 2),
            "frame_width": CAM_WIDTH,
            "frame_height": CAM_HEIGHT,
            "num_frames": len(frames_data),
            "frames": frames_data,
        }
        with json_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return json_path

    def _draw_hand_skeleton(self, rgb_frame, hand_obj: dict, line_color, dot_color) -> None:
        h, w, _ = rgb_frame.shape
        pts = [(int(lm["x"] * w), int(lm["y"] * h)) for lm in hand_obj["landmarks"]]
        for a, b in HAND_CONNECTIONS:
            cv2.line(rgb_frame, pts[a], pts[b], line_color, 2)
        for x, y in pts:
            cv2.circle(rgb_frame, (x, y), 3, dot_color, -1)

    def _draw_joystick_gizmo(self, rgb_frame, mstate: MovementState) -> None:
        if not mstate.active or mstate.anchor is None or mstate.current_pos is None:
            return
        h, w, _ = rgb_frame.shape
        ax, ay = int(mstate.anchor[0] * w), int(mstate.anchor[1] * h)
        cx, cy = int(mstate.current_pos[0] * w), int(mstate.current_pos[1] * h)
        ry_max = int(mstate.max_radius * h)
        rx_max = int(ry_max)  # vì max_radius đang tính theo đơn vị chiều cao đẳng hướng
        ry_dead = int(mstate.deadzone_radius * h)
        rx_dead = int(ry_dead)

        ring_color = (255, 195, 80) if mstate.pinch_recentering else (
            (90, 215, 255) if mstate.mode == MOVE_MODE_JOYSTICK else (140, 240, 170)
        )
        cv2.ellipse(rgb_frame, (ax, ay), (rx_max, ry_max), 0, 0, 360, ring_color, 2)
        cv2.ellipse(rgb_frame, (ax, ay), (rx_dead, ry_dead), 0, 0, 360, (150, 160, 175), 1)
        cv2.line(rgb_frame, (ax, ay), (cx, cy), (255, 235, 110), 2)
        cv2.circle(rgb_frame, (cx, cy), 7, (255, 210, 60), -1)

    def _run(self) -> None:
        cap = cv2.VideoCapture(self.cam_index)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, CAM_FPS)

        if not cap.isOpened():
            with self.lock:
                self.camera_available = False
                self.live_debug = "Khong co Webcam (dung phim WASD + G/Space)"
            return

        with self.lock:
            self.camera_available = True

        both_history: deque[dict] = deque()
        right_history: deque[dict] = deque()
        last_eval_time = 0.0
        start_time = time.monotonic()
        prev_loop = start_time
        fps_est = 30.0
        video_writer = None

        try:
            with HandTracker() as tracker:
                while self.running and cap.isOpened():
                    success, frame = cap.read()
                    if not success:
                        time.sleep(0.01)
                        continue

                    now = time.monotonic()
                    dt = now - prev_loop
                    prev_loop = now
                    if dt > 0:
                        fps_est = 0.9 * fps_est + 0.1 * (1.0 / dt)

                    frame = cv2.flip(frame, 1)
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    timestamp_ms = int((now - start_time) * 1000)

                    result = tracker.detect(rgb_frame, timestamp_ms)
                    split = split_user_hands(result)

                    with self.lock:
                        if self._reload_flag:
                            both_history.clear()
                            right_history.clear()
                            self._reload_flag = False
                        templates = self._templates
                        mstate = self._movement_ctrl.update(split.user_left_hand, now)
                        rec_state = self._rec_state
                        rec_skill = self._rec_skill
                        rec_start = self._rec_start

                    # Vẽ khung xương tay trái + vòng tròn đánh dấu điểm đầu ngón giữa (12)
                    if split.user_left_hand is not None:
                        self._draw_hand_skeleton(rgb_frame, split.user_left_hand, (70, 185, 255), (255, 220, 80))
                        if len(split.user_left_hand["landmarks"]) > 12:
                            fh, fw, _ = rgb_frame.shape
                            tip = split.user_left_hand["landmarks"][12]
                            cv2.circle(rgb_frame, (int(tip["x"] * fw), int(tip["y"] * fh)), 8, (92, 240, 255), 2)
                    self._draw_joystick_gizmo(rgb_frame, mstate)

                    if split.user_right_hand is not None:
                        self._draw_hand_skeleton(rgb_frame, split.user_right_hand, (60, 245, 160), (255, 80, 90))

                    # Xử lý ghi mẫu ngay trong game nếu đang bật ở Tàng Kinh Các
                    lab_rgb = rgb_frame.copy()
                    if rec_state == "COUNTDOWN":
                        elapsed = now - rec_start
                        remain = max(0.0, self._rec_countdown_sec - elapsed)
                        cv2.putText(lab_rgb, f"CHUAN BI: {remain:.1f}s", (160, 180), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 215, 75), 3)
                        if elapsed >= self._rec_countdown_sec:
                            gesture_dir = TEMPLATES_DIR / rec_skill
                            gesture_dir.mkdir(parents=True, exist_ok=True)
                            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                            vpath = gesture_dir / f"{rec_skill}_{stamp}.mp4"
                            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                            video_writer = cv2.VideoWriter(str(vpath), fourcc, float(max(15.0, min(60.0, round(fps_est, 1)))), (CAM_WIDTH, CAM_HEIGHT))
                            with self.lock:
                                self._rec_state = "RECORDING"
                                self._rec_start = now
                                self._rec_frames = []
                                self._rec_status = f"Dang ghi [{rec_skill}]..."
                    elif rec_state == "RECORDING":
                        elapsed = now - rec_start
                        remain = max(0.0, self._rec_duration_sec - elapsed)
                        frame_entry = {
                            "timestamp_ms": timestamp_ms,
                            "num_hands_detected": len(split.all_hands),
                            "hands": split.all_hands,
                        }
                        if video_writer is not None:
                            video_writer.write(cv2.cvtColor(rgb_frame, cv2.COLOR_RGB2BGR))
                        cv2.rectangle(lab_rgb, (4, 4), (CAM_WIDTH - 4, CAM_HEIGHT - 4), (255, 70, 85), 4)
                        cv2.putText(lab_rgb, f"GHI [{rec_skill}]: {remain:.1f}s", (24, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 85, 95), 2)
                        with self.lock:
                            self._rec_frames.append(frame_entry)
                            if elapsed >= self._rec_duration_sec:
                                saved_frames = list(self._rec_frames)
                                self._rec_frames = []
                                self._rec_state = "IDLE"
                            else:
                                saved_frames = None
                        if saved_frames is not None:
                            if video_writer is not None:
                                video_writer.release()
                                video_writer = None
                            saved_path = self._save_recorded_sample(rec_skill, saved_frames, fps_est)
                            new_templates = load_templates(TEMPLATES_DIR)
                            with self.lock:
                                self._templates = new_templates
                                self._reload_flag = True
                                self._rec_status = f"Da luu: {saved_path.name}"

                    # Cửa sổ trượt DTW
                    both_history.append({"time_sec": now, "hands": split.all_hands})
                    right_history.append(
                        {
                            "time_sec": now,
                            "hands": [split.user_right_hand] if split.user_right_hand is not None else [],
                        }
                    )
                    cutoff = now - SLIDING_WINDOW_SEC
                    while both_history and both_history[0]["time_sec"] < cutoff:
                        both_history.popleft()
                    while right_history and right_history[0]["time_sec"] < cutoff:
                        right_history.popleft()

                    triggered_skill = None
                    triggered_score = 0.0
                    eval_debug = None
                    eval_scores = None

                    if templates and rec_state == "IDLE" and (now - last_eval_time) >= EVAL_INTERVAL_SEC:
                        last_eval_time = now
                        both_vecs = [frame_to_feature_vector(fr) for fr in both_history if fr.get("hands")]
                        rh_vecs = [frame_to_feature_vector(fr) for fr in right_history if fr.get("hands")]

                        both_seq = np.stack(both_vecs, axis=0) if len(both_vecs) >= 6 else None
                        rh_seq = np.stack(rh_vecs, axis=0) if len(rh_vecs) >= 6 else None

                        rh_motion = compute_motion_energy(rh_seq[:, :68] if rh_seq is not None else None)
                        both_motion = compute_motion_energy(both_seq)

                        if max(rh_motion, both_motion) >= MIN_HAND_MOTION:
                            best_skill, best_score, skill_scores = evaluate_live_windows(both_seq, rh_seq, templates)
                            eval_scores = skill_scores
                            eval_debug = f"{best_skill}: {best_score:.0f}%"
                            with self.lock:
                                if self._recognizer.try_trigger(best_skill, best_score, now, skill_scores):
                                    triggered_skill = best_skill
                                    triggered_score = best_score
                                    both_history.clear()
                                    right_history.clear()
                        else:
                            eval_debug = "Cho dong tac tay phai..."

                    mini_rgb = cv2.resize(rgb_frame, (PIP_WIDTH, PIP_HEIGHT))
                    cam_surf = pygame.image.frombuffer(mini_rgb.tobytes(), (PIP_WIDTH, PIP_HEIGHT), "RGB")

                    lab_scaled = cv2.resize(lab_rgb, (440, 248))
                    lab_surf = pygame.image.frombuffer(lab_scaled.tobytes(), (440, 248), "RGB")

                    with self.lock:
                        self.move_state = mstate
                        self.cam_surface = cam_surf
                        self.lab_surface = lab_surf
                        if eval_scores is not None:
                            self.last_skill_scores = eval_scores
                        if eval_debug is not None:
                            self.live_debug = eval_debug
                        elif not templates:
                            self.live_debug = "Chua co mau trong gesture_templates"
                        if triggered_skill is not None:
                            self.skill_queue.append((triggered_skill, triggered_score))
                        self.cooldowns_snapshot = {
                            k: self._recognizer.remaining_cooldown(k, now)
                            for k in templates.keys()
                        }
        finally:
            if video_writer is not None:
                video_writer.release()
            cap.release()
