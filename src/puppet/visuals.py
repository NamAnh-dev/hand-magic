"""Phần nhìn của robot rối: robot giáp đỏ, dây phát sáng, đá rơi, cờ đích, bảng trạng thái (HUD).

Khi chơi bằng tay, ảnh webcam trải kín màn hình làm nền và 5 sợi dây đi ra từ chính 5 đầu ngón tay của bạn
(giống video "múa rối bằng ngón tay" của poetengineer__). Chơi bằng chuột / code thì nền là thành phố đêm.

Nguyên tắc giống phần 1: file này CHỈ VẼ, đọc trạng thái thế giới nhưng không sửa gì, nên đổi đồ hoạ không
ảnh hưởng tới vật lý và số liệu đo của AI.

Robot: hình vẽ 6 bộ phận (src/puppet/art/) ghép vào khung vật lý, xem robot_art.py.

Màu dây: cam sáng = người điều khiển (giống video mẫu), cyan = người chơi code, tím = AI.
Vàng = đích, cam đỏ = nguy hiểm (đá rơi).
"""

import math
import random
from dataclasses import dataclass, field

import pygame

from src.puppet.controls import camera_view
from src.puppet.hud import AgentTag, TerminalLog
from src.puppet.robot import STRING_NAMES
from src.puppet.robot_art import RobotSprites, place
from src.puppet.world import (
    FLAG_X,
    MAX_LIVES,
    OUT_OF_LIVES,
    ROCK_RADIUS,
    SUCCESS,
    TIMEOUT,
    PuppetWorld,
)
from src.runner.visuals import load_font, mix

WIDTH, HEIGHT = 960, 600
GROUND_Y = 540              # mặt đất (y = 0 trong thế giới) nằm ở hàng pixel này

NIGHT = (9, 12, 26)
DEEP = (15, 21, 38)
NAVY = (28, 40, 66)
GRID = (34, 52, 90)
CYAN = (53, 214, 232)
VIOLET = (167, 139, 250)
GOLD = (245, 196, 81)
ORANGE = (255, 140, 60)
AMBER = (255, 166, 60)          # màu dây của người, giống video mẫu
STRING_CORE = (255, 236, 200)   # lõi sáng của dây
WHITE = (234, 242, 255)
MUTED = (120, 140, 175)

# Bảng màu robot giáp đỏ
ARMOR = (214, 38, 52)
ARMOR_LIGHT = (255, 96, 102)
ARMOR_DARK = (120, 16, 30)

MODE_TITLES = {
    "tay": ("BẠN ĐANG GIẬT DÂY", "5 đầu ngón tay = 5 sợi dây"),
    "chuot": ("BẠN ĐANG GIẬT DÂY", "chuột = thanh điều khiển, A S D F G = kéo từng dây"),
    "code": ("NGƯỜI CHƠI CODE", "làm mẫu bằng công thức"),
    "ai": ("AI TỰ GIẬT DÂY", "mạng nơ-ron học từ cách bạn giật dây"),
}
MODE_COLORS = {"tay": AMBER, "chuot": AMBER, "code": CYAN, "ai": VIOLET}
OUTCOME_TEXT = {SUCCESS: "TỚI CỜ!", OUT_OF_LIVES: "HẾT MẠNG", TIMEOUT: "HẾT GIỜ"}


@dataclass
class ViewInfo:
    """Thông tin để vẽ mà không nằm trong thế giới vật lý (chế độ chơi, webcam, điểm phiên chơi...)."""

    mode: str = "chuot"
    assist: float = 1.0
    recording: bool = False
    countdown: int | None = None
    runs: int = 0
    wins: int = 0
    saved: int = 0
    camera_frame: object = None        # ảnh webcam RGB (numpy) nếu chơi bằng tay
    hand_seen: bool = False
    calibrated: bool = False
    hint: str = ""
    extra: dict = field(default_factory=dict)


