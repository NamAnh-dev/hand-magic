"""Behavior cloning: dạy một mạng nơ-ron nhỏ bắt chước hành động trong dữ liệu làm mẫu.

Thực chất đây là bài toán phân loại có giám sát:
    đầu vào  = 12 số quan sát ở một bước
    nhãn     = hành động người làm mẫu đã chọn ở bước đó (đứng / chạy / nhảy)
Train bằng cross-entropy như phân loại ảnh, chỉ khác là lúc dùng thì mạng TỰ CHƠI:
mỗi quyết định sai đẩy nhân vật tới tình huống mà dữ liệu mẫu không có ("lỗi tích luỹ").

Có thêm DAgger: cho AI tự chơi, nhờ người chơi mẫu chấm lại hành động đúng ở những tình huống AI tự
đi tới, gộp vào dữ liệu rồi train lại. Xem study_vi/DOC_TRUOC.md.
"""

from pathlib import Path

import numpy as np
import torch
from torch import nn

from src.runner.demo_player import expert_action
from src.runner.episodes import Episode, finish_episode, play_episode
from src.runner.level import make_level
from src.runner.world import JUMP, OBS_NAMES, RUN, STAND, RunnerWorld

N_ACTIONS = 3


class PolicyNet(nn.Module):
    """Mạng 2 lớp ẩn, mỗi lớp 64 nơ-ron: 12 số -> điểm cho 3 hành động."""

    def __init__(self, hidden: int = 64):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(len(OBS_NAMES), hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, N_ACTIONS),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)


def episodes_to_arrays(episodes: list[Episode]) -> tuple[np.ndarray, np.ndarray]:
    """Gộp mọi bước của mọi episode thành bảng X (n x 12) và nhãn y (n)."""
    x = np.array([obs for ep in episodes for obs in ep.observations], dtype=np.float32)
    y = np.array([action for ep in episodes for action in ep.actions], dtype=np.int64)
    return x, y


def train_policy(x: np.ndarray, y: np.ndarray, updates: int = 3000, seed: int = 0,
                 batch_size: int = 256, lr: float = 1e-3) -> PolicyNet:
    """Train mạng trên CPU bằng Adam + cross-entropy, vài giây.

    Số lần cập nhật trọng số (`updates`) cố định, KHÔNG phụ thuộc lượng dữ liệu. Nếu train theo số epoch,
    bộ 5 episode chỉ được cập nhật vài trăm lần còn bộ 50 episode được vài nghìn lần, và khi so sánh
    ta không biết AI kém vì ít dữ liệu hay vì học chưa đủ lâu.
    """
    torch.manual_seed(seed)
    model = PolicyNet()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()
    x_tensor, y_tensor = torch.from_numpy(x), torch.from_numpy(y)
    generator = torch.Generator().manual_seed(seed)

    model.train()
    for _ in range(updates):
        batch = torch.randint(len(x_tensor), (batch_size,), generator=generator)  # lấy ngẫu nhiên một mẻ
        optimizer.zero_grad()
        loss = loss_fn(model(x_tensor[batch]), y_tensor[batch])
        loss.backward()
        optimizer.step()
    model.eval()
    return model


def accuracy(model: PolicyNet, x: np.ndarray, y: np.ndarray) -> float:
    """Tỉ lệ bước mà mạng chọn đúng hành động như người làm mẫu (đo "trên giấy", chưa tự chơi)."""
    with torch.no_grad():
        predicted = model(torch.from_numpy(x)).argmax(dim=1).numpy()
    return float((predicted == y).mean())


def choose_with_threshold(probabilities: torch.Tensor, jump_threshold: float) -> torch.Tensor:
    """Nhảy khi xác suất nhảy >= ngưỡng; nếu không thì chọn giữa đứng và chạy cái nào cao hơn.

    Argmax thì nhảy khi xác suất nhảy cao nhất trong 3 hành động (gần như là vượt 50% khi xác suất đứng
    gần 0). Hạ ngưỡng xuống thì AI nhảy sớm hơn.
    """
    jump = probabilities[:, JUMP] >= jump_threshold
    stand_or_run = probabilities[:, [STAND, RUN]].argmax(dim=1)     # vị trí 0, 1 trùng mã STAND = 0, RUN = 1
    return torch.where(jump, torch.full_like(stand_or_run, JUMP), stand_or_run)


