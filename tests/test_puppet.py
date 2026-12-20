"""Test robot rối dây (src/puppet): vật lý, dây, đá rơi, bàn tay -> 5 điểm, ghi episode, vẽ."""

import math
import os

import pytest

from src.puppet.controls import (
    HandMapper,
    ScriptedWalker,
    Smoother,
    bar_position,
    mouse_points,
    offsets_from_center,
)
from src.puppet.episodes import (
    ACTION_NAMES,
    PuppetEpisode,
    decode_action,
    encode_action,
    finish_episode,
    load_episodes,
    record_step,
    save_episode,
)
from src.puppet.robot import STRING_NAMES
from src.puppet.world import (
    CONTROL_TOP,
    MAX_LIVES,
    OBS_NAMES,
    OUT_OF_LIVES,
    SUCCESS,
    WORLD_WIDTH,
    PuppetWorld,
    Rock,
    clamp_point,
)
from tests.conftest import make_hand


def run(world: PuppetWorld, points, steps: int) -> None:
    for _ in range(steps):
        world.step(points)


def head_y(world: PuppetWorld) -> float:
    return world.robot.parts["dau"].body.position.y


# ---------------------------------------------------------------------------
# Vật lý và dây
# ---------------------------------------------------------------------------

def test_robot_stands_still_when_controls_rest():
    world = PuppetWorld(seed=1, rocks=False)
    start_head = head_y(world)
    run(world, world.robot.rest_controls(), 90)          # 3 giây
    torso = world.robot.parts["than"].body
    assert abs(head_y(world) - start_head) < 15
    assert abs(torso.angle) < 0.1
    assert not world.is_fallen()


def test_raising_the_bar_lifts_the_robot_off_the_ground():
    world = PuppetWorld(seed=1, rocks=False)
    rest = world.robot.rest_controls()
    run(world, [(x, y + 120) for x, y in rest], 20)
    assert world.is_airborne()


def test_slack_strings_robot_collapses_without_assist_but_stands_with_assist():
    """Thả hết dây: rối thật (assist = 0) sụp xuống, có tự giữ thăng bằng (assist = 1) thì vẫn đứng."""
    heads = {}
    for assist in (0.0, 1.0):
        world = PuppetWorld(seed=1, rocks=False, assist=assist)
        run(world, [(x, y - 100) for x, y in world.robot.rest_controls()], 60)
        heads[assist] = head_y(world)
    assert heads[0.0] < heads[1.0] - 40


def test_strings_only_pull_and_never_stretch_much():
    """Dây là SlideJoint: dù tay giật lung tung, khoảng cách từ điểm điều khiển tới chỗ buộc không vượt quá
    độ dài dây nhiều (chỉ sai số nhỏ của bộ giải vật lý), và không có số NaN."""
    world = PuppetWorld(seed=4, rocks=False)
    rest = world.robot.rest_controls()
    for k in range(150):
        wobble = 160 * math.sin(k * 0.7)
        world.step([(x + wobble, y + 0.5 * wobble) for x, y in rest])
        for i in range(len(STRING_NAMES)):
            assert world.robot.string_length(i) <= world.robot.strings[i].max + 25
    assert all(math.isfinite(v) for v in world.observation())


def test_control_points_move_at_limited_speed():
    world = PuppetWorld(seed=1, rocks=False)
    rest = world.robot.rest_controls()
    world.step([(x + 400, y) for x, y in rest])           # muốn nhảy 400 pixel trong 1 khung hình
    moved = world.robot.controls[0].position.x - rest[0][0]
    assert 0 < moved < 30


def test_clamp_point_keeps_controls_inside_the_screen():
    assert clamp_point((-50, 9999)) == (10.0, CONTROL_TOP)
    assert clamp_point((WORLD_WIDTH + 50, -5)) == (WORLD_WIDTH - 10, 20.0)


# ---------------------------------------------------------------------------
# Thử thách: tới cờ, né đá rơi
# ---------------------------------------------------------------------------

def test_scripted_walker_reaches_the_flag():
    world, player = PuppetWorld(seed=1, rocks=False), ScriptedWalker()
    while world.outcome is None:
        world.step(player.act(world))
    assert world.outcome == SUCCESS
    assert world.progress() == 1.0


def test_standing_still_under_rocks_loses_lives():
    world = PuppetWorld(seed=3)
    rest = world.robot.rest_controls()
    while world.outcome is None:
        world.step(rest)
    assert world.hits >= 2
    assert world.lives == MAX_LIVES - world.hits
    if world.lives == 0:
        assert world.outcome == OUT_OF_LIVES


def test_rock_dropped_on_head_costs_exactly_one_life():
    world = PuppetWorld(seed=1, rocks=False)
    rest = world.robot.rest_controls()
    world.rocks_enabled = True
    world.next_rock_step = 10**9                          # không tự sinh đá, chỉ có viên mình thả
    rock = Rock(x=world.robot.parts["dau"].body.position.x, fall_step=0)
    world.rocks.append(rock)
    run(world, rest, 40)
    assert rock.has_hit
    assert world.lives == MAX_LIVES - 1


def test_rocks_are_announced_before_they_fall():
    world = PuppetWorld(seed=2)
    rest = world.robot.rest_controls()
    while not world.rocks:
        world.step(rest)
    rock = world.rocks[0]
    assert rock.body is None                               # mới cảnh báo, chưa rơi
    assert world.observation()[OBS_NAMES.index("da_co")] == 1.0


