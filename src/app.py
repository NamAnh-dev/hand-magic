"""Hand Magic: điều khiển hạt sáng bằng cử chỉ tay qua webcam.

Chạy (từ thư mục hand-magic):
    python -m src.app                         # chơi
    python -m src.app --participant nguoi_02  # đặt mã người thử cho chế độ đo

Phím tắt trong cửa sổ:
    t  bắt đầu đo độ chính xác (4 cử chỉ x 3 giây, dùng MỘT tay)
    q  thoát (hoặc bấm nút X của cửa sổ)

Luồng chạy mỗi khung hình:
    1. Đọc ảnh từ webcam, lật ngang như soi gương           (main)
    2. MediaPipe tìm 21 điểm của mỗi bàn tay                 (tracker.py)
    3. Phân loại cử chỉ, tạo hiệu ứng, ghi kết quả đo         (process_frame)
    4. Hiện khung hình, đọc phím bấm                          (main)

Bước 3 nằm riêng trong process_frame và không đụng tới webcam, nên test được bằng tay giả.
"""

import argparse
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from src.evaluation import MeasureSession, save_records, summarize
from src.gestures import GESTURE_LABELS, INDEX_TIP, MIDDLE_BASE, THUMB_TIP, WRIST, classify_gesture
from src.particles import CYAN, PINK, YELLOW, ParticleSystem
from src.tracker import HandTracker

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
WINDOW = "Hand Magic (t: do do chinh xac, q: thoat)"
DIM = 0.6   # làm tối video còn 60% để hạt sáng nổi bật


@dataclass
class AppState:
    """Những gì cần nhớ giữa các khung hình."""

    particles: ParticleSystem = field(default_factory=ParticleSystem)
    previous_gestures: list[str] = field(default_factory=list)
    session: MeasureSession | None = None


# ---------------------------------------------------------------------------
# Vẽ
# ---------------------------------------------------------------------------

def to_pixels(point, frame) -> tuple[int, int]:
    """Đổi toạ độ MediaPipe (0..1) sang pixel trên khung hình."""
    height, width = frame.shape[:2]
    return int(point.x * width), int(point.y * height)


def draw_hand_points(frame, landmarks) -> None:
    """Vẽ 21 chấm trắng nhỏ để thấy máy đang "nhìn" tay ở đâu."""
    for point in landmarks:
        cv2.circle(frame, to_pixels(point, frame), 3, (255, 255, 255), thickness=-1)


def draw_text(frame, text, position, scale=0.7) -> None:
    """Viết chữ có viền đen để dễ đọc trên mọi nền."""
    cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4)
    cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2)


# ---------------------------------------------------------------------------
# Xử lý một khung hình
# ---------------------------------------------------------------------------

def apply_effect(particles, gesture, previous_gesture, landmarks, frame) -> None:
    """Mỗi cử chỉ một hiệu ứng."""
    palm = to_pixels(landmarks[MIDDLE_BASE], frame)
    index_tip = to_pixels(landmarks[INDEX_TIP], frame)
    thumb_tip = to_pixels(landmarks[THUMB_TIP], frame)

    if gesture == "open":
        particles.emit(*palm, count=6, color=CYAN)            # xoè tay: phun hạt xanh
    elif gesture == "point":
        particles.emit(*index_tip, count=4, color=YELLOW)     # chỉ tay: vẽ vệt vàng
    elif gesture == "pinch":
        middle = ((index_tip[0] + thumb_tip[0]) / 2, (index_tip[1] + thumb_tip[1]) / 2)
        particles.attract(*middle)                            # chụm tay: hút hạt lại
        particles.emit(*middle, count=1, color=PINK)
    elif gesture == "fist" and previous_gesture != "fist":
        particles.explode(*to_pixels(landmarks[WRIST], frame))  # vừa nắm tay: nổ tung (1 lần)


def process_frame(frame: np.ndarray, hands: list, latency_ms: float, state: AppState,
                  now: float) -> tuple[np.ndarray, str]:
    """Cử chỉ -> hiệu ứng -> vẽ -> ghi kết quả đo. Trả về (khung hình đã vẽ, cử chỉ chính)."""
    gestures = [classify_gesture(hand) for hand in hands]
    for i, hand in enumerate(hands):
        previous = state.previous_gestures[i] if i < len(state.previous_gestures) else "none"
        apply_effect(state.particles, gestures[i], previous, hand, frame)
    state.previous_gestures = gestures

    output = (frame * DIM).astype(np.uint8)
    state.particles.update()
    output = state.particles.draw(output)
    for hand in hands:
        draw_hand_points(output, hand)

    # Chế độ đo: dùng cử chỉ của bàn tay đầu tiên; không thấy tay thì ghi "none" (tính là sai)
    main_gesture = gestures[0] if gestures else "none"
    if state.session is not None:
        prompt = state.session.update(now, main_gesture, latency_ms)
        if prompt:
            draw_text(output, prompt, (20, 80), scale=0.9)
        else:
            finish_session(state.session)
            state.session = None

    return output, main_gesture


def finish_session(session: MeasureSession) -> None:
    """Lưu kết quả đo và in tóm tắt ra màn hình console."""
    path = save_records(session.records, RESULTS_DIR, session.participant)
    print(f"\nĐã lưu kết quả vào {path}")
    print(summarize(pd.DataFrame(session.records)).to_string())


# ---------------------------------------------------------------------------
# Vòng lặp chính
# ---------------------------------------------------------------------------

def window_closed() -> bool:
    """Người dùng bấm nút X của cửa sổ chưa? (nếu không kiểm tra, vòng lặp chạy mãi)"""
    return cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1


def main():
    parser = argparse.ArgumentParser(description="Hand Magic")
    parser.add_argument("--participant", default="nguoi_01", help="mã ẩn danh của người thử")
    parser.add_argument("--camera", type=int, default=0, help="số thứ tự webcam")
    args = parser.parse_args()

    camera = cv2.VideoCapture(args.camera)
    if not camera.isOpened():
        print("Không mở được webcam. Thử --camera 1, hoặc kiểm tra quyền dùng camera của Windows.")
        return

    tracker = HandTracker()
    state = AppState()
    fps, frame_count, fps_timer = 0.0, 0, time.monotonic()

    while True:
        ok, frame = camera.read()
        if not ok:
            print("Mất tín hiệu webcam.")
            break
        frame = cv2.flip(frame, 1)   # lật ngang như soi gương

        start = time.perf_counter()
        hands = tracker.detect(frame)
        latency_ms = (time.perf_counter() - start) * 1000

        output, main_gesture = process_frame(frame, hands, latency_ms, state, time.monotonic())

        # FPS: đếm số khung hình, cứ nửa giây tính lại một lần
        frame_count += 1
        if time.monotonic() - fps_timer >= 0.5:
            fps = frame_count / (time.monotonic() - fps_timer)
            frame_count, fps_timer = 0, time.monotonic()
        label = GESTURE_LABELS[main_gesture] if hands else "Khong thay tay"
        draw_text(output, f"{label} | FPS {fps:.0f} | Do tre {latency_ms:.0f} ms", (20, 35))

        cv2.imshow(WINDOW, output)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or window_closed():
            break
        if key == ord("t") and state.session is None:
            state.session = MeasureSession(args.participant, start_time=time.monotonic())

    if state.session is not None:
        print("Buổi đo chưa xong nên không lưu (thiếu cử chỉ sẽ làm kết quả bị lệch).")
    camera.release()
    tracker.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
