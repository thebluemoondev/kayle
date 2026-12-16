"""Kiểm chứng một lượt động tác tay với bộ mẫu DTW trong gesture_templates/."""

import time

import cv2
import numpy as np

from ai_cam.config import (
    CAM_INDEX,
    DEFAULT_UNLOCK_THRESHOLD,
    HAND_CONNECTIONS,
    SLIDING_WINDOW_SEC,
    TEMPLATES_DIR,
)
from ai_cam.features import frame_to_feature_vector
from ai_cam.gesture_dtw import evaluate_live_windows, load_templates
from ai_cam.hand_tracker import HandTracker, split_user_hands


def main() -> None:
    templates = load_templates(TEMPLATES_DIR)
    if not templates:
        print(f"Chua tim thay mau dong tac hop le trong '{TEMPLATES_DIR}'.")
        return

    print("Da tai cac ky nang mau:")
    for k, v in templates.items():
        hand_type = "2 tay" if v.is_two_handed else "1 tay (phai)"
        print(f"  - {k}: {len(v.samples_2h)} mau ({hand_type})")

    cap = cv2.VideoCapture(CAM_INDEX)
    if not cap.isOpened():
        raise RuntimeError("Khong mo duoc webcam (VideoCapture(0)).")

    state = "IDLE"
    test_start_time = 0.0
    both_frames: list[dict] = []
    rh_frames: list[dict] = []
    result_banner = "Nhan 's' de thuc hien dong tac kiem chung | 'q' thoat"
    unlocked_skill = None
    start_time = time.monotonic()

    try:
        with HandTracker() as tracker:
            while cap.isOpened():
                success, frame = cap.read()
                if not success:
                    break

                now = time.monotonic()
                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                timestamp_ms = int((now - start_time) * 1000)
                result = tracker.detect(rgb_frame, timestamp_ms)
                split = split_user_hands(result)

                if result.hand_landmarks:
                    for hand_lms in result.hand_landmarks:
                        pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_lms]
                        for a, b in HAND_CONNECTIONS:
                            cv2.line(frame, pts[a], pts[b], (0, 255, 0), 2)
                        for x, y in pts:
                            cv2.circle(frame, (x, y), 3, (0, 0, 255), -1)

                if state == "TESTING":
                    both_frames.append({"hands": split.all_hands})
                    rh_frames.append({"hands": [split.user_right_hand] if split.user_right_hand else []})
                    elapsed = now - test_start_time
                    remain = max(0.0, SLIDING_WINDOW_SEC - elapsed)
                    cv2.rectangle(frame, (5, 5), (w - 5, h - 5), (0, 255, 255), 4)
                    cv2.putText(
                        frame,
                        f"DANG KIEM CHUNG: {remain:.1f}s",
                        (20, 75),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 255),
                        2,
                    )

                    if elapsed >= SLIDING_WINDOW_SEC:
                        both_vecs = [frame_to_feature_vector(fr) for fr in both_frames if fr.get("hands")]
                        rh_vecs = [frame_to_feature_vector(fr) for fr in rh_frames if fr.get("hands")]
                        both_seq = np.stack(both_vecs, axis=0) if len(both_vecs) >= 5 else None
                        rh_seq = np.stack(rh_vecs, axis=0) if len(rh_vecs) >= 5 else None

                        if both_seq is not None or rh_seq is not None:
                            best_skill, best_score, all_scores = evaluate_live_windows(both_seq, rh_seq, templates)
                            scores_str = " | ".join(f"{k}:{v:.1f}%" for k, v in all_scores.items())
                            print(f"[DTW] {scores_str} -> Best: {best_skill} ({best_score:.1f}%)")
                            if best_score >= DEFAULT_UNLOCK_THRESHOLD:
                                unlocked_skill = best_skill
                                result_banner = f"MO KHOA: {best_skill} ({best_score:.1f}%)"
                            else:
                                unlocked_skill = None
                                result_banner = (
                                    f"CHUA DAT: {best_skill} ({best_score:.1f}% < {DEFAULT_UNLOCK_THRESHOLD:.0f}%)"
                                )
                        else:
                            unlocked_skill = None
                            result_banner = "Khong nhan du tay trong luc kiem chung"

                        state = "IDLE"
                        both_frames = []
                        rh_frames = []

                banner_color = (0, 255, 0) if unlocked_skill else (0, 200, 255)
                cv2.putText(frame, result_banner, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, banner_color, 2)
                cv2.putText(
                    frame,
                    f"Nguong: {DEFAULT_UNLOCK_THRESHOLD:.0f}% | 's' kiem chung | 'q' thoat",
                    (20, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2,
                )

                cv2.imshow("Gesture DTW Verifier", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("s") and state == "IDLE":
                    state = "TESTING"
                    test_start_time = time.monotonic()
                    both_frames = []
                    rh_frames = []
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
