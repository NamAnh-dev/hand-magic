"""Quay GIF robot 3D bằng trình duyệt không giao diện (Playwright).

Trang được mở ở chế độ ?quay=1&mode=chuot: không tự chạy, mỗi khung mình gọi app.step(1/24)
rồi chụp, nên GIF đều và lần nào quay cũng giống nhau. Chuột giả làm bàn tay theo kịch bản bên dưới.

Cần chạy server trước:  python -m http.server 8506 --directory web
Rồi:                    python web/tools/quay_gif.py --out reports/robot_3d.gif
"""

import argparse
import math
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

FPS = 24
GIF_EVERY = 2  # GIF lấy 1 khung trong 2 (12 khung / giây) cho nhẹ
WIDTH, HEIGHT = 1280, 720


def smooth(a, b, u):
    """Đi từ a tới b, nhanh dần rồi chậm dần (u từ 0 tới 1)."""
    u = max(0.0, min(1.0, u))
    u = u * u * (3 - 2 * u)
    return a + (b - a) * u


def hand_at(t):
    """Vị trí chuột (tỉ lệ màn hình) và có đang giữ chuột (nắm tay) hay không, tại giây t.

    Tay để bên phải robot như video mẫu, dây chéo xuống.
    """
    x = 0.43
    if 1.2 <= t < 3.6:
        x = smooth(0.43, 0.62, (t - 1.2) / 1.2)  # kéo tay sang phải: robot đi rồi chạy theo
    elif t >= 3.6:
        x = 0.62
    y = 0.28
    # Hất tay lên lúc 4,2 giây (thử bộ nhận "hất tay" thật, không gọi thẳng lệnh nhảy)
    if 4.2 <= t < 4.32:
        y = smooth(0.28, 0.12, (t - 4.2) / 0.12)
    elif 4.32 <= t < 4.8:
        y = smooth(0.12, 0.28, (t - 4.32) / 0.45)
    # Nắm tay (giữ chuột) từ 13,2 tới 15,4 giây: dây nhấc robot lên, tay đưa lên chậm và lắc nhẹ
    down = 13.2 <= t < 15.4
    if down:
        y = 0.28 - 0.05 * smooth(0, 1, (t - 13.2) / 0.6) + 0.015 * math.sin(t * 5)
    return x, y, down


# Động tác gọi thẳng (chuột không làm được hình chữ V hay một ngón). Cách nhau đủ để động tác trước diễn xong.
EVENTS = [(6.6, "lon"), (8.6, "xoay"), (12.1, "dam"), (15.9, "like")]
DURATION = 19.0


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # để in được tiếng Việt trên Windows
    parser = argparse.ArgumentParser(description="Quay GIF robot 3D")
    parser.add_argument("--url", default="http://127.0.0.1:8506/?quay=1&mode=chuot")
    parser.add_argument("--out", default="reports/robot_3d.gif")
    parser.add_argument("--sheet", default=None, help="lưu thêm ảnh ghép nhiều khung để xem nhanh")
    parser.add_argument("--scale", type=float, default=0.45, help="thu nhỏ GIF")
    args = parser.parse_args()

    frames = []
    with sync_playwright() as p:
        # Dùng Edge / Chrome có sẵn trên máy, khỏi tải trình duyệt riêng cho Playwright.
        browser = p.chromium.launch(channel="msedge", args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.on("console", lambda m: print("console:", m.text) if m.type == "error" else None)
        page.goto(args.url)
        page.wait_for_function("window.app && window.app.ready", timeout=60000)
        page.evaluate("document.fonts.ready")

        done = set()
        total = int(DURATION * FPS)
        for i in range(total):
            t = i / FPS
            x, y, down = hand_at(t)
            page.evaluate(
                "([x, y, down]) => { const h = app.getHand();"
                " h.pos = {x: x * innerWidth, y: y * innerHeight}; h.down = down; }",
                [x, y, down],
            )
            for when, name in EVENTS:
                if t >= when and when not in done:
                    page.evaluate(f"app.robot.play('{name}')")
                    done.add(when)
            page.evaluate(f"app.step({1 / FPS})")
            shot = page.screenshot(type="png")
            frames.append(Image.open(BytesIO(shot)).convert("RGB"))
            if i % FPS == 0:
                print(f"{t:4.1f}s / {DURATION}s")
        browser.close()

    size = (int(WIDTH * args.scale), int(HEIGHT * args.scale))
    small = [f.resize(size, Image.LANCZOS) for f in frames[::GIF_EVERY]]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    frame_ms = int(1000 * GIF_EVERY / FPS)
    small[0].save(out, save_all=True, append_images=small[1:], duration=frame_ms, loop=0, optimize=True)
    print("đã lưu", out, f"({out.stat().st_size / 1e6:.1f} MB, {len(small)} khung)")

    if args.sheet:
        # Ảnh ghép: 6 khung mỗi giây, mỗi hàng 6 khung (= 1 giây)
        picked = frames[:: FPS // 6]
        tw, th = 320, 180
        cols = 6
        rows = math.ceil(len(picked) / cols)
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for k, f in enumerate(picked):
            sheet.paste(f.resize((tw, th)), ((k % cols) * tw, (k // cols) * th))
        sheet.save(args.sheet)
        print("đã lưu", args.sheet)


if __name__ == "__main__":
    main()
