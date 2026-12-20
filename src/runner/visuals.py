"""Phần nhìn của game: nền nhiều lớp, nhân vật có hoạt ảnh, hạt hiệu ứng, bảng thông tin (HUD).

Nguyên tắc: file này CHỈ VẼ. Nó đọc trạng thái của thế giới (vị trí, vận tốc, kết quả) nhưng không sửa gì,
nên đổi đồ hoạ không ảnh hưởng tới vật lý và tới số liệu đo của AI. Co giãn, rung màn hình... chỉ là vẽ,
hitbox của nhân vật vẫn là hình chữ nhật 28 x 36 pixel như trong world.py.

Phong cách "Neural Arcade" (kỹ thuật "game feel" học từ các bài nói "Juice it or lose it" và
"The art of screenshake"): nền tối như phòng thí nghiệm AI, vật thể phát sáng, mỗi màu một nghĩa:
    cyan  = người điều khiển / dữ liệu     tím  = AI điều khiển
    vàng  = người chơi code, vạch đích     đỏ   = nguy hiểm

Mọi thứ vẽ bằng code (hình chữ nhật, tam giác, hình tròn), không dùng ảnh tải về.
"""

import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import pygame

from src.runner.demo_player import jump_window
from src.runner.world import (
    FELL,
    HIT_SPIKE,
    JUMP,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    RUN,
    STAND,
    START_X,
    SUCCESS,
    TIMEOUT,
    RunnerWorld,
)

WIDTH, HEIGHT = 960, 420
GROUND_Y = 330             # mặt đất nằm ở hàng pixel này trên màn hình
CAMERA_LEAD = 220          # nhân vật đứng cách mép trái màn hình bấy nhiêu pixel

# Bảng màu
NIGHT = (11, 16, 32)
DEEP = (16, 24, 39)
NAVY = (29, 43, 69)
CYAN = (53, 214, 232)
VIOLET = (167, 139, 250)
GOLD = (245, 196, 81)
RED = (255, 93, 115)
WHITE = (234, 242, 255)
MUTED = (120, 140, 175)

MODE_COLORS = {"tay": CYAN, "ban_phim": CYAN, "ai": VIOLET, "code": GOLD}
MODE_TITLES = {          # (dòng lớn, dòng nhỏ): ai xem GIF 1-2 giây cũng biết ngay ai đang điều khiển
    "tay": ("BẠN ĐANG ĐIỀU KHIỂN", "bằng cử chỉ tay qua webcam"),
    "ban_phim": ("BẠN ĐANG ĐIỀU KHIỂN", "bằng bàn phím"),
    "ai": ("AI TỰ CHƠI", "mạng nơ-ron tự quyết định từng bước"),
    "code": ("NGƯỜI CHƠI CODE", "làm mẫu bằng công thức vật lý"),
}
ACTION_LABELS = {STAND: "đứng", RUN: "chạy", JUMP: "nhảy"}
OUTCOME_TEXT = {
    SUCCESS: "QUA MÀN!",
    HIT_SPIKE: "CHẠM GAI",
    FELL: "RƠI XUỐNG HỐ",
    TIMEOUT: "HẾT GIỜ",
}
GESTURE_TEXT = {"open": "xoè tay → chạy", "point": "chỉ tay → nhảy", "fist": "nắm tay → đứng",
                "pinch": "chụm tay → đứng", "none": "chưa thấy tay → đứng"}


@dataclass
class ViewInfo:
    """Những gì game muốn hiện ở khung hình này (ngoài bản thân thế giới)."""

    mode: str = "ban_phim"                    # tay | ban_phim | ai | code
    action: int = RUN
    probabilities: list[float] | None = None  # xác suất thật của mạng (đứng, chạy, nhảy), chỉ khi AI chơi
    gesture: str | None = None                # cử chỉ đang thấy, chỉ khi chơi bằng tay
    camera_frame: object = None               # ảnh webcam RGB (numpy), chỉ khi chơi bằng tay
    level_seed: int = 1
    level_kind: str = "thuong"
    recording: bool = False
    saved: int = 0                            # số lượt đã ghi vào bộ dữ liệu
    runs: int = 0                             # số lượt đã chơi trong phiên này
    wins: int = 0                             # số lượt qua màn trong phiên này
    countdown: int | None = None              # số giây còn lại trước khi chạy (3, 2, 1)
    show_window: bool = False                 # vẽ "cửa sổ nhảy an toàn" trước vật cản sắp tới
    title_screen: bool = False
    caption: str | None = None                # chú thích lớn ở cuối màn hình (dùng khi quay GIF so sánh)


# ---------------------------------------------------------------------------
# Hàm nhỏ (thuần, test được)
# ---------------------------------------------------------------------------

FONT_NAMES = "segoeui,arial,dejavusans,notosans,liberationsans"   # đều có đủ chữ tiếng Việt có dấu


def find_font_path(bold: bool = False) -> str | None:
    """Tìm một font vẽ được tiếng Việt. Font mặc định của Pygame thiếu các chữ như "ạ", "ằ", "ở".

    Thứ tự: font của máy (Windows có Segoe UI; Linux có DejaVu Sans nếu cài gói fonts-dejavu-core),
    rồi tới DejaVu Sans đi kèm matplotlib nếu có. Không tìm thấy thì trả về None (dùng font mặc định).
    """
    path = pygame.font.match_font(FONT_NAMES, bold=bold)
    if path:
        return path
    try:
        import matplotlib
    except ImportError:
        return None
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidate = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / name
    return str(candidate) if candidate.exists() else None


def load_font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.Font(find_font_path(bold), size)


def ease_out_back(t: float) -> float:
    """Đi từ 0 tới 1, vượt quá một chút rồi quay về (hiệu ứng "nảy" khi bảng kết quả hiện ra)."""
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    return 1 + (c1 + 1) * (t - 1) ** 3 + c1 * (t - 1) ** 2


