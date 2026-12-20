"""Test màn chơi, thế giới vật lý và người chơi mẫu bằng code (không cần cửa sổ, không cần webcam)."""

import pytest

from src.runner.controls import action_from_gesture, action_from_keys
from src.runner.demo_player import ScriptedPlayer, jump_window, time_above
from src.runner.level import LEVEL_KINDS, Level, Obstacle, make_level
from src.runner.world import (
    FELL,
    FPS,
    HIT_SPIKE,
    JUMP,
    MAX_STEPS,
    OBS_NAMES,
    RUN,
    RUN_SPEED,
    STAND,
    SUCCESS,
    TIMEOUT,
    RunnerWorld,
)


def one_obstacle_level(obstacle: Obstacle) -> Level:
    return Level(seed=0, kind="test", obstacles=(obstacle,), finish_x=obstacle.end + 150)


def play(world: RunnerWorld, player) -> str:
    while not world.step(player.act(world)).done:
        pass
    return world.outcome


class Always:
    def __init__(self, action):
        self.action = action

    def act(self, world):
        return self.action


# ---------------------------------------------------------------------------
# Màn chơi
# ---------------------------------------------------------------------------

def test_same_seed_gives_same_level():
    assert make_level(7) == make_level(7)
    assert make_level(7) != make_level(8)
    assert make_level(7, "thuong") != make_level(7, "la")


@pytest.mark.parametrize("kind", list(LEVEL_KINDS))
def test_obstacles_follow_the_ranges_and_do_not_overlap(kind):
    ranges = LEVEL_KINDS[kind]
    for seed in range(30):
        level = make_level(seed, kind)
        low, high = ranges["count"]
        assert low <= len(level.obstacles) <= high
        for previous, current in zip(level.obstacles, level.obstacles[1:], strict=False):
            assert current.x - previous.end >= ranges["gap"][0] - 1e-9
        for obstacle in level.obstacles:
            if obstacle.kind == "spike":
                assert ranges["spike_height"][0] <= obstacle.height <= ranges["spike_height"][1]
            else:
                assert ranges["pit_width"][0] <= obstacle.width <= ranges["pit_width"][1]
        assert level.finish_x > level.obstacles[-1].end


def test_unknown_level_kind_raises():
    with pytest.raises(ValueError):
        make_level(0, "khong_co")


# ---------------------------------------------------------------------------
# Vật lý
# ---------------------------------------------------------------------------

def test_standing_still_does_not_move_and_times_out():
    world = RunnerWorld(make_level(0))
    start = world.x
    assert play(world, Always(STAND)) == TIMEOUT
    assert world.steps == MAX_STEPS
    assert world.x == pytest.approx(start, abs=0.5)


def test_running_moves_right_at_run_speed():
    world = RunnerWorld(make_level(0))
    start = world.x
    for _ in range(10):
        world.step(RUN)
    assert world.x - start == pytest.approx(10 * RUN_SPEED / FPS, rel=0.02)


def test_jump_only_works_from_the_ground():
    world = RunnerWorld(make_level(0))
    world.step(RUN)
    assert world.on_ground()
    world.step(JUMP)
    assert not world.on_ground()
    height_after_jump = world.bottom
    vy_before = world.body.velocity.y
    world.step(JUMP)   # bấm nhảy giữa không trung: không được nhảy thêm
    assert world.body.velocity.y < vy_before
    assert world.bottom > height_after_jump


def test_running_into_a_spike_loses():
    world = RunnerWorld(one_obstacle_level(Obstacle("spike", 300, 30, 40)))
    assert play(world, Always(RUN)) == HIT_SPIKE


def test_running_into_a_pit_falls():
    world = RunnerWorld(one_obstacle_level(Obstacle("pit", 300, 80)))
    assert play(world, Always(RUN)) == FELL


def test_observation_has_twelve_numbers_and_sees_the_next_obstacle():
    world = RunnerWorld(one_obstacle_level(Obstacle("spike", 300, 30, 40)))
    obs = world.observation()
    assert len(obs) == len(OBS_NAMES) == 12
    assert obs[2] == 1.0                                   # đang đứng trên đất
    assert obs[4] == pytest.approx((300 - world.front) / 100)
    assert obs[6] == pytest.approx(0.4)                    # gai cao 40 pixel
    assert obs[7] == 0.0                                   # không phải hố
    assert obs[8] == 6.0                                   # không có vật cản thứ hai: coi như ở rất xa


def test_world_stays_finished_after_the_end():
    world = RunnerWorld(one_obstacle_level(Obstacle("pit", 300, 80)))
    play(world, Always(RUN))
    steps = world.steps
    assert world.step(RUN).done
    assert world.steps == steps


# ---------------------------------------------------------------------------
# Người chơi mẫu bằng code
# ---------------------------------------------------------------------------

def test_time_above_is_none_when_too_high():
    assert time_above(1000) is None
    t1, t2 = time_above(50)
    assert 0 < t1 < t2


def test_jump_window_is_not_empty_for_every_obstacle():
    for kind in LEVEL_KINDS:
        for seed in range(30):
            for obstacle in make_level(seed, kind).obstacles:
                latest, earliest = jump_window(obstacle)
                assert latest < earliest


@pytest.mark.parametrize("kind", list(LEVEL_KINDS))
def test_clean_scripted_player_passes_every_level(kind):
    for seed in range(15):
        world = RunnerWorld(make_level(seed, kind), start_jitter=20, seed=seed)
        assert play(world, ScriptedPlayer(timing_noise=0.0)) == SUCCESS
        assert world.obstacles_passed() == len(world.level.obstacles)


def test_noisy_player_jumps_at_different_moments():
    obstacle = Obstacle("spike", 300, 30, 40)
    targets = {ScriptedPlayer(timing_noise=1.0, seed=s).jump_target(obstacle) for s in range(5)}
    assert len(targets) == 5
    clean = {ScriptedPlayer(timing_noise=0.0, seed=s).jump_target(obstacle) for s in range(5)}
    assert len(clean) == 1


# ---------------------------------------------------------------------------
# Điều khiển
# ---------------------------------------------------------------------------

def test_gestures_map_to_actions():
    assert action_from_gesture("open") == RUN
    assert action_from_gesture("point") == JUMP
    assert action_from_gesture("fist") == STAND
    assert action_from_gesture("none") == STAND
    assert action_from_gesture("la_qua") == STAND


def test_keys_map_to_actions():
    assert action_from_keys(run_pressed=False, jump_pressed=False) == STAND
    assert action_from_keys(run_pressed=True, jump_pressed=False) == RUN
    assert action_from_keys(run_pressed=True, jump_pressed=True) == JUMP
    assert action_from_keys(run_pressed=False, jump_pressed=True) == JUMP
