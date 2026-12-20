"""Biến bàn tay (hoặc chuột + phím, hoặc người chơi bằng code) thành 5 điểm điều khiển dây.

Chỉ có hàm và lớp thuần Python, test được không cần webcam hay cửa sổ game.

Bàn tay -> 5 điểm (xem hand_to_points):
    1. Tâm lòng bàn tay trong ảnh webcam -> vị trí "thanh điều khiển" trên màn hình game.
       Chỉ dùng vùng giữa của ảnh (tay không cần với ra tận mép camera).
    2. Mỗi đầu ngón tay -> điểm điều khiển = tâm + SPREAD x (đầu ngón - tâm).
       Ngón nào giơ cao hơn thì dây đó bị kéo lên.
    3. Hiệu chỉnh (calibrate): giơ tay thả lỏng rồi bấm K, game ghi lại "dáng nghỉ" của bàn tay bạn,
       sau đó dáng đó ứng với lúc robot đứng yên. Mỗi người có bàn tay khác nhau nên cần bước này.
    4. Lọc rung: MediaPipe trả về điểm hơi rung mỗi khung hình, nên làm mượt bằng trung bình trượt (EMA).
"""

import math

Point = tuple[float, float]

FINGER_TIPS = [4, 8, 12, 16, 20]     # chỉ số điểm MediaPipe: đầu ngón cái, trỏ, giữa, áp út, út
PALM_POINTS = [0, 5, 9, 13, 17]      # cổ tay + 4 gốc ngón: trung bình của chúng là tâm lòng bàn tay

SCREEN_WIDTH = 960.0
CAMERA_ASPECT = 4 / 3                # ảnh webcam 640 x 480: 1 đơn vị x dài hơn 1 đơn vị y
CAMERA_MARGIN = 0.2                  # bỏ 20% mỗi mép ảnh: tay ở giữa 60% ảnh đã đi được hết màn hình
SPREAD = 520.0                       # độ lệch đầu ngón (đơn vị ảnh) nhân với số này ra pixel trên màn hình
BAR_LOW, BAR_HIGH = 120.0, 480.0     # tâm bàn tay thấp nhất / cao nhất trong ảnh ứng với độ cao này


def _clamp01(value: float) -> float:
    return min(max(value, 0.0), 1.0)


def palm_center(landmarks) -> Point:
    xs = [landmarks[i].x for i in PALM_POINTS]
    ys = [landmarks[i].y for i in PALM_POINTS]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def finger_offsets(landmarks) -> list[Point]:
    """Độ lệch của 5 đầu ngón so với tâm bàn tay, đổi sang pixel màn hình (trục y hướng lên)."""
    cx, cy = palm_center(landmarks)
    offsets = []
    for tip in FINGER_TIPS:
        dx = (landmarks[tip].x - cx) * CAMERA_ASPECT * SPREAD
        dy = -(landmarks[tip].y - cy) * SPREAD          # ảnh: y hướng xuống; game: y hướng lên
        offsets.append((dx, dy))
    return offsets


def bar_position(landmarks) -> Point:
    """Tâm bàn tay trong ảnh -> vị trí thanh điều khiển trên màn hình game."""
    cx, cy = palm_center(landmarks)
    x = _clamp01((cx - CAMERA_MARGIN) / (1 - 2 * CAMERA_MARGIN)) * SCREEN_WIDTH
    height = _clamp01((cy - CAMERA_MARGIN) / (1 - 2 * CAMERA_MARGIN))   # 0 = tay ở cao, 1 = tay ở thấp
    y = BAR_HIGH - height * (BAR_HIGH - BAR_LOW)
    return (x, y)


