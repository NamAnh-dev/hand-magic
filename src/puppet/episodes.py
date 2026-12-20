"""Ghi mỗi lượt giật dây thành một "episode" kiểu LeRobot (bản rút gọn, giống src/runner/episodes.py).

    data/puppet/<ten_bo_du_lieu>/
        meta/info.json                 fps, tên các số quan sát, tên 10 số hành động, số episode
        meta/episodes.jsonl            mỗi dòng một episode: số bước, seed, kết quả, ai điều khiển
        data/episode_000000.parquet    mỗi dòng một bước: observation.state (36 số), action (10 số)

Hành động = toạ độ 5 điểm điều khiển (x, y), chia cho kích thước màn chơi để nằm trong khoảng 0..1.
Đây là thứ AI sẽ học cách tự đưa ra ở giai đoạn 2.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd

from src.puppet.robot import FINGER_NAMES
from src.puppet.world import CONTROL_TOP, FPS, OBS_NAMES, SUCCESS, WORLD_WIDTH

ACTION_NAMES = [f"{finger}_{axis}" for finger in FINGER_NAMES for axis in ("x", "y")]


def encode_action(points: list[tuple[float, float]]) -> list[float]:
    """5 điểm (pixel) -> 10 số trong khoảng 0..1."""
    values = []
    for x, y in points:
        values += [x / WORLD_WIDTH, y / CONTROL_TOP]
    return values


def decode_action(values: list[float]) -> list[tuple[float, float]]:
    """10 số -> 5 điểm (pixel). Ngược lại với encode_action."""
    return [(values[2 * i] * WORLD_WIDTH, values[2 * i + 1] * CONTROL_TOP) for i in range(5)]


@dataclass
class PuppetEpisode:
    seed: int
    source: str                         # ai điều khiển: "tay", "chuot", "code", "ai"
    assist: float
    observations: list[list[float]] = field(default_factory=list)
    actions: list[list[float]] = field(default_factory=list)
    outcome: str | None = None
    progress: float = 0.0
    hits: int = 0

    @property
    def length(self) -> int:
        return len(self.actions)

    @property
    def success(self) -> bool:
        return self.outcome == SUCCESS


def record_step(episode: PuppetEpisode, world, points) -> None:
    """Ghi (quan sát TRƯỚC khi làm, hành động) của một bước."""
    episode.observations.append(world.observation())
    episode.actions.append(encode_action(points))


def finish_episode(episode: PuppetEpisode, world) -> None:
    episode.outcome = world.outcome
    episode.progress = world.progress()
    episode.hits = world.hits


def save_episode(folder: Path, episode: PuppetEpisode) -> int:
    """Thêm một episode vào bộ dữ liệu ở `folder`. Trả về số thứ tự của episode vừa lưu."""
    (folder / "meta").mkdir(parents=True, exist_ok=True)
    (folder / "data").mkdir(parents=True, exist_ok=True)
    index_file = folder / "meta" / "episodes.jsonl"
    index = sum(1 for _ in index_file.open(encoding="utf-8")) if index_file.exists() else 0

    table = pd.DataFrame({
        "episode_index": index,
        "frame_index": range(episode.length),
        "timestamp": [i / FPS for i in range(episode.length)],
        "observation.state": episode.observations,
        "action": episode.actions,
    })
    table.to_parquet(folder / "data" / f"episode_{index:06d}.parquet", index=False)

    summary = {key: value for key, value in asdict(episode).items() if key not in ("observations", "actions")}
    summary.update(episode_index=index, length=episode.length)
    with index_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(summary, ensure_ascii=False) + "\n")

    info = {"fps": FPS, "observation_names": OBS_NAMES, "action_names": ACTION_NAMES,
            "total_episodes": index + 1, "task": "toi_co_ne_da"}
    info_text = json.dumps(info, ensure_ascii=False, indent=2)
    (folder / "meta" / "info.json").write_text(info_text, encoding="utf-8")
    return index


def load_episodes(folder: Path) -> list[PuppetEpisode]:
    """Đọc lại toàn bộ episode trong `folder`."""
    episodes = []
    for line in (folder / "meta" / "episodes.jsonl").read_text(encoding="utf-8").splitlines():
        meta = json.loads(line)
        table = pd.read_parquet(folder / "data" / f"episode_{meta['episode_index']:06d}.parquet")
        episodes.append(PuppetEpisode(
            seed=meta["seed"], source=meta["source"], assist=meta["assist"],
            observations=[list(v) for v in table["observation.state"]],
            actions=[list(v) for v in table["action"]],
            outcome=meta["outcome"], progress=meta["progress"], hits=meta["hits"],
        ))
    return episodes
