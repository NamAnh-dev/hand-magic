"""Test cho src/gestures.py, dùng bàn tay giả trong conftest.py."""

import pytest

from src.gestures import classify_gesture, count_extended_fingers, hand_size, is_pinching
from tests.conftest import ALL_FINGERS, make_hand


def test_fake_hand_has_expected_size():
    assert hand_size(make_hand()) == pytest.approx(0.2)


def test_count_extended_fingers():
    assert count_extended_fingers(make_hand(ALL_FINGERS)) == 4
    assert count_extended_fingers(make_hand()) == 0
    assert count_extended_fingers(make_hand({"index": True, "middle": True})) == 2


@pytest.mark.parametrize("extended, pinch, expected", [
    (ALL_FINGERS, False, "open"),          # xoè cả bàn tay
    ({}, False, "fist"),                   # gập hết
    ({"index": True}, False, "point"),     # chỉ duỗi ngón trỏ
    ({"pinky": True}, False, "none"),      # chỉ duỗi ngón út: không phải cử chỉ nào
    (ALL_FINGERS, True, "pinch"),          # chụm được ưu tiên dù các ngón khác duỗi
])
def test_classify_gesture(extended, pinch, expected):
    assert classify_gesture(make_hand(extended, pinch)) == expected


@pytest.mark.parametrize("extended, pinch, expected", [
    (ALL_FINGERS, False, "open"),
    ({}, False, "fist"),
    (ALL_FINGERS, True, "pinch"),
])
def test_hand_far_from_camera_gives_same_result(extended, pinch, expected):
    # Tay nhỏ đi một nửa (ở xa camera) vẫn phải nhận đúng, nhờ chia cho hand_size
    assert classify_gesture(make_hand(extended, pinch, scale=0.5)) == expected


def test_pinch_detection():
    assert is_pinching(make_hand(pinch=True))
    assert not is_pinching(make_hand(ALL_FINGERS))


@pytest.mark.parametrize("bad_input", [None, [], make_hand()[:10]])
def test_invalid_input_gives_none(bad_input):
    assert classify_gesture(bad_input) == "none"
