"""Công cụ thu mẫu động tác tay (JSON + MP4) lưu vào gesture_templates/<skill_name>/."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import time

import cv2

from ai_cam.config import CAM_INDEX, HAND_CONNECTIONS, TEMPLATES_DIR
from ai_cam.hand_tracker import HandTracker, extract_hands_from_result

RECORD_DURATION_SEC = 1.8
COUNTDOWN_SEC = 2.0


def prompt_gesture_name(current_name: str) -> str:
    print(f"\nTen dong tac hien tai: '{current_name}'")
    new_name = input("Nhap ten dong tac moi (Enter de giu nguyen): ").strip()
    return new_name if new_name else current_name


def create_video_writer(video_path: Path, width: int, height: int, fps: float) -> cv2.VideoWriter:
    safe_fps = float(max(10.0, min(60.0, round(fps, 1))))
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(video_path), fourcc, safe_fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"Khong khoi tao duoc VideoWriter tai: {video_path}")
    return writer


def save_json_sample(
    json_path: Path,
    gesture_name: str,
    video_filename: str,
    frames_data: list,
    fps_est: float,
    frame_size: tuple[int, int],
) -> None:
    payload = {
        "gesture_name": gesture_name,
        "video_file": video_filename,
        "recorded_at": datetime.now().isoformat(),
        "duration_sec": RECORD_DURATION_SEC,
        "estimated_fps": round(fps_est, 2),
        "frame_width": frame_size[0],
        "frame_height": frame_size[1],
        "num_frames": len(frames_data),
        "frames": frames_data,
    }
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def main(initial_skill: str = "default_skill") -> None:
    cap = cv2.VideoCapture(CAM_INDEX)
    if not cap.isOpened():
        raise RuntimeError("Khong mo duoc webcam (VideoCapture(0)).")

    gesture_name = initial_skill
    state = "IDLE"  # IDLE | COUNTDOWN | RECORDING
    state_start_time = 0.0
    recorded_frames: list[dict] = []
    video_writer = None
    current_json_path: Path | None = None
    current_video_path: Path | None = None

    status_message = "Nhan 'n' doi ten skill | 'r' ghi (JSON + MP4) | 'q' thoat"
    message_until = 0.0

    start_time = time.monotonic()
    prev_loop_time = start_time
    fps_est = 30.0

    print("Huong dan: Nhan 'n' de dat ten dong tac, 'r' de bat dau ghi (JSON + MP4), 'q' de thoat.")

    with HandTracker() as tracker:
        try:
            while cap.isOpened():
                success, frame = cap.read()
                if not success:
                    break

                now = time.monotonic()
                dt = now - prev_loop_time
                prev_loop_time = now
                if dt > 0:
                    fps_est = 0.9 * fps_est + 0.1 * (1.0 / dt)

                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                timestamp_ms = int((now - start_time) * 1000)

                result = tracker.detect(rgb_frame, timestamp_ms)
                hands_list = extract_hands_from_result(result)

                clean_vis_frame = frame.copy()
                if result.hand_landmarks:
                    for i, hand_lms in enumerate(result.hand_landmarks):
                        pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_lms]
                        for a, b in HAND_CONNECTIONS:
                            cv2.line(clean_vis_frame, pts[a], pts[b], (0, 255, 0), 2)
                        for x, y in pts:
                            cv2.circle(clean_vis_frame, (x, y), 3, (0, 0, 255), -1)
                        if result.handedness and i < len(result.handedness):
                            label = result.handedness[i][0].category_name
                            cv2.putText(
                                clean_vis_frame,
                                label,
                                (pts[0][0], pts[0][1] - 10),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.65,
                                (255, 255, 0),
                                2,
                            )

                display_frame = clean_vis_frame.copy()
                num_hands_now = len(hands_list)

                if state == "COUNTDOWN":
                    elapsed = now - state_start_time
                    remain = max(0.0, COUNTDOWN_SEC - elapsed)
                    cv2.putText(
                        display_frame,
                        f"CHUAN BI: {remain:.1f}s",
                        (w // 2 - 130, h // 2),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1.1,
                        (0, 255, 255),
                        3,
                    )
                    if elapsed >= COUNTDOWN_SEC:
                        gesture_dir = TEMPLATES_DIR / gesture_name
                        gesture_dir.mkdir(parents=True, exist_ok=True)
                        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                        base_name = f"{gesture_name}_{stamp}"

                        current_json_path = gesture_dir / f"{base_name}.json"
                        current_video_path = gesture_dir / f"{base_name}.mp4"
                        video_writer = create_video_writer(current_video_path, w, h, fps_est)

                        recorded_frames = []
                        state = "RECORDING"
                        state_start_time = now

                elif state == "RECORDING":
                    elapsed = now - state_start_time
                    recorded_frames.append(
                        {
                            "timestamp_ms": timestamp_ms,
                            "num_hands_detected": len(hands_list),
                            "hands": hands_list,
                        }
                    )
                    if video_writer is not None:
                        video_writer.write(clean_vis_frame)

                    remain = max(0.0, RECORD_DURATION_SEC - elapsed)
                    cv2.rectangle(display_frame, (5, 5), (w - 5, h - 5), (0, 0, 255), 4)
                    cv2.putText(
                        display_frame,
                        f"DANG GHI [{gesture_name}]: {remain:.1f}s ({len(recorded_frames)} frames)",
                        (20, 75),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.75,
                        (0, 0, 255),
                        2,
                    )

                    if elapsed >= RECORD_DURATION_SEC:
                        if video_writer is not None:
                            video_writer.release()
                            video_writer = None

                        if current_json_path is not None and current_video_path is not None:
                            save_json_sample(
                                json_path=current_json_path,
                                gesture_name=gesture_name,
                                video_filename=current_video_path.name,
                                frames_data=recorded_frames,
                                fps_est=fps_est,
                                frame_size=(w, h),
                            )
                            print(f"[OK] Da luu JSON : {current_json_path}")
                            print(f"[OK] Da luu VIDEO: {current_video_path}")
                            status_message = f"Da luu JSON + MP4 cho '{gesture_name}'"
                            message_until = now + 3.0

                        current_json_path = None
                        current_video_path = None
                        recorded_frames = []
                        state = "IDLE"

                cv2.putText(
                    display_frame,
                    f"Skill: {gesture_name} | Hands: {num_hands_now} | State: {state}",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2,
                )

                active_msg = (
                    status_message
                    if now < message_until
                    else "Nhan 'n' doi ten | 'r' ghi (JSON + MP4) | 'q' thoat"
                )
                cv2.putText(
                    display_frame,
                    active_msg,
                    (20, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 180),
                    2,
                )

                cv2.imshow("Gesture & Video Recorder", display_frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("n") and state == "IDLE":
                    gesture_name = prompt_gesture_name(gesture_name)
                    cv2.waitKey(1)
                elif key == ord("r") and state == "IDLE":
                    state = "COUNTDOWN"
                    state_start_time = time.monotonic()
        finally:
            if video_writer is not None:
                video_writer.release()
            cap.release()
            cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Thu mau dong tac tay JSON + MP4")
    parser.add_argument("--skill", default="default_skill", help="Ten thu muc/dong tac mac dinh")
    args = parser.parse_args()
    main(initial_skill=args.skill)
