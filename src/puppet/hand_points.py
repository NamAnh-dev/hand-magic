"""Đọc 21 điểm bàn tay từ webcam ở một luồng (thread) riêng, giống src/runner/hand_input.py.

Khác phần 1: phần 1 chỉ cần biết cử chỉ (xoè / chỉ / nắm), còn robot rối cần VỊ TRÍ từng đầu ngón tay,
nên luồng này giữ lại cả 21 điểm của bàn tay mới nhất.
"""

import threading

import cv2

from src.tracker import HandTracker


class HandPoints:
    """Dùng: hand = HandPoints(); hand.start(); landmarks, frame = hand.latest(); hand.stop()."""

    def __init__(self, camera_index: int = 0):
        self.camera = cv2.VideoCapture(camera_index)
        if not self.camera.isOpened():
            raise RuntimeError("Không mở được webcam. Thử --camera 1, hoặc kiểm tra quyền dùng camera.")
        self.tracker = HandTracker(num_hands=1)
        self.landmarks = None        # 21 điểm (x, y từ 0 tới 1 theo ảnh), None nếu không thấy tay
        self.frame = None            # khung hình RGB mới nhất (đã lật như soi gương) để hiện góc màn hình
        self.running = False
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self.running = True
        self.thread.start()

    def _loop(self) -> None:
        while self.running:
            ok, frame = self.camera.read()
            if not ok:
                continue
            frame = cv2.flip(frame, 1)
            hands = self.tracker.detect(frame)
            landmarks = hands[0] if hands else None
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)     # ảnh này làm nền màn hình game
            with self.lock:
                self.landmarks = landmarks
                self.frame = rgb

    def latest(self):
        """(21 điểm hoặc None, khung hình RGB) mới nhất."""
        with self.lock:
            return self.landmarks, self.frame

    def stop(self) -> None:
        self.running = False
        self.thread.join(timeout=1.0)
        self.camera.release()
        self.tracker.close()
