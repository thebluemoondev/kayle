"""Xem trước khung xương bàn tay MediaPipe qua Webcam (chạy: python -m ai_cam.tools.hand_preview)."""

import time

import cv2

from ai_cam.config import CAM_INDEX, HAND_CONNECTIONS
from ai_cam.hand_tracker import HandTracker


def main() -> None:
    cap = cv2.VideoCapture(CAM_INDEX)
    if not cap.isOpened():
        raise RuntimeError("Khong mo duoc webcam (VideoCapture(0)).")

    start_time = time.monotonic()

    try:
        with HandTracker() as tracker:
            while cap.isOpened():
                success, frame = cap.read()
                if not success:
                    break

                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                timestamp_ms = int((time.monotonic() - start_time) * 1000)
                result = tracker.detect(rgb_frame, timestamp_ms)

                if result.hand_landmarks:
                    for i, hand_lms in enumerate(result.hand_landmarks):
                        pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_lms]
                        for start_idx, end_idx in HAND_CONNECTIONS:
                            cv2.line(frame, pts[start_idx], pts[end_idx], (0, 255, 0), 2)
                        for x, y in pts:
                            cv2.circle(frame, (x, y), 4, (0, 0, 255), -1)

                        if result.handedness and i < len(result.handedness):
                            label = result.handedness[i][0].category_name
                            wrist_x, wrist_y = pts[0]
                            cv2.putText(
                                frame,
                                label,
                                (wrist_x, wrist_y - 10),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.7,
                                (255, 255, 0),
                                2,
                            )

                cv2.imshow("MediaPipe Hand Detection", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
