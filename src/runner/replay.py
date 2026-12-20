"""Cho AI chơi một màn, vừa quay GIF vừa ghi lại "AI nghĩ gì" ở từng bước (dùng cho app web).

Mỗi bước ghi: xác suất 3 hành động, hành động đã chọn, và mép trước nhân vật có đang ở trong cửa sổ nhảy
an toàn của vật cản sắp tới không. Nhờ vậy vẽ được biểu đồ "xác suất nhảy theo thời gian" và thấy AI nhảy
sớm hay muộn.
"""

import io
import os
from dataclasses import dataclass

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # vẽ vào bộ nhớ, không mở cửa sổ

import pandas as pd  # noqa: E402
import pygame  # noqa: E402

from src.runner.demo_player import jump_window  # noqa: E402
from src.runner.game import new_round  # noqa: E402
from src.runner.policy import PolicyNet, PolicyPlayer  # noqa: E402
from src.runner.record_gif import shrink_colors, surface_to_image  # noqa: E402
from src.runner.visuals import HEIGHT, WIDTH, Renderer, ViewInfo  # noqa: E402
from src.runner.world import JUMP, STAND  # noqa: E402


@dataclass
class Replay:
    gif: bytes                 # ảnh GIF của lượt chơi
    steps: pd.DataFrame        # mỗi bước: buoc, p_dung, p_chay, p_nhay, hanh_dong, tren_dat, trong_cua_so
    outcome: str
    obstacles_passed: int
    obstacles_total: int


def in_jump_window(world) -> bool:
    """Đang đứng trên đất và mép trước nhân vật nằm trong cửa sổ nhảy an toàn của vật cản sắp tới?"""
    upcoming = world.upcoming_obstacles(1)
    if not upcoming or not world.on_ground():
        return False
    latest, earliest = jump_window(upcoming[0])
    return upcoming[0].x - earliest <= world.front <= upcoming[0].x - latest


def replay(model: PolicyNet, level_seed: int, level_kind: str = "thuong", jump_threshold: float | None = None,
           caption: str | None = None, every: int = 3, scale: float = 0.6) -> Replay:
    """Chơi hết một màn và quay lại. Mất vài giây trên CPU."""
    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = Renderer(surface)
    world, _ = new_round(level_seed, level_kind)
    player = PolicyPlayer(model, jump_threshold=jump_threshold)
    view = ViewInfo(mode="ai", level_seed=level_seed, level_kind=level_kind, show_window=True,
                    caption=caption)
    frames, rows = [], []

    while world.outcome is None:
        inside, on_ground = in_jump_window(world), world.on_ground()
        view.action = player.act(world)
        view.probabilities = player.last_probabilities
        p_stand, p_run, p_jump = player.last_probabilities
        rows.append({"buoc": world.steps, "p_dung": p_stand, "p_chay": p_run, "p_nhay": p_jump,
                     "hanh_dong": view.action, "tren_dat": on_ground, "trong_cua_so": inside})
        world.step(view.action)
        if world.outcome is not None:
            view.runs, view.wins = 1, int(world.outcome == "qua_man")
        renderer.draw(world, view)
        if world.steps % every == 0:
            frames.append(surface_to_image(surface, scale))
    for i in range(45):                                    # 1,5 giây bảng kết quả
        renderer.draw(world, view)
        if i % every == 0:
            frames.append(surface_to_image(surface, scale))

    frames = shrink_colors(frames)
    buffer = io.BytesIO()
    frames[0].save(buffer, format="GIF", save_all=True, append_images=frames[1:], duration=100, loop=0,
                   optimize=True)
    return Replay(buffer.getvalue(), pd.DataFrame(rows), world.outcome, world.obstacles_passed(),
                  len(world.level.obstacles))


def jump_summary(steps: pd.DataFrame) -> dict:
    """Đếm các lần bật nhảy từ mặt đất: bao nhiêu lần nằm trong cửa sổ an toàn."""
    jumps = steps[(steps["hanh_dong"] == JUMP) & steps["tren_dat"]]
    return {"so_lan_nhay": len(jumps), "nhay_trong_cua_so": int(jumps["trong_cua_so"].sum()),
            "buoc_dung": int((steps["hanh_dong"] == STAND).sum())}

