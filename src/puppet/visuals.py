"""Phần nhìn của robot rối: robot giáp đỏ, dây phát sáng, đá rơi, cờ đích, bảng trạng thái (HUD).

Nguyên tắc giống phần 1: file này CHỈ VẼ, đọc trạng thái thế giới nhưng không sửa gì, nên đổi đồ hoạ không
ảnh hưởng tới vật lý và số liệu đo của AI.

Robot: thiết kế riêng, lấy cảm hứng từ phong cách robot giáp đỏ trong phim hoạt hình siêu anh hùng
(thân tròn chắc, giáp đỏ viền đậm, kính mắt và các khớp phát sáng).
Mọi thứ vẽ bằng code, không dùng ảnh tải về.

Màu mang nghĩa như phần 1: cyan = người điều khiển (dây người), tím = AI, vàng = đích / người chơi code,
đỏ cam = nguy hiểm (đá rơi).
"""

import math
import random
from dataclasses import dataclass, field

import pygame

from src.puppet.robot import HEAD_H, HEAD_W, STRING_NAMES, TORSO_H, TORSO_W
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
WHITE = (234, 242, 255)
MUTED = (120, 140, 175)

# Bảng màu robot giáp đỏ
ARMOR = (214, 38, 52)
ARMOR_LIGHT = (255, 96, 102)
ARMOR_DARK = (120, 16, 30)
OUTLINE = (40, 6, 14)
VISOR = (12, 16, 28)

