"""Cửa sổ game robot rối: giật 5 sợi dây bằng 5 ngón tay (webcam) hoặc bằng chuột + phím, ghi demo.

Chạy (từ thư mục hand-magic):
    python -m src.puppet.game                          # chơi bằng chuột + phím
    python -m src.puppet.game --control tay            # chơi bằng 5 ngón tay qua webcam
    python -m src.puppet.game --control tay --record data/puppet/tay_01   # vừa chơi vừa ghi demo
    python -m src.puppet.game --control code           # xem người chơi bằng code
    python -m src.puppet.game --control tay --tu-do    # chế độ tự do: chỉ giật dây cho robot cử động
    python -m src.puppet.game --assist 0               # tắt "tự giữ thăng bằng" (rối mềm như rối thật)

Chuột + phím: chuột là thanh điều khiển (đưa lên cao thì robot bay lên), giữ A S D F G để kéo
từng dây (tay trái, gối trái, đầu, gối phải, tay phải).
Bằng tay: giơ tay phải trước webcam, lòng bàn tay hướng vào camera. Dây tự buộc vào 5 đầu ngón tay
khi game thấy tay; bấm K để buộc lại (ví dụ khi đổi dáng tay).
Phím chung: R = chơi lại lượt này, N = lượt mới, B = bật / tắt tự giữ thăng bằng (áp dụng từ lượt sau),
Esc = thoát.
"""

import argparse
from pathlib import Path

import pygame

from src.puppet.controls import (
    ScriptedWalker,
    Smoother,
    fingertips_on_screen,
    mouse_points,
    offsets_from_center,
)
from src.puppet.episodes import PuppetEpisode, finish_episode, record_step, save_episode
from src.puppet.visuals import GROUND_Y, HEIGHT, WIDTH, PuppetRenderer, ViewInfo
from src.puppet.world import FPS, SUCCESS, PuppetWorld

COUNTDOWN_FRAMES = 2 * FPS
PULL_KEYS = [pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_f, pygame.K_g]
HINTS = {
    "chuot": "Chuột: thanh điều khiển · A S D F G: kéo dây tay trái, gối trái, đầu, gối phải, tay phải · "
             "R / N / B / Esc",
    "tay": "Ngón cái, trỏ, giữa, áp út, út = dây tay trái, gối trái, đầu, gối phải, tay phải · "
           "K: buộc lại dây",
    "code": "Người chơi code đi tới cờ và chạy nhanh khi thấy đá sắp rơi",
}


# ---------------------------------------------------------------------------
# Người điều khiển: mỗi lớp có act(world) -> 5 điểm điều khiển
# ---------------------------------------------------------------------------

class MouseControl:
    source = "chuot"

    def __init__(self):
        self.rest_offsets = None
        self.rest_bar_y = 0.0

    def reset(self, world: PuppetWorld) -> None:
        rest = world.robot.rest_controls()
        self.rest_offsets, self.rest_bar_y = offsets_from_center(rest), rest[2][1]

    def act(self, world: PuppetWorld):
        if pygame.mouse.get_focused():
            mx, my = pygame.mouse.get_pos()
            bar = (mx, GROUND_Y - my)
        else:                                          # chuột ở ngoài cửa sổ: giữ thanh ở chỗ đứng yên
            bar = (world.robot.parts["than"].body.position.x, self.rest_bar_y)
        keys = pygame.key.get_pressed()
        return mouse_points(bar, self.rest_offsets, [keys[k] for k in PULL_KEYS])


class HandControl:
    """5 đầu ngón tay thật (webcam) = 5 điểm điều khiển dây.

    Lần đầu thấy tay ở mỗi lượt (hoặc khi bấm K), dây được buộc lại vào đúng 5 đầu ngón tay
    (world.rig_strings), rồi tự thu ngắn cho tới khi robot treo ngay dưới bàn tay.
    """

    source = "tay"

    def __init__(self, camera_index: int):
        from src.puppet.hand_points import HandPoints  # chỉ cần OpenCV / MediaPipe khi chơi bằng tay
        self.hand = HandPoints(camera_index)
        self.hand.start()
        self.smoother = Smoother(alpha=0.5)
        self.last_points = None
        self.rig_requested = True

    def reset(self, world: PuppetWorld) -> None:
        self.smoother = Smoother(alpha=0.5)
        self.last_points = world.robot.rest_controls()
        self.rig_requested = True                       # lượt mới: buộc lại dây khi thấy tay

    def act(self, world: PuppetWorld):
        landmarks, _ = self.hand.latest()
        if landmarks is None:                           # mất tay: giữ nguyên dây như khung trước
            return self.last_points
        self.last_points = self.smoother.update(fingertips_on_screen(landmarks))
        if self.rig_requested:
            world.rig_strings(self.last_points)
            self.rig_requested = False
        return self.last_points


