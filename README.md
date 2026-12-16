# Kayle: Thiên Dực Ngự Kiếm

**Kayle: Wings of Ten Thousand Swords** — Trò chơi hành động nhập vai 2D phong cách **Thủy Mặc Kiếm Hiệp** kết hợp **Thị giác máy tính (MediaPipe HandLandmarker + Sakoe-Chiba DTW + One-Euro Filter)**, cho phép người chơi dùng **cử chỉ tay qua webcam** (hoặc bàn phím) để điều khiển **Thiên Dực Kayle** thi triển kiếm quyết, tương tác cốt truyện, trang bị thần binh và khai mở **10 Đại Kiếm Trận** cùng **Tuyệt Kỹ Ẩn**.

<p align="center">
  <img src="docs/slide_images/01_main_menu_thuy_mac.png" alt="Menu chính Kayle: Thiên Dực Ngự Kiếm" width="49%" />
  <img src="docs/slide_images/04_stage1_bamboo_combat.png" alt="Chiến đấu Ải 1 Rừng Trúc Thanh Vân" width="49%" />
</p>
<p align="center">
  <img src="docs/slide_images/16_hub_thanh_dan_5npc.png" alt="Thánh Đàn Thanh Vân - Hub 5 NPC" width="49%" />
  <img src="docs/slide_images/17_equipment_paperdoll_uxui.png" alt="Hệ thống Trang Bị 6 ô & Ngoại Trang" width="49%" />
</p>

---

## Tính Năng Nổi Bật

### 1. Điều Khiển Bằng Thị Giác Máy Tính (`ai_cam/`)
- **Theo dõi bàn tay 21 điểm mốc**: Sử dụng **MediaPipe HandLandmarker** ở độ phân giải 16:9 (`640×360 @ 60 FPS`), tự động tách bạch tay trái / tay phải thật trên luồng nền riêng (`camera_worker.py`) để không làm tụt FPS game.
- **Trích xuất đặc trưng bất biến (`features.py`)**: Vector **68 chiều / tay** gồm 63 tọa độ 3D tịnh tiến theo cổ tay và chuẩn hóa theo độ dài bàn tay + 5 góc gập khớp ngón tay (độc lập góc xoay), kết hợp vận tốc động học `[Pose + Angles | Velocity]`.
- **Nhận diện chiêu thức bằng Sakoe-Chiba DTW (`gesture_dtw.py`)**: So khớp chuỗi thời gian trên cửa sổ trượt (`1.65s`), phân tách rõ chiêu **1 tay / 2 tay**, lọc nhiễu bằng năng lượng chuyển động tối thiểu, *margin rejection* (`>= 6.0` điểm so với chiêu hạng 2) và hồi chiêu riêng theo từng kỹ năng.
- **Di chuyển mượt theo đầu ngón giữa tay trái (`movement_controller.py`)**: Áp dụng **One-Euro Filter**, bù tỷ lệ khung hình 16:9 và hỗ trợ 2 chế độ:
  - *Joystick Động (Adaptive Floating Joystick)*: chụm ngón cái + trỏ hoặc nhấn `C` để đặt lại tâm.
  - *Vùng Màn Hình (Screen-Zone)*: ánh xạ trực tiếp vị trí tay ở nửa trái khung hình.
- **Thân pháp Tự Né Quái (`auto_pilot.py`)**: Bật/tắt nhanh bằng phím `A` để AI hỗ trợ né đạn, né đòn lao của Boss và giữ cự ly thả diều khi tập trung kết ấn bằng tay.
- **Tàng Kinh Các Studio**: Tích hợp sẵn trong game để đo phần trăm khớp DTW theo thời gian thực và thu mẫu động tác tay mới (lưu JSON ngay vào `gesture_templates/`).

### 2. Cốt Truyện Sống, Thánh Đàn Hub & 5 NPC Tương Tác
- **Cốt truyện 4 Chương + Đại Kết Cục (`story_director.py`)**: Các đoạn thoại diễn tiến song song ngay trong lúc chơi theo từng chương, từng ải, mốc diệt quái và khi Boss xuất hiện.
- **Thánh Đàn Thanh Vân (Hub Town)** quy tụ **5 NPC**:
  - *Lão Kiếm Sư Thanh Vân* (Võ Quán & Ải I) — Linh Dược, Kiếm Ý & nhiệm vụ *Thanh Tẩy Sơn Đạo*.
  - *Tiên Nữ Vân Nghê* (Thánh Đàn) — Tàng Bảo Các, Trang Bị & Ngoại Trang Thiên Dực.
  - *Sư Thái Vô Trần* (Ải II) — Phật Quang Kim Thân, Thiền Định & nhiệm vụ *Tịnh Hóa Cổ Tự*.
  - *Kiếm Linh Băng Ngọc* (Ải III) — Hàn Băng Kiếm Tâm & nhiệm vụ *Giải Phong Kiếm Trì*.
  - *Morgana — Tàn Ảnh Song Sinh* (Ải IV) — Hắc Quang Song Dực & nhiệm vụ *Phá Huyết Tế Đàn*.

