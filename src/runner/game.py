"""Cửa sổ game (Pygame): chơi bằng bàn phím hoặc cử chỉ tay, xem người chơi code / AI chơi, ghi dữ liệu mẫu.

Chạy (từ thư mục hand-magic):
    python -m src.runner.game                                   # chơi bằng bàn phím
    python -m src.runner.game --control tay                     # chơi bằng cử chỉ tay qua webcam
    python -m src.runner.game --control tay --record data/demos/tay_nguoi_01   # vừa chơi vừa ghi làm mẫu
    python -m src.runner.game --control code                    # xem người chơi bằng code
    python -m src.runner.game --control ai --model models/ai_chuan_50.pt      # xem AI tự chơi
    python -m src.runner.game --kind la                         # màn "lạ": vật cản khó hơn

Phím: Space = bắt đầu, R = chơi lại màn này, N = sang màn khác,
      C = bật / tắt "cửa sổ nhảy an toàn", Esc = thoát.
Mỗi màn có 3 giây đếm ngược trước khi bắt đầu (lúc này chưa ghi dữ liệu).

File này lo phần chơi (ai điều khiển, khi nào ghi dữ liệu). Phần vẽ nằm trong visuals.py.
"""

import argparse
from pathlib import Path

import pygame

from src.runner.controls import action_from_gesture, action_from_keys
from src.runner.demo_player import ScriptedPlayer
from src.runner.episodes import Episode, finish_episode, save_episode
from src.runner.level import LEVEL_KINDS, make_level
from src.runner.visuals import (  # noqa: F401  (ACTION_LABELS, OUTCOME_TEXT dùng lại ở record_gif.py)
    ACTION_LABELS,
    HEIGHT,
    OUTCOME_TEXT,
    WIDTH,
    Renderer,
    ViewInfo,
)
from src.runner.world import FPS, RUN, SUCCESS, RunnerWorld

COUNTDOWN_FRAMES = 3 * FPS   # 3 giây
RESULT_FRAMES = 75           # hiện kết quả 2,5 giây rồi sang màn mới
OPEN_HAND_TO_START = 15      # giữ tay xoè nửa giây ở màn hình đầu để bắt đầu


# ---------------------------------------------------------------------------
# Người điều khiển
# ---------------------------------------------------------------------------

class KeyboardControl:
    source = "ban_phim"

    def act(self, world) -> int:
        keys = pygame.key.get_pressed()
        run = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        jump = keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]
        return action_from_keys(run, jump)


class HandControl:
    source = "tay"

    def __init__(self, camera_index: int):
        from src.runner.hand_input import HandInput  # chỉ cần OpenCV / MediaPipe khi chơi bằng tay
        self.hand = HandInput(camera_index)
        self.hand.start()

    def act(self, world) -> int:
        gesture, _ = self.hand.latest()
        return action_from_gesture(gesture)


def make_control(args):
    """Tạo người điều khiển theo --control."""
    if args.control == "ban_phim":
        return KeyboardControl()
    if args.control == "tay":
        return HandControl(args.camera)
    if args.control == "code":
        player = ScriptedPlayer(timing_noise=0.0)
        player.source = "code"
        return player
    if args.control == "ai":
        from src.runner.policy import PolicyPlayer, load_policy  # chỉ cần PyTorch khi xem AI chơi
        player = PolicyPlayer(load_policy(args.model))
        player.source = "ai"
        return player
    raise ValueError(f"Không có kiểu điều khiển {args.control!r}")


# ---------------------------------------------------------------------------
# Vòng lặp game
# ---------------------------------------------------------------------------

def new_round(seed: int, kind: str) -> tuple[RunnerWorld, Episode]:
    world = RunnerWorld(make_level(seed, kind), start_jitter=20.0, seed=seed)
    return world, Episode(level_seed=seed, level_kind=kind, source="")


def main():
    parser = argparse.ArgumentParser(description="Hand Magic v2: dạy AI bằng tay")
    parser.add_argument("--control", default="ban_phim", choices=["ban_phim", "tay", "code", "ai"])
    parser.add_argument("--model", default="models/ai_chuan_50.pt", help="file model khi --control ai")
    parser.add_argument("--record", default=None, help="thư mục lưu các lượt chơi, ví dụ data/demos/tay_01")
    parser.add_argument("--kind", default="thuong", choices=list(LEVEL_KINDS), help="kiểu màn")
    parser.add_argument("--seed", type=int, default=1, help="màn đầu tiên (mỗi màn sau +1)")
    parser.add_argument("--camera", type=int, default=0, help="số thứ tự webcam")
    args = parser.parse_args()

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Dạy AI bằng tay")
    renderer, clock = Renderer(screen), pygame.time.Clock()
    control = make_control(args)
    is_hand = isinstance(control, HandControl)

    view = ViewInfo(mode=args.control, level_kind=args.kind, recording=bool(args.record),
                    show_window=args.control in ("code", "ai"), title_screen=True)
    seed = args.seed
    world, episode = new_round(seed, args.kind)
    countdown, result_timer, open_hand_frames = COUNTDOWN_FRAMES, 0, 0
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and view.title_screen:
                view.title_screen = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_c:
                view.show_window = not view.show_window
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_r, pygame.K_n):
                if event.key == pygame.K_n:
                    seed += 1
                world, episode = new_round(seed, args.kind)
                countdown, result_timer = COUNTDOWN_FRAMES, 0

        if is_hand:
            view.gesture, view.camera_frame = control.hand.latest()

        view.countdown = None
        if view.title_screen:
            # Ở màn hình đầu, giữ tay xoè một lúc cũng bắt đầu được (khỏi phải với tay ra bàn phím)
            open_hand_frames = open_hand_frames + 1 if view.gesture == "open" else 0
            if open_hand_frames >= OPEN_HAND_TO_START:
                view.title_screen = False
        elif countdown > 0:
            countdown -= 1
            view.countdown = countdown // FPS + 1
        elif world.outcome is None:
            view.action = control.act(world)
            view.probabilities = getattr(control, "last_probabilities", None)
            episode.observations.append(world.observation())
            episode.actions.append(view.action)
            world.step(view.action)
            if world.outcome is not None:           # vừa kết thúc lượt: cập nhật điểm phiên chơi, ghi dữ liệu
                view.runs += 1
                if world.outcome == SUCCESS:
                    view.wins += 1
                if args.record:
                    episode.source = control.source
                    finish_episode(episode, world)
                    save_episode(Path(args.record), episode)
                    view.saved += 1
        else:
            result_timer += 1
            if result_timer >= RESULT_FRAMES:
                seed += 1
                world, episode = new_round(seed, args.kind)
                countdown, result_timer = COUNTDOWN_FRAMES, 0
                view.action, view.probabilities = RUN, None

        view.level_seed = seed
        renderer.draw(world, view)
        pygame.display.flip()
        clock.tick(FPS)

    if is_hand:
        control.hand.stop()
    pygame.quit()
    if args.record:
        print(f"Đã ghi {view.saved} lượt vào {args.record}")


if __name__ == "__main__":
    main()
