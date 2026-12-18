"""Test cho src/particles.py và src/evaluation.py."""

import numpy as np
import pandas as pd
import pytest

from src.evaluation import (
    PREP_SECONDS,
    RECORD_SECONDS,
    MeasureSession,
    accuracy_by_person,
    confusion_matrix,
    load_all_results,
    save_records,
    summarize,
)
from src.particles import CYAN, MAX_PARTICLES, Particle, ParticleSystem

# --- Hạt sáng --------------------------------------------------------------

def test_emit_adds_particles():
    system = ParticleSystem(seed=0)
    system.emit(100, 100, count=10, color=CYAN)
    assert len(system.particles) == 10


def test_particle_limit():
    system = ParticleSystem(seed=0)
    system.emit(0, 0, count=MAX_PARTICLES + 100, color=CYAN)
    assert len(system.particles) == MAX_PARTICLES


def test_particles_fade_and_disappear():
    system = ParticleSystem(seed=0)
    system.emit(0, 0, count=5, color=CYAN)
    for _ in range(100):          # 100 x 0.015 > 1
        system.update()
    assert system.particles == []


def test_attract_and_explode():
    system = ParticleSystem()
    system.particles = [Particle(0, 0, 0, 0, CYAN)]
    system.attract(100, 0)
    system.update()
    assert system.particles[0].x > 0      # bị hút về phía x = 100

    system.particles = [Particle(0, 0, 0, 0, CYAN)]
    system.explode(100, 0)
    system.update()
    assert system.particles[0].x < 0      # bị đẩy ra xa


def test_draw_keeps_frame_shape_and_adds_light():
    system = ParticleSystem(seed=0)
    system.emit(50, 50, count=20, color=CYAN)
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    out = system.draw(frame)
    assert out.shape == frame.shape
    assert out.sum() > 0                  # có điểm sáng được vẽ lên


# --- Buổi đo ---------------------------------------------------------------

def test_session_prep_is_not_recorded_then_recording_starts():
    session = MeasureSession("p01", start_time=0.0)
    assert session.update(0.5, "open", 20).startswith("Chuan bi")
    assert session.records == []

    assert "dang ghi" in session.update(PREP_SECONDS + 0.1, "open", 20)
    assert session.records[0] == {"participant": "p01", "target": "open",
                                  "predicted": "open", "latency_ms": 20}


def test_session_moves_through_all_gestures_and_finishes():
    session = MeasureSession("p01", start_time=0.0)
    step = PREP_SECONDS + RECORD_SECONDS
    targets = []
    for i in range(4):
        session.update(i * step + PREP_SECONDS + 0.5, "none", 10)
        targets.append(session.records[-1]["target"])
    assert targets == ["open", "fist", "point", "pinch"]
    assert session.update(4 * step + 0.1, "none", 10) == ""
    assert session.is_finished(4 * step + 0.1)


# --- Tổng hợp kết quả ------------------------------------------------------

@pytest.fixture
def records():
    return pd.DataFrame([
        {"participant": "p01", "target": "open", "predicted": "open", "latency_ms": 20},
        {"participant": "p01", "target": "open", "predicted": "open", "latency_ms": 22},
        {"participant": "p02", "target": "fist", "predicted": "fist", "latency_ms": 25},
        {"participant": "p02", "target": "fist", "predicted": "none", "latency_ms": 30},
    ])


def test_summarize(records):
    table = summarize(records)
    assert table.loc["open", "accuracy"] == 1.0
    assert table.loc["fist", "accuracy"] == 0.5
    assert "point" not in table.index      # chưa đo thì không có dòng


def test_accuracy_by_person_and_confusion(records):
    assert accuracy_by_person(records).to_dict() == {"p01": 1.0, "p02": 0.5}
    assert confusion_matrix(records).loc["fist", "none"] == 1


def test_save_and_load_results(tmp_path, records):
    save_records(records[records.participant == "p01"].to_dict("records"), tmp_path, "p01")
    save_records(records[records.participant == "p02"].to_dict("records"), tmp_path, "p02")
    loaded = load_all_results(tmp_path)
    assert len(loaded) == 4
    assert set(loaded["participant"]) == {"p01", "p02"}


