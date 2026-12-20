"""Thử thách 1 "Tới cờ, né đá rơi": giật dây cho robot đi từ trái sang cờ bên phải, đá rơi từ trên xuống.

Không vẽ gì ở đây (vẽ nằm trong visuals.py), nên chạy nhanh khi train / đo, và test được.

Mỗi lần gọi `step(points)` là 1/30 giây, bên trong chia thành 6 bước vật lý nhỏ cho ổn định.
`points` là toạ độ 5 điểm điều khiển (5 đầu ngón tay), theo thứ tự trong robot.STRING_NAMES.

Đá rơi được báo trước 1 giây (dấu cảnh báo trên màn hình) rồi mới rơi, để người chơi kịp né.
Bị đá rơi trúng đầu hoặc thân thì mất 1 mạng; hết 3 mạng là thua.
"""

import math
import random
from dataclasses import dataclass

import pymunk

from src.puppet.robot import Robot

FPS = 30
SUBSTEPS = 6
GRAVITY = 900.0
WORLD_WIDTH = 960.0
CONTROL_TOP = 500.0           # điểm điều khiển không lên cao hơn mức này
START_X = 130.0
FLAG_X = 850.0
MAX_STEPS = 45 * FPS          # 45 giây
MAX_LIVES = 3
REEL_SPEED = 180.0            # pixel / giây: sau khi buộc lại dây, dây tự thu ngắn với tốc độ này
MAX_CONTROL_SPEED = 600.0     # pixel / giây: tay giật nhanh hơn thì điểm điều khiển vẫn chỉ đi tới đây

ROCK_RADIUS = 20.0
ROCK_MASS = 2.5
ROCK_SPAWN_Y = 520.0
ROCK_WARNING = FPS            # báo trước 1 giây
ROCK_FIRST = 3 * FPS          # viên đầu tiên rơi sau 3 giây
ROCK_GAP = (40, 70)           # mỗi viên cách nhau 40-70 bước (1,3-2,3 giây)
ROCK_LIFETIME = 5 * FPS

SUCCESS = "toi_co"
OUT_OF_LIVES = "het_mang"
TIMEOUT = "het_gio"

ROCK = 3                      # collision_type của đá

# Bộ phận dùng trong quan sát (vị trí so với thân)
OBS_PARTS = ["dau", "cang_tay_trai", "cang_tay_phai", "dui_trai", "dui_phai",
             "cang_chan_trai", "cang_chan_phai"]


def _obs_names() -> list[str]:
    names = ["than_x", "than_y", "than_vx", "than_vy", "than_goc", "than_quay"]
    for part in OBS_PARTS:
        names += [f"{part}_dx", f"{part}_dy"]
    for finger in range(5):
        names += [f"diem_{finger}_dx", f"diem_{finger}_dy"]
    names += ["da_dx", "da_dy", "da_vy", "da_co", "cach_co", "mang"]
    return names


OBS_NAMES = _obs_names()


@dataclass
class Rock:
    x: float
    fall_step: int                       # bước bắt đầu rơi (trước đó chỉ hiện cảnh báo)
    body: pymunk.Body | None = None
    shape: pymunk.Circle | None = None
    age: int = 0
    has_hit: bool = False                # mỗi viên chỉ trừ mạng một lần