def is_confused(probabilities: list[float] | None, margin: float = 0.2) -> bool:
    """AI "phân vân" khi hai hành động có xác suất cao nhất gần nhau (chênh dưới `margin`)."""
    if not probabilities or len(probabilities) < 2:
        return False
    top, second = sorted(probabilities, reverse=True)[:2]
    return top - second < margin


def mix(color_a, color_b, t: float) -> tuple[int, int, int]:
    """Trộn hai màu: t = 0 ra màu a, t = 1 ra màu b."""
    return tuple(int(a + (b - a) * t) for a, b in zip(color_a, color_b, strict=True))


# ---------------------------------------------------------------------------
# Hạt hiệu ứng
# ---------------------------------------------------------------------------

@dataclass
class Particle:
    x: float                # toạ độ thế giới (y hướng lên), để hạt đứng yên khi camera chạy
    y: float
    vx: float
    vy: float
    life: int               # còn sống bao nhiêu khung hình
    max_life: int
    color: tuple
    size: float
    gravity: float = 0.0
    target: tuple | None = None   # hạt "dữ liệu" bay về một điểm trên màn hình


@dataclass
class ParticleSystem:
    particles: list[Particle] = field(default_factory=list)
    rng: random.Random = field(default_factory=lambda: random.Random(3))
    max_particles: int = 250

    def add(self, particle: Particle) -> None:
        if len(self.particles) < self.max_particles:
            self.particles.append(particle)

    def dust(self, x: float, y: float, count: int, strength: float = 1.0) -> None:
        """Bụi bay ra hai bên chân (khi đáp đất hoặc lúc chạy)."""
        for _ in range(count):
            side = self.rng.choice((-1, 1))
            self.add(Particle(x, y + 2, side * self.rng.uniform(0.5, 2.5) * strength,
                              self.rng.uniform(0.3, 1.5) * strength,
                              life=self.rng.randint(8, 14), max_life=14,
                              color=mix(MUTED, WHITE, self.rng.random() * 0.4),
                              size=self.rng.uniform(2, 4)))

    def burst(self, x: float, y: float, colors: list[tuple], count: int, speed: float,
              gravity: float) -> None:
        """Nổ tung ra mọi hướng (mảnh vỡ khi thua, pháo giấy khi qua màn)."""
        for _ in range(count):
            angle = self.rng.uniform(0, 2 * math.pi)
            power = self.rng.uniform(0.3, 1.0) * speed
            life = self.rng.randint(18, 34)
            self.add(Particle(x, y, math.cos(angle) * power, math.sin(angle) * power + speed * 0.3, life, 34,
                              self.rng.choice(colors), self.rng.uniform(3, 6), gravity=gravity))

    def update(self) -> None:
        for p in self.particles:
            p.x += p.vx
            p.y += p.vy
            p.vy -= p.gravity
            p.vx *= 0.97
            p.life -= 1
        self.particles = [p for p in self.particles if p.life > 0]

    def clear(self) -> None:
        self.particles.clear()


# ---------------------------------------------------------------------------
# Hoạt ảnh nhân vật
# ---------------------------------------------------------------------------

@dataclass
class CharacterAnimator:
    """Co giãn khi nhảy / đáp đất, chớp mắt, bước chân, vệt mờ khi bay. Chỉ ảnh hưởng hình vẽ."""

    scale_x: float = 1.0
    scale_y: float = 1.0
    blink_timer: int = 0
    trail: list[tuple[float, float]] = field(default_factory=list)

    def stretch(self) -> None:          # vừa bật nhảy: cao và gầy lại
        self.scale_x, self.scale_y = 0.82, 1.2

    def squash(self) -> None:           # vừa đáp đất: lùn và bè ra
        self.scale_x, self.scale_y = 1.22, 0.78

    def update(self, frame: int, airborne: bool, position: tuple[float, float]) -> None:
        # Co giãn hồi dần về 1 (mỗi khung hình đi được 35% quãng còn lại)
        self.scale_x += (1.0 - self.scale_x) * 0.35
        self.scale_y += (1.0 - self.scale_y) * 0.35
        # Chớp mắt khoảng 3 giây một lần, mỗi lần 4 khung hình
        self.blink_timer = 4 if frame % 95 == 0 else max(0, self.blink_timer - 1)
        # Vệt mờ: nhớ 5 vị trí gần nhất khi đang bay
        if airborne:
            self.trail = ([position] + self.trail)[:4]
        elif self.trail:
            self.trail.pop()


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------

