"""Quay GIF một lượt chơi (không cần mở cửa sổ), hoặc hai AI chơi cùng một màn để so sánh.

Chạy (từ thư mục hand-magic):
    python -m src.runner.record_gif --model models/ai_chuan_50.pt --kind la --out reports/ai_choi.gif
    python -m src.runner.record_gif --control code --out reports/code_choi.gif
    python -m src.runner.record_gif --model models/ai_chuan_50.pt --model2 models/ai_giong_nguoi_50.pt \\
        --kind gai_cao --seed 5008 --out reports/so_sanh.gif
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

RESULT_FRAMES = 60          # sau khi kết thúc, quay thêm 2 giây bảng kết quả


def surface_to_image(surface: pygame.Surface, scale: float) -> Image.Image:
    image = Image.frombytes("RGB", surface.get_size(), pygame.image.tobytes(surface, "RGB"))
    return image.resize((int(WIDTH * scale), int(HEIGHT * scale)), Image.LANCZOS)


def record(player, mode: str, seed: int, kind: str, show_window: bool, caption: str | None = None,
           every: int = 3, scale: float = 0.6, title_frames: int = 0,
           min_frames: int = 0) -> list[Image.Image]:
    """Chơi hết một màn, cứ `every` bước lấy một khung hình, rồi quay thêm bảng kết quả.

    min_frames: nếu lượt chơi ngắn hơn thì quay tiếp bảng kết quả cho đủ (để ghép hai GIF dài bằng nhau).
    """
    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = Renderer(surface)
    world, _ = new_round(seed, kind)
    view = ViewInfo(mode=mode, level_seed=seed, level_kind=kind, show_window=show_window, caption=caption)
    frames = []

    def snap(step: int) -> None:
        renderer.draw(world, view)
        if step % every == 0:
            frames.append(surface_to_image(surface, scale))

    view.title_screen = True
    for i in range(title_frames):
        snap(i)
    view.title_screen = False

    while world.outcome is None:
        view.action = player.act(world)
        view.probabilities = getattr(player, "last_probabilities", None)
        world.step(view.action)
        if world.outcome is not None:
            view.runs, view.wins = 1, int(world.outcome == "qua_man")
        snap(world.steps)
    i = 0
    while i < RESULT_FRAMES or len(frames) < min_frames:
        snap(i)
        i += 1
    return frames


def stack(top: list[Image.Image], bottom: list[Image.Image]) -> list[Image.Image]:
    """Ghép hai GIF trên - dưới. GIF ngắn hơn giữ nguyên khung cuối."""
    width, height = top[0].size
    frames = []
    for i in range(max(len(top), len(bottom))):
        frame = Image.new("RGB", (width, height * 2 + 4), (234, 242, 255))
        frame.paste(top[min(i, len(top) - 1)], (0, 0))
        frame.paste(bottom[min(i, len(bottom) - 1)], (0, height + 4))
        frames.append(frame)
    return frames


def shrink_colors(frames: list[Image.Image], colors: int = 96) -> list[Image.Image]:
    """Mỗi khung hình chỉ giữ 96 màu, không chấm nhiễu (dither): GIF nhẹ đi nhiều lần mà màu vẫn đúng."""
    return [frame.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
            for frame in frames]


def load_ai(path: str):
    from src.runner.policy import PolicyPlayer, load_policy
    return PolicyPlayer(load_policy(path))


def main():
    parser = argparse.ArgumentParser(description="Quay GIF một lượt chơi")
    parser.add_argument("--control", default="ai", choices=["ai", "code"])
    parser.add_argument("--model", default="models/ai_chuan_50.pt")
    parser.add_argument("--model2", default=None, help="model thứ hai: hai AI cùng một màn, ghép trên dưới")
    parser.add_argument("--caption", default=None, help="chú thích cho GIF (hoặc GIF trên)")
    parser.add_argument("--caption2", default=None, help="chú thích cho GIF dưới")
    parser.add_argument("--kind", default="thuong", choices=list(LEVEL_KINDS))
    parser.add_argument("--seed", type=int, default=5000)
    parser.add_argument("--window", action="store_true", help="vẽ cửa sổ nhảy an toàn")
    parser.add_argument("--title", type=int, default=0, help="số bước hiện màn hình đầu ở đầu GIF")
    parser.add_argument("--scale", type=float, default=0.6, help="thu nhỏ khung hình cho GIF nhẹ hơn")
    parser.add_argument("--out", default="reports/ai_choi.gif")
    args = parser.parse_args()

    player = load_ai(args.model) if args.control == "ai" else ScriptedPlayer()
    frames = record(player, args.control, args.seed, args.kind, args.window, args.caption,
                    scale=args.scale, title_frames=args.title)
    if args.model2:
        second = record(load_ai(args.model2), "ai", args.seed, args.kind, args.window, args.caption2,
                        scale=args.scale, title_frames=args.title, min_frames=len(frames))
        frames = stack(frames, second)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    frames = shrink_colors(frames)
    # 3 bước mỗi khung hình, game 30 bước / giây -> 10 khung hình / giây (100 ms mỗi khung)
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)
    print(f"Đã lưu {len(frames)} khung hình vào {args.out} ({Path(args.out).stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