class PuppetRenderer:
    """Vẽ một khung hình lên `surface` (cửa sổ thật, hoặc Surface trong bộ nhớ khi test / quay GIF)."""

    def __init__(self, surface: pygame.Surface):
        pygame.font.init()
        self.surface = surface
        self.fonts = {
            "small": load_font(14),
            "body": load_font(17),
            "bold": load_font(17, bold=True),
            "head": load_font(24, bold=True),
            "mono": load_font(15, bold=True),
            "banner": load_font(44, bold=True),
            "huge": load_font(96, bold=True),
        }
        self.frame = 0
        self.shake = 0.0
        self.flash = 0
        self.result_frames = 0
        self.sparks: list[list[float]] = []       # [x, y, vx, vy, tuổi, màu...] theo toạ độ màn hình
        self._glow_cache: dict = {}
        self._world_id = None
        self._last_hits = 0
        self._background = self._make_background()
        self.sprites = RobotSprites()
        self.log = TerminalLog()
        self.tag = AgentTag()
        self._seen = {}                             # trạng thái lần trước, để biết khi nào ghi log

    # ------------------------------------------------------------------
    # Vẽ sẵn (làm một lần)
    # ------------------------------------------------------------------

    def _make_background(self) -> pygame.Surface:
        """Nền: trời tối chuyển màu, sao, dãy nhà xa, sàn lưới phối cảnh."""
        background = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            t = min(1.0, y / GROUND_Y)
            color = mix(NIGHT, NAVY, t ** 1.7)
            if 360 < y <= GROUND_Y:
                color = mix(color, ARMOR, 0.10 * (y - 360) / (GROUND_Y - 360))   # quầng đỏ mờ sát chân trời
            pygame.draw.line(background, color, (0, y), (WIDTH, y))
        rng = random.Random(3)
        for _ in range(120):
            x, y = rng.uniform(0, WIDTH), rng.uniform(0, 330)
            shade = rng.randint(70, 170)
            background.set_at((int(x), int(y)), (shade, shade, min(255, shade + 40)))
        x = 0
        while x < WIDTH:                                   # dãy nhà xa
            width, height = rng.randint(40, 100), rng.randint(50, 170)
            top = GROUND_Y - height
            pygame.draw.rect(background, (18, 26, 46), (x, top, width - 4, height))
            pygame.draw.line(background, (36, 52, 88), (x, top), (x + width - 5, top), 2)
            for wy in range(top + 10, GROUND_Y - 8, 14):
                for wx in range(x + 6, x + width - 12, 12):
                    if rng.random() < 0.15:
                        color = CYAN if rng.random() < 0.6 else ARMOR_LIGHT
                        pygame.draw.rect(background, mix((18, 26, 46), color, 0.35), (wx, wy, 4, 5))
            x += width
        floor = pygame.Rect(0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y)
        pygame.draw.rect(background, DEEP, floor)
        for k in range(-12, 13):                           # sàn lưới phối cảnh
            top, bottom = (WIDTH / 2 + k * 40, GROUND_Y), (WIDTH / 2 + k * 160, HEIGHT)
            pygame.draw.line(background, GRID, top, bottom, 1)
        for row in range(1, 5):
            y = GROUND_Y + row * row * 4
            pygame.draw.line(background, GRID, (0, y), (WIDTH, y), 1)
        pygame.draw.line(background, CYAN, (0, GROUND_Y), (WIDTH, GROUND_Y), 2)
        return background

    def glow(self, color: tuple, radius: int) -> pygame.Surface:
        """Đốm sáng tròn mờ dần ra ngoài, dán bằng chế độ cộng màu để trông như phát sáng."""
        key = (color, radius)
        if key not in self._glow_cache:
            surface = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            for r in range(radius, 0, -2):
                strength = (1 - r / radius) ** 2
                shade = (*[int(c * strength * 0.6) for c in color], 255)
                pygame.draw.circle(surface, shade, (radius, radius), r)
            self._glow_cache[key] = surface
        return self._glow_cache[key]

    def add_glow(self, color: tuple, radius: int, center: tuple[float, float]) -> None:
        self.surface.blit(self.glow(color, radius), (center[0] - radius, center[1] - radius),
                          special_flags=pygame.BLEND_ADD)

    def text(self, value: str, font: str, color: tuple, position: tuple, anchor: str = "topleft",
             shadow: bool = True) -> pygame.Rect:
        image = self.fonts[font].render(value, True, color)
        rect = image.get_rect(**{anchor: position})
        if shadow:
            self.surface.blit(self.fonts[font].render(value, True, NIGHT), rect.move(2, 2))
        self.surface.blit(image, rect)
        return rect

    def panel(self, rect: pygame.Rect, border: tuple, alpha: int = 200) -> None:
        surface = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(surface, (*DEEP, alpha), surface.get_rect(), border_radius=10)
        pygame.draw.rect(surface, (*border, 210), surface.get_rect(), width=2, border_radius=10)
        self.surface.blit(surface, rect)

    # ------------------------------------------------------------------
    # Vẽ một khung hình
    # ------------------------------------------------------------------

    def to_screen(self, point) -> tuple[int, int]:
        shake_x = math.sin(self.frame * 2.3) * self.shake
        shake_y = math.cos(self.frame * 3.1) * self.shake
        return (int(point[0] + shake_x), int(GROUND_Y - point[1] + shake_y))

    def draw(self, world: PuppetWorld, view: ViewInfo) -> None:
        self.frame += 1
        self._watch_events(world, view)
        if view.mode == "tay":
            self._draw_camera_background(view)
        else:
            self.surface.blit(self._background, (0, 0))
        if not world.free:
            self._draw_flag()
        self._draw_rock_warnings(world)
        self._draw_rocks(world)
        self._draw_controller(world, view)
        self._draw_strings(world, view)          # dây vẽ sau lưng robot để không che mặt và thân
        self._draw_robot(world)
        self._draw_string_knots(world, view)     # chỗ buộc dây phát sáng, vẽ đè lên robot
        self._draw_sparks()
        if self.flash > 0:                                 # loé đỏ khi bị đá trúng
            shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            shade.fill((*ARMOR, int(90 * self.flash / 8)))
            self.surface.blit(shade, (0, 0))
            self.flash -= 1
        self._draw_hud(world, view)
        if view.countdown is not None:
            self._draw_countdown(view.countdown, world)
        if world.outcome is not None:
            self.result_frames += 1
            self._draw_result(world, view)
        else:
            self.result_frames = 0
        self.shake *= 0.85

    def _watch_events(self, world: PuppetWorld, view: ViewInfo) -> None:
        """So với khung trước để bật hiệu ứng (rung, loé, tia lửa) và ghi dòng log khi có chuyện mới."""
        seen, log, frame = self._seen, self.log, self.frame
        if id(world) != self._world_id:              # lượt mới: xoá hiệu ứng cũ
            self._world_id, self._last_hits = id(world), 0
            self.sparks.clear()
            self.shake, self.flash = 0.0, 0
            seen.clear()
            log.clear()
            log.add(f"[ok] agent R0B0T-R01 online · lượt {world.seed}", WHITE, frame)
            assist = "BẬT" if world.robot.assist > 0 else "TẮT"
            log.add(f"[ok] 5 dây sẵn sàng · tự giữ thăng bằng {assist}", MUTED, frame)
        if world.hits > self._last_hits:             # vừa bị đá trúng
            self._last_hits = world.hits
            self.shake, self.flash = 9.0, 8
            head = self.to_screen(world.robot.parts["dau"].body.position)
            for _ in range(26):
                angle, speed = random.uniform(0, 2 * math.pi), random.uniform(2, 7)
                self.sparks.append([head[0], head[1], math.cos(angle) * speed, math.sin(angle) * speed, 0])
            log.add(f"[!!] trúng đá · còn {world.lives}/{MAX_LIVES} mạng", ARMOR_LIGHT, frame)

        if view.mode == "tay" and seen.get("hand") != view.hand_seen:
            seen["hand"] = view.hand_seen
            if view.hand_seen:
                log.add("[ok] hand tracked · 21 điểm / bàn tay", CYAN, frame)
            else:
                log.add("[..] chờ thấy tay trước webcam", ORANGE, frame)
        if world.rigged_step is not None and seen.get("rig") != world.rigged_step:
            seen["rig"] = world.rigged_step
            log.add("[ok] buộc dây vào 5 đầu ngón tay", AMBER, frame)
        warned = sum(1 for rock in world.rocks if rock.body is None)
        if warned > seen.get("warned", 0):
            newest = max((r for r in world.rocks if r.body is None), key=lambda r: r.fall_step)
            log.add(f"[!] đá sắp rơi · x = {int(newest.x)}", ORANGE, frame)
        seen["warned"] = warned
        status, color = self._agent_status(world)              # chỉ ghi khi trạng thái giữ được 0,4 giây
        if status != seen.get("candidate"):
            seen["candidate"], seen["since"] = status, frame
        if seen.get("status") != status and frame - seen["since"] >= 12:
            seen["status"] = status
            log.add(f"status: {status.lower()}", color, frame)
        if view.saved != seen.get("saved", view.saved):
            log.add(f"[ok] đã lưu demo #{view.saved}", CYAN, frame)
        seen["saved"] = view.saved

    # --- cảnh vật -------------------------------------------------------

    def _draw_camera_background(self, view: ViewInfo) -> None:
        """Ảnh webcam trải kín màn hình, tối bớt cho robot nổi.

        Cách trải ảnh giống hệt controls.fingertips_on_screen, nên dây đi ra đúng chỗ đầu ngón tay trong ảnh.
        """
        self.surface.fill(NIGHT)
        if view.camera_frame is not None:
            frame = view.camera_frame
            height, width = frame.shape[:2]
            image = pygame.image.frombuffer(frame.tobytes(), (width, height), "RGB")
            view_w, view_h, left, top = camera_view()
            self.surface.blit(pygame.transform.scale(image, (view_w, view_h)), (left, top))
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((6, 8, 20, 120))                                   # tối và hơi xanh như phòng thí nghiệm
        self.surface.blit(shade, (0, 0))
        floor = pygame.Surface((WIDTH, HEIGHT - GROUND_Y), pygame.SRCALPHA)
        floor.fill((*DEEP, 200))
        for k in range(-12, 13):                                       # sàn lưới phối cảnh
            pygame.draw.line(floor, (*GRID, 255), (WIDTH / 2 + k * 40, 0), (WIDTH / 2 + k * 160, HEIGHT), 1)
        self.surface.blit(floor, (0, GROUND_Y))
        pygame.draw.line(self.surface, CYAN, (0, GROUND_Y), (WIDTH, GROUND_Y), 2)
        if not view.hand_seen:
            self.text("Giơ bàn tay phải trước webcam, lòng bàn tay hướng vào camera", "bold", AMBER,
                      (WIDTH // 2, 150), "midtop")

    def _draw_flag(self) -> None:
        base = self.to_screen((FLAG_X, 0))
        top = (base[0], base[1] - 120)
        pygame.draw.line(self.surface, GOLD, base, top, 4)
        wave = math.sin(self.frame * 0.15) * 6
        flag = [top, (top[0] + 46, top[1] + 12 + wave), (top[0], top[1] + 28)]
        pygame.draw.polygon(self.surface, GOLD, flag)
        self.add_glow(GOLD, 50, (top[0] + 18, top[1] + 14))
        self.text("ĐÍCH", "bold", GOLD, (base[0], base[1] + 8), "midtop", shadow=False)

    def _draw_rock_warnings(self, world: PuppetWorld) -> None:
        """Đá sắp rơi: dấu "!" nhấp nháy ở mép trên và vạch chấm chỉ chỗ rơi."""
        for rock in world.rocks:
            if rock.body is not None:
                continue
            x = int(rock.x)
            if (self.frame // 4) % 2 == 0:
                pygame.draw.polygon(self.surface, ORANGE, [(x, 80), (x - 14, 106), (x + 14, 106)])
                self.text("!", "bold", NIGHT, (x, 105), "midbottom", shadow=False)
            for y in range(112, GROUND_Y, 18):
                pygame.draw.line(self.surface, mix(DEEP, ORANGE, 0.45), (x, y), (x, y + 7), 1)

    def _draw_rocks(self, world: PuppetWorld) -> None:
        for rock in world.rocks:
            if rock.body is None:
                continue
            center = self.to_screen(rock.body.position)
            if rock.body.velocity.y < -50:                       # đang rơi: có vệt lửa phía trên
                for k in range(1, 4):
                    pygame.draw.circle(self.surface, mix(DEEP, ORANGE, 0.5 / k),
                                       (center[0], center[1] - k * 9), int(ROCK_RADIUS - k * 3))
                self.add_glow(ORANGE, 34, center)
            radius = int(ROCK_RADIUS)
            pygame.draw.circle(self.surface, (92, 78, 84), center, radius)                 # đá xám nâu
            pygame.draw.circle(self.surface, (140, 122, 120), (center[0] - 4, center[1] - 4), radius // 2)
            pygame.draw.circle(self.surface, ORANGE, center, radius, 3)

    # --- dây và tay điều khiển ------------------------------------------

    def _string_color(self, view: ViewInfo) -> tuple:
        return MODE_COLORS.get(view.mode, CYAN)

    def _draw_controller(self, world: PuppetWorld, view: ViewInfo) -> None:
        """5 điểm điều khiển. Chơi bằng tay: chỉ là 5 chấm sáng ở đầu ngón tay thật.

        Chuột / code: thêm thanh phát sáng nối 5 điểm, có tay cầm ở giữa (như thanh điều khiển con rối).
        """
        color = self._string_color(view)
        points = [self.to_screen(b.position) for b in world.robot.controls]
        if view.mode != "tay":
            layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            pygame.draw.lines(layer, (*color, 60), False, points, 9)
            pygame.draw.lines(layer, (*color, 170), False, points, 3)
            handle_top = (points[2][0], min(p[1] for p in points) - 34)
            pygame.draw.line(layer, (*color, 140), points[2], handle_top, 4)
            self.surface.blit(layer, (0, 0))
            self.add_glow(color, 22, handle_top)
        for point in points:
            self.add_glow(color, 18, point)
            pygame.draw.circle(self.surface, WHITE, point, 5)

    def _draw_strings(self, world: PuppetWorld, view: ViewInfo) -> None:
        """Dây phát sáng hơi cong như sợi tơ: căng thì gần thẳng và sáng, chùng thì võng xuống và mờ hơn.

        Mỗi dây vẽ 3 lớp (quầng sáng rộng, thân dây, lõi sáng) và một sợi mảnh song song cho giống sợi quang.
        """
        color = self._string_color(view)
        robot = world.robot
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for i in range(len(STRING_NAMES)):
            start = self.to_screen(robot.controls[i].position)
            end = self.to_screen(robot.anchor_world(i))
            slack = max(0.0, robot.strings[i].max - robot.string_length(i))
            tight = robot.string_is_tight(i)
            sag = 6.0 + min(50.0, slack * 0.7)
            curve = bezier(start, end, sag)
            strength = 1.0 if tight else 0.65
            pygame.draw.lines(layer, (*color, int(45 * strength)), False, curve, 9)
            pygame.draw.lines(layer, (*color, int(160 * strength)), False, curve, 3)
            pygame.draw.lines(layer, (*STRING_CORE, int(230 * strength)), False, curve, 1)
            twin = [(x + 3, y) for x, y in bezier(start, end, sag * 1.15)]
            pygame.draw.lines(layer, (*color, int(110 * strength)), False, twin, 1)
        self.surface.blit(layer, (0, 0))

    def _draw_string_knots(self, world: PuppetWorld, view: ViewInfo) -> None:
        color = self._string_color(view)
        for i in range(len(STRING_NAMES)):
            knot = self.to_screen(world.robot.anchor_world(i))
            self.add_glow(color, 10, knot)
            pygame.draw.circle(self.surface, WHITE, knot, 2)

    # --- robot ----------------------------------------------------------

    def _place_limb(self, parts: dict, name: str, side: str) -> None:
        part = parts[f"{name}_{side}"]
        mirrored = side == "phai"                       # hình vẽ cho bên trái, bên phải thì lật ngang
        place(self.surface, self.sprites.limbs[name], part.body, part.shape.a, self.to_screen, mirrored)

    def _draw_robot(self, world: PuppetWorld) -> None:
        """Dán hình từng bộ phận theo khung vật lý.

        Thứ tự vẽ: chân (nằm sau thân) -> thân -> đầu -> tay (nằm trước thân).
        Đùi vẽ trước để cẳng chân (có đèn gối) đè lên; cẳng tay vẽ trước để giáp vai đè lên khuỷu.
        """
        parts = world.robot.parts
        self._draw_ground_shadow(world)
        for side in ("trai", "phai"):
            self._place_limb(parts, "dui", side)
            self._place_limb(parts, "cang_chan", side)
        place(self.surface, self.sprites.torso, parts["than"].body, (0, 0), self.to_screen)
        place(self.surface, self.sprites.head, parts["dau"].body, (0, 0), self.to_screen)
        for side in ("trai", "phai"):
            self._place_limb(parts, "cang_tay", side)
            self._place_limb(parts, "canh_tay", side)
        pulse = 0.85 + 0.15 * math.sin(self.frame * 0.12)
        eyes = self.to_screen(parts["dau"].body.position)
        core = self.to_screen(parts["than"].body.local_to_world((0, 8)))
        self.add_glow(CYAN, int(22 * pulse), eyes)       # mắt toả sáng
        self.add_glow(CYAN, int(14 * pulse), core)       # lõi năng lượng ở ngực

    def _draw_ground_shadow(self, world: PuppetWorld) -> None:
        """Bóng mờ dưới chân: robot càng bay cao thì bóng càng nhỏ và nhạt."""
        torso = world.robot.parts["than"].body
        height = max(0.0, torso.position.y - 110)
        width = max(20, int(70 - height * 0.12))
        alpha = max(30, int(120 - height * 0.3))
        shadow = pygame.Surface((width, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, alpha), shadow.get_rect())
        x, y = self.to_screen((torso.position.x, 0))
        self.surface.blit(shadow, (x - width // 2, y - 6))

    def _draw_sparks(self) -> None:
        for spark in self.sparks:
            spark[0] += spark[2]
            spark[1] += spark[3]
            spark[3] += 0.25
            spark[4] += 1
            alpha = max(0.0, 1 - spark[4] / 24)
            pygame.draw.circle(self.surface, mix(DEEP, ORANGE, alpha), (int(spark[0]), int(spark[1])), 3)
        self.sparks = [s for s in self.sparks if s[4] < 24]

    # --- bảng thông tin -------------------------------------------------

    def _agent_status(self, world: PuppetWorld) -> tuple[str, tuple]:
        """Dòng "STATUS" của robot, giống bảng trạng thái agent trong video mẫu."""
        if world.outcome == SUCCESS:
            return "NHIỆM VỤ HOÀN THÀNH", GOLD
        if world.outcome is not None:
            return "NGỪNG HOẠT ĐỘNG", ARMOR_LIGHT
        if world.steps - world.last_hit_step < 20:
            return "BỊ TRÚNG ĐÁ!", ARMOR_LIGHT
        if world.is_fallen():
            return "ĐANG NGÃ", ORANGE
        if world.is_airborne():
            return "ĐANG BAY", CYAN
        if abs(world.robot.parts["than"].body.velocity.x) > 25:
            return "ĐANG DI CHUYỂN", CYAN
        return "SẴN SÀNG", MUTED

    def _draw_hud(self, world: PuppetWorld, view: ViewInfo) -> None:
        color = MODE_COLORS.get(view.mode, CYAN)
        title, subtitle = MODE_TITLES.get(view.mode, ("", ""))
        if view.mode != "tay":                      # chơi bằng tay: để trống phía trên cho bàn tay và dây
            self.text(title, "head", color, (WIDTH // 2, 10), "midtop")
            self.text(subtitle, "small", MUTED, (WIDTH // 2, 40), "midtop", shadow=False)

        bar = pygame.Rect(WIDTH // 2 - 160, 62, 320, 8)             # thanh tiến độ tới cờ
        pygame.draw.rect(self.surface, NAVY, bar, border_radius=4)
        filled = bar.copy()
        filled.width = int(bar.width * world.progress())
        pygame.draw.rect(self.surface, GOLD, filled, border_radius=4)

        box = pygame.Rect(12, 12, 200, 64)                           # nhiệm vụ: mạng + thời gian
        self.panel(box, ORANGE)
        self.text("NHIỆM VỤ: TỚI CỜ, NÉ ĐÁ", "small", ORANGE, (box.left + 10, box.top + 8), shadow=False)
        for i in range(MAX_LIVES):
            cell = pygame.Rect(box.left + 10 + i * 28, box.top + 36, 22, 14)
            alive = i < world.lives
            pygame.draw.rect(self.surface, ARMOR if alive else NAVY, cell, border_radius=3)
            pygame.draw.rect(self.surface, ARMOR_LIGHT if alive else MUTED, cell, width=1, border_radius=3)
        seconds = world.steps / 30
        self.text(f"{seconds:4.1f} s".replace(".", ","), "mono", WHITE, (box.right - 10, box.top + 33),
                  "topright", shadow=False)

        lines = [f"Tự giữ thăng bằng: {'BẬT' if view.assist > 0 else 'TẮT'}"]
        if view.recording:
            lines.append(f"● Đang ghi demo · đã lưu {view.saved}")
        if view.runs:
            lines.append(f"Phiên này: tới cờ {view.wins}/{view.runs}")
        for i, line in enumerate(lines):
            line_color = ARMOR_LIGHT if line.startswith("●") else MUTED
            self.text(line, "small", line_color, (14, 84 + i * 18), shadow=False)
        if view.hint:
            self.text(view.hint, "small", MUTED, (WIDTH // 2, HEIGHT - 8), "midbottom", shadow=False)

        status, status_color = self._agent_status(world)
        head = self.to_screen(world.robot.parts["dau"].body.position)
        self.tag.draw(self.surface, head, status, status_color, WIDTH)
        self.log.draw(self.surface, pygame.Rect(WIDTH - 330, 84, 318, 238), self.frame, "agent --watch")

    def _draw_countdown(self, seconds: int, world: PuppetWorld) -> None:
        pulse = 1 + 0.3 * (1 - (self.frame % 30) / 30)
        image = self.fonts["huge"].render(str(seconds), True, WHITE)
        image = pygame.transform.rotozoom(image, 0, pulse)
        self.add_glow(ARMOR, 90, (WIDTH // 2, 230))
        self.surface.blit(image, image.get_rect(center=(WIDTH // 2, 230)))

    def _draw_result(self, world: PuppetWorld, view: ViewInfo) -> None:
        win = world.outcome == SUCCESS
        accent = GOLD if win else ARMOR_LIGHT
        scale = min(1.0, self.result_frames / 10)
        card = pygame.Surface((440, 140), pygame.SRCALPHA)
        pygame.draw.rect(card, (*DEEP, 235), card.get_rect(), border_radius=16)
        pygame.draw.rect(card, accent, card.get_rect(), width=3, border_radius=16)
        title = self.fonts["banner"].render(OUTCOME_TEXT[world.outcome], True, accent)
        card.blit(title, title.get_rect(midtop=(220, 10)))
        line = f"{world.steps / 30:.1f} giây · bị đá trúng {world.hits} lần".replace(".", ",")
        detail = self.fonts["body"].render(line, True, WHITE)
        card.blit(detail, detail.get_rect(midtop=(220, 72)))
        hint = self.fonts["small"].render("R: chơi lại · N: lượt mới · Esc: thoát", True, MUTED)
        card.blit(hint, hint.get_rect(midtop=(220, 104)))
        if scale > 0.05:
            card = pygame.transform.rotozoom(card, 0, scale)
            self.surface.blit(card, card.get_rect(center=(WIDTH // 2, 250)))


def bezier(start: tuple, end: tuple, sag: float, pieces: int = 14) -> list[tuple[float, float]]:
    """Đường cong bậc 2 từ start tới end, võng xuống `sag` pixel ở giữa (điểm điều khiển ở giữa, hạ thấp)."""
    control = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2 + 2 * sag)
    points = []
    for k in range(pieces + 1):
        t = k / pieces
        x = (1 - t) ** 2 * start[0] + 2 * (1 - t) * t * control[0] + t ** 2 * end[0]
        y = (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * control[1] + t ** 2 * end[1]
        points.append((x, y))
    return points
