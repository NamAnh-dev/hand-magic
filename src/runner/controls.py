"""Đổi phím bấm / cử chỉ tay thành hành động của game. Chỉ có hàm thuần, test được không cần webcam.

Cử chỉ tay (dùng lại 4 cử chỉ của Hand Magic v1, xem src/gestures.py):
    ✋ xoè tay  -> chạy
    ☝️ chỉ tay  -> nhảy (vừa chạy vừa nhảy)
    ✊ nắm tay  -> đứng lại
    🤏 chụm tay hoặc không thấy tay -> đứng lại (an toàn: mất tay thì nhân vật dừng)

Bàn phím: giữ → (hoặc D) để chạy, bấm Space (hoặc ↑, W) để nhảy, không bấm gì thì đứng.
"""

from src.runner.world import JUMP, RUN, STAND

GESTURE_TO_ACTION = {
    "open": RUN,
    "point": JUMP,
    "fist": STAND,
    "pinch": STAND,
    "none": STAND,
}


def action_from_gesture(gesture: str) -> int:
    """Cử chỉ lạ (không có trong bảng) cũng coi như đứng lại."""
    return GESTURE_TO_ACTION.get(gesture, STAND)


def action_from_keys(run_pressed: bool, jump_pressed: bool) -> int:
    """Nhảy được ưu tiên hơn chạy (nhảy cũng đã bao gồm chạy)."""
    if jump_pressed:
        return JUMP
    if run_pressed:
        return RUN
    return STAND