def make_control(args):
    if args.control == "chuot":
        return MouseControl()
    if args.control == "tay":
        return HandControl(args.camera)
    if args.control == "code":
        return ScriptedWalker()
    raise ValueError(f"Không có kiểu điều khiển {args.control!r}")


# ---------------------------------------------------------------------------
# Vòng lặp game
# ---------------------------------------------------------------------------

def new_round(seed: int, assist: float, control, rocks: bool,
              free: bool = False) -> tuple[PuppetWorld, PuppetEpisode]:
    world = PuppetWorld(seed=seed, assist=assist, rocks=rocks, free=free)
    control.reset(world)
    return world, PuppetEpisode(seed=seed, source=control.source, assist=assist)


def main():
    parser = argparse.ArgumentParser(description="Hand Magic phần 2: robot rối dây")
    parser.add_argument("--control", default="chuot", choices=["chuot", "tay", "code"])
    parser.add_argument("--record", default=None, help="thư mục lưu demo, ví dụ data/puppet/tay_01")
    parser.add_argument("--assist", type=float, default=1.0, help="tự giữ thăng bằng: 1 = bật, 0 = tắt")
    parser.add_argument("--seed", type=int, default=1, help="lượt đầu tiên (mỗi lượt sau +1)")
    parser.add_argument("--camera", type=int, default=0, help="số thứ tự webcam")
    parser.add_argument("--no-rocks", action="store_true", help="tắt đá rơi (để tập giật dây)")
    parser.add_argument("--tu-do", action="store_true",
                        help="chế độ tự do: không đá, không đích, không giới hạn giờ, chỉ giật dây chơi")
    args = parser.parse_args()

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Robot rối dây: dạy AI bằng 5 ngón tay")
    renderer, clock = PuppetRenderer(screen), pygame.time.Clock()
    control = make_control(args)
    is_hand = isinstance(control, HandControl)

    view = ViewInfo(mode=args.control, assist=args.assist, recording=bool(args.record),
                    hint=HINTS[args.control])
    seed, assist = args.seed, args.assist
    world, episode = new_round(seed, assist, control, not args.no_rocks, args.tu_do)
    countdown = COUNTDOWN_FRAMES
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_r, pygame.K_n):
                seed += 1 if event.key == pygame.K_n else 0
                world, episode = new_round(seed, assist, control, not args.no_rocks, args.tu_do)
                countdown = COUNTDOWN_FRAMES
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_b:
                assist = 0.0 if assist > 0 else 1.0
                view.hint = f"Tự giữ thăng bằng: {'BẬT' if assist > 0 else 'TẮT'} từ lượt sau (bấm R hoặc N)"
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_k and is_hand:
                control.rig_requested = True           # buộc lại dây vào 5 đầu ngón tay hiện tại

        if is_hand:
            landmarks, view.camera_frame = control.hand.latest()
            view.hand_seen = landmarks is not None
            view.calibrated = not control.rig_requested

        view.countdown = None
        if countdown > 0:                              # đếm ngược: robot đứng yên, chưa ghi dữ liệu
            countdown -= 1
            view.countdown = countdown // FPS + 1
            control.act(world)                         # cho tay / chuột "làm nóng" (hiệu chỉnh, lọc rung)
        elif world.outcome is None:
            points = control.act(world)
            record_step(episode, world, points)
            world.step(points)
            if world.outcome is not None:              # vừa kết thúc lượt
                view.runs += 1
                view.wins += world.outcome == SUCCESS
                if args.record:
                    finish_episode(episode, world)
                    save_episode(Path(args.record), episode)
                    view.saved += 1

        view.assist = world.robot.assist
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
