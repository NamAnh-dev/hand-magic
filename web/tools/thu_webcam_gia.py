"""Tự kiểm tra app bằng "webcam giả": trình duyệt Edge phát một video bàn tay thật thay cho webcam.

App chạy y như khi người dùng thật dùng: mở camera, MediaPipe nhận tay, tính độ gập ngón, giật dây robot.
Công cụ ghi lại số đo (thời gian nhận tay, khung/giây, độ rung đầu dây, độ gập ngón) và quay GIF để xem.

Chuẩn bị video (định dạng y4m cho webcam giả của Chrome / Edge):
    ffmpeg -i tay.mp4 -vf scale=1280:720,fps=30 -pix_fmt yuv420p tay.y4m
Chạy server:  python web/tools/chay_web.py
Rồi:          python web/tools/thu_webcam_gia.py --video duong_dan/tay.y4m --out reports/thu_webcam
"""

import argparse
import json
import math
import statistics
import sys
import time
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright


def jitter(track):
    """Độ rung: trung bình độ lớn "gia tốc" (sai phân bậc hai) của một điểm qua các khung liên tiếp, điểm ảnh.

    Tay đi đều thì gia tốc gần 0; điểm rung qua lại thì gia tốc lớn.
    """
    values = []
    for a, b, c in zip(track, track[1:], track[2:], strict=False):
        if a is None or b is None or c is None:
            continue
        values.append(math.hypot(a[0] - 2 * b[0] + c[0], a[1] - 2 * b[1] + c[1]))
    return statistics.mean(values) if values else float("nan")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True, help="file .y4m dùng làm webcam giả")
    parser.add_argument("--url", default="http://127.0.0.1:8506/")
    parser.add_argument("--seconds", type=float, default=10.0, help="số giây đo (không chụp màn hình)")
    parser.add_argument("--out", default="reports/thu_webcam")
    parser.add_argument("--headless", action="store_true", help="chạy ẩn (không dùng card đồ hoạ thật)")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="msedge",
            headless=args.headless,
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",  # trình duyệt thử nghiệm tự cho phép camera
                f"--use-file-for-fake-video-capture={Path(args.video).resolve()}",
            ],
        )
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(args.url)
        page.wait_for_function("window.app && window.app.ready", timeout=120000)
        mode = page.evaluate("app.getHand().mode + ' / ' + app.getHand().engine")
        print("chế độ:", mode)
        page.keyboard.press("KeyP")  # bật bảng đo

        # Giai đoạn 1: chỉ đo, không chụp màn hình (chụp màn hình chiếm card đồ hoạ, làm sai số đo).
        # App tự ghi số liệu từng khung vào app.debugLog; bộ đo hiệu năng được làm mới trước khi đo.
        page.wait_for_timeout(2000)  # bỏ qua lúc khởi động
        page.evaluate("app.debugLog = []; app.perf.samples = {}; app.perf.size = 2000")
        page.wait_for_timeout(int(args.seconds * 1000))
        samples = page.evaluate("app.debugLog")
        perf = {k: page.evaluate(f"app.perf.stats('{k}')") for k in ("frame", "detect", "step")}

        # Giai đoạn 2: chụp ảnh thưa để làm GIF xem lại
        start = time.time()
        while time.time() - start < 6:
            frames.append(Image.open(BytesIO(page.screenshot(type="jpeg", quality=80))).convert("RGB"))
            page.wait_for_timeout(150)
        browser.close()

    present = [s for s in samples if s["present"]]

    def finger_range(fn):
        return [round(fn(s["curls"][f] for s in present), 2) for f in range(5)] if present else None

    def count(items, key):
        return {k: sum(1 for s in items if s[key] == k) for k in {s[key] for s in items}}

    tip_tracks = [[s["tips"][f] if s["tips"] else None for s in samples] for f in range(5)]
    report = {
        "che_do": mode,
        "so_mau": len(samples),
        "ti_le_thay_tay": round(len(present) / max(1, len(samples)), 3),
        "hieu_nang_ms": perf,
        "do_rung_dau_day_px": [round(jitter(track), 2) for track in tip_tracks],
        "do_gap_ngon": {"nho_nhat": finger_range(min), "lon_nhat": finger_range(max)},
        "hinh_dang_tay": count(present, "shape"),
        "trang_thai_robot": count(samples, "state"),
    }
    (out / "so_lieu.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "mau.json").write_text(json.dumps(samples, ensure_ascii=False), encoding="utf-8")
    small = [f.resize((640, 360)) for f in frames]
    small[0].save(out / "thu_webcam.gif", save_all=True, append_images=small[1:], duration=200, loop=0)
    sheet = Image.new("RGB", (480 * 4, 270 * math.ceil(len(frames[::5]) / 4)))
    for k, f in enumerate(frames[::5]):
        sheet.paste(f.resize((480, 270)), ((k % 4) * 480, (k // 4) * 270))
    sheet.save(out / "moi_giay.png")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
