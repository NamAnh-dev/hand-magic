"""Test app web bằng AppTest của Streamlit (không cần trình duyệt).

Đặt số lần cập nhật và số màn đo nhỏ qua biến môi trường để test chạy nhanh;
số liệu thật không được kiểm tra ở đây.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP_FILE = str(ROOT / "app" / "streamlit_app.py")


@pytest.fixture
def app(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("HAND_MAGIC_UPDATES", "200")
    monkeypatch.setenv("HAND_MAGIC_EVAL_LEVELS", "2")
    at = AppTest.from_file(APP_FILE, default_timeout=300)
    at.run()
    assert not at.exception
    return at


def test_app_has_three_tabs(app):
    assert [tab.label for tab in app.tabs] == ["Tự dạy AI", "Kết quả đầy đủ", "Cách hoạt động"]


def test_teach_tab_shows_accuracy_and_pass_rates(app):
    labels = [metric.label for metric in app.metric]
    assert labels == ["Độ chính xác từng bước", "AI qua màn thường", "AI qua màn lạ", "Người làm mẫu tự qua"]


def test_changing_teacher_and_decision_does_not_crash(app):
    app.radio[0].set_value("chuan").run()
    assert not app.exception
    app.radio[1].set_value("nguong").run()
    assert not app.exception
    app.select_slider[0].set_value(1).run()
    assert not app.exception
