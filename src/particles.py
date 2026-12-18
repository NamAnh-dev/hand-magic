"""Hiệu ứng hạt sáng.

Mỗi hạt có vị trí (x, y) tính bằng pixel, vận tốc (vx, vy), "tuổi thọ" life (1 -> 0) và màu.
Mỗi khung hình: cập nhật vị trí -> giảm tuổi thọ -> xoá hạt đã "chết" -> vẽ lại.

Phần tính toán (emit, attract, update) không cần OpenCV, nên test được dễ dàng.
Chỉ hàm draw mới dùng OpenCV để vẽ.
"""

import math
import random
from dataclasses import dataclass

import cv2
import numpy as np

MAX_PARTICLES = 600   # giới hạn để máy yếu vẫn chạy mượt
FRICTION = 0.96       # mỗi khung hình vận tốc còn 96% => hạt chậm dần
FADE_SPEED = 0.015    # mỗi khung hình hạt mờ đi bấy nhiêu

# Màu theo kiểu OpenCV: (Xanh dương, Xanh lá, Đỏ) – thứ tự BGR, không phải RGB
CYAN = (255, 200, 50)
YELLOW = (40, 220, 255)
PINK = (200, 80, 255)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple
    size: float = 3.0
    life: float = 1.0


class ParticleSystem:
    def __init__(self, seed: int | None = None):
        self.particles: list[Particle] = []
        self.random = random.Random(seed)   # truyền seed để test cho kết quả cố định

    def emit(self, x: float, y: float, count: int, color: tuple) -> None:
        """Phun `count` hạt ra từ điểm (x, y), mỗi hạt bay theo một hướng ngẫu nhiên."""
        for _ in range(count):
            angle = self.random.uniform(0, 2 * math.pi)
            speed = self.random.uniform(0, 3)
            self.particles.append(Particle(
                x=x, y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                color=color,
                size=self.random.uniform(2, 5),
            ))
        # Quá giới hạn thì bỏ bớt hạt cũ nhất (nằm ở đầu danh sách)
        if len(self.particles) > MAX_PARTICLES:
            self.particles = self.particles[-MAX_PARTICLES:]

    def attract(self, x: float, y: float, strength: float = 0.8) -> None:
        """Kéo mọi hạt về phía điểm (x, y), giống nam châm. strength âm = đẩy ra."""
        for p in self.particles:
            dx, dy = x - p.x, y - p.y
            dist = math.hypot(dx, dy) + 1   # +1 để không chia cho 0
            p.vx += dx / dist * strength
            p.vy += dy / dist * strength

    def explode(self, x: float, y: float, strength: float = 10) -> None:
        """Đẩy mọi hạt bung ra xa điểm (x, y)."""
        self.attract(x, y, -strength)

    def update(self) -> None:
        """Cập nhật vị trí và tuổi thọ, xoá hạt đã mờ hẳn."""
        for p in self.particles:
            p.vx *= FRICTION
            p.vy *= FRICTION
            p.x += p.vx
            p.y += p.vy
            p.life -= FADE_SPEED
        self.particles = [p for p in self.particles if p.life > 0]

    def draw(self, frame: np.ndarray) -> np.ndarray:
        """Vẽ hạt lên một lớp đen riêng rồi CỘNG vào khung hình, để chỗ nhiều hạt sáng hơn."""
        layer = np.zeros_like(frame)
        for p in self.particles:
            color = tuple(int(c * p.life) for c in p.color)   # hạt càng già càng tối
            radius = max(1, int(p.size * p.life))
            cv2.circle(layer, (int(p.x), int(p.y)), radius, color, thickness=-1)
        return cv2.add(frame, layer)
