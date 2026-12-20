"""Người chơi mẫu viết bằng code: dùng công thức vật lý để biết lúc nào phải nhảy.

Dùng để sinh dữ liệu làm mẫu thử trước khi có người làm mẫu thật qua webcam,
và để "chấm" hành động đúng ở bất kỳ tình huống nào (cần cho DAgger, xem policy.py).

Ý tưởng: sau khi bật nhảy t giây, chân nhân vật cao
    y(t) = JUMP_SPEED * t - GRAVITY * t^2 / 2
và đã đi ngang thêm RUN_SPEED * t. Từ đó tính được một "cửa sổ": nhảy khi khoảng cách tới vật cản
nằm trong [sớm nhất, muộn nhất] thì chắc chắn qua. Người chơi mẫu nhảy ở giữa cửa sổ.
"""

import math
import random

from src.runner.level import Obstacle
from src.runner.world import (
    FPS,
    GRAVITY,
    JUMP,
    JUMP_SPEED,
    PLAYER_WIDTH,
    RUN,
    RUN_SPEED,
    RunnerWorld,
)

SAFETY = 4.0                    # chừa thêm vài pixel cho an toàn
STEP_DISTANCE = RUN_SPEED / FPS  # mỗi bước điều khiển đi được ~6,7 pixel


def time_above(height: float) -> tuple[float, float] | None:
    """Khoảng thời gian (t1, t2) sau khi bật nhảy mà chân cao hơn `height`. None nếu nhảy không tới."""
    disc = JUMP_SPEED**2 - 2 * GRAVITY * height
    if disc <= 0:
        return None
    root = math.sqrt(disc)
    return (JUMP_SPEED - root) / GRAVITY, (JUMP_SPEED + root) / GRAVITY


def jump_window(obstacle: Obstacle) -> tuple[float, float]:
    """Nhảy khi (mép trái vật cản - mép trước nhân vật) nằm trong [sớm nhất, muộn nhất] thì qua được.

    Trả về (muộn nhất, sớm nhất) theo khoảng cách: số nhỏ = nhảy muộn (đã sát vật cản).
    """
    if obstacle.kind == "pit":
        air_time = 2 * JUMP_SPEED / GRAVITY
        latest = -PLAYER_WIDTH + SAFETY                       # lưng chưa qua mép hố
        earliest = RUN_SPEED * air_time - obstacle.width - SAFETY  # lúc chạm đất mũi đã qua mép bên kia
        return latest, earliest

    times = time_above(obstacle.height + SAFETY)
    if times is None:
        return 0.0, 0.0
    t1, t2 = times
    latest = RUN_SPEED * t1                                       # lúc mũi tới gai thì đã đủ cao
    earliest = RUN_SPEED * t2 - obstacle.width - PLAYER_WIDTH     # lúc lưng qua hết gai vẫn còn đủ cao
    return latest, earliest


class ScriptedPlayer:
    """Luôn chạy, nhảy đúng lúc.

    timing_noise = 0: luôn nhảy ở giữa cửa sổ (chuẩn nhất, dùng làm "chuyên gia" chấm điểm).
    timing_noise = 1: chọn thời điểm nhảy ngẫu nhiên trong cả cửa sổ, giống người thật lúc sớm lúc muộn.
    """

    def __init__(self, timing_noise: float = 0.0, seed: int = 0):
        self.timing_noise = timing_noise
        self.rng = random.Random(seed)
        self.targets: dict[Obstacle, float] = {}   # mỗi vật cản chỉ chọn thời điểm nhảy một lần

    def jump_target(self, obstacle: Obstacle) -> float:
        if obstacle not in self.targets:
            latest, earliest = jump_window(obstacle)
            middle = (latest + earliest) / 2
            half = (earliest - latest) / 2 * self.timing_noise
            target = middle + self.rng.uniform(-half, half)
            # Mỗi bước đi ~6,7 pixel nên lúc thật sự nhảy sẽ gần hơn target một chút: bù nửa bước
            self.targets[obstacle] = target + STEP_DISTANCE / 2
        return self.targets[obstacle]

    def act(self, world: RunnerWorld) -> int:
        if not world.on_ground():
            return RUN
        upcoming = world.upcoming_obstacles(1)
        if not upcoming:
            return RUN
        obstacle = upcoming[0]
        distance = obstacle.x - world.front
        return JUMP if distance <= self.jump_target(obstacle) else RUN


def expert_action(world: RunnerWorld) -> int:
    """Hành động "đúng" ở tình huống hiện tại theo người chơi mẫu chuẩn (không nhiễu)."""
    return ScriptedPlayer(timing_noise=0.0).act(world)
