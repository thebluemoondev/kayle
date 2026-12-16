"""Xuất video HD 1280x720 full màn hình sắc nét từ bản quay gốc (cắt UI/viền, xóa con trỏ chuột, nâng nét 2 tầng)."""

from pathlib import Path
import shutil
import tempfile
import cv2
import imageio_ffmpeg
import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PRIMARY_ORIG_SRC = PROJECT_ROOT / "Quay màn hình 2026-12-06 220723.mp4"
BACKUP_ORIG_SRC = PROJECT_ROOT / "assets" / "sources" / "viduvankiem.mp4"
LEGACY_PIXEL_SRC = PROJECT_ROOT / "assets" / "sources" / "nhat_kiem_doat_thien_dia_hdr_pixel.mp4"
OUT_PATH = PROJECT_ROOT / "assets" / "cutscenes" / "nhat_kiem_doat_thien_dia_hd.mp4"
LEGACY_PATH = PROJECT_ROOT / "assets" / "cutscenes" / "nhat_kiem_doat_thien_dia_pixel.mp4"

TARGET_W = 1280
TARGET_H = 720
TARGET_FPS = 30.0
TARGET_DURATION_SEC = 12.8
TARGET_FRAMES = int(round(TARGET_DURATION_SEC * TARGET_FPS))  # 384 frames

# Khung hình cắt sạch (bỏ màn hình TFT đầu/cuối, bỏ nút player y < 90 và viền trắng phải x >= 444)
TRIM_START_FRAME = 32
TRIM_END_FRAME = 348
CLEAN_RIGHT_X = 444
SAFE_TOP_Y = 90
CROP_H = 260  # 444x260 (~16:9 tự nhiên 1.04x), giữ khuôn mặt & cánh/kiếm không bị kéo giãn

# Quỹ đạo lia máy dọc mượt theo từng cảnh chính (frame gốc -> y0)
CAMERA_KEYFRAMES: tuple[tuple[int, float], ...] = (
    (32, 150.0),   # Mây vàng bùng lên
    (50, 116.0),   # Nữ kiếm tiên hiện ra
    (92, 116.0),   # Giữ trọn khuôn mặt & đôi cánh vàng
    (112, 128.0),  # Sét đánh xuống đài sen
    (135, 94.0),   # Thần tượng vàng vươn lên
    (156, 94.0),   # Cận cảnh gương mặt thần tượng vàng
    (174, 175.0),  # Bắt kiếm quyết & bung cánh thần
    (198, 175.0),  # Giữ toàn cảnh thần tượng
    (226, 235.0),  # Cự kiếm pha lê xé mây lao xuống
    (252, 248.0),  # Cự kiếm giáng xuống đất + sét nổ
    (305, 248.0),  # Cột lửa & sóng xung kích
    (348, 232.0),  # Đá vỡ & mây tan
)


def _interp_camera_y0(frame_idx: int, sh: int) -> int:
    if frame_idx <= CAMERA_KEYFRAMES[0][0]:
        y0 = CAMERA_KEYFRAMES[0][1]
    elif frame_idx >= CAMERA_KEYFRAMES[-1][0]:
        y0 = CAMERA_KEYFRAMES[-1][1]
    else:
        y0 = CAMERA_KEYFRAMES[0][1]
        for (f0, y_a), (f1, y_b) in zip(CAMERA_KEYFRAMES, CAMERA_KEYFRAMES[1:]):
            if f0 <= frame_idx <= f1:
                t = (frame_idx - f0) / max(1, f1 - f0)
                # Smoothstep ease-in-out cho chuyển cảnh êm
                t_smooth = t * t * (3.0 - 2.0 * t)
                y0 = y_a + (y_b - y_a) * t_smooth
                break
    return max(SAFE_TOP_Y, min(sh - CROP_H - 10, int(round(y0))))