### 3. 5 Khu Vực, 4 Đại Boss & Hệ Thống Tu Tiên
| Khu vực | Chủ đề | Đại Boss |
| :--- | :--- | :--- |
| **Võ Quán Thanh Vân** | Luyện tập tự do (Dojo) | Mộc Nhân |
| **Ải I — Thanh Vân Sơn Đạo** | Rừng Trúc Sơn Tặc | **Hắc Phong Đao Khách** |
| **Ải II — Cổ Tự Hoang Phế** | Tà Đạo Trú Ngụ | **U Minh Tà Sư** |
| **Ải III — Hàn Băng Kiếm Trì** | Tuyết Vực Vô Cực | **Băng Cung Yêu Hậu** |
| **Ải IV — Huyết Ma Tế Đàn** | Quyết Chiến Đỉnh Tế Đàn | **Huyết Ma Lão Tổ** |

- Tùy chọn **Max quái / map (`100–1000`, bước `100`)** ngay trong Menu hoặc Cài đặt.
- Cứ mỗi **100 quái** bị hạ sẽ chọn 1 trong 3 **Phúc Chúc Đột Phá** (bao gồm `+1 Kiếm Gọi Tối Đa` để hội tụ đủ 5 thanh kiếm), đồng thời quái mạnh dần và triệu hồi Boss tăng tiến.
- Hệ thống **Cảnh giới Tu Tiên** (*Luyện Khí → Hóa Thần*), **Thẻ Tâm Pháp**, **Trang Bị 6 ô** (*Thiên Quán, Chiến Bào, Kinh Công Hài, Thánh Kiếm, Linh Giới, Hộ Mệnh Phù* với 6 bậc phẩm chất) và **4 bộ Ngoại Trang Thiên Dực** thay đổi hào quang, màu cánh và màu phi kiếm.

### 4. Tuyệt Kỹ Ẩn & 10 Đại Kiếm Trận Sàn
Thực hiện liên hoàn các ấn kỹ năng (`G`: *Gọi Kiếm*, `Space`: *Vẩy Kiếm Đơn*, `E`: *Kiếm Trận*, `Q`: *Hộ Thế*) bằng cử chỉ tay hoặc bàn phím để khai mở:

| Tên chiêu thức | Chuỗi ấn (Phím tắt) | Đặc điểm nổi bật |
| :--- | :--- | :--- |
| **Nhất Kiếm Đoạt Thiên Địa** *(Tuyệt Kỹ Ẩn)* | `G → G → G → G → G → E` *(hoặc `V`)* | Yêu cầu đủ **5 thanh kiếm**; phát cutscene Full HD, giáng Đại Kiếm cắm đất & phóng sét tam sắc toàn bản đồ |
| **Bát Quái Lưỡng Nghi Đại Trận** | `E → Q → E → Q` | 22s • R=430 — Thái Cực 2 tầng xóa đạn, hồi máu, hộ thể & phóng lôi âm dương |
| **Chu Tước Phần Thiên Đại Trận** | `Space → Space → E → Space` | 20.5s • R=450 — 5 hỏa cầu quay quanh & liên hoàn hỏa trụ thiêu đốt |
| **Huyền Băng Cửu U Đại Trận** | `Q → Q → E → Space` | 23s • R=460 — Làm chậm sâu 60% quái & phóng băng thương sét lam |
| **Thất Tinh Bắc Đẩu Đại Trận** | `E → Space → Space → E` | 22s • R=470 — 7 cột thiên tinh khai trận & giáng tinh lôi xuyên giáp |
| **Thanh Long Phá Vân Đại Trận** | `G → G → E → Space` | 22.5s • R=455 — Song xoáy ngọc bích hút quái về tâm & trảm kiếm khí liên tục |
| **Bạch Hổ Sát Phạt Đại Trận** | `Space → E → Space → E` | 20s • R=445 — 100% bạo kích chí mạng kèm liên hoàn kiếm trảm bạch kim |
| **Trấn Hồn Kim Cương Đại Trận** | `Q → E → Q → E` | 25s • R=440 — Mạn Đà La xóa đạn, hồi 30% HP & bất tử hộ thể trong trận |
| **Huyết Sát Tu La Đại Trận** | `Space → Q → Space → E` | 21s • R=460 — 8 huyết kiếm quay quanh, huyết trảm cực mạnh & hút máu liên tục |
| **Thái Hư Tinh Hà Đại Trận** | `E → E → Q → Space → E` | 24s • R=495 — Hố đen kéo toàn bộ quái về tâm & nổ tinh vân kèm hư không lôi |
| **Cửu Cung Vạn Kiếm Đại Trận** | `G → E → G → E → Space` | 26s • R=520 — 36 mưa kiếm khai trận, 9 kiếm quang & triệu kiếm liên tục toàn cung |

