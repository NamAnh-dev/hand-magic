"""Thế giới vật lý 2D (pymunk): nhân vật chạy sang phải, nhảy qua gai và hố.

Không vẽ gì ở đây (vẽ nằm trong game.py), nên chạy được rất nhanh khi train / đo, và test được.

Toạ độ của pymunk: trục y hướng LÊN, mặt đất ở y = 0, đơn vị là pixel.
Mỗi lần gọi `step(action)` là 1/30 giây (giống game chạy 30 khung hình / giây),
bên trong chia nhỏ thành 4 bước vật lý cho ổn định.

Hành động (giống nhau cho bàn phím, cử chỉ tay, người chơi bằng code và AI):
    0 = STAND  đứng lại
    1 = RUN    chạy sang phải
    2 = JUMP   chạy và nhảy (chỉ nhảy được khi đang đứng trên đất)
"""

import random
from dataclasses import dataclass

import pymunk

from src.runner.level import START_FLAT, Level, Obstacle

STAND, RUN, JUMP = 0, 1, 2
ACTION_NAMES = {STAND: "dung", RUN: "chay", JUMP: "nhay"}

FPS = 30                 # số lần điều khiển mỗi giây
SUBSTEPS = 4             # số bước vật lý trong một lần điều khiển
GRAVITY = 1500.0         # pixel / giây^2
RUN_SPEED = 200.0        # pixel / giây
JUMP_SPEED = 600.0       # vận tốc lúc bật nhảy (pixel / giây)
PLAYER_WIDTH = 28.0
PLAYER_HEIGHT = 36.0
START_X = 100.0          # vị trí tâm nhân vật lúc bắt đầu
MAX_STEPS = 900          # 30 giây: quá thời gian này mà chưa tới đích thì tính là thua
FALL_LIMIT = -40.0       # chân nhân vật thấp hơn mức này = đã rơi xuống hố

GROUND = 1               # collision_type của mặt đất
SPIKE = 2                # collision_type của gai

# Các kiểu kết thúc một lượt chơi
SUCCESS = "qua_man"
HIT_SPIKE = "cham_gai"
FELL = "roi_ho"
TIMEOUT = "het_gio"

# Quan sát gồm 12 số (đều chia cho một hằng số để nằm quanh khoảng -1..1, giúp mạng nơ-ron học dễ hơn)
SEE_AHEAD = 600.0        # vật cản xa hơn thế này coi như chưa thấy
OBS_NAMES = [
    "vx", "vy", "tren_dat", "do_cao",
    "vat1_cach", "vat1_het", "vat1_cao", "vat1_la_ho",
    "vat2_cach", "vat2_het", "vat2_cao", "vat2_la_ho",
]


@dataclass
class StepResult:
    done: bool
    outcome: str | None   # None khi lượt chơi chưa kết thúc


