"""Test robot rối dây (src/puppet): vật lý, dây, đá rơi, bàn tay -> 5 điểm, ghi episode, vẽ."""

import math
import os

import pytest

from src.puppet.controls import (
    GROUND_SCREEN_Y,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    ScriptedWalker,
    Smoother,
    camera_view,
    fingertips_on_screen,
    mouse_points,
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

def test_screen_constants_match_the_renderer():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    from src.puppet.visuals import GROUND_Y, HEIGHT, WIDTH

    assert (SCREEN_WIDTH, SCREEN_HEIGHT, GROUND_SCREEN_Y) == (WIDTH, HEIGHT, GROUND_Y)


def test_camera_view_covers_the_whole_screen():
    width, height, left, top = camera_view()
    assert left <= 0 and top <= 0
    assert left + width >= SCREEN_WIDTH and top + height >= SCREEN_HEIGHT
    assert width / height == pytest.approx(4 / 3, abs=0.01)


def test_fingertips_map_to_matching_screen_positions():
    hand = make_hand(extended={"index": True, "middle": True, "ring": True, "pinky": True})
    points = fingertips_on_screen(hand)
    width, height, left, top = camera_view()
    middle_tip = hand[12]
    assert points[2][0] == pytest.approx(middle_tip.x * width + left)
    assert points[2][1] == pytest.approx(GROUND_SCREEN_Y - (middle_tip.y * height + top))
    assert points[2][1] > points[0][1]                     # ngón giữa giơ cao hơn ngón cái
    xs = [p[0] for p in points]
    assert xs == sorted(xs)                                # trái sang phải: cái, trỏ, giữa, áp út, út


def test_rigging_to_far_fingers_then_robot_is_reeled_under_the_hand():
    world = PuppetWorld(seed=1, rocks=False)
    rest = world.robot.rest_controls()
    hand = [(x + 300, y + 60) for x, y in rest]            # tay ở xa bên phải, cao hơn
    world.rig_strings(hand)
    assert world.robot.controls[2].position.x == pytest.approx(hand[2][0])
    run(world, hand, 150)                                  # 5 giây
    torso_x = world.robot.parts["than"].body.position.x
    assert abs(torso_x - hand[2][0]) < 40                  # robot đã được kéo về dưới bàn tay
    for string, target in zip(world.robot.strings, world.robot.target_lengths, strict=True):
        assert string.max == pytest.approx(target)


def test_rigging_with_rest_shape_keeps_rest_lengths():
    world = PuppetWorld(seed=1, rocks=False)
    before = list(world.robot.target_lengths)
    world.rig_strings(world.robot.rest_controls())
    assert world.robot.target_lengths == pytest.approx(before, abs=0.5)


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


def test_free_mode_never_ends_and_has_no_rocks():
    world = PuppetWorld(seed=1, free=True)
    rest = world.robot.rest_controls()
    run(world, [(x + 800, y) for x, y in rest], 60 * 30)     # 60 giây, kéo robot qua cả chỗ cờ
    assert world.outcome is None
    assert world.rocks == []