class Renderer:
    """Vẽ một khung hình lên `surface` (cửa sổ thật hoặc Surface trong bộ nhớ khi test / quay GIF)."""

    def __init__(self, surface: pygame.Surface):
        pygame.font.init()
        self.surface = surface
        self.fonts = {
            "small": load_font(14),
            "body": load_font(17),
            "bold": load_font(17, bold=True),
            "head": load_font(24, bold=True),
            "banner": load_font(42, bold=True),
            "title": load_font(58, bold=True),
            "huge": load_font(96, bold=True),
        }
        self.frame = 0
        self.particles = ParticleSystem()
        self.character = CharacterAnimator()
        self.shake = 0.0
        self.flash = 0
        self.result_frames = 0
        self.popups: list[list] = []          # chữ nổi lên: [chữ, x thế giới, y thế giới, số khung còn lại]
        self._passed = 0
        self._world_id = None
        self._was_on_ground = True
        self._last_outcome = None
        self._glow_cache: dict = {}
        self._panel_cache: dict = {}
        self._sky = self._make_sky()
        self._stars = self._make_stars()
        self._network = self._make_network()
        self._skyline = self._make_skyline()

    # ------------------------------------------------------------------
    # Vẽ sẵn các lớp nền (chỉ làm một lần, sau đó chỉ việc dán lên)
    # ------------------------------------------------------------------

    def _make_sky(self) -> pygame.Surface:
        """Trời chuyển màu từ đen xanh ở trên xuống xanh đậm ở chân trời, có quầng tím mờ."""
        sky = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            t = min(1.0, y / GROUND_Y)
            color = mix(NIGHT, NAVY, t ** 1.6)
            if 220 < y <= GROUND_Y:   # quầng sáng tím sát chân trời
                color = mix(color, VIOLET, 0.18 * (y - 220) / (GROUND_Y - 220))
            pygame.draw.line(sky, color, (0, y), (WIDTH, y))
        return sky

    def _make_stars(self) -> list[tuple[float, float, float, float]]:
        rng = random.Random(11)
        return [(rng.uniform(0, 2000), rng.uniform(5, 230), rng.uniform(0.6, 1.8), rng.uniform(0, 6.3))
                for _ in range(110)]

    def _make_network(self) -> pygame.Surface:
        """Lớp nền xa: một "mạng nơ-ron" mờ (nút và dây nối), hợp với chủ đề dạy AI."""
        rng = random.Random(5)
        tile = pygame.Surface((1600, HEIGHT), pygame.SRCALPHA)
        nodes = [(rng.uniform(0, 1600), rng.uniform(60, 250)) for _ in range(46)]
        self._network_nodes = nodes
        self._network_edges = []
        for i, a in enumerate(nodes):
            near = sorted(nodes, key=lambda b: (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)[1:3]
            for b in near:
                self._network_edges.append((a, b))
                pygame.draw.line(tile, (60, 80, 130, 45), a, b, 1)
            pygame.draw.circle(tile, (90, 120, 190, 75), a, 3 if i % 3 else 4)
        return tile

    def _make_skyline(self) -> pygame.Surface:
        """Lớp nền gần hơn: dãy toà nhà / máy chủ, vài ô cửa sáng."""
        rng = random.Random(9)
        tile = pygame.Surface((1200, HEIGHT), pygame.SRCALPHA)
        x = 0
        while x < 1200:
            width, height = rng.randint(40, 110), rng.randint(40, 140)
            top = GROUND_Y - height
            pygame.draw.rect(tile, (20, 31, 54, 255), (x, top, width - 4, height))
            pygame.draw.line(tile, (40, 58, 96, 255), (x, top), (x + width - 5, top), 2)
            for wy in range(top + 10, GROUND_Y - 8, 14):          # ô cửa sổ
                for wx in range(x + 6, x + width - 12, 12):
                    if rng.random() < 0.18:
                        color = CYAN if rng.random() < 0.6 else VIOLET
                        pygame.draw.rect(tile, (*color, 75), (wx, wy, 4, 5))
            x += width
        return tile

    def glow(self, color: tuple, radius: int) -> pygame.Surface:
        """Đốm sáng tròn mờ dần ra ngoài, dán bằng chế độ cộng màu để trông như phát sáng."""
        key = (color, radius)
        if key not in self._glow_cache:
            surface = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            for r in range(radius, 0, -2):
                strength = (1 - r / radius) ** 2
                pygame.draw.circle(surface, (*[int(c * strength * 0.5) for c in color], 255),
                                   (radius, radius), r)
            self._glow_cache[key] = surface
        return self._glow_cache[key]

    def panel(self, rect: pygame.Rect, border: tuple, alpha: int = 200) -> None:
        """Khung bo tròn nửa trong suốt."""
        key = (rect.size, border, alpha)
        if key not in self._panel_cache:
            surface = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(surface, (*DEEP, alpha), surface.get_rect(), border_radius=12)
            pygame.draw.rect(surface, (*border, 200), surface.get_rect(), width=2, border_radius=12)
            self._panel_cache[key] = surface
        self.surface.blit(self._panel_cache[key], rect)

    def text(self, value: str, font: str, color: tuple, position: tuple, anchor: str = "topleft",
             shadow: bool = True) -> pygame.Rect:
        image = self.fonts[font].render(value, True, color)
        rect = image.get_rect(**{anchor: position})
        if shadow:
            self.surface.blit(self.fonts[font].render(value, True, NIGHT), rect.move(2, 2))
        self.surface.blit(image, rect)
        return rect

    # ------------------------------------------------------------------
    # Theo dõi sự kiện (nhảy, đáp đất, thua, thắng) để bật hiệu ứng
    # ------------------------------------------------------------------

    def _watch_events(self, world: RunnerWorld) -> None:
        if id(world) != self._world_id:          # màn mới: xoá hiệu ứng cũ
            self._world_id = id(world)
            self.particles.clear()
            self.character = CharacterAnimator()
            self._was_on_ground, self._last_outcome = True, None
            self.result_frames = 0
            self.popups, self._passed = [], 0
            return

        passed = world.obstacles_passed()
        if passed > self._passed and world.outcome in (None, SUCCESS):
            self.popups.append(["+1 vượt qua", world.x, world.bottom + PLAYER_HEIGHT + 20, 24])
        self._passed = passed

        on_ground = world.on_ground()
        feet = (world.x, world.bottom)
        if self._was_on_ground and not on_ground and world.body.velocity.y > 0:
            self.character.stretch()
            self.particles.dust(*feet, count=6)
        elif not self._was_on_ground and on_ground:
            self.character.squash()
            self.particles.dust(*feet, count=10, strength=1.3)
            self.shake = max(self.shake, 2.0)
        elif on_ground and world.outcome is None and self.frame % 5 == 0:
            self.particles.dust(*feet, count=1, strength=0.6)
        self._was_on_ground = on_ground

        if world.outcome != self._last_outcome and world.outcome is not None:
            center = (world.x, world.bottom + PLAYER_HEIGHT / 2)
            if world.outcome == SUCCESS:
                self.particles.burst(*center, [GOLD, CYAN, VIOLET, WHITE], count=70, speed=7, gravity=0.25)
            elif world.outcome in (HIT_SPIKE, FELL):
                debris_colors = [RED, WHITE, self._player_color]
                self.particles.burst(*center, debris_colors, count=45, speed=6, gravity=0.35)
                self.shake, self.flash = 7.0, 4
        self._last_outcome = world.outcome

    # ------------------------------------------------------------------
    # Vẽ một khung hình
    # ------------------------------------------------------------------

    def draw(self, world: RunnerWorld, view: ViewInfo) -> None:
        self.frame += 1
        self._player_color = MODE_COLORS.get(view.mode, CYAN)
        self._watch_events(world)
        self.particles.update()
        self.character.update(self.frame, not world.on_ground() and world.outcome is None,
                              (world.back, world.bottom))
        if world.outcome is not None:
            self.result_frames += 1

        # Rung màn hình: lệch camera một chút, giảm dần
        shake_x = random.uniform(-self.shake, self.shake) if self.shake > 0.3 else 0.0
        shake_y = random.uniform(-self.shake, self.shake) if self.shake > 0.3 else 0.0
        self.shake *= 0.78
        camera_x = world.x - CAMERA_LEAD + shake_x

        self._draw_background(camera_x)
        self._draw_ground(world, camera_x, shake_y)
        if view.show_window and not view.title_screen:
            self._draw_jump_window(world, camera_x, shake_y)
        self._draw_spikes(world, camera_x, shake_y)
        self._draw_finish(world, camera_x, shake_y)
        self._draw_particles(camera_x, shake_y)
        if view.mode == "ai" and world.outcome is None and not view.title_screen:
            self._draw_sensors(world, camera_x, shake_y)
        if world.outcome not in (HIT_SPIKE, FELL):
            self._draw_player(world, camera_x, shake_y, view)
        self._draw_popups(camera_x, shake_y)

        if self.flash > 0:                       # nháy trắng-đỏ một chút khi thua
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((255, 120, 140, 22 * self.flash))
            self.surface.blit(overlay, (0, 0))
            self.flash -= 1

        if view.title_screen:
            self._draw_title(view)
            return
        self._draw_hud(world, view)
        if view.countdown is not None:
            self._draw_countdown(view.countdown)
        if world.outcome is not None:
            self._draw_result(world, view)

    # ------------------------------------------------------------------
    # Nền và thế giới
    # ------------------------------------------------------------------

    def _blit_tiled(self, tile: pygame.Surface, offset: float) -> None:
        width = tile.get_width()
        x = -(offset % width)
        while x < WIDTH:
            self.surface.blit(tile, (x, 0))
            x += width

    def _draw_background(self, camera_x: float) -> None:
        self.surface.blit(self._sky, (0, 0))
        for sx, sy, size, phase in self._stars:               # sao lấp lánh, trôi rất chậm
            x = (sx - camera_x * 0.05) % 2000
            if x < WIDTH:
                light = 0.55 + 0.45 * math.sin(self.frame * 0.08 + phase)
                pygame.draw.circle(self.surface, mix(NAVY, WHITE, light), (x, sy), size)
        self._blit_tiled(self._network, camera_x * 0.15)       # mạng nơ-ron xa
        # Vài "xung tín hiệu" chạy dọc dây nối của mạng, như dữ liệu đang được truyền
        for i in range(0, len(self._network_edges), 9):
            (ax, ay), (bx, by) = self._network_edges[i]
            t = ((self.frame + i * 13) % 60) / 60
            px = (ax + (bx - ax) * t - camera_x * 0.15) % 1600
            if px < WIDTH:
                self.surface.blit(self.glow(CYAN, 7), (px - 7, ay + (by - ay) * t - 7),
                                  special_flags=pygame.BLEND_ADD)
        self._blit_tiled(self._skyline, camera_x * 0.35)       # dãy nhà gần hơn

    def to_screen(self, x: float, y: float, camera_x: float, shake_y: float = 0.0) -> tuple[int, int]:
        """Toạ độ vật lý (y hướng lên) -> pixel màn hình (y hướng xuống)."""
        return int(x - camera_x), int(GROUND_Y - y + shake_y)

    def _draw_ground(self, world: RunnerWorld, camera_x: float, shake_y: float) -> None:
        for obstacle in world.level.obstacles:                 # hố: vực tối, đáy ánh đỏ
            if obstacle.kind != "pit":
                continue
            left, top = self.to_screen(obstacle.x, 0, camera_x, shake_y)
            if left > WIDTH or left + obstacle.width < 0:
                continue
            pit = pygame.Rect(left, top, int(obstacle.width) + 1, HEIGHT - top)
            pygame.draw.rect(self.surface, (6, 9, 18), pit)
            for i in range(6):
                glow_line = mix((6, 9, 18), RED, 0.07 * (i + 1))
                y = HEIGHT - 1 - i * 3
                pygame.draw.line(self.surface, glow_line, (pit.left, y), (pit.right, y), 3)
        for start, end in world.ground_pieces():
            left, top = self.to_screen(start, 0, camera_x, shake_y)
            right, _ = self.to_screen(end, 0, camera_x, shake_y)
            left, right = max(left, -10), min(right, WIDTH + 10)
            if right <= left:
                continue
            pygame.draw.rect(self.surface, (14, 22, 40), (left, top, right - left, HEIGHT - top))
            # Lưới ô vuông chạy theo mặt đất (kiểu arcade), tạo cảm giác tốc độ
            first = int((start - camera_x) % 40)
            for gx in range(left + (first - left) % 40, right, 40):
                pygame.draw.line(self.surface, (26, 40, 70), (gx, top + 6), (gx, HEIGHT), 1)
            for gy in (top + 30, top + 62):
                pygame.draw.line(self.surface, (26, 40, 70), (left, gy), (right, gy), 1)
            pygame.draw.rect(self.surface, (24, 60, 90), (left, top, right - left, 6))
            pygame.draw.line(self.surface, CYAN, (left, top), (right - 1, top), 2)   # mép đất phát sáng
            for edge in (left, right):                                               # mép hố: ánh đỏ cảnh báo
                if 0 < edge < WIDTH:
                    self.surface.blit(self.glow(RED, 16), (edge - 16, top - 16),
                                      special_flags=pygame.BLEND_ADD)

    def _draw_jump_window(self, world: RunnerWorld, camera_x: float, shake_y: float) -> None:
        """Dải xanh trên mặt đất: mép trước nhân vật ở trong dải này lúc bật nhảy thì chắc chắn qua."""
        upcoming = world.upcoming_obstacles(1)
        if not upcoming:
            return
        obstacle = upcoming[0]
        latest, earliest = jump_window(obstacle)
        x0, top = self.to_screen(obstacle.x - earliest, 0, camera_x, shake_y)
        x1, _ = self.to_screen(obstacle.x - latest, 0, camera_x, shake_y)
        green = (120, 255, 170)
        # Sáng lên khi mép trước nhân vật đang nằm trong dải (bật nhảy lúc này là qua)
        inside = obstacle.x - earliest <= world.front <= obstacle.x - latest
        band = pygame.Surface((max(1, x1 - x0), 10), pygame.SRCALPHA)
        band.fill((*green, 200 if inside else 110))
        shimmer = (self.frame * 4) % max(1, x1 - x0)                 # vệt sáng chạy dọc dải
        pygame.draw.rect(band, (*WHITE, 120), (shimmer, 0, 6, 10))
        self.surface.blit(band, (x0, top - 10))
        obstacle_x, _ = self.to_screen(obstacle.x, 0, camera_x, shake_y)
        for dash in range(x1 + 4, obstacle_x - 2, 8):                  # vạch nối tới vật cản
            dash_end = min(dash + 4, obstacle_x - 2)
            pygame.draw.line(self.surface, green, (dash, top - 5), (dash_end, top - 5), 1)
        self.text("cửa sổ nhảy an toàn", "small", green, (x0 + (x1 - x0) // 2, top - 12), "midbottom")

    def _draw_spikes(self, world: RunnerWorld, camera_x: float, shake_y: float) -> None:
        for obstacle in world.level.obstacles:
            if obstacle.kind != "spike":
                continue
            left, base = self.to_screen(obstacle.x, 0, camera_x, shake_y)
            if left > WIDTH + 20 or left + obstacle.width < -20:
                continue
            radius = int(obstacle.width * 0.6 + 14)
            self.surface.blit(self.glow(RED, radius), (left + obstacle.width / 2 - radius, base - radius),
                              special_flags=pygame.BLEND_ADD)
            teeth = max(1, round(obstacle.width / 14))
            tooth = obstacle.width / teeth
            for i in range(teeth):
                x0 = obstacle.x + i * tooth
                a = self.to_screen(x0, 0, camera_x, shake_y)
                b = self.to_screen(x0 + tooth, 0, camera_x, shake_y)
                tip = self.to_screen(x0 + tooth / 2, obstacle.height, camera_x, shake_y)
                middle = ((a[0] + b[0]) // 2, a[1])
                pygame.draw.polygon(self.surface, RED, [a, middle, tip])                 # nửa sáng
                pygame.draw.polygon(self.surface, (184, 50, 80), [middle, b, tip])       # nửa tối: có khối
                pygame.draw.line(self.surface, (255, 170, 185), a, tip, 1)

    def _draw_finish(self, world: RunnerWorld, camera_x: float, shake_y: float) -> None:
        """Cổng đích phát sáng màu vàng, các vòng sáng chạy lên liên tục."""
        x, y = self.to_screen(world.level.finish_x, 0, camera_x, shake_y)
        if x < -60 or x > WIDTH + 60:
            return
        self.surface.blit(self.glow(GOLD, 70), (x - 70, y - 100), special_flags=pygame.BLEND_ADD)
        for i in range(4):
            ring_y = y - ((self.frame * 2 + i * 30) % 120)
            ring_color = mix(GOLD, NIGHT, (y - ring_y) / 140)
            pygame.draw.ellipse(self.surface, ring_color, (x - 22, ring_y - 4, 44, 8), 2)
        for px in (x - 24, x + 20):
            pygame.draw.rect(self.surface, (60, 50, 30), (px, y - 120, 4, 120))
            pygame.draw.rect(self.surface, GOLD, (px, y - 120, 4, 120), 1)
        wave = math.sin(self.frame * 0.2) * 4
        flag = [(x - 20, y - 120), (x + 14, y - 112 + wave), (x - 20, y - 102)]
        pygame.draw.polygon(self.surface, GOLD, flag)
        self.text("ĐÍCH", "small", GOLD, (x, y - 126), "midbottom")

    def _draw_sensors(self, world: RunnerWorld, camera_x: float, shake_y: float) -> None:
        """Tia cảm biến: AI "nhìn thấy" khoảng cách tới 2 vật cản sắp tới (nằm trong 12 số quan sát)."""
        eye = self.to_screen(world.front, world.bottom + PLAYER_HEIGHT * 0.65, camera_x, shake_y)
        for i, obstacle in enumerate(world.upcoming_obstacles(2)):
            distance = obstacle.x - world.front
            if distance < 0 or distance > 600:
                continue
            target = self.to_screen(obstacle.x, max(obstacle.height, 4) / 2, camera_x, shake_y)
            dashed_line(self.surface, mix(VIOLET, NIGHT, 0.35 + 0.3 * i), eye, target)
            self.text(f"{distance:.0f} px", "small", mix(VIOLET, WHITE, 0.4 - 0.2 * i),
                      ((eye[0] + target[0]) // 2, (eye[1] + target[1]) // 2 - 4), "midbottom", shadow=False)

    def _draw_popups(self, camera_x: float, shake_y: float) -> None:
        for popup in self.popups:
            label, x, y, life = popup
            sx, sy = self.to_screen(x, y + (24 - life) * 1.5, camera_x, shake_y)
            self.text(label, "bold", mix(NAVY, CYAN, life / 24), (sx, sy), "midbottom", shadow=False)
            popup[3] -= 1
        self.popups = [p for p in self.popups if p[3] > 0]

    def _draw_particles(self, camera_x: float, shake_y: float) -> None:
        for p in self.particles.particles:
            sx, sy = self.to_screen(p.x, p.y, camera_x, shake_y)
            size = max(1, int(p.size * p.life / p.max_life + 1))
            pygame.draw.rect(self.surface, p.color, (sx - size // 2, sy - size // 2, size, size))

    def _draw_player(self, world: RunnerWorld, camera_x: float, shake_y: float, view: ViewInfo) -> None:
        color = self._player_color
        anim = self.character
        feet_x, feet_y = self.to_screen(world.x, world.bottom, camera_x, shake_y)

        # Bóng dưới chân khi đang bay (cho cảm giác độ cao)
        if world.bottom > 2:
            shadow_w = max(8, int(30 - world.bottom * 0.15))
            shadow = pygame.Surface((shadow_w, 6), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
            self.surface.blit(shadow, (feet_x - shadow_w // 2, GROUND_Y + shake_y - 3))

        # Vệt mờ phía sau khi bay
        for i, (bx, by) in enumerate(anim.trail[1:], start=1):
            ghost = pygame.Surface((PLAYER_WIDTH, PLAYER_HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(ghost, (*color, 120 - i * 35), ghost.get_rect(), border_radius=8)
            gx, gy = self.to_screen(bx, by + PLAYER_HEIGHT, camera_x, shake_y)
            self.surface.blit(ghost, (gx, gy))

        # Thân co giãn quanh điểm giữa chân
        width = PLAYER_WIDTH * anim.scale_x
        height = PLAYER_HEIGHT * anim.scale_y
        body = pygame.Rect(0, 0, int(width), int(height))
        body.midbottom = (feet_x, feet_y)
        self.surface.blit(self.glow(color, 46), (body.centerx - 46, body.centery - 46),
                          special_flags=pygame.BLEND_ADD)

        # Hai chân: đung đưa khi chạy trên đất, co lại khi bay
        running = world.on_ground() and view.action != STAND and world.outcome is None
        swing = math.sin(world.x * 0.25) * 5 if running else 0
        for side, phase in ((-1, 1), (1, -1)):
            leg_x = body.centerx + side * 6 + int(swing * phase)
            pygame.draw.line(self.surface, mix(color, NIGHT, 0.4), (leg_x, body.bottom - 4),
                             (leg_x, body.bottom + (2 if running else 0)), 4)

        pygame.draw.rect(self.surface, color, body, border_radius=8)
        pygame.draw.rect(self.surface, mix(color, WHITE, 0.75), body, width=2, border_radius=8)

        # Kính mắt tối và hai mắt phát sáng nhìn về phía trước
        visor = pygame.Rect(0, 0, int(width * 0.78), int(height * 0.32))
        visor.topright = (body.right - 2, body.top + int(height * 0.18))
        pygame.draw.rect(self.surface, NIGHT, visor, border_radius=5)
        eye_h = 2 if anim.blink_timer else max(3, int(visor.height * 0.55))
        for ex in (visor.right - 6, visor.right - 15):
            eye = (ex - 2, visor.centery - eye_h // 2, 4, eye_h)
            pygame.draw.rect(self.surface, WHITE, eye, border_radius=2)

        # Ăng-ten với đèn trạng thái nhấp nháy
        tip = (body.centerx - 4, body.top - 9)
        pygame.draw.line(self.surface, mix(color, WHITE, 0.3), (body.centerx - 4, body.top), tip, 2)
        light = 0.5 + 0.5 * math.sin(self.frame * 0.25)
        pygame.draw.circle(self.surface, mix(color, WHITE, light), tip, 3)

        # AI phân vân (hai hành động có xác suất gần nhau): hiện dấu "?" trên đầu
        if view.mode == "ai" and is_confused(view.probabilities) and world.outcome is None:
            self.text("?", "banner", GOLD, (body.centerx + 10, body.top - 8), "midbottom")

    # ------------------------------------------------------------------
    # Bảng thông tin
    # ------------------------------------------------------------------

    def _draw_hud(self, world: RunnerWorld, view: ViewInfo) -> None:
        color = MODE_COLORS.get(view.mode, CYAN)

        # Góc trái: ai đang điều khiển, đang làm gì, có ghi dữ liệu không
        self.panel(pygame.Rect(10, 10, 300, 112), color)
        headline, subtitle = MODE_TITLES.get(view.mode, (view.mode, ""))
        self.text(headline, "head", color, (24, 14), shadow=False)
        self.text(subtitle, "small", MUTED, (24, 44), shadow=False)
        label = self.text("Hành động:", "body", MUTED, (24, 64), shadow=False)
        chip = pygame.Rect(label.right + 10, 64, 84, 24)
        chip_color = {STAND: MUTED, RUN: CYAN, JUMP: GOLD}[view.action]
        pygame.draw.rect(self.surface, mix(chip_color, NIGHT, 0.6), chip, border_radius=8)
        pygame.draw.rect(self.surface, chip_color, chip, width=2, border_radius=8)
        self.text(ACTION_LABELS[view.action].upper(), "bold", WHITE, chip.center, "center", shadow=False)
        if view.recording:
            if (self.frame // 15) % 2 == 0:
                pygame.draw.circle(self.surface, RED, (30, 103), 6)
            self.text(f"ĐANG GHI · {view.saved} lượt mẫu", "body", RED, (44, 92), shadow=False)
        else:
            self.text("Không ghi dữ liệu", "body", MUTED, (24, 92), shadow=False)

        # Ở giữa: thanh tiến độ của màn, có vạch đánh dấu từng vật cản
        self._draw_progress(world, view)

        # Góc phải: AI đang nghĩ gì / webcam / phím bấm
        if view.mode == "ai" and view.probabilities is not None:
            self._draw_brain(view)
        elif view.mode == "tay":
            self._draw_webcam(view)
        elif view.mode == "ban_phim":
            self.panel(pygame.Rect(WIDTH - 250, 10, 240, 64), color)
            self.text("Giữ → để chạy", "body", WHITE, (WIDTH - 236, 18), shadow=False)
            self.text("Space để nhảy", "body", WHITE, (WIDTH - 236, 42), shadow=False)
        else:
            self.panel(pygame.Rect(WIDTH - 250, 10, 240, 64), color)
            self.text("Nhảy giữa cửa sổ an toàn", "body", WHITE, (WIDTH - 236, 18), shadow=False)
            self.text("(tính bằng công thức vật lý)", "small", MUTED, (WIDTH - 236, 44), shadow=False)

        if view.caption:
            self.text(view.caption, "banner", color, (WIDTH // 2, HEIGHT - 6), "midbottom")
        else:
            self.text("R chơi lại · N màn khác · C hiện cửa sổ nhảy · Esc thoát", "small", MUTED,
                      (WIDTH // 2, HEIGHT - 8), "midbottom")

    def _draw_progress(self, world: RunnerWorld, view: ViewInfo) -> None:
        bar = pygame.Rect(WIDTH // 2 - 150, 22, 300, 8)
        kind = {"thuong": "thường", "la": "lạ"}.get(view.level_kind, view.level_kind)
        passed = world.obstacles_passed()
        self.text(f"Màn {view.level_seed} · {kind} · vượt {passed}/{len(world.level.obstacles)}",
                  "body", WHITE, (WIDTH // 2, 36), "midtop")
        pygame.draw.rect(self.surface, NAVY, bar, border_radius=4)
        start, finish = START_X, world.level.finish_x
        for obstacle in world.level.obstacles:
            tick_x = bar.left + int(bar.width * (obstacle.x - start) / (finish - start))
            tick_color = RED if obstacle.kind == "spike" else MUTED
            pygame.draw.rect(self.surface, tick_color, (tick_x - 1, bar.top - 3, 3, bar.height + 6))
        progress = world.progress()
        pygame.draw.rect(self.surface, self._player_color, (bar.left, bar.top, int(bar.width * progress),
                                                            bar.height), border_radius=4)
        pygame.draw.circle(self.surface, WHITE, (bar.left + int(bar.width * progress), bar.centery), 6)
        pygame.draw.circle(self.surface, GOLD, (bar.right, bar.centery), 5)
        self.text("đích", "small", GOLD, (bar.right + 10, bar.centery), "midleft", shadow=False)

    def _draw_brain(self, view: ViewInfo) -> None:
        """Khung "AI đang nghĩ": xác suất THẬT mạng nơ-ron cho mỗi hành động ở bước này."""
        box = pygame.Rect(WIDTH - 260, 10, 250, 134)
        self.panel(box, VIOLET)
        self.text("AI ĐANG QUYẾT ĐỊNH", "bold", VIOLET, (box.left + 14, box.top + 8), shadow=False)
        chosen = max(range(3), key=lambda i: view.probabilities[i])
        for row, action in enumerate((JUMP, RUN, STAND)):
            y = box.top + 36 + row * 24
            p = view.probabilities[action]
            label_color = WHITE if action == chosen else MUTED
            font = "bold" if action == chosen else "body"
            self.text(ACTION_LABELS[action], font, label_color, (box.left + 14, y - 2), shadow=False)
            track = pygame.Rect(box.left + 66, y + 3, 120, 12)
            pygame.draw.rect(self.surface, NAVY, track, border_radius=6)
            fill_color = {JUMP: GOLD, RUN: CYAN, STAND: MUTED}[action]
            filled = (track.left, track.top, int(track.width * p), track.height)
            pygame.draw.rect(self.surface, fill_color, filled, border_radius=6)
            if action == chosen:
                pygame.draw.rect(self.surface, WHITE, track.inflate(4, 4), width=1, border_radius=7)
            if action == JUMP:      # vạch 50%: chọn bằng argmax thì chỉ nhảy khi thanh vàng vượt vạch này
                half = track.left + track.width // 2
                pygame.draw.line(self.surface, WHITE, (half, track.top - 3), (half, track.bottom + 2), 2)
            self.text(f"{p:.0%}", "small", label_color, (box.right - 12, y), "topright", shadow=False)
        self.text(f"Chọn: {ACTION_LABELS[chosen].upper()}", "bold", WHITE, (box.left + 14, box.bottom - 28),
                  shadow=False)

    def _draw_webcam(self, view: ViewInfo) -> None:
        box = pygame.Rect(WIDTH - 230, 10, 220, 186)
        self.panel(box, CYAN)
        if view.camera_frame is not None:
            frame = view.camera_frame
            height, width = frame.shape[:2]
            image = pygame.image.frombuffer(frame.tobytes(), (width, height), "RGB")
            self.surface.blit(pygame.transform.smoothscale(image, (200, 150)), (box.left + 10, box.top + 8))
        else:
            self.text("đang mở webcam...", "small", MUTED, (box.centerx, box.top + 80), "center",
                      shadow=False)
        gesture = GESTURE_TEXT.get(view.gesture or "none", view.gesture or "")
        self.text(gesture, "bold", CYAN, (box.centerx, box.bottom - 6), "midbottom", shadow=False)

    def _draw_countdown(self, seconds: int) -> None:
        pulse = 1 + 0.3 * (1 - (self.frame % 30) / 30)
        image = self.fonts["huge"].render(str(seconds), True, WHITE)
        image = pygame.transform.rotozoom(image, 0, pulse)
        self.surface.blit(self.glow(self._player_color, 90), (WIDTH // 2 - 90, 190 - 90),
                          special_flags=pygame.BLEND_ADD)
        self.surface.blit(image, image.get_rect(center=(WIDTH // 2, 190)))

    def _draw_result(self, world: RunnerWorld, view: ViewInfo) -> None:
        """Bảng kết quả nảy ra giữa màn hình."""
        scale = ease_out_back(self.result_frames / 12)
        if scale <= 0.05:
            return
        win = world.outcome == SUCCESS
        accent = GOLD if win else RED
        card = pygame.Surface((420, 150), pygame.SRCALPHA)
        pygame.draw.rect(card, (*DEEP, 230), card.get_rect(), border_radius=16)
        pygame.draw.rect(card, accent, card.get_rect(), width=3, border_radius=16)
        title = self.fonts["banner"].render(OUTCOME_TEXT[world.outcome], True, accent)
        card.blit(title, title.get_rect(midtop=(210, 10)))
        lines = [f"Vượt {world.obstacles_passed()}/{len(world.level.obstacles)} vật cản · "
                 f"{world.steps / 30:.1f} giây".replace(".", ","),
                 f"Phiên này: qua {view.wins}/{view.runs} màn"]
        if view.recording:
            lines.append("Đã lưu lượt này · chỉ lượt qua màn được dùng để dạy AI")
        for i, line in enumerate(lines):
            image = self.fonts["body"].render(line, True, WHITE if i == 0 else MUTED)
            card.blit(image, image.get_rect(midtop=(210, 66 + i * 24)))
        card = pygame.transform.rotozoom(card, 0, scale)
        self.surface.blit(card, card.get_rect(center=(WIDTH // 2, 200)))

    def _draw_title(self, view: ViewInfo) -> None:
        """Màn hình bắt đầu."""
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((*NIGHT, 150))
        self.surface.blit(shade, (0, 0))
        self.surface.blit(self.glow(VIOLET, 160), (WIDTH // 2 - 160, -70), special_flags=pygame.BLEND_ADD)
        bob = math.sin(self.frame * 0.08) * 4
        self.text("DẠY AI BẰNG TAY", "title", WHITE, (WIDTH // 2, 48 + bob), "midtop")
        self.text("Bạn làm mẫu  →  mỗi lượt thành dữ liệu  →  AI học và tự chơi màn mới",
                  "body", CYAN, (WIDTH // 2, 124), "midtop")
        cards = [("open", "XOÈ TAY", "chạy"), ("point", "CHỈ TAY", "nhảy"), ("fist", "NẮM TAY", "đứng")]
        for i, (kind, name, meaning) in enumerate(cards):
            box = pygame.Rect(WIDTH // 2 - 255 + i * 175, 168, 160, 110)
            self.panel(box, CYAN)
            draw_hand_icon(self.surface, kind, (box.centerx, box.top + 46), CYAN)
            self.text(f"{name} = {meaning}", "bold", WHITE, (box.centerx, box.bottom - 10), "midbottom",
                      shadow=False)
        hint = "Xoè tay hoặc nhấn Space để bắt đầu" if view.mode == "tay" else "Nhấn Space để bắt đầu"
        pill = pygame.Rect(0, 0, 360, 34)
        pill.center = (WIDTH // 2, 304)
        self.panel(pill, GOLD, alpha=230)
        if (self.frame // 20) % 2 == 0:
            self.text(hint, "bold", GOLD, pill.center, "center", shadow=False)
        self.text("Bàn phím: giữ → chạy, Space nhảy", "small", MUTED, (WIDTH // 2, HEIGHT - 10), "midbottom")


def dashed_line(surface: pygame.Surface, color: tuple, start: tuple, end: tuple, dash: int = 5) -> None:
    """Đường chấm chấm: vẽ xen kẽ một đoạn, bỏ một đoạn, mỗi đoạn dài `dash` pixel."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    pieces = max(1, int(math.hypot(dx, dy) // dash))
    for k in range(0, pieces, 2):
        a = (start[0] + dx * k / pieces, start[1] + dy * k / pieces)
        b = (start[0] + dx * (k + 1) / pieces, start[1] + dy * (k + 1) / pieces)
        pygame.draw.line(surface, color, a, b, 1)


def draw_hand_icon(surface: pygame.Surface, kind: str, center: tuple[int, int], color: tuple) -> None:
    """Bàn tay vẽ bằng hình cơ bản: lòng bàn tay + các ngón đang duỗi."""
    cx, cy = center
    palm = pygame.Rect(0, 0, 34, 30)
    palm.midtop = (cx, cy - 4)
    fingers = {"open": [0, 1, 2, 3], "point": [0], "fist": []}[kind]
    for i in range(4):
        x = cx - 12 + i * 8
        top = cy - 30 if i in fingers else cy - 10
        pygame.draw.rect(surface, color, (x - 3, top, 7, cy - top + 4), border_radius=3)
    if kind == "open":                                      # ngón cái chìa ra
        pygame.draw.line(surface, color, (cx - 17, cy + 10), (cx - 27, cy - 4), 7)
    pygame.draw.rect(surface, color, palm, border_radius=8)
