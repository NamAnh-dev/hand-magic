"""Nhận diện cử chỉ tay từ 21 điểm (landmark) mà MediaPipe trả về.

Mỗi điểm có thuộc tính .x, .y (từ 0 đến 1, tỉ lệ so với khung hình) và .z.
Đánh số các điểm (xem hình trong study_vi/DOC_TRUOC.md):

    0      = cổ tay
    1-4    = ngón cái     (4 = đầu ngón)
    5-8    = ngón trỏ     (8 = đầu ngón, 6 = khớp giữa)
    9-12   = ngón giữa
    13-16  = ngón áp út
    17-20  = ngón út

File này chỉ có hàm "thuần": nhận vào điểm, trả ra kết quả, không đụng tới camera
hay màn hình. Nhờ vậy test được bằng pytest mà không cần webcam.
"""

import math

WRIST = 0
THUMB_TIP = 4
INDEX_TIP = 8
MIDDLE_BASE = 9

# (đầu ngón, khớp giữa) của 4 ngón, không tính ngón cái
FINGERS = {
    "index": (8, 6),
    "middle": (12, 10),
    "ring": (16, 14),
    "pinky": (20, 18),
}

# Ngưỡng, chọn bằng tay giả và ước lượng; cần chỉnh lại sau khi đo trên tay thật
PINCH_RATIO = 0.35     # khoảng cách cái–trỏ < 35% kích thước tay => chụm
EXTENDED_RATIO = 1.1   # đầu ngón xa cổ tay hơn khớp giữa 10% => ngón duỗi

GESTURES = ["open", "fist", "point", "pinch"]

# Tên hiển thị. Cửa sổ OpenCV không vẽ được chữ có dấu, nên dùng chữ không dấu.
GESTURE_LABELS = {
    "open": "Xoe tay",
    "fist": "Nam tay",
    "point": "Chi tay",
    "pinch": "Chum tay",
    "none": "Chua ro",
}


def distance(a, b) -> float:
    """Khoảng cách giữa hai điểm (chỉ dùng x, y)."""
    return math.hypot(a.x - b.x, a.y - b.y)


def hand_size(landmarks) -> float:
    """Kích thước bàn tay = khoảng cách cổ tay -> gốc ngón giữa.

    Dùng để chia, cho kết quả không phụ thuộc tay gần hay xa camera.
    """
    return distance(landmarks[WRIST], landmarks[MIDDLE_BASE])


def is_finger_extended(landmarks, finger: str) -> bool:
    """Ngón có đang duỗi không? Duỗi = đầu ngón xa cổ tay hơn hẳn khớp giữa."""
    tip, joint = FINGERS[finger]
    wrist = landmarks[WRIST]
    return distance(landmarks[tip], wrist) > distance(landmarks[joint], wrist) * EXTENDED_RATIO


def count_extended_fingers(landmarks) -> int:
    """Đếm số ngón đang duỗi (0..4, không tính ngón cái)."""
    return sum(is_finger_extended(landmarks, finger) for finger in FINGERS)


def is_pinching(landmarks) -> bool:
    """Ngón cái và ngón trỏ có đang chụm vào nhau không?"""
    gap = distance(landmarks[THUMB_TIP], landmarks[INDEX_TIP])
    return gap / hand_size(landmarks) < PINCH_RATIO


def classify_gesture(landmarks) -> str:
    """Phân loại cử chỉ: "pinch" | "fist" | "point" | "open" | "none".

    Thứ tự kiểm tra quan trọng: chụm được ưu tiên nhất, vì khi chụm thì ngón trỏ
    cũng đang cong một nửa, dễ bị nhầm sang "nắm tay".
    """
    if not landmarks or len(landmarks) != 21:
        return "none"

    if is_pinching(landmarks):
        return "pinch"

    count = count_extended_fingers(landmarks)
    if count == 0:
        return "fist"
    if count == 1 and is_finger_extended(landmarks, "index"):
        return "point"
    if count >= 4:
        return "open"
    return "none"