def test_same_seed_gives_same_game():
    def final_state(seed):
        world, player = PuppetWorld(seed=seed), ScriptedWalker()
        while world.outcome is None:
            world.step(player.act(world))
        return world.outcome, world.steps, world.hits

    assert final_state(7) == final_state(7)


def test_observation_matches_names_and_is_finite():
    world = PuppetWorld(seed=1)
    values = world.observation()
    assert len(values) == len(OBS_NAMES)
    assert all(math.isfinite(v) for v in values)


# ---------------------------------------------------------------------------
# Bàn tay / chuột -> 5 điểm điều khiển
# ---------------------------------------------------------------------------

def test_hand_mapper_calibrated_rest_hand_gives_rest_controls():
    world = PuppetWorld(seed=1, rocks=False)
    rest = world.robot.rest_controls()
    mapper = HandMapper(offsets_from_center(rest), rest[2][1])
    hand = make_hand(extended={"index": True, "middle": True, "ring": True, "pinky": True})
    mapper.calibrate(hand)
    points = mapper.points(hand)
    bar_x = bar_position(hand)[0]
    for (x, y), (rx, ry) in zip(points, rest, strict=True):
        assert y == pytest.approx(ry)                      # độ cao đúng như lúc robot đứng yên
        assert x - bar_x == pytest.approx(rx - rest[2][0])  # dáng ngang đúng như lúc robot đứng yên


def test_raising_a_finger_pulls_only_that_string_up():
    world = PuppetWorld(seed=1, rocks=False)
    rest = world.robot.rest_controls()
    mapper = HandMapper(offsets_from_center(rest), rest[2][1])
    relaxed = make_hand(extended={"index": True, "middle": True, "ring": True, "pinky": True})
    mapper.calibrate(relaxed)
    before = mapper.points(relaxed)
    curled_index = make_hand(extended={"middle": True, "ring": True, "pinky": True})
    after = mapper.points(curled_index)
    assert after[1][1] < before[1][1] - 20                # gập ngón trỏ: điểm của dây gối trái hạ xuống
    for i in (0, 2, 3, 4):
        assert after[i] == pytest.approx(before[i])


def test_moving_the_hand_right_moves_the_bar_right():
    hand = make_hand(extended={"middle": True})
    moved = [type(p)(p.x + 0.2, p.y) for p in hand]
    assert bar_position(moved)[0] > bar_position(hand)[0] + 100


def test_smoother_moves_part_of_the_way():
    smoother = Smoother(alpha=0.5)
    smoother.update([(0.0, 0.0)] * 5)
    assert smoother.update([(10.0, 20.0)] * 5)[0] == (5.0, 10.0)


def test_mouse_points_pull_only_pressed_strings():
    offsets = [(-40, 0), (-20, 0), (0, 0), (20, 0), (40, 0)]
    points = mouse_points((300, 200), offsets, [False, False, True, False, False], pull=70)
    assert points[2] == (300, 270)
    assert points[0] == (260, 200)


# ---------------------------------------------------------------------------
# Ghi episode kiểu LeRobot
# ---------------------------------------------------------------------------

def test_action_encoding_round_trip():
    points = [(100.0, 300.0), (200.0, 310.0), (300.0, 320.0), (400.0, 330.0), (500.0, 340.0)]
    values = encode_action(points)
    assert len(values) == len(ACTION_NAMES) == 10
    assert all(0 <= v <= 1 for v in values)
    for decoded, original in zip(decode_action(values), points, strict=True):
        assert decoded == pytest.approx(original)


def test_save_and_load_episodes(tmp_path):
    world, player = PuppetWorld(seed=1, rocks=False), ScriptedWalker()
    episode = PuppetEpisode(seed=1, source="code", assist=1.0)
    for _ in range(20):
        points = player.act(world)
        record_step(episode, world, points)
        world.step(points)
    finish_episode(episode, world)
    save_episode(tmp_path, episode)
    save_episode(tmp_path, episode)
    loaded = load_episodes(tmp_path)
    assert len(loaded) == 2
    assert loaded[1].length == 20
    assert loaded[0].observations[5] == pytest.approx(episode.observations[5])
    assert loaded[0].actions[5] == pytest.approx(episode.actions[5])


# ---------------------------------------------------------------------------
# Vẽ (không cần cửa sổ thật)
# ---------------------------------------------------------------------------

def test_renderer_draws_every_state_without_error():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    from src.puppet.visuals import HEIGHT, WIDTH, PuppetRenderer, ViewInfo

    pygame.init()
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer = PuppetRenderer(surface)
    world, player = PuppetWorld(seed=3), ScriptedWalker()
    for mode in ("chuot", "tay", "code"):
        renderer.draw(world, ViewInfo(mode=mode, countdown=2))
    while world.outcome is None:
        world.step(player.act(world))
        renderer.draw(world, ViewInfo(mode="code", recording=True, runs=1))
    renderer.draw(world, ViewInfo(mode="code"))
    assert surface.get_at((WIDTH // 2, HEIGHT // 2)) is not None


def test_robot_art_files_exist_and_joint_marks_make_sense():
    from src.puppet.robot_art import ART_DIR, LIMBS

    for name in ("than.png", "dau.png"):
        assert (ART_DIR / name).exists()
    for art in LIMBS.values():
        assert (ART_DIR / art.file).exists()
        assert 0 <= art.top < art.bottom <= 1
        assert art.length > 0
