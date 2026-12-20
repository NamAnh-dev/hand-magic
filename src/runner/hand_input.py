"""Đọc cử chỉ tay từ webcam ở một luồng (thread) chạy song song với game.

Vì sao cần luồng riêng: MediaPipe mất khoảng 30 ms mỗi khung hình. Nếu chạy ngay trong vòng lặp game
thì game bị giật. Luồng riêng cứ đọc webcam liên tục và giữ lại cử chỉ MỚI NHẤT; game chỉ việc hỏi.
"""

import threading

import cv2

from src.gestures import classify_gesture
from src.tracker import HandTracker


class HandInput:
    """Dùng: hand = HandInput(); hand.start(); ... hand.gesture ...; hand.stop()."""

    def __init__(self, camera_index: int = 0):
        self.camera = cv2.VideoCapture(camera_index)
        if not self.camera.isOpened():
            raise RuntimeError("Không mở được webcam. Thử --camera 1, hoặc kiểm tra quyền dùng camera.")
        self.tracker = HandTracker(num_hands=1)
        self.gesture = "none"
        self.frame = None            # khung hình mới nhất (RGB, đã lật như soi gương) để hiện góc màn hình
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
            gesture = classify_gesture(hands[0]) if hands else "none"
            with self.lock:
                self.gesture = gesture
                self.frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    def latest(self):
        """(cử chỉ, khung hình RGB) mới nhất."""
        with self.lock:
            return self.gesture, self.frame

    def stop(self) -> None:
        self.running = False
        self.thread.join(timeout=1.0)
        self.camera.release()
        self.tracker.close()
