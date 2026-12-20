"""Test phần quay lại lượt chơi cho app web (không mở cửa sổ)."""

from src.runner.experiment import make_demos
from src.runner.level import Level, Obstacle
from src.runner.policy import episodes_to_arrays, train_policy
from src.runner.replay import in_jump_window, jump_summary, replay
from src.runner.world import RUN, RunnerWorld


def test_replay_returns_a_gif_and_one_row_per_step():
    demos, _ = make_demos("chuan", 2)
    x, y = episodes_to_arrays(demos)
    model = train_policy(x, y, updates=300, seed=0)
    result = replay(model, level_seed=5000, level_kind="thuong", scale=0.2, every=10)
    assert result.gif[:3] == b"GIF"
    assert len(result.steps) > 0
    assert set(result.steps.columns) >= {"buoc", "p_nhay", "hanh_dong", "tren_dat", "trong_cua_so"}
    assert result.steps[["p_dung", "p_chay", "p_nhay"]].sum(axis=1).round(4).eq(1).all()
    summary = jump_summary(result.steps)
    assert summary["nhay_trong_cua_so"] <= summary["so_lan_nhay"]


def test_jump_window_turns_on_only_near_the_obstacle():
    spike = Obstacle("spike", 300, 30, 40)
    world = RunnerWorld(Level(seed=0, kind="test", obstacles=(spike,), finish_x=500))
    seen = []
    while world.front < spike.x and world.outcome is None:
        seen.append(in_jump_window(world))
        world.step(RUN)
    assert not seen[0]                  # lúc mới xuất phát còn xa gai
    assert any(seen)                    # có lúc đi qua cửa sổ an toàn
