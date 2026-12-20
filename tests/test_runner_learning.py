"""Test ghi / đọc episode, train behavior cloning, DAgger, thí nghiệm thu nhỏ và phần vẽ game."""

import json
import os

import numpy as np
import pytest
import torch

from src.runner.demo_player import ScriptedPlayer
from src.runner.episodes import count_episodes, load_episodes, play_episode, save_episode
from src.runner.experiment import (
    AlwaysRun,
    JumpTimer,
    compounding_check,
    experiment_dagger,
    experiment_demo_count,
    experiment_jump_threshold,
    experiment_jump_timing,
    experiment_label_consistency,
    experiment_new_obstacles,
    make_demos,
    make_relabeled_demos,
    summarize,
    write_report,
)
from src.runner.level import Level, Obstacle
from src.runner.policy import (
    PolicyPlayer,
    accuracy,
    choose_with_threshold,
    dagger_round,
    episodes_to_arrays,
    load_policy,
    play_many,
    save_policy,
    train_policy,
)
from src.runner.world import FELL, HIT_SPIKE, JUMP, OBS_NAMES, RUN, SUCCESS, RunnerWorld


@pytest.fixture(scope="module")
def clean_demos():
    demos, dropped = make_demos("chuan", 3)
    assert dropped == 0
    return demos


@pytest.fixture(scope="module")
def trained_model(clean_demos):
    x, y = episodes_to_arrays(clean_demos)
    return train_policy(x, y, updates=1500, seed=0)


# ---------------------------------------------------------------------------
# Episode
# ---------------------------------------------------------------------------

def test_play_episode_records_every_step():
    episode = play_episode(ScriptedPlayer(), level_seed=3)
    assert episode.outcome == SUCCESS
    assert episode.length == len(episode.observations) > 100
    assert all(len(obs) == len(OBS_NAMES) for obs in episode.observations)
    assert JUMP in episode.actions and RUN in episode.actions
    assert episode.obstacles_passed == episode.obstacles_total


def test_save_and_load_keeps_everything(tmp_path):
    first = play_episode(ScriptedPlayer(), level_seed=1)
    second = play_episode(AlwaysRun(), level_seed=2, source="ai")
    assert save_episode(tmp_path, first) == 0
    assert save_episode(tmp_path, second) == 1
    assert count_episodes(tmp_path) == 2

    loaded = load_episodes(tmp_path)
    assert [ep.actions for ep in loaded] == [first.actions, second.actions]
    assert np.allclose(loaded[0].observations, first.observations)
    assert loaded[1].outcome in (HIT_SPIKE, FELL)
    assert loaded[1].source == "ai"

    info = json.loads((tmp_path / "meta" / "info.json").read_text("utf-8"))
    assert info["total_episodes"] == 2
    assert info["features"]["observation.state"]["names"] == OBS_NAMES
    assert (tmp_path / "data" / "episode_000001.parquet").exists()


def test_count_episodes_of_missing_folder_is_zero(tmp_path):
    assert count_episodes(tmp_path / "chua_co") == 0


def test_make_demos_keeps_only_successful_runs():
    demos, dropped = make_demos("giong_nguoi", 5)
    assert len(demos) == 5
    assert all(ep.success for ep in demos)
    assert dropped >= 0


# ---------------------------------------------------------------------------
# Behavior cloning
# ---------------------------------------------------------------------------

def test_episodes_to_arrays_shapes(clean_demos):
    x, y = episodes_to_arrays(clean_demos)
    assert x.shape == (sum(ep.length for ep in clean_demos), len(OBS_NAMES))
    assert y.shape == (x.shape[0],)
    assert x.dtype == np.float32


def test_always_run_already_has_high_accuracy(clean_demos):
    """Vì sao không tin độ chính xác: 'không bao giờ nhảy' đã đúng ~98% số bước."""
    _, y = episodes_to_arrays(clean_demos)
    assert np.mean(y == RUN) > 0.95


def test_trained_model_copies_the_demos_and_plays(trained_model, clean_demos):
    x, y = episodes_to_arrays(clean_demos)
    assert accuracy(trained_model, x, y) > 0.97
    results = [play_episode(PolicyPlayer(trained_model), seed, source="ai").outcome
               for seed in range(5000, 5005)]
    assert results.count(SUCCESS) >= 3


def test_save_and_load_policy_gives_same_outputs(trained_model, tmp_path):
    path = tmp_path / "ai.pt"
    save_policy(trained_model, path)
    loaded = load_policy(path)
    x = torch.rand(20, len(OBS_NAMES))
    with torch.no_grad():
        assert torch.allclose(loaded(x), trained_model(x))


def test_play_many_matches_playing_one_level_at_a_time(trained_model):
    seeds = [5000, 5001, 5002]
    together = play_many(trained_model, seeds)
    one_by_one = [play_episode(PolicyPlayer(trained_model), seed, source="ai") for seed in seeds]
    assert [ep.actions for ep in together] == [ep.actions for ep in one_by_one]
    assert [ep.outcome for ep in together] == [ep.outcome for ep in one_by_one]


def test_sampling_player_returns_valid_actions(trained_model):
    episode = play_episode(PolicyPlayer(trained_model, sample=True, seed=1), level_seed=5000, source="ai")
    assert set(episode.actions) <= {0, 1, 2}


