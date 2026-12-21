"""Cho người chơi bằng code chơi nhiều lượt và ghi thành bộ demo (để thử đường ống dữ liệu cho giai đoạn 2).

Chạy (từ thư mục hand-magic):
    python -m src.puppet.make_demos --count 20 --out data/puppet/code_20
"""

import argparse
from pathlib import Path

from src.puppet.controls import ScriptedWalker
from src.puppet.episodes import PuppetEpisode, finish_episode, record_step, save_episode
from src.puppet.world import PuppetWorld


def play(seed: int, assist: float = 1.0, rocks: bool = True) -> PuppetEpisode:
    """Người chơi code chơi một lượt, ghi lại từng bước."""
    world, player = PuppetWorld(seed=seed, assist=assist, rocks=rocks), ScriptedWalker()
    episode = PuppetEpisode(seed=seed, source=player.source, assist=assist)
    while world.outcome is None:
        points = player.act(world)
        record_step(episode, world, points)
        world.step(points)
    finish_episode(episode, world)
    return episode


def main():
    parser = argparse.ArgumentParser(description="Ghi demo của người chơi code")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--first-seed", type=int, default=1000)
    parser.add_argument("--assist", type=float, default=1.0)
    parser.add_argument("--out", default="data/puppet/code_20")
    args = parser.parse_args()

    wins = 0
    for seed in range(args.first_seed, args.first_seed + args.count):
        episode = play(seed, args.assist)
        save_episode(Path(args.out), episode)
        wins += episode.success
        print(f"lượt {seed}: {episode.outcome}, {episode.length} bước, bị trúng {episode.hits} lần")
    print(f"Tới cờ {wins}/{args.count} lượt. Đã lưu vào {args.out}")


if __name__ == "__main__":
    main()
