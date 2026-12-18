"""Bọc MediaPipe HandLandmarker: đưa ảnh vào, nhận về 21 điểm của mỗi bàn tay.

Model (khoảng 8 MB) là file có sẵn do Google công bố. Lần chạy đầu tiên sẽ tự tải về
thư mục models/, các lần sau dùng lại.
"""

import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "hand_landmarker.task"


def ensure_model(path: Path = MODEL_PATH) -> Path:
    """Tải model nếu chưa có."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Đang tải model nhận diện tay về {path} (khoảng 8 MB)...")
        urllib.request.urlretrieve(MODEL_URL, path)
    return path


class HandTracker:
    def __init__(self, num_hands: int = 2):
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model())),
            running_mode=vision.RunningMode.VIDEO,   # chế độ video: dùng thông tin khung trước
            num_hands=num_hands,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)
        self.start = time.monotonic()
        self.last_timestamp_ms = -1

    def detect(self, frame_bgr):
        """Nhận khung hình OpenCV (BGR), trả về danh sách bàn tay, mỗi tay 21 điểm."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)   # MediaPipe cần RGB, OpenCV dùng BGR
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # Chế độ VIDEO yêu cầu mốc thời gian (ms) luôn tăng dần
        timestamp_ms = max(int((time.monotonic() - self.start) * 1000), self.last_timestamp_ms + 1)
        self.last_timestamp_ms = timestamp_ms

        result = self.landmarker.detect_for_video(image, timestamp_ms)
        return result.hand_landmarks

    def close(self):
        self.landmarker.close()