def test_load_from_empty_folder(tmp_path):
    assert load_all_results(tmp_path).empty


# --- Hiệu ứng trong app (không cần webcam) ---------------------------------

def test_apply_effect_for_each_gesture():
    from src.app import apply_effect
    from tests.conftest import ALL_FINGERS, make_hand

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    system = ParticleSystem(seed=0)

    apply_effect(system, "open", "none", make_hand(ALL_FINGERS), frame)
    assert len(system.particles) == 6          # xoè tay: phun 6 hạt

    before = len(system.particles)
    apply_effect(system, "fist", "fist", make_hand(), frame)
    assert len(system.particles) == before     # vẫn nắm tay: không nổ lại, không thêm hạt


# --- Các lỗi đã tìm thấy khi rà soát lại -------------------------------------

def test_participant_name_cannot_escape_results_folder(tmp_path):
    path = save_records([{"participant": "x"}], tmp_path, "../../hack")
    assert path.parent == tmp_path
    assert path.name == "______hack.csv"


def test_process_frame_with_fake_hands():
    from src.app import AppState, process_frame
    from tests.conftest import ALL_FINGERS, make_hand

    state = AppState(particles=ParticleSystem(seed=0))
    frame = np.full((480, 640, 3), 200, dtype=np.uint8)

    output, gesture = process_frame(frame, [make_hand(ALL_FINGERS)], 20.0, state, now=0.0)
    assert gesture == "open"
    assert output.shape == frame.shape and output.dtype == np.uint8
    assert len(state.particles.particles) == 6

    output, gesture = process_frame(frame, [], 20.0, state, now=0.1)
    assert gesture == "none"                      # không có tay


def test_process_frame_records_measurement_and_saves_at_the_end(tmp_path, monkeypatch):
    import src.app as app
    from src.evaluation import MeasureSession
    from tests.conftest import make_hand

    monkeypatch.setattr(app, "RESULTS_DIR", tmp_path)   # lưu vào thư mục tạm, không đụng results/ thật
    state = app.AppState(session=MeasureSession("p01", start_time=0.0))
    frame = np.zeros((100, 100, 3), dtype=np.uint8)

    app.process_frame(frame, [make_hand()], 15.0, state, now=PREP_SECONDS + 0.5)   # đang ghi "Xoe tay"
    assert state.session.records[-1]["predicted"] == "fist"

    app.process_frame(frame, [], 15.0, state, now=100.0)   # hết giờ -> lưu file, kết thúc buổi đo
    assert state.session is None
    assert (tmp_path / "p01.csv").exists()


def test_point_and_pinch_effects():
    from src.app import apply_effect
    from tests.conftest import ALL_FINGERS, make_hand

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    system = ParticleSystem(seed=0)
    apply_effect(system, "point", "none", make_hand({"index": True}), frame)
    assert len(system.particles) == 4             # chỉ tay: 4 hạt vàng ở đầu ngón trỏ
    apply_effect(system, "pinch", "none", make_hand(ALL_FINGERS, pinch=True), frame)
    assert len(system.particles) == 5             # chụm tay: hút hạt + thêm 1 hạt hồng


def test_report_prints_summary(tmp_path, monkeypatch, capsys):
    import src.report as report

    pd.DataFrame([{"participant": "p01", "target": "open", "predicted": "open", "latency_ms": 12}]) \
        .to_csv(tmp_path / "p01.csv", index=False)
    monkeypatch.setattr(report, "RESULTS_DIR", tmp_path)
    report.main()
    assert "1 người" in capsys.readouterr().out


def test_tracker_runs_on_blank_frame():
    from src.tracker import MODEL_PATH, HandTracker

    if not MODEL_PATH.exists():
        pytest.skip("Chưa có model MediaPipe (chạy app một lần để tự tải)")
    tracker = HandTracker()
    assert tracker.detect(np.zeros((240, 320, 3), dtype=np.uint8)) == []   # ảnh đen: không có tay
    tracker.close()
