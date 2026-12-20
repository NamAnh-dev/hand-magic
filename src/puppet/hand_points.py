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
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            if landmarks is not None:                     # vẽ 5 đầu ngón lên ảnh nhỏ cho người chơi dễ nhìn
                height, width = rgb.shape[:2]
                for tip in (4, 8, 12, 16, 20):
                    center = (int(landmarks[tip].x * width), int(landmarks[tip].y * height))
                    cv2.circle(rgb, center, 9, (53, 214, 232), -1)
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