def _extract_cursor_template(raw_frames: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray] | None:
    """Tách mẫu con trỏ chuột Windows sạch từ frame mây vàng f=42 để xóa tự động bằng inpaint."""
    if len(raw_frames) <= 42:
        return None
    f42 = raw_frames[42]
    sub = f42[150:350, 150:300]
    gray = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)
    ys, xs = np.where(gray < 65)
    if len(xs) < 15:
        return None
    x0 = max(0, int(xs.min() + 150) - 2)
    y0 = max(0, int(ys.min() + 150) - 2)
    x1 = min(f42.shape[1], int(xs.max() + 150) + 3)
    y1 = min(f42.shape[0], int(ys.max() + 150) + 3)
    tmpl_bgr = f42[y0:y1, x0:x1]
    tmpl_gray = cv2.cvtColor(tmpl_bgr, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(tmpl_bgr, cv2.COLOR_BGR2HSV)
    mask = ((tmpl_gray < 110) | ((hsv[:, :, 1] < 40) & (hsv[:, :, 2] > 215))).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    return tmpl_gray, mask


def _remove_cursor(frame: np.ndarray, cursor_info: tuple[np.ndarray, np.ndarray] | None) -> tuple[np.ndarray, bool]:
    if cursor_info is None:
        return frame, False
    tmpl_gray, mask_t = cursor_info
    roi_y0, roi_y1 = 80, 560
    roi_x0, roi_x1 = 20, min(CLEAN_RIGHT_X, frame.shape[1])
    search_gray = cv2.cvtColor(frame[roi_y0:roi_y1, roi_x0:roi_x1], cv2.COLOR_BGR2GRAY)
    if search_gray.shape[0] < tmpl_gray.shape[0] or search_gray.shape[1] < tmpl_gray.shape[1]:
        return frame, False
    res = cv2.matchTemplate(search_gray, tmpl_gray, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if score < 0.72:
        return frame, False
    cx = loc[0] + roi_x0
    cy = loc[1] + roi_y0
    mh, mw = mask_t.shape[:2]
    full_mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    full_mask[cy : cy + mh, cx : cx + mw] = mask_t
    cleaned = cv2.inpaint(frame, full_mask, 3, cv2.INPAINT_TELEA)
    return cleaned, True


def _enhance_hd_frame(crop: np.ndarray, clahe: cv2.CLAHE) -> np.ndarray:
    """Nâng độ phân giải tiến cấp 2 tầng Lanczos4 + detailEnhance + CLAHE + tăng nét cạnh sắc cao."""
    # 1) Làm sạch nhẹ nhiễu nén H.264 ở độ phân giải gốc (giữ nguyên đường nét)
    c = cv2.bilateralFilter(crop, d=5, sigmaColor=14, sigmaSpace=7)

    # 2) Phóng tiến cấp 2x + tăng chi tiết cục bộ & siết viền anime sắc gọn
    ch, cw = c.shape[:2]
    mid = cv2.resize(c, (cw * 2, ch * 2), interpolation=cv2.INTER_LANCZOS4)
    det = cv2.detailEnhance(mid, sigma_s=8, sigma_r=0.14)
    mid = cv2.addWeighted(mid, 0.78, det, 0.22, 0)
    blur_m = cv2.GaussianBlur(mid, (0, 0), sigmaX=0.9)
    mid = cv2.addWeighted(mid, 1.80, blur_m, -0.80, 0)
    mid = cv2.bilateralFilter(mid, d=5, sigmaColor=14, sigmaSpace=6)

    # 3) Phóng lên chuẩn 1280x720 bằng Lanczos4
    up = cv2.resize(mid, (TARGET_W, TARGET_H), interpolation=cv2.INTER_LANCZOS4)

    # 4) Cân bằng tương phản cục bộ trong không gian LAB + tăng độ trong màu nhẹ
    lab = cv2.cvtColor(up, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    l_eq = clahe.apply(l_ch)
    l_mix = cv2.addWeighted(l_eq, 0.36, l_ch, 0.64, 0)
    up = cv2.cvtColor(cv2.merge((l_mix, a_ch, b_ch)), cv2.COLOR_LAB2BGR)
    hsv = cv2.cvtColor(up, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.07, 0, 255)
    up = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    # 5) Làm nét 2 tầng sắc cao (cấu trúc + vi chi tiết cạnh)
    b1 = cv2.GaussianBlur(up, (0, 0), sigmaX=1.2)
    s1 = cv2.addWeighted(up, 2.15, b1, -1.15, 0)
    b2 = cv2.GaussianBlur(s1, (0, 0), sigmaX=0.55)
    s2 = cv2.addWeighted(s1, 1.48, b2, -0.48, 0)
    return np.clip(s2, 0, 255).astype(np.uint8)


def build_cutscene(src_path: Path, out_path: Path) -> tuple[int, float, int]:
    cap = cv2.VideoCapture(str(src_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Không mở được video nguồn: {src_path}")

    raw_frames: list[np.ndarray] = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        raw_frames.append(frame)
    cap.release()

    if not raw_frames:
        raise RuntimeError(f"Video nguồn rỗng: {src_path}")

    sh, sw = raw_frames[0].shape[:2]
    is_orig_recording = (sw <= 500 and len(raw_frames) >= 360)

    clahe = cv2.createCLAHE(clipLimit=1.85, tileGridSize=(8, 8))
    cursor_info = _extract_cursor_template(raw_frames) if is_orig_recording else None
    cursor_cleaned = 0

    hd_src: list[np.ndarray] = []
    if is_orig_recording:
        start_f = TRIM_START_FRAME
        end_f = min(len(raw_frames) - 1, TRIM_END_FRAME)
        right_x = min(sw, CLEAN_RIGHT_X)
        for idx in range(start_f, end_f + 1):
            frame, cleaned = _remove_cursor(raw_frames[idx], cursor_info)
            if cleaned:
                cursor_cleaned += 1
            y0 = _interp_camera_y0(idx, sh)
            crop = frame[y0 : y0 + CROP_H, 0:right_x]
            hd_src.append(_enhance_hd_frame(crop, clahe))
    else:
        src_max = max(1, len(raw_frames) - 1)
        crop_h = min(sh, int(round(sw * 9.0 / 16.0)))
        for idx, frame in enumerate(raw_frames):
            cy = int(round(sh * (0.35 + 0.12 * (idx / src_max))))
            y0 = max(0, min(sh - crop_h, cy - crop_h // 2))
            hd_src.append(_enhance_hd_frame(frame[y0 : y0 + crop_h, 0:sw], clahe))

    hd_max = len(hd_src) - 1
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_out = Path(tmpdir) / out_path.name
        writer = imageio_ffmpeg.write_frames(
            str(tmp_out),
            (TARGET_W, TARGET_H),
            pix_fmt_in="bgr24",
            fps=TARGET_FPS,
            codec="libx264",
            macro_block_size=1,
            output_params=["-crf", "12", "-preset", "medium", "-movflags", "+faststart"],
        )
        writer.send(None)

        for i in range(TARGET_FRAMES):
            pos = (i / max(1, TARGET_FRAMES - 1)) * hd_max
            i0 = int(pos)
            i1 = min(hd_max, i0 + 1)
            frac = pos - i0
            if frac < 0.08 or i0 == i1:
                frame_out = hd_src[i0]
            elif frac > 0.92:
                frame_out = hd_src[i1]
            else:
                frame_out = cv2.addWeighted(hd_src[i0], 1.0 - frac, hd_src[i1], frac, 0)
            writer.send(np.ascontiguousarray(frame_out))

        writer.close()
        shutil.copyfile(tmp_out, out_path)
        try:
            shutil.copyfile(tmp_out, LEGACY_PATH)
        except PermissionError:
            pass

    return TARGET_FRAMES, TARGET_FRAMES / TARGET_FPS, cursor_cleaned


def main() -> None:
    if PRIMARY_ORIG_SRC.exists():
        src = PRIMARY_ORIG_SRC
    elif BACKUP_ORIG_SRC.exists():
        src = BACKUP_ORIG_SRC
    else:
        src = LEGACY_PIXEL_SRC
    frames, dur, cleaned = build_cutscene(src, OUT_PATH)
    print(
        f"Built clean full-screen HD 1280x720 {OUT_PATH} "
        f"({frames} frames @ {TARGET_FPS} fps = {dur:.2f}s, cursor removed on {cleaned} frames) from {src.name}"
    )


if __name__ == "__main__":
    main()