def test_dagger_round_labels_states_the_ai_visits(trained_model):
    x, y = dagger_round(trained_model, [2000, 2001])
    assert x.shape[0] == y.shape[0] > 0
    assert set(np.unique(y)) <= {0, 1, 2}


# ---------------------------------------------------------------------------
# Thí nghiệm thu nhỏ (chỉ kiểm tra chạy đúng, không kiểm tra số)
# ---------------------------------------------------------------------------

def test_jump_timer_says_clean_scripted_player_jumps_inside_the_window():
    timer = JumpTimer(ScriptedPlayer(timing_noise=0.0))
    play_episode(timer, level_seed=4)
    assert timer.timing and set(timer.timing) == {"dung"}


def test_jump_timer_flags_a_late_jump():
    class LateJumper:
        """Chỉ nhảy khi còn cách gai dưới 10 pixel (cửa sổ an toàn với gai cao 40 bắt đầu từ ~16 pixel)."""

        def act(self, world):
            obstacle = world.upcoming_obstacles(1)[0]
            return JUMP if obstacle.x - world.front < 10 else RUN

    spike = Obstacle("spike", 300, 30, 40)
    world = RunnerWorld(Level(seed=0, kind="test", obstacles=(spike,), finish_x=500))
    timer = JumpTimer(LateJumper())
    while not world.step(timer.act(world)).done:
        pass
    assert timer.timing == ["muon"]
    assert world.outcome == HIT_SPIKE


def test_relabeled_demos_keep_the_same_situations_but_consistent_labels():
    original, _ = make_demos("giong_nguoi", 3)
    relabeled = make_relabeled_demos("giong_nguoi", 3)
    assert [ep.observations for ep in original] == [ep.observations for ep in relabeled]
    assert [ep.actions for ep in original] != [ep.actions for ep in relabeled]


def test_threshold_rule_jumps_earlier_than_argmax():
    probabilities = torch.tensor([[0.0, 0.7, 0.3], [0.0, 0.4, 0.6], [0.6, 0.3, 0.1]])
    assert choose_with_threshold(probabilities, 0.5).tolist() == [RUN, JUMP, 0]
    assert choose_with_threshold(probabilities, 0.25).tolist() == [JUMP, JUMP, 0]


def test_summarize_counts_outcomes():
    episodes = [play_episode(ScriptedPlayer(), 1), play_episode(AlwaysRun(), 2)]
    summary = summarize(episodes)
    assert summary["qua_man"] == 0.5
    assert summary["cham_gai"] + summary["roi_ho"] == 1
    assert 0 < summary["qua_tung_vat_can"] < 1


def test_tiny_experiment_writes_a_report(tmp_path):
    demo_count = experiment_demo_count([1], [0], n_test=2, updates=20, styles=["chuan", "giong_nguoi"])
    assert set(demo_count["chon_hanh_dong"]) == {"argmax", "boc_tham"}
    dagger = experiment_dagger(1, rounds=1, per_round=1, train_seeds=[0], n_test=2, updates=20)
    assert set(dagger["cach"]) == {"dagger", "them_mau"}
    baselines = demo_count.head(1)[["thuong_qua_man", "la_qua_man"]]
    new_obstacles = experiment_new_obstacles(n_test=1, updates=20, train_seeds=[0])
    assert {"gai_cao_qua_man", "ho_rong_qua_man", "sat_nhau_qua_man"} <= set(new_obstacles.columns)
    results = {"moc_so_sanh": baselines, "so_luot_mau": demo_count,
               "loi_tich_luy": compounding_check(demo_count, 2), "dagger": dagger,
               "vat_can_moi": new_obstacles,
               "thoi_diem_nhay": experiment_jump_timing(n_test=1, updates=20, train_seeds=[0]),
               "doi_nhan": experiment_label_consistency([1], [0], n_test=1, updates=20)}
    results["nguong_nhay"], results["duong_nguong"] = experiment_jump_threshold(n_test=1, updates=20,
                                                                                train_seeds=[0])
    path = write_report(results, {"thu": True}, tmp_path)
    assert path.exists()
    assert (tmp_path / "so_luot_mau.csv").exists()
    assert "DAgger" in path.read_text("utf-8")


# ---------------------------------------------------------------------------
# Vẽ game (không mở cửa sổ thật)
# ---------------------------------------------------------------------------

def test_renderer_draws_every_screen_without_a_window():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    from src.runner.game import new_round
    from src.runner.visuals import HEIGHT, WIDTH, Renderer, ViewInfo

    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = Renderer(surface)
    world, _ = new_round(1, "thuong")
    camera = np.zeros((48, 64, 3), np.uint8)
    views = [ViewInfo(title_screen=True),
             ViewInfo(mode="tay", gesture="open", camera_frame=camera, countdown=3),
             ViewInfo(mode="ai", probabilities=[0.1, 0.5, 0.4], show_window=True, recording=True, saved=4),
             ViewInfo(mode="code"), ViewInfo(mode="ban_phim")]
    for view in views:
        renderer.draw(world, view)
    while not world.step(RUN).done:          # chạy thẳng vào vật cản đầu tiên: hiệu ứng thua, bảng kết quả
        renderer.draw(world, views[2])
    for _ in range(15):
        renderer.draw(world, views[2])
    assert world.outcome in (HIT_SPIKE, FELL)
    assert renderer.particles.particles      # có mảnh vỡ bay ra
    assert surface.get_at((5, HEIGHT - 5))[:3] != (0, 0, 0)
    pygame.quit()