class HandMapper:
    """Đổi 21 điểm bàn tay thành 5 điểm điều khiển, có hiệu chỉnh dáng nghỉ.

    rest_offsets: độ lệch của 5 điểm điều khiển so với điểm giữa khi robot đứng yên (dây vừa đủ căng).
    rest_bar_y:   độ cao của điểm giữa khi robot đứng yên.
    Trước khi hiệu chỉnh, dùng luôn dáng tay đo được.
    """

    def __init__(self, rest_offsets: list[Point], rest_bar_y: float):
        self.rest_offsets = rest_offsets
        self.rest_bar_y = rest_bar_y
        self.correction = [(0.0, 0.0)] * 5
        self.calibrated = False

    def calibrate(self, landmarks) -> None:
        """Ghi nhớ dáng tay VÀ độ cao tay hiện tại là "dáng nghỉ": từ giờ, tay ở đúng chỗ này, dáng này
        thì 5 điểm điều khiển nằm đúng chỗ của robot đang đứng yên. Chiều ngang thì không chỉnh (tay đưa
        sang trái / phải vẫn kéo robot đi)."""
        measured = finger_offsets(landmarks)
        lift = self.rest_bar_y - bar_position(landmarks)[1]
        self.correction = [(rx - mx, ry - my + lift)
                           for (rx, ry), (mx, my) in zip(self.rest_offsets, measured, strict=True)]
        self.calibrated = True

    def points(self, landmarks) -> list[Point]:
        bar_x, bar_y = bar_position(landmarks)
        result = []
        for (dx, dy), (fix_x, fix_y) in zip(finger_offsets(landmarks), self.correction, strict=True):
            result.append((bar_x + dx + fix_x, bar_y + dy + fix_y))
        return result


class Smoother:
    """Trung bình trượt (EMA): mới = alpha x đo được + (1 - alpha) x cũ.

    alpha nhỏ thì mượt hơn nhưng trễ hơn.
    """

    def __init__(self, alpha: float = 0.5):
        self.alpha = alpha
        self.value: list[Point] | None = None

    def update(self, points: list[Point]) -> list[Point]:
        if self.value is None:
            self.value = list(points)
        else:
            a = self.alpha
            self.value = [(a * x + (1 - a) * ox, a * y + (1 - a) * oy)
                          for (x, y), (ox, oy) in zip(points, self.value, strict=True)]
        return self.value


def offsets_from_center(points: list[Point]) -> list[Point]:
    """Độ lệch của các điểm so với điểm giữa (điểm thứ 3 = dây đầu)."""
    cx, cy = points[2]
    return [(x - cx, y - cy) for x, y in points]


def mouse_points(mouse: Point, rest_offsets: list[Point], pulled: list[bool],
                 pull: float = 70.0) -> list[Point]:
    """Chơi bằng chuột + phím: chuột là thanh điều khiển, giữ phím A S D F G để kéo từng dây lên."""
    return [(mouse[0] + dx, mouse[1] + dy + (pull if is_pulled else 0.0))
            for (dx, dy), is_pulled in zip(rest_offsets, pulled, strict=True)]


class ScriptedWalker:
    """Người chơi bằng code: đẩy thanh điều khiển sang phải, nhấc hai gối luân phiên như bước đi.

    Thấy đá sắp rơi trúng thì chạy nhanh hơn để vượt qua (né đơn giản). Dùng để làm mẫu tự động và để test.
    """

    source = "code"

    def __init__(self, speed: float = 60.0, step_period: float = 0.8, knee_lift: float = 45.0):
        self.speed, self.step_period, self.knee_lift = speed, step_period, knee_lift
        self.reset()

    def reset(self, world=None) -> None:
        """Bắt đầu lượt mới: quên vị trí thanh điều khiển cũ (lấy lại từ robot ở bước đầu tiên)."""
        self.bar = None
        self.rest_offsets = None
        self.time = 0.0

    def act(self, world) -> list[Point]:
        from src.puppet.world import FPS, rock_x  # import muộn để tránh vòng lặp import

        if self.bar is None:
            rest = world.robot.rest_controls()
            self.bar, self.rest_offsets = rest[2], offsets_from_center(rest)
        torso_x = world.robot.parts["than"].body.position.x
        rock = world.falling_rock()
        danger = rock is not None and abs(rock_x(rock) - torso_x) < 70
        speed = self.speed * (2.5 if danger else 1.0)
        self.bar = (self.bar[0] + speed / FPS, self.bar[1])
        self.time += 1 / FPS

        phase = math.sin(2 * math.pi * self.time / self.step_period)
        lifts = [0.0, self.knee_lift * max(0.0, phase), 0.0, self.knee_lift * max(0.0, -phase), 0.0]
        return [(self.bar[0] + dx, self.bar[1] + dy + lift)
                for (dx, dy), lift in zip(self.rest_offsets, lifts, strict=True)]
