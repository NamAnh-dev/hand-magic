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
from src.runner.game import ACTION_LABELS, HEIGHT, OUTCOME_TEXT, WIDTH, Renderer, new_round  # noqa: E402
from src.runner.level import LEVEL_KINDS  # noqa: E402


def surface_to_image(surface: pygame.Surface, scale: float) -> Image.Image:
    image = Image.frombytes("RGB", surface.get_size(), pygame.image.tobytes(surface, "RGB"))
    return image.resize((int(WIDTH * scale), int(HEIGHT * scale)))


def record(player, name: str, seed: int, kind: str, every: int = 3, scale: float = 0.5) -> list[Image.Image]:
    """Chơi hết một màn, cứ `every` bước lấy một khung hình. Thêm 1 giây hiện kết quả ở cuối."""
    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = Renderer(surface)
    world, _ = new_round(seed, kind)
    frames, action = [], 1
    while world.outcome is None:
        action = player.act(world)
        world.step(action)
        if world.steps % every == 0:
            hud = [f"{name} | màn {seed} ({kind}) | hành động: {ACTION_LABELS[action]}",
                   f"Đã vượt {world.obstacles_passed()}/{len(world.level.obstacles)} vật cản"]
            renderer.draw(world, hud)
            frames.append(surface_to_image(surface, scale))
    renderer.draw(world, [f"{name} | màn {seed} ({kind})"], banner=OUTCOME_TEXT[world.outcome])
    frames += [surface_to_image(surface, scale)] * 10
    pygame.quit()
    return frames


def main():
    parser = argparse.ArgumentParser(description="Quay GIF một lượt chơi")
    parser.add_argument("--control", default="ai", choices=["ai", "code"])
    parser.add_argument("--model", default="models/ai_chuan_50.pt")
    parser.add_argument("--kind", default="thuong", choices=list(LEVEL_KINDS))
    parser.add_argument("--seed", type=int, default=5000)
    parser.add_argument("--out", default="reports/ai_choi.gif")
    args = parser.parse_args()

    if args.control == "ai":
        from src.runner.policy import PolicyPlayer, load_policy
        player, name = PolicyPlayer(load_policy(args.model)), f"AI ({Path(args.model).stem})"
    else:
        player, name = ScriptedPlayer(), "Người chơi code"

    frames = record(player, name, args.seed, args.kind)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    # 3 bước mỗi khung hình, game 30 bước / giây -> 10 khung hình / giây (100 ms mỗi khung)
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)
    print(f"Đã lưu {len(frames)} khung hình vào {args.out}")


if __name__ == "__main__":
    main()
