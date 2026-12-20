"""Quay GIF một lượt chơi (không cần mở cửa sổ): người chơi code hoặc AI chơi một màn.

Chạy (từ thư mục hand-magic):
    python -m src.runner.record_gif --model models/ai_chuan_50.pt --kind la --out reports/ai_choi.gif
    python -m src.runner.record_gif --control code --out reports/code_choi.gif
"""

import argparse
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # vẽ vào bộ nhớ, không mở cửa sổ

import pygame  # noqa: E402  (phải đặt biến môi trường trước khi import pygame)
from PIL import Image  # noqa: E402

from src.runner.demo_player import ScriptedPlayer  # noqa: E402
from src.runner.game import new_round  # noqa: E402
from src.runner.level import LEVEL_KINDS  # noqa: E402
from src.runner.visuals import HEIGHT, WIDTH, Renderer, ViewInfo  # noqa: E402


def surface_to_image(surface: pygame.Surface, scale: float) -> Image.Image:
    image = Image.frombytes("RGB", surface.get_size(), pygame.image.tobytes(surface, "RGB"))
    return image.resize((int(WIDTH * scale), int(HEIGHT * scale)), Image.LANCZOS)


def record(player, mode: str, seed: int, kind: str, show_window: bool, every: int = 2,
           scale: float = 0.6, title_frames: int = 0) -> list[Image.Image]:
    """Chơi hết một màn, cứ `every` bước lấy một khung hình. Thêm khoảng 2 giây bảng kết quả ở cuối."""
    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = Renderer(surface)
    world, _ = new_round(seed, kind)
    view = ViewInfo(mode=mode, level_seed=seed, level_kind=kind, show_window=show_window)
    frames = []

    view.title_screen = True
    for i in range(title_frames):
        renderer.draw(world, view)
        if i % every == 0:
            frames.append(surface_to_image(surface, scale))
    view.title_screen = False

    while world.outcome is None:
        view.action = player.act(world)
        view.probabilities = getattr(player, "last_probabilities", None)
        world.step(view.action)
        if world.outcome is not None:
            view.runs, view.wins = 1, int(world.outcome == "qua_man")
        renderer.draw(world, view)
        if world.steps % every == 0:
            frames.append(surface_to_image(surface, scale))
    for i in range(60):                                    # bảng kết quả nảy ra rồi đứng yên
        renderer.draw(world, view)
        if i % every == 0:
            frames.append(surface_to_image(surface, scale))
    pygame.quit()
    return frames


def main():
    parser = argparse.ArgumentParser(description="Quay GIF một lượt chơi")
    parser.add_argument("--control", default="ai", choices=["ai", "code"])
    parser.add_argument("--model", default="models/ai_chuan_50.pt")
    parser.add_argument("--kind", default="thuong", choices=list(LEVEL_KINDS))
    parser.add_argument("--seed", type=int, default=5000)
    parser.add_argument("--window", action="store_true", help="vẽ cửa sổ nhảy an toàn")
    parser.add_argument("--title", type=int, default=0, help="số khung hình màn hình đầu ở đầu GIF")
    parser.add_argument("--out", default="reports/ai_choi.gif")
    args = parser.parse_args()

    if args.control == "ai":
        from src.runner.policy import PolicyPlayer, load_policy
        player = PolicyPlayer(load_policy(args.model))
    else:
        player = ScriptedPlayer()

    frames = record(player, args.control, args.seed, args.kind, args.window, title_frames=args.title)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    # 2 bước mỗi khung hình, game 30 bước / giây -> 15 khung hình / giây (67 ms mỗi khung)
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=67, loop=0, optimize=True)
    print(f"Đã lưu {len(frames)} khung hình vào {args.out} ({Path(args.out).stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