---

## Cấu Trúc Thư Mục

```text
computer-vision/
├── main.py                         # Điểm khởi chạy chính của trò chơi
├── requirements.txt                # Các thư viện Python cốt lõi (mediapipe, numpy, opencv-python, pygame)
├── NguKiemGiangHo.spec             # Cấu hình PyInstaller đóng gói thành 1 file .exe duy nhất
├── README.md                       # Tài liệu tổng quan dự án
├── .gitignore                      # Quy tắc loại trừ môi trường ảo, build, dữ liệu cục bộ & asset nguồn lớn
├── ai_cam/                         # Mô-đun Thị giác máy tính, Camera AI & Nhận diện cử chỉ
│   ├── config.py                   # Cấu hình Camera 16:9, MediaPipe, DTW, One-Euro Filter & Joystick
│   ├── hand_landmarker.task        # Mô hình MediaPipe HandLandmarker
│   ├── hand_tracker.py             # Theo dõi 21 điểm mốc & phân tách tay trái / tay phải thật
│   ├── features.py                 # Trích xuất đặc trưng 3D chuẩn hóa + góc gập 5 ngón + vận tốc
│   ├── movement_controller.py      # Điều khiển đầu ngón giữa (landmark 12), One-Euro Filter & Joystick
│   ├── gesture_dtw.py              # Sakoe-Chiba DTW tách 1 tay / 2 tay, margin rejection & hồi chiêu
│   ├── camera_worker.py            # Luồng nền xử lý webcam, khung PIP & quay mẫu trong game
│   └── tools/                      # Công cụ CLI test/huấn luyện mô-đun AI độc lập
│       ├── hand_preview.py         # Xem trước khung xương bàn tay MediaPipe
│       ├── record_gesture.py       # Thu mẫu cử chỉ tay mới (JSON + MP4)
│       ├── verify_gesture.py       # Kiểm chứng một lượt động tác với bộ mẫu DTW
│       └── live_detector.py        # Nhận diện chiêu thức liên tục thời gian thực qua webcam
├── game/                           # Toàn bộ mã nguồn game 2D Pygame
│   ├── config.py                   # Cấu hình màn hình 1280×720, nhân vật, phi kiếm & 5 khu vực
│   ├── app.py                      # Vòng lặp chính, State Machine (Story → Menu → Hub → Dojo/Combat)
│   ├── entities/                   # Thực thể trong game
│   │   ├── player.py               # Thiên Dực Kayle (di chuyển, kinh công, hộ thuẫn, ngoại trang)
│   │   ├── flying_sword.py         # Hệ thống Phi Kiếm quỹ đạo & truy kích mục tiêu
│   │   ├── enemy.py                # Quái thường, quái tầm xa, tinh anh & 4 Đại Boss đa pha
│   │   ├── npc.py                  # 5 NPC cốt truyện, hộp thoại, phúc chúc & nhiệm vụ phụ
│   │   └── loot.py                 # Vật phẩm rơi & nhặt chiến lợi phẩm
│   ├── graphics/                   # Đồ họa pixel thủy mặc, hiệu ứng & hoạt cảnh
│   │   ├── tilesets.py             # Sinh gạch đá, rừng trúc, cổ tự, băng hồ, tế đàn & kiếm trủng
│   │   ├── pixel_sprites.py        # Sprite nhân vật, 4 frame vỗ cánh, phi kiếm, quái & Boss
│   │   ├── map_renderer.py         # Kết xuất Thánh Đàn, Võ Quán & bản đồ chiến đấu theo chunk
│   │   ├── vfx.py                  # Hiệu ứng 10 Đại Kiếm Trận, kiếm khí, sét tam sắc & số sát thương
│   │   └── cutscene.py             # Trình chiếu cutscene HD Tuyệt Kỹ Ẩn & màn chữ Hán Đại Trận
│   ├── systems/                    # Hệ thống gameplay cốt lõi
│   │   ├── combat.py               # Va chạm, sát thương, phúc chúc mỗi 100 quái & kỹ năng Boss
│   │   ├── combo_chains.py         # Bộ theo dõi chuỗi ấn cho Tuyệt Kỹ Ẩn & 10 Đại Kiếm Trận
│   │   ├── cultivation.py          # Cảnh giới Tu Tiên & thẻ Tâm Pháp đột phá
│   │   ├── equipment.py            # Hệ thống 6 ô trang bị (19 vật phẩm) & 4 bộ Ngoại Trang Kayle
│   │   ├── auto_pilot.py           # AI thân pháp tự động né đạn, né Boss & thả diều
│   │   ├── story_director.py       # Hệ thống Cốt Truyện Sống phát thoại theo tiến trình chơi
│   │   ├── stage_manager.py        # Quản lý đợt quái, mở khóa ải & triệu hồi Boss
│   │   ├── skills.py               # Hồi chiêu & trạng thái kỹ năng
│   │   ├── sound.py                # Tổng hợp âm thanh & phát giọng gọi chiêu (.ogg)
│   │   └── persistence.py          # Lưu / đọc hồ sơ người chơi tại data/profile.json
│   └── ui/                         # Giao diện người dùng phong cách Thủy Mặc
│       ├── theme.py                # Bảng màu, font chữ & thành phần UI dùng chung
│       ├── menu.py                 # Cốt truyện mở đầu, Menu chính, Bí Kíp, Cài Đặt & Thoại NPC
│       ├── hud.py                  # Thanh máu/linh khí, mặt trận kiếm, nhiệm vụ & khung PIP cam
│       ├── equipment_view.py       # Giao diện Paperdoll Trang Bị 6 ô & Ngoại Trang
│       └── training_overlay.py     # Lớp phủ Võ Quán & Tàng Kinh Các Studio (DTW Lab)
├── assets/                         # Tài nguyên hình ảnh, sprite, âm thanh & cutscene
│   ├── character.png, player_pixel.png, aetheron_emblem.png, aetheron_sword.png, game_icon.ico
│   ├── player_frames/              # 4 frame hoạt ảnh vỗ cánh của Kayle
│   ├── deep_night/                 # Sprite quái, Boss, trang bị & khung UXUI đã trích xuất
│   └── cutscenes/                  # Video HD Tuyệt Kỹ Ẩn & 11 file giọng gọi tên chiêu thức (.ogg)
├── gesture_templates/              # Bộ mẫu cử chỉ tay DTW định dạng JSON
│   ├── goi_kiem/                   # Triệu Hồi Phi Kiếm (2 tay)
│   ├── vay_kiem_don/               # Ngự Kiếm Trảm (1 tay phải)
│   ├── kiem_tran/                  # Vạn Kiếm Quy Tông
│   └── ho_the/                     # Hộ Thuẫn Kiếm Khiên
├── scripts/                        # Công cụ dựng tài nguyên nội bộ (không cần khi chơi game)
│   ├── build_cutscene_video.py     # Dựng video cutscene HD 1280×720 từ video nguồn
│   └── import_deep_night_assets.py # Trích xuất sprite & UI từ gói Deep-Night-character-uxui
├── docs/                           # Tài liệu thiết kế, cốt truyện, hướng dẫn build & ảnh chụp thật
│   ├── story.txt                   # Nội dung cốt truyện 4 chương & 4 NPC nhiệm vụ
│   ├── easter_egg.txt              # Tài liệu thiết kế Tuyệt Kỹ Ẩn & Đại Kiếm Trận
│   ├── CUTSCENE_HANZI_RULES.md     # Quy tắc hiển thị chữ Hán & hiệu ứng hoạt cảnh
│   ├── build_exe.txt               # Hướng dẫn đóng gói thành 1 file .exe
│   └── slide_images/               # Bộ 19 ảnh chụp màn hình thật phục vụ báo cáo / thuyết trình
├── tests/                          # Bộ kiểm thử tự động headless (unittest)
│   └── test_game_core.py           # 11 bài kiểm thử logic game, đồ họa, AI cử chỉ & State Machine
└── data/                           # Hồ sơ & cài đặt lưu cục bộ (tự sinh khi chạy: data/profile.json)
```

