"""Biến bàn tay (hoặc chuột + phím, hoặc người chơi bằng code) thành 5 điểm điều khiển dây.

Chỉ có hàm và lớp thuần Python, test được không cần webcam hay cửa sổ game.

Bàn tay -> 5 điểm: khi chơi bằng tay, ảnh webcam được trải kín màn hình game làm nền, nên mỗi đầu ngón tay
có đúng một vị trí trên màn hình. Điểm điều khiển dây = ĐÚNG vị trí đầu ngón tay đó: dây phát sáng đi ra
từ chính ngón tay bạn thấy trên màn hình (giống video "múa rối bằng ngón tay").
    - Lần đầu thấy tay (hoặc bấm K), game "buộc lại dây" vào 5 đầu ngón tay (world.rig_strings),
      rồi dây tự thu ngắn dần cho tới khi robot treo ngay dưới bàn tay.
    - Lọc rung: MediaPipe trả về điểm hơi rung mỗi khung hình, nên làm mượt bằng trung bình trượt (EMA).
"""

import math

Point = tuple[float, float]

FINGER_TIPS = [4, 8, 12, 16, 20]     # chỉ số điểm MediaPipe: đầu ngón cái, trỏ, giữa, áp út, út

# Màn hình game (phải giống visuals.py: WIDTH, HEIGHT, GROUND_Y; có test kiểm tra)
SCREEN_WIDTH, SCREEN_HEIGHT, GROUND_SCREEN_Y = 960, 600, 540
CAMERA_WIDTH, CAMERA_HEIGHT = 640, 480


def camera_view() -> tuple[int, int, int, int]:
    """Ảnh webcam trải kín màn hình (giữ tỉ lệ, cắt bớt phần thừa).

    Trả về (rộng, cao, lệch x, lệch y) của ảnh trên màn hình, đơn vị pixel.
    """
    scale = max(SCREEN_WIDTH / CAMERA_WIDTH, SCREEN_HEIGHT / CAMERA_HEIGHT)
    width, height = round(CAMERA_WIDTH * scale), round(CAMERA_HEIGHT * scale)
    return width, height, (SCREEN_WIDTH - width) // 2, (SCREEN_HEIGHT - height) // 2


def fingertips_on_screen(landmarks) -> list[Point]:
    """5 đầu ngón tay (toạ độ 0..1 trong ảnh) -> toạ độ thế giới game (pixel, trục y hướng lên)."""
    width, height, left, top = camera_view()
    points = []
    for tip in FINGER_TIPS:
        screen_x = landmarks[tip].x * width + left
        screen_y = landmarks[tip].y * height + top
        points.append((screen_x, GROUND_SCREEN_Y - screen_y))
    return points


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
