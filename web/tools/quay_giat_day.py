"""Quay GIF ngắn: robot bị giật dây trực tiếp (gập từng ngón → chi tương ứng bị kéo lên).

Lúc quay không có webcam nên độ gập ngón được giả lập theo kịch bản bên dưới (app.curls).
Cần chạy server trước: python web/tools/chay_web.py
Rồi: python web/tools/quay_giat_day.py --out reports/giat_day.gif
"""

import argparse
import math
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

FPS = 20
WIDTH, HEIGHT = 1280, 720
DURATION = 9.0


def bump(t, start, end, ramp=0.35):
    """0 → 1 → 0: lên dần sau `start`, xuống dần trước `end`."""
    if t < start or t > end:
        return 0.0
    up = min(1.0, (t - start) / ramp)
    down = min(1.0, (end - t) / ramp)
    u = min(up, down)
    return u * u * (3 - 2 * u)


def curls_at(t):
    """Độ gập 5 ngón (cái, trỏ, giữa, áp út, út) theo thời gian."""
    thumb = bump(t, 0.8, 2.6)  # tay phải robot giơ lên
    pinky = bump(t, 1.6, 3.4)  # tay trái robot giơ lên
    index = bump(t, 3.6, 4.8)  # gối phải
    ring = bump(t, 4.4, 5.6)  # gối trái
    middle = bump(t, 6.0, 7.0)  # ngửa ngực
    allf = bump(t, 7.2, 8.6)  # gập cả 5 ngón: co người như bị giật bổng
    return [max(thumb, allf), max(index, allf), max(middle, allf), max(ring, allf), max(pinky, allf)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8506/?quay=1&mode=chuot")
    parser.add_argument("--out", default="reports/giat_day.gif")
    parser.add_argument("--scale", type=float, default=0.5)
    args = parser.parse_args()

    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(args.url)
        page.wait_for_function("window.app && window.app.ready", timeout=60000)
        for i in range(int(DURATION * FPS)):
            t = i / FPS
            # bàn tay giả lắc nhẹ cho dây sống động
            x = 0.45 + 0.02 * math.sin(t * 1.3)
            y = 0.30 + 0.015 * math.sin(t * 2.1)
            page.evaluate(
                "([x, y, c]) => { const h = app.getHand(); h.pos = {x: x * innerWidth, y: y * innerHeight};"
                " app.curls = c; }",
                [x, y, curls_at(t)],
            )
            page.evaluate(f"app.step({1 / FPS})")
            frames.append(Image.open(BytesIO(page.screenshot(type="png"))).convert("RGB"))
        browser.close()

    size = (int(WIDTH * args.scale), int(HEIGHT * args.scale))
    small = [f.resize(size, Image.LANCZOS) for f in frames]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    frame_ms = int(1000 / FPS)
    small[0].save(out, save_all=True, append_images=small[1:], duration=frame_ms, loop=0, optimize=True)
    # Ảnh ghép 1 khung mỗi giây để xem nhanh
    picked = frames[::FPS]
    sheet = Image.new("RGB", (320 * 3, 180 * math.ceil(len(picked) / 3)))
    for k, f in enumerate(picked):
        sheet.paste(f.resize((320, 180)), ((k % 3) * 320, (k // 3) * 180))
    sheet.save(out.with_name(out.stem + "_moi_giay.png"))
    print("đã lưu", out, f"({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
