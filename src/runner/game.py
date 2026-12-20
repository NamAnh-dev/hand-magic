"""Cửa sổ game (Pygame): chơi bằng bàn phím hoặc cử chỉ tay, xem người chơi code / AI chơi, ghi dữ liệu mẫu.

Chạy (từ thư mục hand-magic):
    python -m src.runner.game                                   # chơi bằng bàn phím
    python -m src.runner.game --control tay                     # chơi bằng cử chỉ tay qua webcam
    python -m src.runner.game --control tay --record data/demos/tay_nguoi_01   # vừa chơi vừa ghi làm mẫu
    python -m src.runner.game --control code                    # xem người chơi bằng code
    python -m src.runner.game --control ai --model models/ai_chuan_50.pt      # xem AI tự chơi
    python -m src.runner.game --kind la                         # màn "lạ": vật cản khó hơn

Phím: R = chơi lại màn này, N = sang màn khác, Esc = thoát.
Mỗi màn có 1,5 giây đếm ngược trước khi bắt đầu (lúc này chưa ghi dữ liệu).
"""

import argparse
from pathlib import Path

import pygame

from src.runner.controls import action_from_gesture, action_from_keys
from src.runner.demo_player import ScriptedPlayer
from src.runner.episodes import Episode, save_episode
from src.runner.level import make_level
from src.runner.world import (
    ACTION_NAMES,
    FELL,
    FPS,
    HIT_SPIKE,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    SUCCESS,
    TIMEOUT,
    RunnerWorld,
)

WIDTH, HEIGHT = 960, 420
GROUND_Y = 330             # mặt đất nằm ở hàng pixel này trên màn hình
CAMERA_LEAD = 220          # nhân vật đứng cách mép trái màn hình bấy nhiêu pixel
COUNTDOWN_FRAMES = 45      # 1,5 giây
RESULT_FRAMES = 60         # hiện kết quả 2 giây rồi sang màn mới

SKY = (24, 28, 48)
GROUND = (70, 120, 80)
DIRT = (50, 70, 50)
SPIKE_COLOR = (230, 70, 70)
PLAYER_COLOR = (90, 180, 255)
FLAG = (250, 220, 90)
WHITE = (240, 240, 240)

OUTCOME_TEXT = {
    SUCCESS: "Qua màn!",
    HIT_SPIKE: "Chạm gai",
    FELL: "Rơi xuống hố",
    TIMEOUT: "Hết giờ",
}


# ---------------------------------------------------------------------------
# Vẽ
# ---------------------------------------------------------------------------

