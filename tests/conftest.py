"""Bàn tay "giả" để test mà không cần webcam."""

from dataclasses import dataclass


@dataclass
class Point:
    """Giống điểm MediaPipe trả về: có .x, .y, .z."""

    x: float
    y: float
    z: float = 0.0


ALL_FINGERS = {"index": True, "middle": True, "ring": True, "pinky": True}


def make_hand(extended: dict | None = None, pinch: bool = False, scale: float = 1.0) -> list[Point]:
    """Tạo 21 điểm của một bàn tay: cổ tay ở dưới, các ngón hướng lên.

    extended: ngón nào duỗi, ví dụ {"index": True}
    pinch:    True thì đặt đầu ngón cái chạm đầu ngón trỏ
    scale:    < 1 giống tay ở xa camera hơn
    """
    extended = extended or {}
    hand = [Point(0.5, 0.9)]                                                   # 0: cổ tay
    hand += [Point(0.42, 0.85), Point(0.38, 0.8), Point(0.35, 0.75), Point(0.33, 0.7)]  # 1-4: ngón cái

    for finger, x in [("index", 0.45), ("middle", 0.5), ("ring", 0.55), ("pinky", 0.6)]:
        if extended.get(finger):
            hand += [Point(x, 0.7), Point(x, 0.6), Point(x, 0.55), Point(x, 0.5)]   # duỗi thẳng lên
        else:
            hand += [Point(x, 0.7), Point(x, 0.6), Point(x, 0.65), Point(x, 0.72)]  # gập vào lòng bàn tay

    if pinch:
        hand[4] = Point(hand[8].x, hand[8].y)   # đầu ngón cái = đầu ngón trỏ

    return [Point(p.x * scale, p.y * scale) for p in hand]