class RunnerWorld:
    """Một màn chơi đang chạy. Dùng: world = RunnerWorld(level); world.step(RUN); world.observation()."""

    def __init__(self, level: Level, start_jitter: float = 0.0, seed: int = 0):
        """start_jitter > 0: vị trí xuất phát lệch ngẫu nhiên trong khoảng ±start_jitter pixel."""
        self.level = level
        self.space = pymunk.Space()
        self.space.gravity = (0, -GRAVITY)
        self.steps = 0
        self.outcome: str | None = None
        self._add_ground()
        self.spike_shapes = [self._add_spike(o) for o in level.obstacles if o.kind == "spike"]
        start_x = START_X + random.Random(seed).uniform(-start_jitter, start_jitter)
        self.body, self.shape = self._add_player(start_x)

    # ------------------------------------------------------------------
    # Dựng thế giới
    # ------------------------------------------------------------------

    def ground_pieces(self) -> list[tuple[float, float]]:
        """Các đoạn đất (bắt đầu, kết thúc) nằm giữa các hố."""
        pieces, x = [], -START_FLAT
        for obstacle in self.level.obstacles:
            if obstacle.kind == "pit":
                pieces.append((x, obstacle.x))
                x = obstacle.end
        pieces.append((x, self.level.finish_x + 1000))
        return pieces

    def _add_ground(self) -> None:
        for start, end in self.ground_pieces():
            body = self.space.static_body
            box = pymunk.Poly(body, [(start, -200), (end, -200), (end, 0), (start, 0)])
            box.friction = 0.0
            box.collision_type = GROUND
            self.space.add(box)

    def _add_spike(self, obstacle: Obstacle) -> pymunk.Shape:
        """Gai là hình chữ nhật "cảm biến": không đẩy nhân vật ra, chỉ để biết có chạm hay không."""
        x0, x1, h = obstacle.x, obstacle.end, obstacle.height
        shape = pymunk.Poly(self.space.static_body, [(x0, 0), (x1, 0), (x1, h), (x0, h)])
        shape.sensor = True
        shape.collision_type = SPIKE
        self.space.add(shape)
        return shape

    def _add_player(self, x: float) -> tuple[pymunk.Body, pymunk.Shape]:
        # moment = vô cùng: nhân vật không bị lật nghiêng
        body = pymunk.Body(mass=1.0, moment=float("inf"))
        body.position = (x, PLAYER_HEIGHT / 2)
        shape = pymunk.Poly.create_box(body, (PLAYER_WIDTH, PLAYER_HEIGHT))
        shape.friction = 0.0
        self.space.add(body, shape)
        return body, shape

    # ------------------------------------------------------------------
    # Trạng thái nhân vật
    # ------------------------------------------------------------------

    @property
    def x(self) -> float:
        return self.body.position.x

    @property
    def front(self) -> float:
        """Mép phải (phía trước) của nhân vật."""
        return self.x + PLAYER_WIDTH / 2

    @property
    def back(self) -> float:
        return self.x - PLAYER_WIDTH / 2

    @property
    def bottom(self) -> float:
        return self.body.position.y - PLAYER_HEIGHT / 2

    def on_ground(self) -> bool:
        """Đứng trên đất = ngay dưới một trong hai góc chân có mặt đất, và không đang bay lên."""
        if self.body.velocity.y > 1.0:
            return False
        for foot_x in (self.back + 1, self.front - 1):
            hits = self.space.point_query((foot_x, self.bottom - 1), 1.5, pymunk.ShapeFilter())
            if any(hit.shape.collision_type == GROUND for hit in hits):
                return True
        return False

    def touching_spike(self) -> bool:
        box = self.shape.bb
        return any(box.intersects(spike.bb) for spike in self.spike_shapes)

    def upcoming_obstacles(self, count: int = 2) -> list[Obstacle]:
        """Các vật cản chưa vượt qua hết (mép phải còn ở phía trước lưng nhân vật)."""
        ahead = [o for o in self.level.obstacles if o.end > self.back]
        return ahead[:count]

    # ------------------------------------------------------------------
    # Chạy một bước
    # ------------------------------------------------------------------

    def step(self, action: int) -> StepResult:
        """Thực hiện hành động trong 1/30 giây, rồi kiểm tra thắng / thua."""
        if self.outcome is not None:
            return StepResult(True, self.outcome)

        vx = 0.0 if action == STAND else RUN_SPEED
        vy = self.body.velocity.y
        if action == JUMP and self.on_ground():
            vy = JUMP_SPEED
        self.body.velocity = (vx, vy)

        dt = 1.0 / (FPS * SUBSTEPS)
        for _ in range(SUBSTEPS):
            self.body.velocity = (vx, self.body.velocity.y)   # giữ tốc độ ngang không đổi
            self.space.step(dt)
            if self.touching_spike():
                self.outcome = HIT_SPIKE
                break
        self.steps += 1

        if self.outcome is None:
            self.outcome = self._check_end()
        return StepResult(self.outcome is not None, self.outcome)

    def _check_end(self) -> str | None:
        if self.bottom < FALL_LIMIT:
            return FELL
        if self.x >= self.level.finish_x:
            return SUCCESS
        if self.steps >= MAX_STEPS:
            return TIMEOUT
        return None

    def obstacles_passed(self) -> int:
        """Số vật cản đã vượt qua hết (lưng nhân vật đã qua mép phải)."""
        return sum(1 for o in self.level.obstacles if o.end <= self.back)

    def progress(self) -> float:
        """Đã đi được bao nhiêu phần đường (0..1)."""
        total = self.level.finish_x - START_X
        return max(0.0, min(1.0, (self.x - START_X) / total))

    # ------------------------------------------------------------------
    # Quan sát: những gì người chơi / AI "nhìn thấy" để quyết định
    # ------------------------------------------------------------------

    def observation(self) -> list[float]:
        """12 số mô tả tình huống hiện tại (thứ tự như OBS_NAMES)."""
        vx, vy = self.body.velocity
        obs = [vx / RUN_SPEED, vy / JUMP_SPEED, float(self.on_ground()), max(self.bottom, 0) / 100]
        upcoming = self.upcoming_obstacles(2)
        for i in range(2):
            obs += self._describe(upcoming[i] if i < len(upcoming) else None)
        return obs

    def _describe(self, obstacle: Obstacle | None) -> list[float]:
        """Một vật cản -> 4 số: cách bao xa, bao giờ hết, cao bao nhiêu, có phải hố không."""
        if obstacle is None or obstacle.x - self.front > SEE_AHEAD:
            return [SEE_AHEAD / 100, SEE_AHEAD / 100, 0.0, 0.0]
        start = (obstacle.x - self.front) / 100
        end = (obstacle.end - self.back) / 100
        is_pit = float(obstacle.kind == "pit")
        return [start, end, obstacle.height / 100, is_pit]
