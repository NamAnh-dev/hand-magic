"""Ghi mỗi lượt chơi thành một "episode" và lưu theo kiểu LeRobot (bản rút gọn).

Một episode = chuỗi (quan sát, hành động) ở từng bước + kết quả cuối cùng (qua màn / chạm gai / ...).

Cách lưu trên đĩa, giống bố cục thư mục của LeRobot nhưng ít trường hơn:

    data/demos/<ten_bo_du_lieu>/
        meta/info.json                   fps, tên 12 số quan sát, tên hành động, số episode
        meta/episodes.jsonl              mỗi dòng một episode: số bước, màn nào, kết quả, ai chơi
        data/episode_000000.parquet      mỗi dòng một bước: episode_index, frame_index, timestamp,
                                         observation.state (12 số), action

Lưu bảng từng bước bằng parquet (giống LeRobot) để đọc lại nhanh bằng pandas.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd

from src.runner.level import make_level
from src.runner.world import ACTION_NAMES, FPS, OBS_NAMES, SUCCESS, RunnerWorld

DEMOS_DIR = Path(__file__).resolve().parents[2] / "data" / "demos"


@dataclass
class Episode:
    level_seed: int
    level_kind: str
    source: str                       # ai chơi: "code", "ban_phim", "tay", "ai"
    observations: list[list[float]] = field(default_factory=list)
    actions: list[int] = field(default_factory=list)
    outcome: str | None = None
    progress: float = 0.0             # đi được bao nhiêu phần đường (0..1)
    obstacles_passed: int = 0         # đã vượt bao nhiêu vật cản
    obstacles_total: int = 0

    @property
    def length(self) -> int:
        return len(self.actions)

    @property
    def success(self) -> bool:
        return self.outcome == SUCCESS


def play_episode(player, level_seed: int, level_kind: str = "thuong", source: str = "code",
                 start_jitter: float = 20.0) -> Episode:
    """Cho `player` (có hàm act(world)) chơi hết một màn, ghi lại mọi bước."""
    world = RunnerWorld(make_level(level_seed, level_kind), start_jitter=start_jitter, seed=level_seed)
    episode = Episode(level_seed=level_seed, level_kind=level_kind, source=source)
    while True:
        observation = world.observation()
        action = player.act(world)
        episode.observations.append(observation)
        episode.actions.append(action)
        if world.step(action).done:
            break
    finish_episode(episode, world)
    return episode


def finish_episode(episode: Episode, world: RunnerWorld) -> None:
    """Ghi kết quả cuối cùng của lượt chơi vào episode."""
    episode.outcome = world.outcome
    episode.progress = world.progress()
    episode.obstacles_passed = world.obstacles_passed()
    episode.obstacles_total = len(world.level.obstacles)


# ---------------------------------------------------------------------------
# Lưu / đọc
# ---------------------------------------------------------------------------

def episode_to_frame(episode: Episode, episode_index: int) -> pd.DataFrame:
    """Bảng từng bước của một episode."""
    return pd.DataFrame({
        "episode_index": episode_index,
        "frame_index": range(episode.length),
        "timestamp": [i / FPS for i in range(episode.length)],
        "observation.state": episode.observations,
        "action": episode.actions,
    })


def save_episode(folder: Path, episode: Episode) -> int:
    """Thêm một episode vào bộ dữ liệu (tạo thư mục nếu chưa có). Trả về số thứ tự episode."""
    folder = Path(folder)
    (folder / "meta").mkdir(parents=True, exist_ok=True)
    (folder / "data").mkdir(parents=True, exist_ok=True)

    index = count_episodes(folder)
    episode_to_frame(episode, index).to_parquet(folder / "data" / f"episode_{index:06d}.parquet")

    summary = {key: value for key, value in asdict(episode).items()
               if key not in ("observations", "actions")}
    summary.update(episode_index=index, length=episode.length)
    with open(folder / "meta" / "episodes.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(summary, ensure_ascii=False) + "\n")

    info = {
        "fps": FPS,
        "total_episodes": index + 1,
        "features": {
            "observation.state": {"shape": [len(OBS_NAMES)], "names": OBS_NAMES},
            "action": {"shape": [1], "names": ACTION_NAMES},
        },
    }
    (folder / "meta" / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), "utf-8")
    return index


def count_episodes(folder: Path) -> int:
    path = Path(folder) / "meta" / "episodes.jsonl"
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text("utf-8").splitlines() if line.strip())


def load_episodes(folder: Path) -> list[Episode]:
    """Đọc lại toàn bộ episode của một bộ dữ liệu."""
    folder = Path(folder)
    lines = (folder / "meta" / "episodes.jsonl").read_text("utf-8").splitlines()
    episodes = []
    for line in lines:
        if not line.strip():
            continue
        summary = json.loads(line)
        frame = pd.read_parquet(folder / "data" / f"episode_{summary['episode_index']:06d}.parquet")
        episodes.append(Episode(
            level_seed=summary["level_seed"],
            level_kind=summary["level_kind"],
            source=summary["source"],
            observations=[list(map(float, row)) for row in frame["observation.state"]],
            actions=[int(a) for a in frame["action"]],
            outcome=summary["outcome"],
            progress=summary["progress"],
            obstacles_passed=summary.get("obstacles_passed", 0),
            obstacles_total=summary.get("obstacles_total", 0),
        ))
    return episodes
