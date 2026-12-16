"""Hệ thống NPC tương tác, đối thoại cốt truyện & nhiệm vụ phụ cho Kayle: Thiên Dực Ngự Kiếm."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import pygame

from game.entities.flying_sword import SwordArsenal
from game.entities.player import Player
from game.graphics.vfx import VfxManager
from game.ui.theme import (
    BORDER_GOLD,
    BORDER_JADE,
    TEXT_GOLD,
    TEXT_JADE,
    TEXT_LIGHT,
    TEXT_MUTED,
    ThemeFonts,
    draw_panel,
    draw_text_shadow,
)


@dataclass(frozen=True)
class NpcChoice:
    """Một lựa chọn tương tác trong hộp thoại NPC."""

    choice_id: str
    label: str
    sublabel: str
    reward_kind: str
    accent: tuple[int, int, int] = BORDER_GOLD


@dataclass
class NpcQuest:
    """Nhiệm vụ phụ tại bản đồ do NPC giao cho Kayle."""

    quest_id: str
    title: str
    objective_desc: str
    target_kills: int
    reward_summary: str
    reward_swords: int = 1
    reward_damage_mult: float = 0.0
    reward_immortal: int = 0
    progress: int = 0
    accepted: bool = False
    completed: bool = False
    rewarded: bool = False

    def advance(self, kills: int) -> bool:
        """Cập nhật tiến độ diệt quái; trả về True đúng thời điểm vừa hoàn thành."""
        if not self.accepted or self.completed or kills <= 0:
            return False
        self.progress = min(self.target_kills, self.progress + kills)
        if self.progress >= self.target_kills:
            self.completed = True
            return True
        return False


@dataclass
class StoryNpc:
    """Thực thể NPC cốt truyện xuất hiện trực tiếp trong từng ải (và Võ Quán)."""

    npc_id: str
    stage_id: int
    name: str
    title: str
    seal: str
    x: float
    y: float
    accent_color: tuple[int, int, int]
    speech_bubble: str
    greeting_lines: tuple[str, ...]
    kayle_reply: str
    quest_done_lines: tuple[str, ...]
    lore_secret: str
    blessing_choices: tuple[NpcChoice, ...]
    quest: NpcQuest | None = None
    interact_radius: float = 148.0
    blessing_claimed: bool = False
    talked_once: bool = False
    anim_t: float = 0.0
    facing_left: bool = True
    _last_screen_rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 0, 0))

    def update(self, dt: float, player: Player) -> None:
        self.anim_t += dt
        if abs(player.x - self.x) > 8.0:
            self.facing_left = player.x < self.x

    def distance_to(self, player: Player) -> float:
        return math.hypot(player.x - self.x, player.y - self.y)

    def can_interact(self, player: Player) -> bool:
        return self.distance_to(player) <= self.interact_radius

    def on_enemy_killed(self, kills: int) -> bool:
        if self.quest is None:
            return False
        return self.quest.advance(kills)

    def has_pending_turnin(self) -> bool:
        return self.quest is not None and self.quest.completed and not self.quest.rewarded

    def has_available_offer(self) -> bool:
        if self.has_pending_turnin():
            return True
        if not self.blessing_claimed:
            return True
        if self.quest is not None and not self.quest.accepted and not self.quest.rewarded:
            return True
        return False

    def get_active_choices(self) -> list[NpcChoice]:
        """Sinh danh sách lựa chọn phù hợp trạng thái hiện tại của NPC."""
        choices: list[NpcChoice] = []
        if self.has_pending_turnin() and self.quest is not None:
            choices.append(
                NpcChoice(
                    choice_id="claim_quest",
                    label=f"NHẬN THƯỞNG: {self.quest.title}",
                    sublabel=self.quest.reward_summary,
                    reward_kind="claim_quest",
                    accent=TEXT_GOLD,
                )
            )
        if not self.blessing_claimed:
            choices.extend(self.blessing_choices)
        if self.quest is not None and not self.quest.accepted and not self.quest.rewarded:
            choices.append(
                NpcChoice(
                    choice_id="accept_quest",
                    label=f"Nhận Nhiệm Vụ: {self.quest.title}",
                    sublabel=f"{self.quest.objective_desc}  •  {self.quest.reward_summary}",
                    reward_kind="accept_quest",
                    accent=TEXT_JADE,
                )
            )
        if len(choices) < 4 and not any(c.reward_kind == "close" for c in choices):
            choices.append(
                NpcChoice(
                    choice_id="close",
                    label="Tạm Biệt — Tiếp Tục Hành Trình",
                    sublabel="Đóng hội thoại và quay lại  [Esc]",
                    reward_kind="close",
                    accent=(140, 152, 168),
                )
            )
        return choices[:4]

    def hit_test_screen(self, pos: tuple[int, int]) -> bool:
        return self._last_screen_rect.w > 0 and self._last_screen_rect.collidepoint(pos)

    def draw(
        self,
        screen: pygame.Surface,
        sprites,
        offset: tuple[int, int],
        fonts: ThemeFonts,
        player_near: bool = False,
    ) -> None:
        sx = int(self.x + offset[0])
        sy = int(self.y + offset[1])
        if sx < -140 or sx > screen.get_width() + 140 or sy < -140 or sy > screen.get_height() + 140:
            self._last_screen_rect = pygame.Rect(0, 0, 0, 0)
            return

        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 3.4)
        bob = int(math.sin(self.anim_t * 2.6) * 4)

        # Vòng hào quang Thủy Mặc dưới chân NPC
        aura_w = int(68 + pulse * 10)
        aura_h = int(26 + pulse * 4)
        aura_surf = pygame.Surface((aura_w + 16, aura_h + 16), pygame.SRCALPHA)
        ar = pygame.Rect(8, 8, aura_w, aura_h)
        pygame.draw.ellipse(aura_surf, (*self.accent_color, 44 if not player_near else 84), ar)
        pygame.draw.ellipse(aura_surf, (*self.accent_color, 185 if player_near else 130), ar, 2)
        if player_near:
            pygame.draw.ellipse(aura_surf, (*TEXT_GOLD, 210), ar.inflate(8, 5), 1)
        screen.blit(aura_surf, aura_surf.get_rect(center=(sx, sy + 24)))

        # Bóng đất mềm
        shadow = pygame.Surface((46, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (8, 10, 16, 150), shadow.get_rect())
        screen.blit(shadow, shadow.get_rect(center=(sx, sy + 24)))

        # Sprite NPC động 2 khung hình
        npc_bank = getattr(sprites, "npcs", {}).get(self.npc_id)
        if npc_bank:
            side = "left" if self.facing_left else "right"
            frames = npc_bank[side]
            frame = frames[int(self.anim_t * 2.4) % len(frames)]
            rect = frame.get_rect(midbottom=(sx, sy + 26 + bob))
            screen.blit(frame, rect)
            self._last_screen_rect = rect.inflate(36, 36)
        else:
            rect = pygame.Rect(sx - 22, sy - 38 + bob, 44, 62)
            pygame.draw.rect(screen, self.accent_color, rect, border_radius=8)
            self._last_screen_rect = rect.inflate(24, 24)

        # Bảng tên NPC & khung tương tác được vẽ ở lớp nổi (draw_overlay) để không bao giờ bị cây hay nhân vật che khuất
        self._last_top_y = rect.top - 10
        self._last_pos = (sx, sy)

    def draw_overlay(
        self,
        screen: pygame.Surface,
        offset: tuple[int, int],
        fonts: ThemeFonts,
        player_near: bool = False,
    ) -> None:
        """Vẽ biểu tượng (!/?), bảng tên, bong bóng thoại và phím [F] trên lớp nổi (không bị cây/nhân vật che)."""
        if self._last_screen_rect.w <= 0:
            return
        sx, sy = getattr(self, "_last_pos", (int(self.x + offset[0]), int(self.y + offset[1])))
        top_y = getattr(self, "_last_top_y", sy - 50)
        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 3.4)

        if self.has_pending_turnin():
            badge_col = TEXT_JADE
            badge_char = "?"
        elif self.has_available_offer():
            badge_col = TEXT_GOLD
            badge_char = "!"
        elif self.quest is not None and self.quest.accepted and not self.quest.rewarded:
            badge_col = (165, 196, 224)
            badge_char = "..."
        else:
            badge_col = (130, 146, 160)
            badge_char = "OK"

        by = top_y - 24 - int(pulse * 5)
        pygame.draw.circle(screen, (14, 18, 28), (sx, by), 13)
        pygame.draw.circle(screen, badge_col, (sx, by), 13, 2)
        draw_text_shadow(screen, badge_char, fonts.tiny if len(badge_char) > 1 else fonts.small_bold, badge_col, (sx, by), center=True)

        name_w = max(136, fonts.tiny.size(self.name)[0] + 24)
        name_box = pygame.Rect(sx - name_w // 2, top_y - 4, name_w, 20)
        pygame.draw.rect(screen, (12, 16, 24), name_box, border_radius=6)
        pygame.draw.rect(screen, self.accent_color, name_box, 1, border_radius=6)
        draw_text_shadow(screen, self.name, fonts.tiny, TEXT_GOLD if player_near else TEXT_LIGHT, name_box.center, center=True)

        if player_near:
            prompt_txt = (
                f"[F] Trả Nhiệm Vụ — {self.name}"
                if self.has_pending_turnin()
                else f"[F] hoặc Click — Đối thoại ({self.title})"
            )
            pw = max(210, fonts.tiny.size(prompt_txt)[0] + 26)
            p_rect = pygame.Rect(sx - pw // 2, sy + 36, pw, 26)
            draw_panel(screen, p_rect, border_rgb=BORDER_GOLD, border_w=2, radius=7, style="panel_obsidian")
            draw_text_shadow(screen, prompt_txt, fonts.tiny, TEXT_GOLD, p_rect.center, center=True)

            if self.speech_bubble:
                bw = max(180, fonts.tiny.size(self.speech_bubble)[0] + 22)
                b_rect = pygame.Rect(sx - bw // 2, by - 36, bw, 22)
                pygame.draw.rect(screen, (18, 22, 32), b_rect, border_radius=7)
                pygame.draw.rect(screen, BORDER_JADE, b_rect, 1, border_radius=7)
                draw_text_shadow(screen, self.speech_bubble, fonts.tiny, TEXT_LIGHT, b_rect.center, center=True)


def spawn_stage_npcs(stage_id: int, anchor: tuple[float, float] = (0.0, 0.0)) -> list[StoryNpc]:
    """Khởi tạo NPC cốt truyện tương ứng cho Võ Quán và từng ải trong 4 ải giang hồ."""
    ax, ay = anchor
    if stage_id == 0:
        # Võ Quán Thanh Vân: Lão Kiếm Sư đứng bên phải sân luyện công
        return [
            StoryNpc(
                npc_id="sage_thanh_van",
                stage_id=0,
                name="Lão Kiếm Sư Thanh Vân",
                title="Chưởng Môn Võ Quán",
                seal="SƯ",
                x=930.0,
                y=215.0,
                accent_color=(110, 232, 178),
                speech_bubble="“Kayle! Hãy luyện ấn pháp cùng lão phu!”",
                greeting_lines=(
                    "Hoan nghênh Thiên Dực Kayle giáng lâm Võ Quán Thanh Vân!",
                    "Nơi đây Linh Khí vô tận — nàng có thể tự do kết ấn trước Linh Kính, thử nghiệm cả 10 Đại Kiếm Trận lẫn Cấm Thuật Nhất Kiếm Đoạt Thiên Địa.",
                ),
                kayle_reply="“Đa tạ tiền bối chỉ dẫn. Ta sẽ mài sắc kiếm quyết trước khi xuất sơn phán quyết tà đạo.”",
                quest_done_lines=(
                    "Kiếm khí của nàng đã thuần thục như nước chảy mây trôi!",
                ),
                lore_secret="Mẹo Cổ Kiếm: Kết ấn Gọi Kiếm 5 lần rồi tung Kiếm Trận (G×5 → E) sẽ khai mở Nhất Kiếm Đoạt Thiên Địa!",
                blessing_choices=(
                    NpcChoice(
                        choice_id="dojo_sword",
                        label="Ban Tặng +1 Thanh Phi Kiếm",
                        sublabel="Tăng giới hạn kiếm để tập luyện đủ 5 kiếm khai mở Tuyệt Kỹ Ẩn",
                        reward_kind="heal_sword",
                        accent=TEXT_GOLD,
                    ),
                    NpcChoice(
                        choice_id="dojo_atk",
                        label="Truyền Thụ Kiếm Ý (+20% Sát Thương)",
                        sublabel="Gia tăng uy lực phi kiếm trong Võ Quán",
                        reward_kind="atk_boost",
                        accent=TEXT_JADE,
                    ),
                ),
                quest=None,
            )
        ]

    if stage_id == 1:
        return [
            StoryNpc(
                npc_id="sage_thanh_van",
                stage_id=1,
                name="Lão Kiếm Sư Thanh Vân",
                title="Ẩn Sĩ Rừng Trúc",
                seal="DUYÊN",
                x=ax + 215.0,
                y=ay - 108.0,
                accent_color=(110, 232, 178),
                speech_bubble="“Đôi cánh vàng kia... chính là Thiên Dực Kayle!”",
                greeting_lines=(
                    "Cuối cùng ánh sáng thiên giới cũng đáp lời cầu nguyện của Rừng Trúc Thanh Vân!",
                    "Đêm Huyết Nguyệt vừa qua, Hắc Phong Đao Khách cùng lũ sơn tặc ma hóa đã chiếm trọn sơn đạo. Xin Kayle nhận chút linh duyên trước khi xung trận!",
                ),
                kayle_reply="“Hãy yên tâm, tiền bối. Đôi cánh phán quyết sẽ thanh tẩy toàn bộ sơn đạo này.”",
                quest_done_lines=(
                    "Tuyệt vời! Yêu khí rừng trúc đã tan biến phân nửa nhờ kiếm quyết của nàng!",
                    "Hãy nhận lấy thanh Thánh Kiếm cổ và một cuốn tàn thư Đại Kiếm Trận lão phu cất giữ bấy lâu!",
                ),
                lore_secret="Mật truyền Rừng Trúc: Kết ấn [E → Q → E → Q] để khai mở Bát Quái Lưỡng Nghi Đại Trận!",
                blessing_choices=(
                    NpcChoice(
                        choice_id="s1_heal_sword",
                        label="Linh Dược Thanh Vân (+1 Phi Kiếm & Hồi Đầy Máu)",
                        sublabel="Triệu hồi thêm 1 thanh phi kiếm hộ vệ và phục hồi 100% Sinh Lực",
                        reward_kind="heal_sword",
                        accent=TEXT_GOLD,
                    ),
                    NpcChoice(
                        choice_id="s1_atk",
                        label="Kiếm Ý Trúc Lâm (+18% Sát Thương Phi Kiếm)",
                        sublabel="Ngưng tụ thanh phong vào lưỡi kiếm suốt chặng hành trình",
                        reward_kind="atk_boost",
                        accent=TEXT_JADE,
                    ),
                ),
                quest=NpcQuest(
                    quest_id="q_bamboo_purge",
                    title="Thanh Tẩy Sơn Đạo",
                    objective_desc="Diệt 25 yêu tặc",
                    target_kills=25,
                    reward_summary="+1 Thánh Kiếm • Mở 1 Đại Trận",
                    reward_swords=1,
                    reward_damage_mult=0.10,
                ),
            )
        ]

    if stage_id == 2:
        return [
            StoryNpc(
                npc_id="monk_vo_tran",
                stage_id=2,
                name="Sư Thái Vô Trần",
                title="Hộ Tự Cổ Tăng",
                seal="THIỀN",
                x=ax + 220.0,
                y=ay - 112.0,
                accent_color=(244, 198, 94),
                speech_bubble="“A Di Đà Phật! Cổ Tự đang lâm đại nạn!”",
                greeting_lines=(
                    "A Di Đà Phật! Thiện tai khi gặp Thiên Dực Thánh Nữ giữa chốn tàn tích Cổ Tự!",
                    "U Minh Tà Sư đã bẻ gãy kim chung phong ấn, biến các võ tăng thành Khô Lâu và U Minh Pháp Sư. Bần tăng nguyện truyền Phật Quang trợ lực cho thí chủ.",
                ),
                kayle_reply="“Tà khí nơi đây nặng nề quá. Ta sẽ phá tan pháp trận của U Minh Tà Sư ngay lập tức.”",
                quest_done_lines=(
                    "Công đức vô lượng! Tiếng chuông Cổ Tự lại ngân vang thanh tịnh nhờ ánh sáng của Kayle!",
                    "Xin trao thí chủ Xá Lợi Kiếm Tâm cùng bí phổ Đại Trận truyền đời của bản tự!",
                ),
                lore_secret="Mật truyền Cổ Tự: Chuỗi ấn [Q → E → Q → E] triệu hồi Trấn Hồn Kim Cương Đại Trận khắc chế tà tăng!",
                blessing_choices=(
                    NpcChoice(
                        choice_id="s2_hp_shield",
                        label="Phật Quang Kim Thân (+45 Max HP & 1 Khiên Bất Tử)",
                        sublabel="Tăng mạnh sinh lực tối đa và chặn 1 đòn chí tử của Boss",
                        reward_kind="hp_shield",
                        accent=TEXT_GOLD,
                    ),
                    NpcChoice(
                        choice_id="s2_cd",
                        label="Thiền Định Tịnh Tâm (-18% Hồi Chiêu & +15% Công)",
                        sublabel="Giảm thời gian hồi mọi kỹ năng và tăng uy lực kiếm khí",
                        reward_kind="cd_boost",
                        accent=(196, 152, 255),
                    ),
                ),
                quest=NpcQuest(
                    quest_id="q_temple_purify",
                    title="Tịnh Hóa Cổ Tự",
                    objective_desc="Diệt 30 tà tăng",
                    target_kills=30,
                    reward_summary="+1 Thánh Kiếm • Mở 1 Đại Trận • +1 Khiên",
                    reward_swords=1,
                    reward_immortal=1,
                ),
            )
        ]

    if stage_id == 3:
        return [
            StoryNpc(
                npc_id="spirit_bang_ngoc",
                stage_id=3,
                name="Kiếm Linh Băng Ngọc",
                title="Thủ Hộ Kiếm Trì",
                seal="LINH",
                x=ax + 220.0,
                y=ay - 112.0,
                accent_color=(112, 232, 255),
                speech_bubble="“Hàn khí đang gào thét... Kayle, lại đây!”",
                greeting_lines=(
                    "Ta là Kiếm Linh trấn giữ Hàn Băng Kiếm Trì ngàn năm nay. Ngọn lửa thánh quang trên đôi cánh ngươi thật ấm áp!",
                    "Hàn Băng Long Vương đang đóng băng cả vạn thanh cổ kiếm dưới đáy hồ. Hãy nhận lấy Băng Tinh Linh Lực để phá vỡ lớp giáp băng của hắn!",
                ),
                kayle_reply="“Lửa công lý sẽ làm tan chảy hàn băng của Long Vương. Hãy dẫn lối cho ta, Kiếm Linh!”",
                quest_done_lines=(
                    "Vạn thanh cổ kiếm dưới đáy Kiếm Trì đều đang ngân vang tôn vinh ngươi, Thiên Dực Kayle!",
                    "Ta xin hiến tặng Thanh Băng Cổ Kiếm cùng ấn quyết Đại Trận cho ngươi mang tới Huyết Ma Tế Đàn!",
                ),
                lore_secret="Mật truyền Kiếm Trì: Kết ấn [Q → Q → E → Sp] khai mở Huyền Băng Cửu U Đại Trận đóng băng quần ma!",
                blessing_choices=(
                    NpcChoice(
                        choice_id="s3_cd",
                        label="Hàn Băng Kiếm Tâm (-22% Hồi Chiêu & Hồi Đầy Máu)",
                        sublabel="Linh khí thanh lạnh giúp xuất chiêu liên hoàn không ngừng nghỉ",
                        reward_kind="cd_boost",
                        accent=(112, 232, 255),
                    ),
                    NpcChoice(
                        choice_id="s3_sword_spd",
                        label="Băng Tinh Tụ Kiếm (+1 Phi Kiếm & +14% Tốc Chạy)",
                        sublabel="Tăng thêm 1 thanh phi kiếm bay và bước kinh công lướt băng",
                        reward_kind="sword_speed",
                        accent=TEXT_GOLD,
                    ),
                ),
                quest=NpcQuest(
                    quest_id="q_ice_unseal",
                    title="Giải Phong Kiếm Trì",
                    objective_desc="Diệt 35 băng ma",
                    target_kills=35,
                    reward_summary="+1 Thánh Kiếm • Mở 1 Đại Trận • +15% Công",
                    reward_swords=1,
                    reward_damage_mult=0.15,
                ),
            )
        ]

    # Stage 4: Huyết Ma Tế Đàn — Morgana Tàn Ảnh Song Sinh!
    return [
        StoryNpc(
            npc_id="morgana_echo",
            stage_id=4,
            name="Morgana — Tàn Ảnh Song Sinh",
            title="Hắc Dực Phán Quyết",
            seal="SONG",
            x=ax + 225.0,
            y=ay - 115.0,
            accent_color=(214, 128, 255),
            speech_bubble="“Chị gái Kayle... để ta mượn chị đôi cánh bóng tối!”",
            greeting_lines=(
                "Ngạc nhiên khi thấy ta giữa Huyết Ma Tế Đàn sao, chị gái Kayle? Đừng vội rút kiếm — hôm nay ta không tới để tranh luận về công lý.",
                "Huyết Ma Lão Tổ đang hút sinh khí cả nhân gian. Chỉ khi Thánh Quang của chị hòa cùng Hắc Ấn của ta, Tế Đàn này mới thực sự bị nghiền nát!",
            ),
            kayle_reply="“Morgana... dù con đường khác biệt, hôm nay Song Dực sẽ cùng nhau chấm dứt Huyết Nguyệt!”",
            quest_done_lines=(
                "Chị vẫn luôn mạnh mẽ như thuở Cửu Trùng Thiên, Kayle à...",
                "Nhận lấy Toàn Bộ Hắc Quang Song Kiếm này — hãy dùng Nhất Kiếm Đoạt Thiên Địa tiễn Huyết Ma Lão Tổ về hư vô!",
            ),
            lore_secret="Mật truyền Song Dực: Hội tụ đủ 5 thanh kiếm rồi kết ấn G×5 → E để triệu hồi Cấm Thuật kết liễu Huyết Ma Lão Tổ!",
            blessing_choices=(
                NpcChoice(
                    choice_id="s4_dark_wings",
                    label="Hắc Quang Song Dực (+28% Sát Thương & +1 Phi Kiếm)",
                    sublabel="Cộng hưởng Thánh Quang & Hắc Ấn — bùng nổ sức công phá tối thượng",
                    reward_kind="morgana_dark_wings",
                    accent=(214, 128, 255),
                ),
                NpcChoice(
                    choice_id="s4_immortal",
                    label="Thánh Khiên Song Sinh (+65 Max HP • Hồi Đầy • +1 Khiên)",
                    sublabel="Bảo hộ tuyệt đối trước những đòn Huyết Lôi chí mạng của Lão Tổ",
                    reward_kind="hp_shield_full",
                    accent=TEXT_GOLD,
                ),
            ),
            quest=NpcQuest(
                quest_id="q_blood_altar",
                title="Phá Huyết Tế Đàn",
                objective_desc="Diệt 40 huyết ma",
                target_kills=40,
                reward_summary="+2 Thánh Kiếm • Mở 1 Đại Trận • Hồi đầy",
                reward_swords=2,
                reward_damage_mult=0.18,
                reward_immortal=1,
            ),
        )
    ]


def apply_npc_choice(
    npc: StoryNpc,
    choice: NpcChoice,
    player: Player,
    arsenal: SwordArsenal,
    vfx: VfxManager,
    unlock_formation_cb=None,
) -> str:
    """Thực thi lựa chọn NPC (phúc chúc, nhận nhiệm vụ, trả thưởng) và trả về thông báo hiển thị."""
    kind = choice.reward_kind
    if kind == "close":
        return ""

    if kind == "accept_quest" and npc.quest is not None:
        npc.quest.accepted = True
        vfx.spawn_ring(player.x, player.y, 12.0, 96.0, TEXT_JADE, duration=0.4, width=3)
        msg = f"Đã nhận nhiệm vụ: {npc.quest.title} (0/{npc.quest.target_kills})"
        vfx.spawn_text(player.x, player.y - 68, msg, TEXT_JADE, big=True)
        return msg

    if kind == "claim_quest" and npc.quest is not None and npc.quest.completed and not npc.quest.rewarded:
        npc.quest.rewarded = True
        if npc.quest.reward_swords > 0:
            player.max_swords_limit = min(10, player.max_swords_limit + npc.quest.reward_swords)
            if player.swords_summoned:
                arsenal.ensure_sword_count(player.max_swords_limit, player)
                arsenal.summon_all(player, vfx)
        if npc.quest.reward_damage_mult > 0.0:
            player.bonus_damage_mult *= 1.0 + npc.quest.reward_damage_mult
        if npc.quest.reward_immortal > 0:
            player.immortal_charges += npc.quest.reward_immortal
        player.heal(float(player.max_hp))
        player.qi = player.max_qi
        unlocked_id = unlock_formation_cb() if callable(unlock_formation_cb) else None
        vfx.spawn_pillar(player.x, player.y, TEXT_GOLD, duration=0.75)
        vfx.spawn_ring(player.x, player.y, 16.0, 148.0, TEXT_GOLD, duration=0.55, width=4)
        extra = " + Mở Đại Trận Mới!" if unlocked_id else ""
        msg = f"HOÀN THÀNH: {npc.quest.title}! +{npc.quest.reward_swords} Kiếm{extra}"
        vfx.spawn_text(player.x, player.y - 84, msg, TEXT_GOLD, big=True)
        return msg

    # Phúc chúc 1 lần mỗi bản đồ từ NPC
    npc.blessing_claimed = True
    if kind == "heal_sword":
        player.max_swords_limit = min(10, player.max_swords_limit + 1)
        if player.swords_summoned:
            arsenal.ensure_sword_count(player.max_swords_limit, player)
            arsenal.summon_all(player, vfx)
        player.heal(float(player.max_hp))
        msg = f"Phúc Chúc {npc.name}: +1 Phi Kiếm & Hồi Đầy Sinh Lực!"
    elif kind == "atk_boost":
        player.bonus_damage_mult *= 1.18
        msg = f"Phúc Chúc {npc.name}: +18% Sát Thương Kiếm!"
    elif kind == "hp_shield":
        player.bonus_max_hp += 45
        player.heal(45.0)
        player.immortal_charges += 1
        msg = f"Phúc Chúc {npc.name}: +45 Max HP & +1 Khiên Bất Tử!"
    elif kind == "hp_shield_full":
        player.bonus_max_hp += 65
        player.heal(float(player.max_hp))
        player.immortal_charges += 1
        msg = f"Phúc Chúc {npc.name}: +65 Max HP, Hồi Đầy & +1 Khiên Bất Tử!"
    elif kind == "cd_boost":
        player.bonus_cd_mult = max(0.55, player.bonus_cd_mult * 0.80)
        player.bonus_damage_mult *= 1.12
        player.heal(float(player.max_hp) * 0.5)
        msg = f"Phúc Chúc {npc.name}: -20% Hồi Chiêu & +12% Công!"
    elif kind == "sword_speed":
        player.max_swords_limit = min(10, player.max_swords_limit + 1)
        if player.swords_summoned:
            arsenal.ensure_sword_count(player.max_swords_limit, player)
            arsenal.summon_all(player, vfx)
        player.bonus_speed_mult = min(1.85, player.bonus_speed_mult * 1.14)
        msg = f"Phúc Chúc {npc.name}: +1 Phi Kiếm & +14% Tốc Chạy!"
    elif kind == "morgana_dark_wings":
        player.bonus_damage_mult *= 1.28
        player.max_swords_limit = min(10, player.max_swords_limit + 1)
        if player.swords_summoned:
            arsenal.ensure_sword_count(player.max_swords_limit, player)
            arsenal.summon_all(player, vfx)
        msg = "Song Dực Cộng Hưởng: +28% Sát Thương & +1 Thánh Kiếm!"
    else:
        msg = f"Đã nhận phúc chúc từ {npc.name}!"

    vfx.spawn_ring(player.x, player.y, 14.0, 128.0, choice.accent, duration=0.48, width=4)
    vfx.spawn_text(player.x, player.y - 74, msg, choice.accent, big=True)
    return msg


def spawn_hub_npcs(story_chapter: int = 1, selected_stage: int = 1) -> list[StoryNpc]:
    """Khởi tạo 5 NPC cốt truyện sống động ngay tại Thánh Đàn Thanh Vân (Hub an toàn trước khi xuất sơn)."""
    ch = max(1, min(5, story_chapter))
    st = max(1, min(4, selected_stage))

    sage_lines = {
        1: (
            "Hoan nghênh Thiên Dực Kayle giáng lâm Thánh Đàn Thanh Vân — nơi hội tụ các bậc tiền bối kiếm đạo!",
            "Trước khi bước vào Ải 1 (Rừng Trúc Thanh Vân) diệt Hắc Phong Đao Khách, nàng có thể ghé Tiên Nữ Vân Nghê rèn trang bị, hoặc xuất sơn ngay cùng lão phu!",
        ),
        2: (
            "Ải 1 đã được thanh tẩy! Thanh danh Thiên Dực Kayle đã vang khắp giang hồ!",
            "Chương II đã mở: U Minh Tà Sư đang chiếm cứ Cổ Tự Hoang Phế. Hãy nói chuyện với Sư Thái Vô Trần hoặc xuất sơn Ải 2 ngay!",
        ),
        3: (
            "Cổ Tự đã lấy lại tiếng chuông thanh tịnh! Giờ đây hàn khí đang tràn về từ Hàn Băng Kiếm Trì.",
            "Chương III đã mở: Kiếm Linh Băng Ngọc đang chờ chỉ điểm cho nàng trước khi xuất sơn Ải 3!",
        ),
        4: (
            "Chỉ còn một cửa ải cuối cùng: Huyết Ma Tế Đàn! Morgana đã hiện thân ở góc đông Thánh Đàn chờ nàng.",
            "Hãy rèn đủ Thánh Kiếm & Ngoại Trang tối thượng, rồi cùng Song Dực chấm dứt đêm Huyết Nguyệt!",
        ),
        5: (
            "Huyết Nguyệt đã tan biến — giang hồ bình định nhờ đôi cánh công lý của Kayle!",
            "Nàng vẫn có thể tự do xuất sơn tái chiến bất kỳ ải nào để săn thêm Linh Thạch và sưu tập trọn bộ Thần Phẩm!",
        ),
    }[ch]

    morgana_lines = {
        1: (
            "Hừm... cuối cùng chị cũng chịu rời ngai vàng thiên giới rồi sao, Kayle?",
            "Ta sẽ đứng ở Thánh Đàn quan sát. Nếu chị vượt nổi 3 cõi ma chướng phía trước, ta sẽ cho chị mượn sức mạnh Hắc Dực ở Chương IV.",
        ),
        2: (
            "Hắc Phong chỉ là tay sai nhỏ bé thôi, chị gái ạ. Cổ Tự phía trước mới thực sự thấm đẫm u minh ma khí.",
            "Nhớ ghé Tàng Bảo Các nâng cấp trang bị trước khi bước vào trận địa của U Minh Tà Sư.",
        ),
        3: (
            "Vạn thanh cổ kiếm dưới Hàn Băng Kiếm Trì đang gọi tên chị đấy, Kayle.",
            "Vượt qua Hàn Băng Long Vương đi — ở Ải 4, hai chị em ta sẽ cùng nhau ra tay!",
        ),
        4: (
            "Thời khắc đã điểm, chị gái Kayle! Huyết Ma Lão Tổ đang chờ ở Huyết Ma Tế Đàn.",
            "Ta đã chuẩn bị sẵn Ngoại Trang Song Dực Nhật Thực tại Tàng Bảo Các — hãy xuất sơn và kết liễu hắn!",
        ),
        5: (
            "Không tồi chút nào, Thiên Dực Kayle... Song Dực hợp nhất quả nhiên vô địch thiên hạ!",
            "Nếu muốn thử lại cảm giác Nhật Thực, cứ khoác Ngoại Trang Song Dực rồi tái chiến Huyết Ma Tế Đàn nhé.",
        ),
    }[ch]

    return [
        StoryNpc(
            npc_id="sage_thanh_van",
            stage_id=0,
            name="Lão Kiếm Sư Thanh Vân",
            title=f"Sứ Giả Xuất Sơn • Chương {ch}",
            seal="XUẤT",
            x=640.0,
            y=222.0,
            accent_color=(110, 232, 178),
            speech_bubble=f"“Kayle! Nhấn [F] để xuất sơn Ải {st} hoặc chọn ải!”",
            greeting_lines=sage_lines,
            kayle_reply="“Đa tạ tiền bối! Đôi cánh phán quyết đã sẵn sàng xuất sơn chinh phạt tà đạo.”",
            quest_done_lines=sage_lines,
            lore_secret=f"Tiến độ Cốt Truyện: Chương {ch}/5  •  Đi lên Cổng Ánh Sáng phía trên hoặc chọn Ải ngay bên dưới để xuất sơn!",
            blessing_choices=(
                NpcChoice("hub_go_stage_1", "Xuất Sơn: Ải 1 — Thanh Vân Sơn Đạo (Dễ)", "Khởi đầu Chương I • Gặp Lão Kiếm Sư & Boss Hắc Phong", "start_stage_1", (110, 232, 178)),
                NpcChoice("hub_go_stage_2", "Xuất Sơn: Ải 2 — Cổ Tự Hoang Phế (Trung Bình)", "Chương II • Gặp Sư Thái Vô Trần & Boss U Minh Tà Sư", "start_stage_2", (246, 202, 96)),
                NpcChoice("hub_go_stage_3", "Xuất Sơn: Ải 3 — Hàn Băng Kiếm Trì (Khó)", "Chương III • Gặp Kiếm Linh Băng Ngọc & Hàn Băng Long Vương", "start_stage_3", (112, 232, 255)),
                NpcChoice("hub_go_stage_4", "Xuất Sơn: Ải 4 — Huyết Ma Tế Đàn (Ác Mộng)", "Chương IV • Song Dực cùng Morgana diệt Huyết Ma Lão Tổ", "start_stage_4", (244, 78, 96)),
            ),
            quest=None,
        ),
        StoryNpc(
            npc_id="artisan_van_nghe",
            stage_id=0,
            name="Tiên Nữ Vân Nghê",
            title="Chưởng Quỹ Trang Bị & Ngoại Trang",
            seal="BẢO",
            x=265.0,
            y=308.0,
            accent_color=(255, 168, 98),
            speech_bubble="“Ghé Tàng Bảo Các rèn Thánh Kiếm & đổi Ngoại Trang nhé!”",
            greeting_lines=(
                "Chào mừng Thiên Dực Kayle tới Tàng Bảo Các của Vân Nghê!",
                "Nơi đây hội tụ 19 bảo vật Thánh Kiếm, Chiến Bào, Vương Miện cùng 4 bộ Ngoại Trang Thiên Dực tuyệt mỹ. Dùng Linh Thạch kiếm từ diệt quái & nhiệm vụ để rèn ngay!",
            ),
            kayle_reply="“Thật nhiều bảo khí tinh xảo! Hãy cho ta xem Trang Bị và Ngoại Trang Thiên Dực.”",
            quest_done_lines=(),
            lore_secret="Mẹo Tàng Bảo Các: Bạn cũng có thể bấm phím [I] bất cứ lúc nào tại Thánh Đàn để mở nhanh Trang Bị & Ngoại Trang!",
            blessing_choices=(
                NpcChoice("hub_open_gear", "Mở Tàng Bảo Các — Trang Bị 6 Ô", "Rèn & trang bị Thánh Kiếm, Vương Miện, Chiến Bào, Nhẫn, Phù", "open_equipment", TEXT_GOLD),
                NpcChoice("hub_open_cosmetic", "Mở Tủ Ngoại Trang Thiên Dực", "Thay đổi hào quang & diện mạo Kayle (Kim Quang / Ngọc Bích / Hàn Băng / Nhật Thực)", "open_cosmetics", (214, 128, 255)),
                NpcChoice("hub_gift_stones", "Nhận Lì Xì Khai Sơn (+80 Linh Thạch)", "Quà gặp mặt 1 lần từ Tiên Nữ Vân Nghê để rèn món đầu tiên", "hub_gift_stones", TEXT_JADE),
            ),
            quest=None,
        ),
        StoryNpc(
            npc_id="monk_vo_tran",
            stage_id=0,
            name="Sư Thái Vô Trần",
            title="Hộ Tự Cổ Tăng",
            seal="THIỀN",
            x=285.0,
            y=495.0,
            accent_color=(246, 202, 96),
            speech_bubble="“A Di Đà Phật! Nhận Phật Quang Hộ Thể trước khi ra trận!”",
            greeting_lines=(
                "A Di Đà Phật! Tâm tĩnh thì kiếm mới vững, Thiên Dực Thánh Nữ ạ.",
                "Trước mỗi chuyến xuất sơn, thí chủ hãy ghé đây nhận Phật Quang Gia Trì để mang theo Khiên Bất Tử chống đòn chí mạng của Đại Boss!",
            ),
            kayle_reply="“Đa tạ Sư Thái gia trì. Ta sẽ dùng ánh sáng này bảo vệ nhân gian.”",
            quest_done_lines=(),
            lore_secret="Mật truyền Cổ Tự: Chuỗi ấn [Q → E → Q → E] khai mở Trấn Hồn Kim Cương Đại Trận!",
            blessing_choices=(
                NpcChoice("hub_monk_shield", "Nhận Phật Quang Gia Trì (+1 Khiên Bất Tử)", "Mang theo 1 lớp Khiên Bất Tử cho chuyến xuất sơn kế tiếp", "hub_shield_blessing", TEXT_GOLD),
                NpcChoice("hub_monk_stage2", "Dịch Chuyển Thẳng Tới Cổ Tự (Ải 2)", "Tiến thẳng tới Ải 2 giải cứu Cổ Tự Hoang Phế", "start_stage_2", (246, 202, 96)),
            ),
            quest=None,
        ),
        StoryNpc(
            npc_id="spirit_bang_ngoc",
            stage_id=0,
            name="Kiếm Linh Băng Ngọc",
            title="Thủ Hộ Bí Kíp Kiếm Trận",
            seal="LINH",
            x=1005.0,
            y=308.0,
            accent_color=(112, 232, 255),
            speech_bubble="“Muốn xem công thức 10 Đại Kiếm Trận? Lại đây!”",
            greeting_lines=(
                "Ngọn lửa thánh quang của Kayle thật hòa hợp với cổ kiếm ngàn năm!",
                "Ta đang lưu giữ Bí Kíp của cả 10 Đại Kiếm Trận. Mỗi khi hoàn thành nhiệm vụ NPC hoặc diệt 100 quái, bí phổ mới sẽ tự động khắc vào đây!",
            ),
            kayle_reply="“Hãy mở Bí Kíp Kiếm Trận cho ta ôn luyện lại các chuỗi ấn pháp.”",
            quest_done_lines=(),
            lore_secret="Mật truyền Kiếm Trì: Kết ấn [Q → Q → E → Sp] triệu hồi Huyền Băng Cửu U Đại Trận!",
            blessing_choices=(
                NpcChoice("hub_open_codex", "Mở Bí Kíp 10 Đại Kiếm Trận", "Tra cứu các Đại Trận đã lĩnh ngộ & chuỗi ấn kết hợp", "open_codex", (112, 232, 255)),
                NpcChoice("hub_spirit_stage3", "Dịch Chuyển Tới Hàn Băng Kiếm Trì (Ải 3)", "Tiến thẳng vào Ải 3 đối đầu Hàn Băng Long Vương", "start_stage_3", TEXT_JADE),
            ),
            quest=None,
        ),
        StoryNpc(
            npc_id="morgana_echo",
            stage_id=0,
            name="Morgana — Tàn Ảnh Song Sinh",
            title="Hắc Dực Phán Quyết",
            seal="SONG",
            x=990.0,
            y=495.0,
            accent_color=(214, 128, 255),
            speech_bubble="“Chị gái Kayle... dám thử sức với Hắc Dực không?”",
            greeting_lines=morgana_lines,
            kayle_reply="“Dù ánh sáng hay bóng tối, chỉ cần cùng bảo vệ nhân gian thì Song Dực sẽ kề vai chiến đấu!”",
            quest_done_lines=morgana_lines,
            lore_secret="Mật truyền Song Dực: Hội tụ 5 thanh kiếm rồi kết ấn G×5 → E để tung Tuyệt Kỹ Ẩn Nhất Kiếm Đoạt Thiên Địa!",
            blessing_choices=(
                NpcChoice("hub_morgana_cos", "Xem Ngoại Trang Song Dực Nhật Thực", "Mở tủ Ngoại Trang tại Tàng Bảo Các để khoác Hắc Dực", "open_cosmetics", (214, 128, 255)),
                NpcChoice("hub_morgana_stage4", "Tiến Vào Huyết Ma Tế Đàn (Ải 4)", "Đối đầu Boss cuối Huyết Ma Lão Tổ cùng Morgana", "start_stage_4", (244, 78, 96)),
            ),
            quest=None,
        ),
    ]
