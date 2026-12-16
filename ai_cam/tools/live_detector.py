"""Nhận diện chiêu thức tay liên tục qua Webcam (dùng cho test độc lập mô-đun AI)."""

from collections import deque
import time

import cv2
import numpy as np

from ai_cam.config import (
    CAM_INDEX,
    DEFAULT_UNLOCK_THRESHOLD,
    EVAL_INTERVAL_SEC,
    HAND_CONNECTIONS,
    MIN_HAND_MOTION,
    SLIDING_WINDOW_SEC,
    TEMPLATES_DIR,
)
from ai_cam.features import SINGLE_HAND_STATIC_DIM, compute_motion_energy, frame_to_feature_vector
from ai_cam.gesture_dtw import (
    GestureRecognizerState,
    evaluate_live_windows,
    load_templates,
)
from ai_cam.hand_tracker import HandTracker, split_user_hands


def main() -> None:
    templates = load_templates(TEMPLATES_DIR)
    if not templates:
        print(f"Chua tim thay mau dong tac trong '{TEMPLATES_DIR}'.")
        return

    print("Da tai mau nhan dien lien tuc:")
    for k, v in templates.items():
        hand_type = "2 tay" if v.is_two_handed else "1 tay (phai)"
        print(f"  - {k}: {len(v.samples_2h)} mau ({hand_type})")

    cap = cv2.VideoCapture(CAM_INDEX)
    if not cap.isOpened():
        raise RuntimeError("Khong mo duoc webcam (VideoCapture(0)).")

    both_history: deque[dict] = deque()
    right_history: deque[dict] = deque()
    recognizer = GestureRecognizerState()

    last_eval_time = 0.0
    active_banner_until = 0.0
    active_banner_text = "Dang theo doi cu chi lien tuc..."
    last_best_skill = "NONE"
    last_best_score = 0.0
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

                both_history.append({"time_sec": now, "hands": split.all_hands})
                right_history.append(
                    {
                        "time_sec": now,
                        "hands": [split.user_right_hand] if split.user_right_hand else [],
                    }
                )
                cutoff = now - SLIDING_WINDOW_SEC
                while both_history and both_history[0]["time_sec"] < cutoff:
                    both_history.popleft()
                while right_history and right_history[0]["time_sec"] < cutoff:
                    right_history.popleft()

                if result.hand_landmarks:
                    for hand_lms in result.hand_landmarks:
                        pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_lms]
                        for a, b in HAND_CONNECTIONS:
                            cv2.line(frame, pts[a], pts[b], (0, 255, 0), 2)
                        for x, y in pts:
                            cv2.circle(frame, (x, y), 3, (0, 0, 255), -1)

                if (now - last_eval_time) >= EVAL_INTERVAL_SEC:
                    last_eval_time = now
                    both_vecs = [frame_to_feature_vector(fr) for fr in both_history if fr.get("hands")]
                    rh_vecs = [frame_to_feature_vector(fr) for fr in right_history if fr.get("hands")]

                    both_seq = np.stack(both_vecs, axis=0) if len(both_vecs) >= 6 else None
                    rh_seq = np.stack(rh_vecs, axis=0) if len(rh_vecs) >= 6 else None
                    rh_motion = compute_motion_energy(rh_seq[:, :SINGLE_HAND_STATIC_DIM] if rh_seq is not None else None)
                    both_motion = compute_motion_energy(both_seq)

                    if max(rh_motion, both_motion) >= MIN_HAND_MOTION:
                        best_skill, best_score, skill_scores = evaluate_live_windows(both_seq, rh_seq, templates)
                        last_best_skill = best_skill
                        last_best_score = best_score
                        if recognizer.try_trigger(best_skill, best_score, now, skill_scores):
                            active_banner_until = now + 1.5
                            active_banner_text = f"KICH HOAT: {best_skill} ({best_score:.1f}%)"
                            both_history.clear()
                            right_history.clear()
                            print(f"[SKILL TRIGGERED] {best_skill} ({best_score:.1f}%)")

                if now < active_banner_until:
                    banner_text = active_banner_text
                    banner_color = (0, 255, 0)
                else:
                    banner_text = (
                        f"Live DTW -> {last_best_skill} ({last_best_score:.1f}%) | "
                        f"Nguong: {DEFAULT_UNLOCK_THRESHOLD:.0f}%"
                    )
                    banner_color = (255, 255, 255)

                cv2.putText(frame, banner_text, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.68, banner_color, 2)
                cv2.putText(
                    frame,
                    "Nhan 'q' de thoat",
                    (20, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    (0, 255, 180),
                    2,
                )

                cv2.imshow("Live Gesture Detector", frame)
                if (cv2.waitKey(1) & 0xFF) == ord("q"):
                    break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