class Renderer:
    """Vẽ thế giới lên một pygame.Surface. Không cần cửa sổ thật nên test được."""

    def __init__(self, surface: pygame.Surface):
        pygame.font.init()
        self.surface = surface
        self.font = pygame.font.SysFont("segoeui,arial", 20)
        self.big_font = pygame.font.SysFont("segoeui,arial", 44, bold=True)

    def to_screen(self, x: float, y: float, camera_x: float) -> tuple[int, int]:
        """Toạ độ vật lý (y hướng lên) -> pixel màn hình (y hướng xuống)."""
        return int(x - camera_x), int(GROUND_Y - y)

    def draw(self, world: RunnerWorld, hud: list[str], banner: str | None = None, camera_frame=None) -> None:
        camera_x = world.x - CAMERA_LEAD
        self.surface.fill(SKY)
        self._draw_ground(world, camera_x)
        self._draw_spikes(world, camera_x)
        self._draw_finish(world, camera_x)
        self._draw_player(world, camera_x)
        for i, line in enumerate(hud):
            self.surface.blit(self.font.render(line, True, WHITE), (14, 10 + 26 * i))
        if camera_frame is not None:
            self._draw_camera(camera_frame)
        if banner:
            text = self.big_font.render(banner, True, FLAG)
            self.surface.blit(text, text.get_rect(center=(WIDTH // 2, 150)))

    def _draw_ground(self, world, camera_x) -> None:
        for start, end in world.ground_pieces():
            left, top = self.to_screen(start, 0, camera_x)
            right, _ = self.to_screen(end, 0, camera_x)
            pygame.draw.rect(self.surface, DIRT, (left, top, right - left, HEIGHT - top))
            pygame.draw.rect(self.surface, GROUND, (left, top, right - left, 8))

    def _draw_spikes(self, world, camera_x) -> None:
        """Mỗi khối gai vẽ thành một hàng tam giác nhọn."""
        for obstacle in world.level.obstacles:
            if obstacle.kind != "spike":
                continue
            teeth = max(1, round(obstacle.width / 14))
            tooth = obstacle.width / teeth
            for i in range(teeth):
                x0 = obstacle.x + i * tooth
                points = [self.to_screen(x0, 0, camera_x), self.to_screen(x0 + tooth, 0, camera_x),
                          self.to_screen(x0 + tooth / 2, obstacle.height, camera_x)]
                pygame.draw.polygon(self.surface, SPIKE_COLOR, points)

    def _draw_finish(self, world, camera_x) -> None:
        x, y = self.to_screen(world.level.finish_x, 0, camera_x)
        pygame.draw.line(self.surface, WHITE, (x, y), (x, y - 90), 3)
        pygame.draw.polygon(self.surface, FLAG, [(x, y - 90), (x + 34, y - 78), (x, y - 66)])

    def _draw_player(self, world, camera_x) -> None:
        left, top = self.to_screen(world.back, world.bottom + PLAYER_HEIGHT, camera_x)
        body = (left, top, PLAYER_WIDTH, PLAYER_HEIGHT)
        pygame.draw.rect(self.surface, PLAYER_COLOR, body, border_radius=6)
        pygame.draw.circle(self.surface, SKY, (left + PLAYER_WIDTH - 8, top + 11), 3)   # mắt nhìn phía trước

    def _draw_camera(self, frame_rgb) -> None:
        """Ảnh webcam nhỏ ở góc phải trên, để người chơi thấy tay mình."""
        height, width = frame_rgb.shape[:2]
        image = pygame.image.frombuffer(frame_rgb.tobytes(), (width, height), "RGB")
        image = pygame.transform.smoothscale(image, (240, 180))
        self.surface.blit(image, (WIDTH - 250, 10))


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
    parser.add_argument("--kind", default="thuong", choices=["thuong", "la"], help="kiểu màn")
    parser.add_argument("--seed", type=int, default=1, help="màn đầu tiên (mỗi màn sau +1)")
    parser.add_argument("--camera", type=int, default=0, help="số thứ tự webcam")
    args = parser.parse_args()

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Hand Magic v2: day AI bang tay")
    renderer, clock = Renderer(screen), pygame.time.Clock()
    control = make_control(args)

    seed, saved = args.seed, 0
    world, episode = new_round(seed, args.kind)
    countdown, result_timer, action = COUNTDOWN_FRAMES, 0, 0
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_r, pygame.K_n):
                if event.key == pygame.K_n:
                    seed += 1
                world, episode = new_round(seed, args.kind)
                countdown, result_timer = COUNTDOWN_FRAMES, 0

        banner = None
        if countdown > 0:
            countdown -= 1
            banner = f"Sẵn sàng... {countdown // FPS + 1}"
        elif world.outcome is None:
            action = control.act(world)
            episode.observations.append(world.observation())
            episode.actions.append(action)
            world.step(action)
        else:
            banner = OUTCOME_TEXT[world.outcome]
            if result_timer == 0 and args.record:
                episode.source, episode.outcome = control.source, world.outcome
                episode.progress, episode.obstacles_passed = world.progress(), world.obstacles_passed()
                episode.obstacles_total = len(world.level.obstacles)
                save_episode(Path(args.record), episode)
                saved += 1
            result_timer += 1
            if result_timer >= RESULT_FRAMES:
                seed += 1
                world, episode = new_round(seed, args.kind)
                countdown, result_timer = COUNTDOWN_FRAMES, 0

        hud = [f"Màn {seed} ({args.kind}) | điều khiển: {args.control} | hành động: {ACTION_NAMES[action]}",
               f"Đã vượt {world.obstacles_passed()}/{len(world.level.obstacles)} vật cản",
               f"Đã ghi {saved} lượt" if args.record else "Không ghi (thêm --record <thư mục> để ghi)",
               "R: chơi lại   N: màn khác   Esc: thoát"]
        camera_frame = control.hand.latest()[1] if isinstance(control, HandControl) else None
        renderer.draw(world, hud, banner, camera_frame)
        pygame.display.flip()
        clock.tick(FPS)

    if isinstance(control, HandControl):
        control.hand.stop()
    pygame.quit()
    if args.record:
        print(f"Đã ghi {saved} lượt vào {args.record}")


if __name__ == "__main__":
    main()