class PuppetWorld:
    """Một lượt chơi. Dùng: world = PuppetWorld(seed=1); world.step(points); world.observation()."""

    def __init__(self, seed: int = 0, assist: float = 1.0, rocks: bool = True, free: bool = False):
        """free = True: chế độ tự do (không đá, không đích, không giới hạn giờ), chỉ để giật dây chơi."""
        self.seed = seed
        self.random = random.Random(seed)
        self.space = pymunk.Space()
        self.space.gravity = (0, -GRAVITY)
        self.space.damping = 0.45         # mỗi giây chỉ giữ 45% vận tốc: cản lớn, rối không bay vèo
        self._add_ground_and_walls()
        self.robot = Robot(self.space, START_X, assist=assist)
        self.controls_target = self.robot.rest_controls()
        self.head_rest_y = self.robot.parts["dau"].body.position.y
        self.rigged_step: int | None = None     # bước gần nhất buộc lại dây (để vẽ / ghi log)
        self.free = free
        self.rocks_enabled = rocks and not free
        self.rocks: list[Rock] = []
        self.next_rock_step = ROCK_FIRST
        self.steps = 0
        self.lives = MAX_LIVES
        self.hits = 0
        self.last_hit_step = -999
        self.outcome: str | None = None

    # ------------------------------------------------------------------
    # Dựng thế giới
    # ------------------------------------------------------------------

    def _add_ground_and_walls(self) -> None:
        static = self.space.static_body
        segments = [
            pymunk.Segment(static, (-100, 0), (WORLD_WIDTH + 100, 0), 2),           # mặt đất
            pymunk.Segment(static, (0, 0), (0, 2000), 2),                         # tường trái
            pymunk.Segment(static, (WORLD_WIDTH, 0), (WORLD_WIDTH, 2000), 2),     # tường phải
        ]
        for segment in segments:
            segment.friction = 1.0
        self.space.add(*segments)

    # ------------------------------------------------------------------
    # Một bước
    # ------------------------------------------------------------------

    def step(self, points: list[tuple[float, float]]) -> None:
        if self.outcome is not None:
            return
        self.controls_target = [clamp_point(p) for p in points]
        self._move_controls()
        self.robot.reel_in(REEL_SPEED / FPS)
        self._update_rocks()
        dt = 1.0 / (FPS * SUBSTEPS)
        for _ in range(SUBSTEPS):
            falling = self._falling_rocks()      # ghi lại TRƯỚC bước vật lý: lúc va chạm, đá bị nảy ngược lên
            self.robot.update_assist(GRAVITY)
            self.space.step(dt)
            self._check_rock_hits(falling)
        self.steps += 1
        self._check_end()

    def rig_strings(self, points: list[tuple[float, float]]) -> None:
        """Buộc lại dây theo 5 đầu ngón tay (xem Robot.rig_strings). Gọi khi mới thấy tay hoặc bấm K."""
        points = [clamp_point(p) for p in points]
        self.robot.rig_strings(points)
        self.controls_target = points
        self.rigged_step = self.steps

    def _move_controls(self) -> None:
        """Điểm điều khiển là vật thể "kinematic": đặt vận tốc để trong 1/30 giây nó tới đúng chỗ cần tới.

        Dùng vận tốc (thay vì gán thẳng vị trí) để pymunk biết dây đang bị giật nhanh hay chậm.
        """
        max_move = MAX_CONTROL_SPEED / FPS
        for body, target in zip(self.robot.controls, self.controls_target, strict=True):
            dx, dy = target[0] - body.position.x, target[1] - body.position.y
            distance = math.hypot(dx, dy)
            if distance > max_move:
                dx, dy = dx * max_move / distance, dy * max_move / distance
            body.velocity = (dx * FPS, dy * FPS)

    def _update_rocks(self) -> None:
        if not self.rocks_enabled:
            return
        if self.steps >= self.next_rock_step:
            torso_x = self.robot.parts["than"].body.position.x
            x = min(max(torso_x + self.random.uniform(-160, 160), 40), WORLD_WIDTH - 40)
            self.rocks.append(Rock(x=x, fall_step=self.steps + ROCK_WARNING))
            self.next_rock_step = self.steps + self.random.randint(*ROCK_GAP)
        for rock in self.rocks:
            if rock.body is None and self.steps >= rock.fall_step:
                self._drop_rock(rock)
            elif rock.body is not None:
                rock.age += 1
        for rock in [r for r in self.rocks if r.age > ROCK_LIFETIME]:
            self.space.remove(rock.body, rock.shape)
            self.rocks.remove(rock)

    def _drop_rock(self, rock: Rock) -> None:
        body = pymunk.Body(ROCK_MASS, pymunk.moment_for_circle(ROCK_MASS, 0, ROCK_RADIUS))
        body.position = (rock.x, ROCK_SPAWN_Y)
        body.velocity = (0, -150)
        shape = pymunk.Circle(body, ROCK_RADIUS)
        shape.friction = 0.6
        shape.collision_type = ROCK
        self.space.add(body, shape)
        rock.body, rock.shape = body, shape

    def _falling_rocks(self) -> list[Rock]:
        """Những viên đá đang rơi xuống, chưa trúng ai (đá đã nằm trên đất thì không trừ mạng)."""
        return [r for r in self.rocks if r.body is not None and not r.has_hit and r.body.velocity.y < -50]

    def _check_rock_hits(self, falling: list[Rock]) -> None:
        """Đá chạm đầu hoặc thân (khoảng cách từ tâm đá tới hình bộ phận <= bán kính đá) thì mất 1 mạng."""
        targets = [self.robot.parts["dau"].shape, self.robot.parts["than"].shape]
        for rock in falling:
            touching = any(t.point_query(rock.body.position).distance <= ROCK_RADIUS + 1 for t in targets)
            if touching:
                rock.has_hit = True
                self.hits += 1
                self.lives -= 1
                self.last_hit_step = self.steps

    def _check_end(self) -> None:
        if self.free:
            return
        if self.robot.parts["than"].body.position.x >= FLAG_X:
            self.outcome = SUCCESS
        elif self.lives <= 0:
            self.outcome = OUT_OF_LIVES
        elif self.steps >= MAX_STEPS:
            self.outcome = TIMEOUT

    # ------------------------------------------------------------------
    # Đọc trạng thái
    # ------------------------------------------------------------------

    def falling_rock(self) -> Rock | None:
        """Viên đá đang rơi gần thân robot nhất theo chiều ngang (hoặc viên đang được cảnh báo)."""
        torso_x = self.robot.parts["than"].body.position.x
        candidates = [r for r in self.rocks if not r.has_hit and (r.body is None or r.body.velocity.y < -50)]
        if not candidates:
            return None
        return min(candidates, key=lambda r: abs(rock_x(r) - torso_x))

    def observation(self) -> list[float]:
        """Các số mô tả tình huống, chia cho hằng số để nằm quanh -1..1 (mạng nơ-ron học dễ hơn).

        Vị trí bộ phận và điểm điều khiển tính SO VỚI THÂN, để AI học "dáng" chứ không học thuộc toạ độ.
        Thứ tự giống OBS_NAMES.
        """
        torso = self.robot.parts["than"].body
        tx, ty = torso.position
        values = [tx / WORLD_WIDTH, ty / 200, torso.velocity.x / 300, torso.velocity.y / 300,
                  torso.angle, torso.angular_velocity / 10]
        for name in OBS_PARTS:
            px, py = self.robot.parts[name].body.position
            values += [(px - tx) / 100, (py - ty) / 100]
        for body in self.robot.controls:
            values += [(body.position.x - tx) / 200, (body.position.y - ty) / 200]
        rock = self.falling_rock()
        if rock is None:
            values += [0.0, 0.0, 0.0, 0.0]
        elif rock.body is None:                   # đang cảnh báo, chưa rơi
            values += [(rock.x - tx) / 300, (ROCK_SPAWN_Y - ty) / 300, 0.0, 1.0]
        else:
            rx, ry = rock.body.position
            values += [(rx - tx) / 300, (ry - ty) / 300, rock.body.velocity.y / 600, 1.0]
        values += [(FLAG_X - tx) / WORLD_WIDTH, self.lives / MAX_LIVES]
        return values

    def progress(self) -> float:
        """Đi được bao nhiêu phần đường tới cờ (0..1)."""
        torso_x = self.robot.parts["than"].body.position.x
        return min(max((torso_x - START_X) / (FLAG_X - START_X), 0.0), 1.0)

    def is_airborne(self) -> bool:
        """Cả hai bàn chân đều rời đất hẳn (đang bay / nhảy). Bước đi nhấc chân thấp thì không tính."""
        feet = [self.robot.parts[f"cang_chan_{s}"] for s in ("trai", "phai")]
        return all(self._lowest_point(f) > f.shape.radius + 24 for f in feet)

    @staticmethod
    def _lowest_point(part) -> float:
        """Độ cao thấp nhất của trục một khúc chân (chưa trừ độ dày)."""
        return min(part.body.local_to_world(part.shape.a).y, part.body.local_to_world(part.shape.b).y)

    def is_fallen(self) -> bool:
        """Robot ngã: đầu thấp hơn nửa chiều cao lúc đứng."""
        return self.robot.parts["dau"].body.position.y < 0.5 * self.head_rest_y


def clamp_point(point: tuple[float, float]) -> tuple[float, float]:
    """Giữ điểm điều khiển trong khung hình (tay ra ngoài camera thì dừng ở mép)."""
    x = min(max(point[0], 10.0), WORLD_WIDTH - 10.0)
    y = min(max(point[1], 20.0), CONTROL_TOP)
    return (x, y)


def rock_x(rock: Rock) -> float:
    """Toạ độ x của viên đá: lúc đang cảnh báo thì là chỗ nó sắp rơi."""
    return rock.x if rock.body is None else rock.body.position.x
