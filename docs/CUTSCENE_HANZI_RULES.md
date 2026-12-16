# Bộ Quy Tắc Hoạt Họa & Khai Chiêu Chữ Hán Tuyệt Kỹ

Tài liệu này ghi nhận chuẩn thiết kế cho toàn bộ **Tuyệt Kỹ (`UltimateComboSpec`)** trong *Ngự Kiếm Giang Hồ*.

---

## 1. Pha Mở Đầu Màn Đen + Chữ Hán Đồng Bộ Giọng Đọc
1. **Màn đen trước hoạt họa (`intro_duration = 1.85s`)**:
   - Khi kích hoạt Tuyệt Kỹ, game chuyển ngay sang nền đen thuần `(3, 4, 7)` trước khi chiếu video/hoạt ảnh và **chỉ phát giọng lồng tiếng Trung Quốc (`*_voice.ogg`) + tiếng rút kiếm (`summon`)**.
   - Nhạc nền/âm thanh hoạt họa (`play_cutscene_bgm`) chỉ bắt đầu khi `elapsed >= intro_duration` để khớp tuyệt đối 1:1 với video.
2. **Hiện từng chữ theo đúng nhịp đọc (`hanzi_timings`)**:
   - Mỗi chữ Hán giữ ẩn cho tới đúng mốc thời gian âm tiết của giọng đọc (`UltimateComboSpec.hanzi_timings`).
   - Chuẩn mốc thời gian hiện tại (giây, tính từ lúc màn đen mở):
     - `nhat_kiem_doat_thien_dia` (`一 剑 夺 天 地`): `(0.20, 0.48, 0.78, 1.04, 1.24)`
     - `thanh_lien_kiem_vuc` (`青 莲 剑 域`): `(0.20, 0.42, 0.68, 0.90)`
     - `cuu_tieu_than_loi` (`九 霄 神 雷 剑`): `(0.20, 0.44, 0.68, 0.92, 1.16)`
     - `vo_cuc_kiem_dao` (`无 极 剑 道`): `(0.20, 0.44, 0.72, 0.94)`
3. **Chữ cỡ lớn, kiểu chữ màu mè & đa sắc**:
   - Dùng `ThemeFonts.hanzi_big` kích thước **`148`** (`_load_cjk_font`: `simsun`, fallback `microsoftyahei`, `kaiti`, `fangsong`, `simhei`).
   - Mỗi ký tự được dựng sẵn qua `_make_colorful_hanzi_glyph(...)` gồm:
     - **Dải màu gradient 3 tầng + ánh kim (`hanzi_palette`)** trong lõi nét chữ.
     - **Viền vàng kim nổi `(255, 228, 128)`** + **viền mực tối `(18, 10, 30)`** tạo khối chữ màu mè sắc nét.
     - **Hào quang đa sắc tỏa ngoài**, vòng xung kích nở rộng khi vừa bật chữ, tia linh khí bắn tung (`_intro_sparks`), và vệt chém kiếm chạy theo từng chữ vừa đọc.

---

## 2. Giao Diện Khi Chiếu Hoạt Họa (`elapsed >= intro_duration`)
1. **Toàn màn hình, không rác UI**:
   - Chiếu full màn hình `1280x720` (`SCREEN_WIDTH x SCREEN_HEIGHT`), không thu nhỏ vào khung chữ nhật giữa màn hình.
   - **Không hiển thị** tiêu đề chiêu ở trên, **không hiển thị** công thức ấn phím ở dưới, và **không hiển thị** thanh tiến độ dưới đáy. Chỉ giữ gợi ý nhỏ góc phải dưới (`Nhấn [Space] hoặc Click để bỏ qua`).
   - Không vẽ vòng tròn vàng giữa màn hình.
2. **Chất liệu hợp lệ**:
   - Chỉ sử dụng hoạt ảnh tự dựng hoặc video pixel chuyển đổi nội bộ (`assets/cutscenes/*_pixel.mp4` + `.ogg`, không có con trỏ chuột). Không dùng video/nhạc tải ngoài.

---

## 3. Hiệu Ứng Sau Khi Kết Thúc Hoạt Họa
1. Khi hoạt họa kết thúc (`_finish_ultimate_cutscene`), triệu hồi **1 Đại Kiếm khổng lồ (`PlantedGiantSword`)** từ cột thiên quang lao từ trên trời xuống cắm sâu vào vùng mục tiêu (tạo hố nứt 3 vòng ấn pháp `GroundShadowDecal` + trận pháp Bát Quái `BaguaFormation`).
2. Sau khi kiếm cắm xuống đất, phát tiếng sấm sét (`lightning_strike` / `lightning_arc`) rõ nét và phóng **tia sét pha 3 màu xanh dương `(70, 188, 255)` – vàng `(255, 222, 92)` – tím `(192, 112, 255)`** tỏa ra **liên tục** (`arc_timer = 0.075s` cho tia điện quanh kiếm/sân + `pulses = 6` đợt sóng sét tam sắc gây sát thương toàn map).
3. Các hiệu ứng phụ đi kèm (cột sáng `LightPillar`, mưa kiếm `RainSwordVfx`, sóng xung kích đa sắc `ShockwaveRing`, hạt linh khí `spawn_tri_color_burst`) đồng bộ theo bảng màu tam sắc để phần hậu chiêu rực rỡ và liền mạch.

---

## 4. Checklist Khi Thêm Tuyệt Kỹ Mới
- [ ] Thêm `hanzi_title`, `hanzi_timings` (khớp từng âm tiết của `*_voice.ogg`), và `hanzi_palette` 3 màu rực rỡ vào `ULTIMATE_COMBOS` trong `game/systems/combo_chains.py`.
- [ ] Sinh file giọng đọc `assets/cutscenes/<combo_id>_voice.ogg` và đảm bảo âm tiết cuối phát xong trước `intro_duration` (`1.85s`).
- [ ] Chạy `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` sau khi chỉnh sửa.
