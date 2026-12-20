"""Tạo màn chơi: danh sách vật cản (gai và hố) đặt dọc đường chạy.

File này không dùng thư viện vật lý, chỉ sinh số ngẫu nhiên theo `seed`.
Cùng seed thì luôn ra cùng một màn, nhờ vậy thí nghiệm lặp lại được.

Các kiểu màn:
    "thuong"   : vật cản giống lúc làm mẫu (dùng để train và để đo)
    "la"       : gai cao và rộng hơn, hố rộng hơn, đặt sát nhau hơn (phần lớn nằm ngoài khoảng lúc học)
    "gai_cao", "ho_rong", "sat_nhau": như "thuong" nhưng chỉ đổi MỘT yếu tố của "la",
                 để biết AI thua ở màn lạ là vì yếu tố nào
"""

import random
from dataclasses import dataclass

START_FLAT = 300       # đoạn đất bằng ở đầu màn (pixel), để nhân vật kịp chạy
FINISH_FLAT = 300      # đoạn đất bằng sau vật cản cuối, vạch đích nằm giữa đoạn này

# Khoảng giá trị của từng kiểu màn: (nhỏ nhất, lớn nhất)
LEVEL_KINDS = {
    "thuong": {
        "count": (8, 12),           # số vật cản
        "spike_height": (20, 55),
        "spike_width": (20, 45),
        "pit_width": (50, 110),
        "gap": (170, 380),          # khoảng đất bằng giữa hai vật cản
    },
    "la": {
        "count": (10, 14),
        "spike_height": (50, 65),
        "spike_width": (40, 55),
        "pit_width": (100, 125),
        "gap": (130, 200),
    },
}
# Mỗi kiểu dưới đây = màn "thuong", chỉ thay một yếu tố bằng giá trị của màn "la"
LEVEL_KINDS["gai_cao"] = {**LEVEL_KINDS["thuong"], "spike_height": (50, 65), "spike_width": (40, 55)}
LEVEL_KINDS["ho_rong"] = {**LEVEL_KINDS["thuong"], "pit_width": (100, 125)}
LEVEL_KINDS["sat_nhau"] = {**LEVEL_KINDS["thuong"], "gap": (130, 200)}


@dataclass(frozen=True)
class Obstacle:
    """Một vật cản. kind = "spike" (khối gai, chạm là thua) hoặc "pit" (hố, rơi là thua)."""

    kind: str
    x: float           # mép trái
    width: float
    height: float = 0.0  # hố không có chiều cao

    @property
    def end(self) -> float:
        """Mép phải."""
        return self.x + self.width


@dataclass(frozen=True)
class Level:
    seed: int
    kind: str
    obstacles: tuple[Obstacle, ...]
    finish_x: float    # chạm vạch này là qua màn


def make_level(seed: int, kind: str = "thuong") -> Level:
    """Sinh một màn từ seed. Gai và hố xen kẽ ngẫu nhiên (khoảng 60% gai, 40% hố)."""
    if kind not in LEVEL_KINDS:
        raise ValueError(f"Không có kiểu màn {kind!r}, chỉ có {list(LEVEL_KINDS)}")
    ranges = LEVEL_KINDS[kind]
    rng = random.Random(f"{kind}-{seed}")   # chuỗi làm seed: màn "thuong" và "la" không trùng nhau

    obstacles = []
    x = START_FLAT
    for _ in range(rng.randint(*ranges["count"])):
        if rng.random() < 0.6:
            obstacle = Obstacle("spike", x, rng.uniform(*ranges["spike_width"]),
                                rng.uniform(*ranges["spike_height"]))
        else:
            obstacle = Obstacle("pit", x, rng.uniform(*ranges["pit_width"]))
        obstacles.append(obstacle)
        x = obstacle.end + rng.uniform(*ranges["gap"])

    finish_x = obstacles[-1].end + FINISH_FLAT / 2
    return Level(seed=seed, kind=kind, obstacles=tuple(obstacles), finish_x=finish_x)