---

## Cài Đặt & Chạy Dự Án

### Yêu cầu hệ thống
- **Python 3.11+** (khuyến nghị tạo môi trường ảo `.venv`).
- **Webcam** để chơi bằng cử chỉ tay (tùy chọn — game vẫn hoạt động đầy đủ bằng bàn phím nếu không kết nối webcam).

### Cài đặt thư viện
```powershell
# Tạo và kích hoạt môi trường ảo (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
```

### Khởi chạy trò chơi
```powershell
.\.venv\Scripts\python.exe main.py
```

---

## Điều Khiển & Kỹ Năng

| Hành động | Cử chỉ tay (Webcam) | Bàn phím / Chuột |
| :--- | :--- | :--- |
| **Di chuyển** | Đầu ngón giữa tay trái (`landmark 12`) | `W A S D` hoặc phím mũi tên |
| **Đặt lại tâm Joystick** | Chụm ngón cái + ngón trỏ tay trái | `C` |
| **Đổi chế độ di chuyển cam** | — | `M` (*Joystick Động* ↔ *Vùng Màn Hình*) |
| **Bật / Tắt Tự Né Quái (AI)** | — | `A` (trong Võ Quán / Chiến Đấu) |
| **Kinh công (Dash)** | — | `Shift` |
| **Triệu Hồi Phi Kiếm** | Cử chỉ `goi_kiem` (2 tay) | `G` hoặc `1` |
| **Ngự Kiếm Trảm** | Cử chỉ `vay_kiem_don` (tay phải) | `Space` hoặc `J` |
| **Vạn Kiếm Quy Tông** *(CD 10s)* | Cử chỉ `kiem_tran` | `E` hoặc `2` |
| **Hộ Thuẫn Kiếm Khiên** *(CD 2.5s)* | Cử chỉ `ho_the` | `Q` hoặc `3` |
| **Tuyệt Kỹ Ẩn** *(đủ 5 kiếm)* | Chuỗi `goi_kiem ×5 → kiem_tran` | `G ×5 → E` hoặc phím nhanh `V` |
| **Đối thoại NPC / Vào cổng ải** | — | `F` hoặc Click trực tiếp vào NPC |
| **Mở Trang Bị & Ngoại Trang** | — | `I` (tại Menu chính / Thánh Đàn) |
| **Mở Bí Kíp Đại Kiếm Trận** | — | `B` (tại Thánh Đàn) |
| **Tạm dừng / Quay lại** | — | `P` hoặc `Esc` |