MODE_TITLES = {
    "tay": ("BẠN ĐANG GIẬT DÂY", "5 đầu ngón tay = 5 sợi dây"),
    "chuot": ("BẠN ĐANG GIẬT DÂY", "chuột = thanh điều khiển, A S D F G = kéo từng dây"),
    "code": ("NGƯỜI CHƠI CODE", "làm mẫu bằng công thức"),
    "ai": ("AI TỰ GIẬT DÂY", "mạng nơ-ron học từ cách bạn giật dây"),
}
MODE_COLORS = {"tay": CYAN, "chuot": CYAN, "code": GOLD, "ai": VIOLET}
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
        self._torso_image = self._make_torso()
        self._head_image = self._make_head()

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

    def _make_torso(self) -> pygame.Surface:
        """Thân: khối giáp đỏ bo tròn, tấm ngực sẫm, lõi năng lượng phát sáng giữa ngực."""
        w, h = int(TORSO_W) + 8, int(TORSO_H) + 8
        image = pygame.Surface((w, h), pygame.SRCALPHA)
        body = pygame.Rect(2, 2, w - 4, h - 4)
        pygame.draw.rect(image, OUTLINE, body, border_radius=18)
        pygame.draw.rect(image, ARMOR, body.inflate(-4, -4), border_radius=16)
        shine = (body.left + 7, body.top + 5, body.width - 22, 6)
        belt = (body.left + 8, body.bottom - 18, body.width - 16, 10)
        pygame.draw.rect(image, ARMOR_LIGHT, shine, border_radius=3)
        pygame.draw.rect(image, ARMOR_DARK, belt, border_radius=5)
        center = (w // 2, h // 2 - 3)
        pygame.draw.circle(image, OUTLINE, center, 11)
        pygame.draw.circle(image, (20, 70, 90), center, 9)
        pygame.draw.circle(image, CYAN, center, 6)
        pygame.draw.circle(image, WHITE, center, 2)
        return image

    def _make_head(self) -> pygame.Surface:
        """Đầu: mũ giáp đỏ, dải kính đen, hai mắt phát sáng cyan, hai tai giáp nhỏ."""
        w, h = int(HEAD_W) + 12, int(HEAD_H) + 8
        image = pygame.Surface((w, h), pygame.SRCALPHA)
        helmet = pygame.Rect(6, 3, w - 12, h - 6)
        for side in (helmet.left - 4, helmet.right - 2):                  # tai giáp
            pygame.draw.rect(image, OUTLINE, (side, helmet.top + 10, 7, 14), border_radius=3)
            pygame.draw.rect(image, ARMOR_DARK, (side + 1, helmet.top + 11, 5, 12), border_radius=3)
        pygame.draw.rect(image, OUTLINE, helmet, border_radius=14)
        pygame.draw.rect(image, ARMOR, helmet.inflate(-4, -4), border_radius=12)
        shine = (helmet.left + 8, helmet.top + 4, helmet.width - 20, 4)
        pygame.draw.rect(image, ARMOR_LIGHT, shine, border_radius=2)
        visor = pygame.Rect(helmet.left + 5, helmet.top + 12, helmet.width - 10, 12)
        pygame.draw.rect(image, VISOR, visor, border_radius=6)
        for ex in (visor.left + 9, visor.right - 15):
            pygame.draw.rect(image, CYAN, (ex, visor.top + 3, 7, 5), border_radius=2)
        return image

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
        self._watch_events(world)
        self.surface.blit(self._background, (0, 0))
        self._draw_flag()
        self._draw_rock_warnings(world)
        self._draw_rocks(world)
        self._draw_controller(world, view)
        self._draw_robot(world)
        self._draw_strings(world, view)
        self._draw_sparks()
        if self.flash > 0:                                 # loé đỏ khi bị đá trúng
            shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            shade.fill((*ARMOR, int(90 * self.flash / 8)))
            self.surface.blit(shade, (0, 0))
            self.flash -= 1
        self._draw_hud(world, view)
        if view.mode == "tay":
            self._draw_webcam(view)
        if view.countdown is not None:
            self._draw_countdown(view.countdown, world)
        if world.outcome is not None:
            self.result_frames += 1
            self._draw_result(world, view)
        else:
            self.result_frames = 0
        self.shake *= 0.85

    def _watch_events(self, world: PuppetWorld) -> None:
        if id(world) != self._world_id:              # lượt mới: xoá hiệu ứng cũ
            self._world_id, self._last_hits = id(world), 0
            self.sparks.clear()
            self.shake, self.flash = 0.0, 0
        if world.hits > self._last_hits:             # vừa bị đá trúng
            self._last_hits = world.hits
            self.shake, self.flash = 9.0, 8
            head = self.to_screen(world.robot.parts["dau"].body.position)
            for _ in range(26):
                angle, speed = random.uniform(0, 2 * math.pi), random.uniform(2, 7)
                self.sparks.append([head[0], head[1], math.cos(angle) * speed, math.sin(angle) * speed, 0])

    # --- cảnh vật -------------------------------------------------------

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
        """Thanh điều khiển: 5 điểm (5 đầu ngón tay) nối thành một thanh phát sáng, có tay cầm ở giữa."""
        color = self._string_color(view)
        points = [self.to_screen(b.position) for b in world.robot.controls]
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.lines(layer, (*color, 60), False, points, 9)
        pygame.draw.lines(layer, (*color, 170), False, points, 3)
        handle_top = (points[2][0], min(p[1] for p in points) - 34)
        pygame.draw.line(layer, (*color, 140), points[2], handle_top, 4)
        self.surface.blit(layer, (0, 0))
        self.add_glow(color, 22, handle_top)
        for point in points:
            self.add_glow(color, 16, point)
            pygame.draw.circle(self.surface, WHITE, point, 4)

    def _draw_strings(self, world: PuppetWorld, view: ViewInfo) -> None:
        """Dây căng thì sáng và thẳng, dây chùng thì mờ và võng xuống."""
        color = self._string_color(view)
        robot = world.robot
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for i in range(len(STRING_NAMES)):
            start = self.to_screen(robot.controls[i].position)
            end = self.to_screen(robot.anchor_world(i))
            tight = robot.string_is_tight(i)
            if tight:
                pygame.draw.line(layer, (*color, 70), start, end, 7)
                pygame.draw.line(layer, (*WHITE, 230), start, end, 2)
            else:                                                     # dây chùng: võng thành đường cong
                slack = max(0.0, robot.strings[i].max - robot.string_length(i))
                sag = min(40.0, slack * 0.6)
                points = []
                for k in range(13):
                    t = k / 12
                    points.append((start[0] + (end[0] - start[0]) * t,
                                   start[1] + (end[1] - start[1]) * t + sag * 4 * t * (1 - t)))
                pygame.draw.lines(layer, (*color, 150), False, points, 2)
        self.surface.blit(layer, (0, 0))
        for i in range(len(STRING_NAMES)):
            self.add_glow(color, 10, self.to_screen(robot.anchor_world(i)))

    # --- robot ----------------------------------------------------------

    def _draw_limb(self, part, width: int) -> None:
        """Một khúc tay / chân: ống giáp đỏ bo tròn, viền đậm, có vệt sáng."""
        a = self.to_screen(part.body.local_to_world(part.shape.a))
        b = self.to_screen(part.body.local_to_world(part.shape.b))
        pygame.draw.line(self.surface, OUTLINE, a, b, width + 4)
        for end in (a, b):
            pygame.draw.circle(self.surface, OUTLINE, end, (width + 4) // 2)
        pygame.draw.line(self.surface, ARMOR, a, b, width)
        for end in (a, b):
            pygame.draw.circle(self.surface, ARMOR, end, width // 2)
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width * 0.22, dx / length * width * 0.22
        pygame.draw.line(self.surface, ARMOR_LIGHT, (a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), 2)

    def _blit_rotated(self, image: pygame.Surface, body) -> None:
        rotated = pygame.transform.rotozoom(image, math.degrees(body.angle), 1.0)
        self.surface.blit(rotated, rotated.get_rect(center=self.to_screen(body.position)))

    def _draw_robot(self, world: PuppetWorld) -> None:
        parts = world.robot.parts
        for side in ("trai", "phai"):                              # chân trước (nằm sau thân)
            self._draw_limb(parts[f"dui_{side}"], 18)
            self._draw_limb(parts[f"cang_chan_{side}"], 18)
            foot = parts[f"cang_chan_{side}"]
            sole = self.to_screen(foot.body.local_to_world(foot.shape.b))
            pygame.draw.ellipse(self.surface, OUTLINE, (sole[0] - 13, sole[1] - 2, 26, 12))
            pygame.draw.ellipse(self.surface, ARMOR_DARK, (sole[0] - 11, sole[1], 22, 8))
        self._blit_rotated(self._torso_image, parts["than"].body)
        self._blit_rotated(self._head_image, parts["dau"].body)
        for side in ("trai", "phai"):                              # tay vẽ sau cùng (nằm trước thân)
            self._draw_limb(parts[f"canh_tay_{side}"], 15)
            self._draw_limb(parts[f"cang_tay_{side}"], 14)
            forearm = parts[f"cang_tay_{side}"]
            fist = self.to_screen(forearm.body.local_to_world(forearm.shape.b))
            pygame.draw.circle(self.surface, OUTLINE, fist, 10)
            pygame.draw.circle(self.surface, ARMOR_DARK, fist, 8)
        for side in ("trai", "phai"):                              # khớp phát sáng (vai, khuỷu, hông, gối)
            for name in (f"canh_tay_{side}", f"dui_{side}"):
                part = parts[name]
                for local in (part.shape.a, part.shape.b):
                    point = self.to_screen(part.body.local_to_world(local))
                    self.add_glow(CYAN, 9, point)
                    pygame.draw.circle(self.surface, (150, 240, 250), point, 3)
        head = parts["dau"].body
        eyes = self.to_screen(head.position)
        self.add_glow(CYAN, 26, eyes)                              # kính mắt toả sáng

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
        self.text(title, "head", color, (WIDTH // 2, 10), "midtop")
        self.text(subtitle, "small", MUTED, (WIDTH // 2, 40), "midtop", shadow=False)

        box = pygame.Rect(12, 12, 250, 92)                          # bảng trạng thái agent
        self.panel(box, ORANGE)
        self.text("AGENT #01 · ROBOT RỐI", "mono", ORANGE, (box.left + 12, box.top + 8), shadow=False)
        status, status_color = self._agent_status(world)
        self.text(f"STATUS: {status}", "mono", status_color, (box.left + 12, box.top + 30), shadow=False)
        for i in range(MAX_LIVES):                                  # mạng: 3 ô pin
            cell = pygame.Rect(box.left + 12 + i * 30, box.top + 60, 24, 14)
            alive = i < world.lives
            pygame.draw.rect(self.surface, ARMOR if alive else NAVY, cell, border_radius=3)
            pygame.draw.rect(self.surface, ARMOR_LIGHT if alive else MUTED, cell, width=1, border_radius=3)
        seconds = world.steps / 30
        self.text(f"{seconds:4.1f} s".replace(".", ","), "mono", WHITE, (box.right - 12, box.top + 58),
                  "topright", shadow=False)

        bar = pygame.Rect(WIDTH // 2 - 160, 62, 320, 8)             # thanh tiến độ tới cờ
        pygame.draw.rect(self.surface, NAVY, bar, border_radius=4)
        filled = bar.copy()
        filled.width = int(bar.width * world.progress())
        pygame.draw.rect(self.surface, GOLD, filled, border_radius=4)

        lines = [f"Tự giữ thăng bằng: {'BẬT' if view.assist > 0 else 'TẮT'}"]
        if view.recording:
            lines.append(f"● Đang ghi demo · đã lưu {view.saved}")
        if view.runs:
            lines.append(f"Phiên này: tới cờ {view.wins}/{view.runs}")
        for i, line in enumerate(lines):
            line_color = ARMOR_LIGHT if line.startswith("●") else MUTED
            self.text(line, "small", line_color, (14, 112 + i * 18), shadow=False)
        if view.hint:
            self.text(view.hint, "small", MUTED, (WIDTH // 2, HEIGHT - 8), "midbottom", shadow=False)

    def _draw_webcam(self, view: ViewInfo) -> None:
        box = pygame.Rect(WIDTH - 222, 12, 210, 176)
        self.panel(box, CYAN)
        if view.camera_frame is not None:
            frame = view.camera_frame
            height, width = frame.shape[:2]
            image = pygame.image.frombuffer(frame.tobytes(), (width, height), "RGB")
            self.surface.blit(pygame.transform.smoothscale(image, (190, 142)), (box.left + 10, box.top + 8))
        else:
            self.text("đang mở webcam...", "small", MUTED, (box.centerx, box.top + 70), "center",
                      shadow=False)
        if not view.hand_seen:
            label, label_color = "không thấy tay", ORANGE
        elif not view.calibrated:
            label, label_color = "thả lỏng tay rồi bấm K", GOLD
        else:
            label, label_color = "đã hiệu chỉnh", CYAN
        self.text(label, "bold", label_color, (box.centerx, box.bottom - 4), "midbottom", shadow=False)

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
