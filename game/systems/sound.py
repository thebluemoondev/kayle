"""Tổng hợp toàn bộ hiệu ứng âm thanh & nhạc nền kiếm hiệp bằng NumPy (không dùng file tải ngoài)."""

import numpy as np
import pygame

from game.config import ASSETS_DIR


class SoundManager:
    """Sinh và phát âm thanh kiếm khí, gọi kiếm, trận pháp, va chạm, đột phá và nhạc nền kiếm hiệp bằng NumPy."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self._available = False
        self._sr: int = 44100
        self._channels: int = 2
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._bgm_tracks: dict[str, pygame.mixer.Sound] = {}
        self._formation_bgm_tracks: dict[str, pygame.mixer.Sound] = {}
        self._bgm_channel: pygame.mixer.Channel | None = None
        self._form_sfx_channel: pygame.mixer.Channel | None = None
        self._current_track: str | None = None
        self._formation_bgm_active: bool = False
        self._bgm_duck_timer: float = 0.0
        self._sfx_rr_idx: int = 0
        self._cutscene_sounds: dict[str, pygame.mixer.Sound] = {}
        self._voice_sounds: dict[str, pygame.mixer.Sound] = {}
        self._voice_channel: pygame.mixer.Channel | None = None
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            init_info = pygame.mixer.get_init()
            if not init_info:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
                init_info = pygame.mixer.get_init()
            if init_info:
                self._sr = max(11025, int(init_info[0]))
                self._channels = max(1, int(init_info[2]))
            pygame.mixer.set_num_channels(24)
            pygame.mixer.set_reserved(3)  # Kênh 0: BGM/Nhạc Trận, Kênh 1: Giọng gọi tên, Kênh 2: SFX Trận
            self._bgm_channel = pygame.mixer.Channel(0)
            self._voice_channel = pygame.mixer.Channel(1)
            self._form_sfx_channel = pygame.mixer.Channel(2)
            self._available = True
            self._build_all_sounds()
            self._build_bgm_tracks()
        except Exception:
            self._available = False

    def _to_sound(self, mono: np.ndarray, volume: float = 0.72, drive: float = 1.0) -> pygame.mixer.Sound:
        arr = np.asarray(mono, dtype=np.float64)
        peak = float(np.max(np.abs(arr))) if arr.size else 0.0
        if peak > 1e-6:
            arr = arr / peak
        if drive > 1.01:
            arr = np.tanh(arr * drive) / np.tanh(drive)
        clipped = np.clip(arr * volume, -0.98, 0.98)
        pcm = (clipped * 32767.0).astype(np.int16)
        if self._channels >= 2:
            stereo = np.ascontiguousarray(np.column_stack([pcm, pcm]))
            return pygame.sndarray.make_sound(stereo)
        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))

    def _build_all_sounds(self) -> None:
        sr = self._sr

        # 1. Gọi kiếm: tiếng ngân thanh kim loại + hòa âm ngũ cung
        t = np.linspace(0, 0.52, int(sr * 0.52), endpoint=False)
        env = np.exp(-5.0 * t) * (1.0 - np.exp(-90.0 * t))
        sig = (
            0.55 * np.sin(2 * np.pi * 587.3 * t)
            + 0.38 * np.sin(2 * np.pi * 880.0 * t)
            + 0.28 * np.sin(2 * np.pi * 1174.7 * t)
            + 0.18 * np.sin(2 * np.pi * 1760.0 * t)
        ) * env
        self._sounds["summon"] = self._to_sound(sig, 0.74)

        # 2. Vẩy kiếm: tiếng xé gió + kiếm minh rõ nét
        t = np.linspace(0, 0.24, int(sr * 0.24), endpoint=False)
        freq = np.linspace(1240, 340, len(t))
        phase = 2 * np.pi * np.cumsum(freq) / sr
        noise = np.random.default_rng(7).normal(0, 0.24, len(t))
        sig = (0.72 * np.sin(phase) + noise) * np.exp(-10.5 * t)
        self._sounds["slash"] = self._to_sound(sig, 0.68)

        # 3. Kiếm trúng mục tiêu: tiếng keng gọn sắc
        t = np.linspace(0, 0.16, int(sr * 0.16), endpoint=False)
        sig = (
            0.58 * np.sin(2 * np.pi * 540 * t)
            + 0.36 * np.sin(2 * np.pi * 1080 * t)
            + 0.24 * np.random.default_rng(13).normal(0, 0.32, len(t))
        ) * np.exp(-18.0 * t)
        self._sounds["hit"] = self._to_sound(sig, 0.58)

        # 4. Vạn Kiếm Quy Tông: hợp âm trầm + chuông kiếm ngân vang
        t = np.linspace(0, 0.66, int(sr * 0.66), endpoint=False)
        sig = (
            0.48 * np.sin(2 * np.pi * 220 * t)
            + 0.36 * np.sin(2 * np.pi * 440 * t)
            + 0.30 * np.sin(2 * np.pi * 880 * t)
            + 0.22 * np.sin(2 * np.pi * 1175 * t)
        ) * np.exp(-3.6 * t)
        self._sounds["rain"] = self._to_sound(sig, 0.74)

        # 5. Hộ Thể Kiếm Thuẫn: vòng ngọc xoay trong trẻo
        t = np.linspace(0, 0.38, int(sr * 0.38), endpoint=False)
        sig = (
            0.52 * np.sin(2 * np.pi * 523.3 * t)
            + 0.40 * np.sin(2 * np.pi * 784.0 * t)
            + 0.22 * np.sin(2 * np.pi * 1046.5 * t)
        ) * np.exp(-6.2 * t)
        self._sounds["shield"] = self._to_sound(sig, 0.64)

        # 6. Kinh công (Dash): tiếng gió lướt nhanh
        t = np.linspace(0, 0.18, int(sr * 0.18), endpoint=False)
        noise = np.random.default_rng(21).normal(0, 0.55, len(t))
        whoosh = np.sin(2 * np.pi * np.cumsum(np.linspace(620, 180, len(t))) / sr) * 0.4
        self._sounds["dash"] = self._to_sound((noise + whoosh) * np.exp(-13.0 * t), 0.54)

        # 7. Đột phá / Qua ải: chuông chùa + hợp âm thăng hoa
        t = np.linspace(0, 0.85, int(sr * 0.85), endpoint=False)
        sig = (
            0.46 * np.sin(2 * np.pi * 392.0 * t)
            + 0.36 * np.sin(2 * np.pi * 587.3 * t)
            + 0.34 * np.sin(2 * np.pi * 784.0 * t)
            + 0.26 * np.sin(2 * np.pi * 1046.5 * t)
        ) * np.exp(-2.8 * t)
        self._sounds["breakthrough"] = self._to_sound(sig, 0.78)

        # 8. Trúng đòn
        t = np.linspace(0, 0.20, int(sr * 0.20), endpoint=False)
        freq = np.linspace(220, 72, len(t))
        phase = 2 * np.pi * np.cumsum(freq) / sr
        self._sounds["hurt"] = self._to_sound(np.sin(phase) * np.exp(-12.0 * t), 0.68)

        # 9. Click menu (gọn gàng, sắc nét)
        t = np.linspace(0, 0.08, int(sr * 0.08), endpoint=False)
        sig = (0.7 * np.sin(2 * np.pi * 880 * t) + 0.35 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-34.0 * t)
        self._sounds["click"] = self._to_sound(sig, 0.52)

        # 10. Âm thanh hoạt cảnh Tuyệt Kỹ tự dựng (tụ khí -> kiếm minh -> sấm giáng)
        t = np.linspace(0, 3.6, int(sr * 3.6), endpoint=False)
        swell = np.clip(t / 1.85, 0.0, 1.0) ** 1.6 * (t < 1.95)
        impact = np.exp(-2.0 * np.maximum(0.0, t - 1.90)) * (t >= 1.90)
        thunder = np.random.default_rng(99).normal(0, 0.42, len(t)) * impact
        rise_freq = 160.0 + 360.0 * np.clip(t / 1.9, 0.0, 1.0)
        rise_phase = 2 * np.pi * np.cumsum(rise_freq) / sr
        choir = (
            0.34 * np.sin(rise_phase) * swell
            + 0.46 * np.sin(2 * np.pi * 130.8 * t) * (0.35 * swell + impact)
            + 0.36 * np.sin(2 * np.pi * 196.0 * t) * (0.35 * swell + impact)
            + 0.30 * np.sin(2 * np.pi * 392.0 * t) * impact
            + 0.24 * np.sin(2 * np.pi * 587.3 * t) * impact
            + 0.20 * np.sin(2 * np.pi * 784.0 * t) * (0.4 * swell + impact)
        )
        self._sounds["ultimate_epic"] = self._to_sound(choir + thunder, 0.85)

        t2 = np.linspace(0, 1.15, int(sr * 1.15), endpoint=False)
        boom_ph = 2 * np.pi * np.cumsum(np.linspace(148.0, 42.0, len(t2))) / sr
        boom = (0.65 * np.sin(boom_ph) + 0.45 * np.random.default_rng(77).normal(0, 0.45, len(t2))) * np.exp(-3.2 * t2)
        self._sounds["ultimate_impact"] = self._to_sound(boom, 0.86)

        # 11. Tiếng sấm sét đánh mạnh khi Đại Kiếm cắm đất
        tl = np.linspace(0, 0.95, int(sr * 0.95), endpoint=False)
        rng_l = np.random.default_rng(123)
        crack = rng_l.normal(0, 1.0, len(tl)) * np.exp(-14.0 * tl)
        rumble_ph = 2 * np.pi * np.cumsum(np.linspace(155.0, 38.0, len(tl))) / sr
        rumble = (0.65 * np.sin(rumble_ph) + 0.35 * rng_l.normal(0, 0.65, len(tl))) * np.exp(-3.0 * tl)
        zap_mod = np.sin(2 * np.pi * 65 * tl) * 280.0
        zap = np.sin(2 * np.pi * np.cumsum(1350.0 + zap_mod - 850.0 * tl) / sr) * np.exp(-10.0 * tl)
        self._sounds["lightning_strike"] = self._to_sound(0.55 * crack + 0.68 * rumble + 0.48 * zap, 0.90)

        # 12. Tiếng tia điện giật tách tách rõ nét
        ta = np.linspace(0, 0.36, int(sr * 0.36), endpoint=False)
        rng_a = np.random.default_rng(321)
        fm_freq = 1750.0 - 1150.0 * (ta / 0.36) + 420.0 * np.sin(2 * np.pi * 92 * ta)
        arc_tone = np.sin(2 * np.pi * np.cumsum(fm_freq) / sr) * np.exp(-8.5 * ta)
        arc_snap = rng_a.normal(0, 0.85, len(ta)) * (np.exp(-24.0 * ta) + 0.35 * np.exp(-11.0 * np.maximum(0.0, ta - 0.10)))
        self._sounds["lightning_arc"] = self._to_sound(0.60 * arc_tone + 0.50 * arc_snap, 0.78)

        # 13. Âm thanh triệu hồi & mở Đại Kiếm Trận (uy lực lớn: chuông đồng cổ + kiếm khí dâng trào)
        tf = np.linspace(0, 1.35, int(sr * 1.35), endpoint=False)
        rise_env = np.clip(tf / 0.14, 0.0, 1.0) * np.exp(-1.7 * np.maximum(0.0, tf - 0.10))
        bell_harm = (
            0.65 * np.sin(2 * np.pi * 146.8 * tf)
            + 0.48 * np.sin(2 * np.pi * 293.7 * tf)
            + 0.36 * np.sin(2 * np.pi * 440.0 * tf)
            + 0.28 * np.sin(2 * np.pi * 659.3 * tf)
            + 0.22 * np.sin(2 * np.pi * 880.0 * tf)
        )
        sweep_ph = 2 * np.pi * np.cumsum(np.linspace(180.0, 960.0, len(tf))) / sr
        self._sounds["formation_unfurl"] = self._to_sound((bell_harm + 0.38 * np.sin(sweep_ph)) * rise_env, 0.96, drive=1.8)

        # 14. Nhịp trống & thanh âm khi từng chữ Hán khổng lồ của Đại Kiếm Trận giáng xuống
        th = np.linspace(0, 0.28, int(sr * 0.28), endpoint=False)
        h_freq = np.linspace(235.0, 74.0, len(th))
        h_drum = np.sin(2 * np.pi * np.cumsum(h_freq) / sr) * np.exp(-10.5 * th)
        h_chime = (0.44 * np.sin(2 * np.pi * 784.0 * th) + 0.32 * np.sin(2 * np.pi * 1175.0 * th)) * np.exp(-12.5 * th)
        self._sounds["formation_hanzi_hit"] = self._to_sound(0.85 * h_drum + h_chime, 0.94, drive=1.65)

        # 15. 10 ÂM SẮC RIÊNG BIỆT, VANG RÕ & UY LỰC CHO TỪNG ĐẠI KIẾM TRẬN
        te = np.linspace(0, 1.10, int(sr * 1.10), endpoint=False)
        rng_e = np.random.default_rng(515)

        # 15.1 Bát Quái Lưỡng Nghi (taiji): Chuông đạo gia trầm vang + sóng âm dương hòa ngân
        tj_sig = (
            0.58 * np.sin(2 * np.pi * 130.8 * te)
            + 0.42 * np.sin(2 * np.pi * 261.6 * te)
            + 0.32 * np.sin(2 * np.pi * 392.0 * te + 0.8 * np.sin(2 * np.pi * 6.5 * te))
            + 0.24 * np.sin(2 * np.pi * 784.0 * te)
        ) * (1.0 - np.exp(-40.0 * te)) * np.exp(-2.1 * te)
        self._sounds["formation_taiji"] = self._to_sound(tj_sig, 0.95, drive=1.7)

        # 15.2 Chu Tước Phần Thiên (phoenix): Tiếng phượng minh vút cao + bùng cháy hỏa diễm dữ dội
        ph_cry = np.sin(2 * np.pi * np.cumsum(820.0 + 540.0 * np.sin(np.pi * np.clip(te / 0.55, 0.0, 1.0))) / sr) * np.exp(-3.4 * te)
        ph_roar = rng_e.normal(0, 0.85, len(te)) * (np.clip(te / 0.12, 0.0, 1.0) * np.exp(-2.4 * te))
        ph_boom = np.sin(2 * np.pi * np.cumsum(np.linspace(185.0, 52.0, len(te))) / sr) * np.exp(-2.8 * te)
        self._sounds["formation_phoenix"] = self._to_sound(0.52 * ph_cry + 0.68 * ph_roar + 0.65 * ph_boom, 0.96, drive=1.85)

        # 15.3 Huyền Băng Cửu U (frost): Gió băng rít + chuỗi chuông băng pha lê sắc lẹm + tiếng kết băng vỡ
        fr_chime = (
            0.46 * np.sin(2 * np.pi * 1046.5 * te)
            + 0.38 * np.sin(2 * np.pi * 1568.0 * te)
            + 0.32 * np.sin(2 * np.pi * 2093.0 * te)
            + 0.24 * np.sin(2 * np.pi * 2637.0 * te)
        ) * np.exp(-3.0 * te)
        fr_shatter = rng_e.normal(0, 0.65, len(te)) * (np.exp(-10.0 * te) + 0.45 * np.exp(-7.0 * np.maximum(0.0, te - 0.18)))
        self._sounds["formation_frost"] = self._to_sound(fr_chime + 0.65 * fr_shatter, 0.94, drive=1.65)

        # 15.4 Thất Tinh Bắc Đẩu (big_dipper): 7 tiếng chuông thiên tinh nối tiếp (7 ngôi sao!) + âm nền vũ trụ
        bd_buf = np.sin(2 * np.pi * 146.8 * te) * np.exp(-2.2 * te) * 0.48
        star_freqs = (587.3, 659.3, 784.0, 880.0, 1046.5, 1174.7, 1318.5)
        for si, sf in enumerate(star_freqs):
            st_off = si * 0.095
            mask = te >= st_off
            dt_s = np.maximum(0.0, te - st_off)
            bd_buf += mask * (0.42 * np.sin(2 * np.pi * sf * dt_s) + 0.22 * np.sin(2 * np.pi * sf * 2.0 * dt_s)) * np.exp(-9.5 * dt_s)
        self._sounds["formation_big_dipper"] = self._to_sound(bd_buf, 0.95, drive=1.7)

        # 15.5 Thanh Long Phá Vân (dragon): Long ngâm trầm hùng + lốc gió cuộn xoáy + sáo ngọc ngân
        dr_roar = np.sin(2 * np.pi * np.cumsum(155.0 + 48.0 * np.sin(2 * np.pi * 5.0 * te) - 55.0 * te) / sr) * np.exp(-2.1 * te)
        dr_wind = rng_e.normal(0, 0.65, len(te)) * np.sin(np.pi * np.clip(te / 0.95, 0.0, 1.0)) * np.exp(-1.8 * te)
        dr_flute = 0.34 * np.sin(2 * np.pi * 659.3 * te + 0.35 * np.sin(2 * np.pi * 6.0 * te)) * np.exp(-2.4 * te)
        self._sounds["formation_dragon"] = self._to_sound(0.70 * dr_roar + 0.55 * dr_wind + dr_flute, 0.96, drive=1.8)

        # 15.6 Bạch Hổ Sát Phạt (tiger): Hổ gầm kim loại + 3 nhát kiếm trảm xé gió nối tiếp cực sắc
        tg_buf = np.sin(2 * np.pi * np.cumsum(np.linspace(195.0, 68.0, len(te))) / sr) * np.exp(-3.0 * te) * 0.55
        for ti in range(3):
            t_off = ti * 0.14
            mask = te >= t_off
            dt_t = np.maximum(0.0, te - t_off)
            sl_ph = 2 * np.pi * np.cumsum(np.maximum(220.0, 1650.0 - 2400.0 * dt_t)) / sr
            tg_buf += mask * (0.58 * np.sin(sl_ph) + 0.35 * rng_e.normal(0, 0.45, len(te))) * np.exp(-12.0 * dt_t)
        self._sounds["formation_tiger"] = self._to_sound(tg_buf, 0.96, drive=1.85)

        # 15.7 Trấn Hồn Kim Cương (vajra): Đại hồng chung chùa cổ ngân vang hùng vĩ + hợp âm vàng kim
        vj_sig = (
            0.65 * np.sin(2 * np.pi * 110.0 * te)
            + 0.48 * np.sin(2 * np.pi * 220.0 * te)
            + 0.38 * np.sin(2 * np.pi * 330.0 * te)
            + 0.30 * np.sin(2 * np.pi * 523.3 * te)
            + 0.24 * np.sin(2 * np.pi * 784.0 * te)
        ) * (1.0 - np.exp(-55.0 * te)) * np.exp(-1.75 * te)
        self._sounds["formation_vajra"] = self._to_sound(vj_sig, 0.96, drive=1.8)

        # 15.8 Huyết Sát Tu La (blood): Trầm bass huyết sát rung đất + lưỡi kiếm Tu La gào rít
        bl_sub = np.sin(2 * np.pi * np.cumsum(np.linspace(135.0, 40.0, len(te))) / sr) * np.exp(-2.3 * te)
        bl_shriek = np.sin(2 * np.pi * np.cumsum(920.0 + 280.0 * np.sin(2 * np.pi * 28.0 * te) - 420.0 * te) / sr) * np.exp(-3.4 * te)
        bl_noise = rng_e.normal(0, 0.55, len(te)) * np.exp(-4.5 * te)
        self._sounds["formation_blood"] = self._to_sound(0.75 * bl_sub + 0.48 * bl_shriek + 0.42 * bl_noise, 0.96, drive=1.9)

        # 15.9 Thái Hư Tinh Hà (galaxy): Sóng trọng lực hố đen cuộn sâu + hợp âm tinh vân + sét hư không
        gx_warp = np.sin(2 * np.pi * np.cumsum(95.0 + 380.0 * (te / 1.10) ** 1.5 * np.exp(-1.6 * te)) / sr) * np.exp(-1.9 * te)
        gx_chord = (0.38 * np.sin(2 * np.pi * 440.0 * te) + 0.30 * np.sin(2 * np.pi * 659.3 * te) + 0.25 * np.sin(2 * np.pi * 987.8 * te)) * np.exp(-2.4 * te)
        gx_zap = np.sin(2 * np.pi * np.cumsum(1380.0 + 340.0 * np.sin(2 * np.pi * 72 * te)) / sr) * np.exp(-7.0 * te)
        self._sounds["formation_galaxy"] = self._to_sound(0.66 * gx_warp + gx_chord + 0.38 * gx_zap, 0.96, drive=1.8)

        # 15.10 Cửu Cung Vạn Kiếm (nine_palaces): Hợp xướng 9 thanh phi kiếm xuất vỏ liên thanh + chiêng hoàng kim
        np_buf = (0.52 * np.sin(2 * np.pi * 196.0 * te) + 0.36 * np.sin(2 * np.pi * 392.0 * te)) * np.exp(-2.0 * te)
        for ki in range(9):
            k_off = ki * 0.068
            mask = te >= k_off
            dt_k = np.maximum(0.0, te - k_off)
            kf = 760.0 + ki * 95.0
            np_buf += mask * (0.42 * np.sin(2 * np.pi * kf * dt_k) + 0.22 * np.sin(2 * np.pi * kf * 1.5 * dt_k)) * np.exp(-13.0 * dt_k)
        self._sounds["formation_nine_palaces"] = self._to_sound(np_buf, 0.96, drive=1.8)

        # Giữ các khóa cũ tương thích ngược
        self._sounds["formation_fire"] = self._sounds["formation_phoenix"]
        self._sounds["formation_ice"] = self._sounds["formation_frost"]
        self._sounds["formation_thunder"] = self._sounds["formation_galaxy"]
        self._sounds["formation_sword"] = self._sounds["formation_nine_palaces"]
        self._sounds["formation_holy"] = self._sounds["formation_vajra"]

        # 16. Nhịp xung lực vang rõ khi trận pháp phóng tia định kỳ
        tp = np.linspace(0, 0.24, int(sr * 0.24), endpoint=False)
        p_sig = (
            0.52 * np.sin(2 * np.pi * 440.0 * tp)
            + 0.38 * np.sin(2 * np.pi * 659.3 * tp)
            + 0.24 * np.sin(2 * np.pi * 880.0 * tp)
        ) * np.exp(-11.0 * tp)
        self._sounds["formation_pulse"] = self._to_sound(p_sig, 0.72, drive=1.45)

        # Nạp track âm thanh đã tách từ video cho Nhất Kiếm Đoạt Thiên Địa
        pixel_ogg = ASSETS_DIR / "cutscenes" / "nhat_kiem_doat_thien_dia_pixel.ogg"
        if pixel_ogg.exists():
            try:
                snd = pygame.mixer.Sound(str(pixel_ogg))
                snd.set_volume(0.85)
                self._cutscene_sounds["nhat_kiem_doat_thien_dia"] = snd
            except Exception:
                pass

        # Nạp lồng tiếng Trung Quốc gọi tên cho Tuyệt Kỹ Ẩn + toàn bộ 10 Đại Kiếm Trận
        voice_ids = (
            "nhat_kiem_doat_thien_dia",
            "bat_quai_luong_nghi",
            "chu_tuoc_phan_thien",
            "huyen_bang_cuu_u",
            "that_tinh_bac_dau",
            "thanh_long_pha_van",
            "bach_ho_sat_phat",
            "tran_hon_kim_cuong",
            "huyet_sat_tu_la",
            "thai_hu_tinh_ha",
            "cuu_cung_van_kiem",
        )
        for cid in voice_ids:
            vp = ASSETS_DIR / "cutscenes" / f"{cid}_voice.ogg"
            if vp.exists():
                try:
                    vsnd = pygame.mixer.Sound(str(vp))
                    vsnd.set_volume(1.0)
                    self._voice_sounds[cid] = vsnd
                except Exception:
                    pass

    def _build_bgm_tracks(self) -> None:
        """Tổng hợp 3 bản nhạc nền Thủy Mặc Kiếm Hiệp lặp mượt (menu, combat, boss) thuần NumPy."""
        sr = self._sr

        def _synth_guzheng_loop(notes: list[float], dur_sec: float, drum_beats: int = 0, vol: float = 0.26) -> pygame.mixer.Sound:
            n_samples = int(sr * dur_sec)
            buf = np.zeros(n_samples, dtype=np.float64)
            t_all = np.linspace(0, dur_sec, n_samples, endpoint=False)
            # Nền sáo trúc / đàn trầm ngũ cung ấm áp
            root_f = notes[0] * 0.5
            pad = (
                0.22 * np.sin(2 * np.pi * root_f * t_all)
                + 0.14 * np.sin(2 * np.pi * root_f * 1.5 * t_all)
            ) * (0.75 + 0.25 * np.sin(2 * np.pi * t_all / max(1.0, dur_sec * 0.5)))
            buf += pad

            step_len = dur_sec / max(1, len(notes))
            for i, freq in enumerate(notes):
                if freq <= 0.0:
                    continue
                s0 = int(i * step_len * sr)
                note_dur = min(dur_sec - i * step_len, step_len * 1.85)
                n_len = max(64, int(note_dur * sr))
                tn = np.linspace(0, note_dur, n_len, endpoint=False)
                # Âm sắc đàn cổ tranh (tấn công sắc + ngân mềm + hài bậc 2, 3)
                env = (1.0 - np.exp(-120.0 * tn)) * np.exp(-3.4 * tn)
                pluck = (
                    0.62 * np.sin(2 * np.pi * freq * tn)
                    + 0.26 * np.sin(2 * np.pi * freq * 2.0 * tn)
                    + 0.12 * np.sin(2 * np.pi * freq * 3.0 * tn)
                ) * env
                end_idx = min(n_samples, s0 + n_len)
                buf[s0:end_idx] += pluck[: end_idx - s0]

            if drum_beats > 0:
                beat_len = dur_sec / drum_beats
                for b in range(drum_beats):
                    s0 = int(b * beat_len * sr)
                    d_dur = min(0.26, beat_len * 0.9)
                    d_len = max(32, int(d_dur * sr))
                    td = np.linspace(0, d_dur, d_len, endpoint=False)
                    df = np.linspace(132.0 if b % 2 == 0 else 108.0, 52.0, d_len)
                    drum = np.sin(2 * np.pi * np.cumsum(df) / sr) * np.exp(-13.5 * td) * (0.58 if b % 2 == 0 else 0.36)
                    end_idx = min(n_samples, s0 + d_len)
                    buf[s0:end_idx] += drum[: end_idx - s0]

            # Fade mượt ở đầu/cuối 0.06s để nối vòng lặp không bị tiếng tách
            fade_n = min(n_samples // 10, int(sr * 0.06))
            if fade_n > 4:
                ramp = np.linspace(0.0, 1.0, fade_n)
                buf[:fade_n] *= ramp
                buf[-fade_n:] *= ramp[::-1]
            return self._to_sound(buf, vol)

        # Thang ngũ cung D (D4=293.7, E4=329.6, F#4=370.0, A4=440.0, B4=493.9, D5=587.3, E5=659.3)
        menu_notes = [
            293.7, 329.6, 440.0, 587.3, 493.9, 440.0, 329.6, 293.7,
            329.6, 440.0, 493.9, 659.3, 587.3, 440.0, 329.6, 293.7,
        ]
        combat_notes = [
            293.7, 440.0, 493.9, 587.3, 440.0, 587.3, 659.3, 587.3,
            493.9, 440.0, 329.6, 440.0, 587.3, 493.9, 440.0, 293.7,
        ]
        boss_notes = [
            293.7, 329.6, 440.0, 293.7, 587.3, 493.9, 440.0, 329.6,
            659.3, 587.3, 493.9, 440.0, 587.3, 440.0, 329.6, 293.7,
        ]
        self._bgm_tracks["menu"] = _synth_guzheng_loop(menu_notes, 8.0, drum_beats=0, vol=0.22)
        self._bgm_tracks["dojo"] = self._bgm_tracks["menu"]
        self._bgm_tracks["combat"] = _synth_guzheng_loop(combat_notes, 6.4, drum_beats=16, vol=0.24)
        self._bgm_tracks["boss"] = _synth_guzheng_loop(boss_notes, 4.8, drum_beats=16, vol=0.26)

        # 4 bản NHẠC ĐẠI TRẬN hào hùng phát suốt thời gian trận pháp tồn tại (20–26s)
        fire_notes = [
            587.3, 659.3, 784.0, 880.0, 784.0, 659.3, 587.3, 493.9,
            587.3, 784.0, 880.0, 1046.5, 880.0, 784.0, 659.3, 587.3,
        ]
        ice_notes = [
            784.0, 1046.5, 880.0, 1174.7, 1046.5, 880.0, 784.0, 659.3,
            880.0, 1174.7, 1318.5, 1174.7, 1046.5, 880.0, 784.0, 659.3,
        ]
        sword_notes = [
            440.0, 587.3, 659.3, 880.0, 784.0, 659.3, 880.0, 1046.5,
            880.0, 784.0, 659.3, 587.3, 659.3, 784.0, 880.0, 587.3,
        ]
        holy_notes = [
            392.0, 493.9, 587.3, 784.0, 659.3, 587.3, 784.0, 880.0,
            784.0, 659.3, 587.3, 493.9, 587.3, 659.3, 784.0, 587.3,
        ]
        self._formation_bgm_tracks["fire"] = _synth_guzheng_loop(fire_notes, 3.6, drum_beats=16, vol=0.52)
        self._formation_bgm_tracks["ice"] = _synth_guzheng_loop(ice_notes, 4.0, drum_beats=12, vol=0.48)
        self._formation_bgm_tracks["sword"] = _synth_guzheng_loop(sword_notes, 3.6, drum_beats=16, vol=0.52)
        self._formation_bgm_tracks["holy"] = _synth_guzheng_loop(holy_notes, 4.2, drum_beats=12, vol=0.50)

    def _pick_sfx_channel(self) -> pygame.mixer.Channel | None:
        """Chọn kênh SFX an toàn trong [3..23], tuyệt đối không đè Kênh 0 (BGM), Kênh 1 (Giọng nói) & Kênh 2 (SFX Trận)."""
        for cid in range(3, 24):
            ch = pygame.mixer.Channel(cid)
            if not ch.get_busy():
                return ch
        idx = 3 + (self._sfx_rr_idx % 21)
        self._sfx_rr_idx += 1
        return pygame.mixer.Channel(idx)

    def play(self, name: str) -> None:
        if not self.enabled or not self._available:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            ch = self._pick_sfx_channel()
            if ch is not None:
                ch.set_volume(1.0)
                ch.play(snd)

    def play_formation_cast(self, style: str, combo_id: str = "", play_voice: bool = True) -> None:
        """Phát trọn bộ âm thanh triệu hồi Đại Kiếm Trận: Giọng gọi tên Trung Quốc + Âm thanh riêng + Nhạc Trận Pháp!"""
        if not self.enabled or not self._available:
            return
        # 1) Giọng gọi tên trận pháp trên Kênh 1 (nếu chưa phát ở màn đen mở đầu)
        if play_voice and combo_id:
            vsnd = self._voice_sounds.get(combo_id)
            if vsnd is None:
                vp = ASSETS_DIR / "cutscenes" / f"{combo_id}_voice.ogg"
                if vp.exists():
                    try:
                        vsnd = pygame.mixer.Sound(str(vp))
                        vsnd.set_volume(1.0)
                        self._voice_sounds[combo_id] = vsnd
                    except Exception:
                        vsnd = None
            if vsnd is not None and self._voice_channel is not None:
                self._voice_channel.set_volume(1.0)
                self._voice_channel.play(vsnd)

        # 2) Chuyển sang Nhạc Đại Trận hào hùng trên Kênh 0
        fam = (
            "fire" if style in ("phoenix", "blood")
            else ("ice" if style in ("frost", "galaxy", "big_dipper")
            else ("sword" if style in ("tiger", "nine_palaces", "dragon") else "holy"))
        )
        fbgm = self._formation_bgm_tracks.get(fam)
        if fbgm is not None and self._bgm_channel is not None:
            self._formation_bgm_active = True
            self._bgm_duck_timer = 1.85 if play_voice else 0.0
            self._bgm_channel.set_volume(0.28 if play_voice else 0.95)
            self._bgm_channel.play(fbgm, loops=-1)

        # 3) Phát âm thanh khai trận đặc trưng của riêng từng trận trên Kênh 2 + chuông mở trận
        key = f"formation_{style}"
        spec_snd = self._sounds.get(key) or self._sounds.get("formation_holy")
        if spec_snd is not None and self._form_sfx_channel is not None:
            self._form_sfx_channel.set_volume(1.0)
            self._form_sfx_channel.play(spec_snd)
        self.play("formation_unfurl")

    def update(self, dt: float, has_active_formation: bool = False) -> None:
        """Điều tiết âm lượng nhạc trận sau khi giọng đọc xong & tự trả về nhạc nền thường khi trận kết thúc."""
        if not self.enabled or not self._available or self._bgm_channel is None:
            return
        if self._bgm_duck_timer > 0.0:
            self._bgm_duck_timer = max(0.0, self._bgm_duck_timer - dt)
            if self._bgm_duck_timer <= 0.0 and self._formation_bgm_active:
                self._bgm_channel.set_volume(0.95)
        if self._formation_bgm_active and not has_active_formation:
            self._formation_bgm_active = False
            self._bgm_duck_timer = 0.0
            if self._current_track:
                self.play_music(self._current_track)

    def play_formation_pulse(self, style: str) -> None:
        """Phát nhịp xung lực vang rõ khi trận pháp đánh nhịp phóng tia."""
        self.play("formation_pulse")
        if style in ("taiji", "galaxy", "big_dipper", "frost"):
            self.play("lightning_arc")
        elif style in ("tiger", "blood", "nine_palaces"):
            self.play("slash")

    def play_music(self, track_key: str) -> None:
        self._current_track = track_key
        self._formation_bgm_active = False
        self._bgm_duck_timer = 0.0
        if not self.enabled or not self._available or self._bgm_channel is None:
            return
        trk = self._bgm_tracks.get(track_key) or self._bgm_tracks.get("menu")
        if trk is not None:
            self._bgm_channel.set_volume(1.0)
            self._bgm_channel.play(trk, loops=-1)

    def stop_music(self) -> None:
        self._formation_bgm_active = False
        self._bgm_duck_timer = 0.0
        if self._bgm_channel is not None:
            try:
                self._bgm_channel.stop()
            except Exception:
                pass

    def play_cutscene_voice(self, combo_id: str) -> None:
        if not self.enabled or not self._available:
            return
        self.stop_music()
        self.play("summon")
        vsnd = self._voice_sounds.get(combo_id)
        if vsnd is not None and self._voice_channel is not None:
            self._voice_channel.set_volume(1.0)
            self._voice_channel.play(vsnd)

    def play_cutscene_bgm(self, combo_id: str) -> pygame.mixer.Channel | None:
        if not self.enabled or not self._available:
            return None
        self.stop_music()
        custom = self._cutscene_sounds.get(combo_id)
        if custom is not None:
            ch = self._pick_sfx_channel()
            if ch is not None:
                ch.set_volume(1.0)
                ch.play(custom)
                return ch
        snd = self._sounds.get("ultimate_epic")
        if snd is not None:
            ch = self._pick_sfx_channel()
            if ch is not None:
                ch.set_volume(1.0)
                ch.play(snd)
                return ch
        return None

    def play_cutscene_audio(self, combo_id: str) -> pygame.mixer.Channel | None:
        self.play_cutscene_voice(combo_id)
        return self.play_cutscene_bgm(combo_id)

    def resume_after_cutscene(self, channel: pygame.mixer.Channel | None = None) -> None:
        if channel is not None:
            try:
                channel.stop()
            except Exception:
                pass
        if self._voice_channel is not None:
            try:
                self._voice_channel.stop()
            except Exception:
                pass
        if self._current_track and self.enabled:
            self.play_music(self._current_track)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        if not enabled:
            self.stop_music()
        elif self._current_track:
            self.play_music(self._current_track)
