"""Quay GIF một lượt robot rối (không cần mở cửa sổ), kèm một ảnh PNG để đưa vào README.

Chạy (từ thư mục hand-magic):
    python -m src.puppet.record_gif                              # người chơi code, lượt 2
    python -m src.puppet.record_gif --seed 5 --out reports/robot_roi.gif --png reports/anh_robot_roi.png
"""

import argparse
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # không cần màn hình thật

import pygame  # noqa: E402  (phải đặt biến môi trường trước khi import pygame)
from PIL import Image  # noqa: E402

from src.puppet.controls import ScriptedWalker  # noqa: E402
from src.puppet.visuals import HEIGHT, WIDTH, PuppetRenderer, ViewInfo  # noqa: E402
from src.puppet.world import PuppetWorld  # noqa: E402

RESULT_FRAMES = 45          # sau khi kết thúc, quay thêm 1,5 giây bảng kết quả


def surface_to_image(surface: pygame.Surface, scale: float) -> Image.Image:
    image = Image.frombytes("RGB", surface.get_size(), pygame.image.tobytes(surface, "RGB"))
    return image.resize((int(WIDTH * scale), int(HEIGHT * scale)), Image.LANCZOS)


def record(seed: int, every: int = 3, scale: float = 0.5, png_step: int | None = None):
    """Người chơi code chơi hết một lượt. Trả về (các khung GIF, ảnh PNG cỡ thật ở bước png_step)."""
    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = PuppetRenderer(surface)
    world, player = PuppetWorld(seed=seed), ScriptedWalker()
    view = ViewInfo(mode="code", hint="Ngón cái, trỏ, giữa, áp út, út = dây tay trái, gối trái, đầu, "
                                      "gối phải, tay phải")
    frames, still = [], None
    while world.outcome is None:
        world.step(player.act(world))
        renderer.draw(world, view)
        if world.steps % every == 0:
            frames.append(surface_to_image(surface, scale))
        if world.steps == png_step:
            still = surface_to_image(surface, 1.0)
    for i in range(RESULT_FRAMES):
        renderer.draw(world, view)
        if i % every == 0:
            frames.append(surface_to_image(surface, scale))
    return frames, still, world


def main():
    parser = argparse.ArgumentParser(description="Quay GIF robot rối dây")
    parser.add_argument("--seed", type=int, default=2)
    parser.add_argument("--out", default="reports/robot_roi.gif")
    parser.add_argument("--png", default="reports/anh_robot_roi.png")
    parser.add_argument("--png-step", type=int, default=100, help="chụp ảnh PNG ở bước thứ mấy")
    args = parser.parse_args()

    frames, still, world = record(args.seed, png_step=args.png_step)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)
    if still is not None:
        still.save(args.png)
    print(f"Đã lưu {args.out} ({len(frames)} khung), kết quả: {world.outcome}, bị đá trúng {world.hits} lần")


if __name__ == "__main__":
    main()