---

## Công Cụ AI/Cam CLI, Kiểm Thử & Đóng Gói

### 1. Chạy các công cụ AI / Camera độc lập
```powershell
# Xem trước 21 điểm mốc bàn tay MediaPipe
.\.venv\Scripts\python.exe -m ai_cam.tools.hand_preview

# Thu thêm mẫu cử chỉ tay mới vào gesture_templates/
.\.venv\Scripts\python.exe -m ai_cam.tools.record_gesture

# Kiểm chứng một lượt động tác với bộ mẫu DTW hiện có
.\.venv\Scripts\python.exe -m ai_cam.tools.verify_gesture

# Kiểm thử nhận diện chiêu thức liên tục thời gian thực
.\.venv\Scripts\python.exe -m ai_cam.tools.live_detector
```

### 2. Chạy bộ kiểm thử tự động (Headless)
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Bộ kiểm thử trong [test_game_core.py](tests/test_game_core.py) chạy hoàn toàn ở chế độ headless (`SDL_VIDEODRIVER=dummy`) để kiểm tra persistence, AI di chuyển & DTW guard, auto-dodge, combo chains, cutscenes, NPC & nhiệm vụ, Hub Town, trang bị/ngoại trang, tiến trình ải và toàn bộ State Machine của `GameApp`.

### 3. Đóng gói thành 1 file `.exe` độc lập (Windows)
Xem chi tiết tại [docs/build_exe.txt](docs/build_exe.txt):
```powershell
.\.venv\Scripts\pip.exe install pyinstaller

# Build sạch hoàn toàn
.\.venv\Scripts\pyinstaller.exe --clean --noconfirm NguKiemGiangHo.spec

# Hoặc build nhanh khi chỉ chỉnh sửa mã Python
.\.venv\Scripts\pyinstaller.exe --noconfirm NguKiemGiangHo.spec
```
File thành phẩm được xuất tại `dist\KayleThienDucNguKiem.exe` (đã gói sẵn sprite, âm thanh, giọng gọi chiêu, video HD, model MediaPipe `hand_landmarker.task` và bộ mẫu `gesture_templates`). Khi chạy lần đầu, file `.exe` sẽ tự tạo thư mục `data\` và `gesture_templates\` ngay cạnh file thực thi.

> **Ghi chú dành cho nhà phát triển**: Các script dựng tài nguyên trong `scripts/` (`build_cutscene_video.py`, `import_deep_night_assets.py`) chỉ dùng khi cập nhật lại video cutscene hoặc trích xuất lại sprite từ gói nguồn bên ngoài (cần thêm `pillow` / `imageio-ffmpeg` nếu chạy lại).