class PolicyPlayer:
    """Cho mạng nơ-ron tự chơi.

    sample = False: mỗi bước chọn hành động có xác suất cao nhất (argmax).
    sample = True:  bốc thăm hành động theo xác suất mạng đưa ra (giống người làm mẫu lúc nhảy sớm lúc muộn).
    """

    def __init__(self, model: PolicyNet, sample: bool = False, seed: int = 0,
                 jump_threshold: float | None = None):
        self.model = model
        self.sample = sample
        self.jump_threshold = jump_threshold                  # có thì chọn bằng ngưỡng nhảy thay argmax
        self.generator = torch.Generator().manual_seed(seed)
        self.last_probabilities: list[float] | None = None   # để game hiện khung "AI đang nghĩ"

    def act(self, world: RunnerWorld) -> int:
        with torch.no_grad():
            x = torch.tensor([world.observation()], dtype=torch.float32)
            scores = self.model(x)
        probabilities = torch.softmax(scores, dim=1)
        self.last_probabilities = probabilities[0].tolist()
        if self.sample:
            return int(torch.multinomial(probabilities, 1, generator=self.generator).item())
        if self.jump_threshold is not None:
            return int(choose_with_threshold(probabilities, self.jump_threshold).item())
        return int(scores.argmax(dim=1).item())


def play_many(model: PolicyNet, level_seeds: list[int], level_kind: str = "thuong",
              sample: bool = False, seed: int = 0, jump_threshold: float | None = None) -> list[Episode]:
    """Cho AI chơi nhiều màn CÙNG LÚC (kết quả giống chơi từng màn bằng PolicyPlayer, chỉ nhanh hơn).

    Gọi mạng nơ-ron một lần cho mọi màn đang chơi ở mỗi bước, thay vì một lần cho mỗi màn:
    gọi PyTorch rất nhiều lần với 1 dòng dữ liệu chậm hơn nhiều so với vài lần với 100 dòng.
    jump_threshold: nếu có, chọn hành động bằng ngưỡng nhảy thay vì argmax (xem choose_with_threshold).
    """
    worlds = [RunnerWorld(make_level(s, level_kind), start_jitter=20.0, seed=s) for s in level_seeds]
    episodes = [Episode(level_seed=s, level_kind=level_kind, source="ai") for s in level_seeds]
    generator = torch.Generator().manual_seed(seed)
    playing = list(range(len(worlds)))

    while playing:
        observations = [worlds[i].observation() for i in playing]
        with torch.no_grad():
            scores = model(torch.tensor(observations, dtype=torch.float32))
        if sample:
            actions = torch.multinomial(torch.softmax(scores, dim=1), 1, generator=generator)[:, 0]
        elif jump_threshold is not None:
            actions = choose_with_threshold(torch.softmax(scores, dim=1), jump_threshold)
        else:
            actions = scores.argmax(dim=1)

        still_playing = []
        for i, observation, action in zip(playing, observations, actions.tolist(), strict=True):
            episodes[i].observations.append(observation)
            episodes[i].actions.append(action)
            if worlds[i].step(action).done:
                finish_episode(episodes[i], worlds[i])
            else:
                still_playing.append(i)
        playing = still_playing
    return episodes


class ExpertLabeler:
    """Dùng khi chạy DAgger: AI cầm lái, nhưng ở mỗi bước ghi lại hành động người chơi mẫu SẼ chọn."""

    def __init__(self, model: PolicyNet):
        self.ai = PolicyPlayer(model)
        self.expert_labels: list[int] = []

    def act(self, world: RunnerWorld) -> int:
        self.expert_labels.append(expert_action(world))
        return self.ai.act(world)


def dagger_round(model: PolicyNet, level_seeds: list[int], level_kind: str = "thuong"
                 ) -> tuple[np.ndarray, np.ndarray]:
    """Một vòng DAgger: AI tự chơi các màn.

    Trả về (các tình huống AI đã gặp, hành động đúng do người chơi mẫu chuẩn chấm ở từng tình huống).
    """
    xs, ys = [], []
    for seed in level_seeds:
        labeler = ExpertLabeler(model)
        episode = play_episode(labeler, seed, level_kind, source="ai")
        xs += episode.observations
        ys += labeler.expert_labels
    return np.array(xs, dtype=np.float32), np.array(ys, dtype=np.int64)


def save_policy(model: PolicyNet, path: Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), path)


def load_policy(path: Path) -> PolicyNet:
    model = PolicyNet()
    model.load_state_dict(torch.load(path, map_location="cpu"))
    model.eval()
    return model
