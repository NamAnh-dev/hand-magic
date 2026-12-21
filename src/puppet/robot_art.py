"""Ghép hình vẽ robot giáp đỏ (6 file PNG nền trong suốt trong src/puppet/art/) vào khung vật lý pymunk.

Mỗi hình là một bộ phận vẽ thẳng đứng. Với mỗi bộ phận, mình đo sẵn trên hình xem khớp trên và khớp dưới nằm ở
bao nhiêu phần chiều cao (0 = mép trên, 1 = mép dưới), rồi:
    1. phóng / thu hình sao cho khoảng cách hai khớp trên hình = chiều dài bộ phận trong pymunk;
    2. mỗi khung hình: xoay hình theo góc của bộ phận, dán sao cho khớp trên của hình trùng khớp trên thật.
Nhờ vậy hình luôn bám đúng khung vật lý, dù tay chân đung đưa thế nào.

Hình được thu nhỏ sẵn ở độ phân giải gấp đôi (SS = 2), mỗi khung xoay + thu nhỏ một nửa bằng rotozoom
(có làm mượt), nên viền không răng cưa. Tay chân được bóp hẹp bề ngang (SLIM) cho dáng thon, nhanh nhẹn.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import pygame

from src.puppet.robot import FOREARM, HEAD_W, LEG_RADIUS, SHIN, THIGH, TORSO_H, UPPER_ARM

ART_DIR = Path(__file__).resolve().parent / "art"
SS = 2


@dataclass
class LimbArt:
    """Thông số ghép hình cho một khúc tay / chân."""

    file: str
    top: float          # khớp trên nằm ở phần này của chiều cao hình
    bottom: float       # khớp dưới
    length: float       # chiều dài khúc này trong pymunk (pixel)
    slim: float = 0.8   # bóp bề ngang: < 1 thì thon hơn hình gốc


LIMBS = {
    "canh_tay": LimbArt("canh_tay.png", top=0.18, bottom=0.72, length=UPPER_ARM),
    "cang_tay": LimbArt("cang_tay.png", top=0.15, bottom=0.90, length=FOREARM),
    "dui": LimbArt("dui.png", top=0.06, bottom=0.95, length=THIGH),
    # Cẳng chân: khớp dưới là tâm bàn chân, đáy giày (mép dưới hình) thấp hơn tâm đúng LEG_RADIUS.
    "cang_chan": LimbArt("cang_chan.png", top=0.12, bottom=1.0, length=SHIN + LEG_RADIUS, slim=0.85),
}
TORSO_TOP, TORSO_BOTTOM = 0.08, 1.0       # phần hình ứng với khối thân trong pymunk (trên cùng là cổ áo)
HEAD_HELMET_WIDTH = 0.8                   # mũ chiếm 80% bề ngang hình (hai bên là tai)
HEAD_CENTER = 0.56                        # tâm mũ nằm ở phần này của chiều cao hình


def _load(name: str) -> pygame.Surface:
    return pygame.image.load(str(ART_DIR / name))


def _scaled(image: pygame.Surface, width: float, height: float) -> pygame.Surface:
    return pygame.transform.smoothscale(image, (max(1, round(width * SS)), max(1, round(height * SS))))


@dataclass
class Sprite:
    image: pygame.Surface       # đã phóng / thu, gấp đôi cỡ thật
    mirrored: pygame.Surface    # lật ngang, dùng cho bên phải
    offset_y: float             # tâm hình cách điểm mốc bấy nhiêu pixel theo trục dọc của bộ phận (hướng lên)


class RobotSprites:
    """Nạp 6 hình một lần, tính sẵn cỡ và độ lệch để dán."""

    def __init__(self):
        self.limbs: dict[str, Sprite] = {}
        for name, art in LIMBS.items():
            raw = _load(art.file)
            height = art.length / (art.bottom - art.top)            # chiều cao hình khi hiện ra (pixel)
            width = raw.get_width() * height / raw.get_height() * art.slim
            image = _scaled(raw, width, height)
            # Mốc = khớp trên. Tâm hình thấp hơn khớp trên (0,5 - top) x chiều cao.
            self.limbs[name] = Sprite(image, pygame.transform.flip(image, True, False),
                                      offset_y=-(0.5 - art.top) * height)

        raw = _load("than.png")
        height = TORSO_H / (TORSO_BOTTOM - TORSO_TOP)
        image = _scaled(raw, raw.get_width() * height / raw.get_height() * 0.95, height)
        box_center = (TORSO_TOP + TORSO_BOTTOM) / 2
        self.torso = Sprite(image, image, offset_y=(box_center - 0.5) * height)   # mốc = tâm khối thân

        raw = _load("dau.png")
        width = HEAD_W / HEAD_HELMET_WIDTH
        height = width * raw.get_height() / raw.get_width()
        image = _scaled(raw, width, height)
        self.head = Sprite(image, image, offset_y=(HEAD_CENTER - 0.5) * height)  # mốc = tâm khối đầu


def place(surface: pygame.Surface, sprite: Sprite, body, anchor_local, to_screen,
          mirrored: bool = False) -> None:
    """Dán sprite theo bộ phận `body`: điểm mốc `anchor_local` (toạ độ cục bộ), xoay theo body.angle."""
    center_local = (anchor_local[0], anchor_local[1] + sprite.offset_y)
    center = to_screen(body.local_to_world(center_local))
    image = sprite.mirrored if mirrored else sprite.image
    rotated = pygame.transform.rotozoom(image, math.degrees(body.angle), 1 / SS)
    surface.blit(rotated, rotated.get_rect(center=center))
