"""Chụp 3 kiểu vẻ ngoài của nhân vật ở vài tư thế rồi ghép thành một ảnh để so sánh.

Cần chạy server trước:  python -m http.server 8506 --directory web
Rồi:                    python web/tools/so_sanh_kieu.py --out reports/so_sanh_kieu.png [--mau anh_video.png]
"""

import argparse
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

KIEU = ["trang_cam", "xanh_dem", "den_cam", "hologram"]
TEN_KIEU = {
    "trang_cam": "1. Trang cam",
    "xanh_dem": "2. Xanh dem",
    "den_cam": "3. Den nham cam",
    "hologram": "4. Hologram",
}
# (động tác, giây trong clip, tên hiện trên ảnh)
TU_THE = [("dung", 1.0, "dung"), ("chay", 0.25, "chay"), ("lon_sau", 1.05, "lon sau")]
W, H = 480, 600


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8506/kieu.html")
    parser.add_argument("--out", default="reports/so_sanh_kieu.png")
    parser.add_argument("--mau", default=None, help="ảnh khung hình video mẫu để đặt ở hàng đầu")
    args = parser.parse_args()

    shots = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": W, "height": H})
        for kieu in KIEU:
            page.goto(f"{args.url}?kieu={kieu}")
            page.wait_for_function("window.ready === true", timeout=120000)
            for dong, t, _ in TU_THE:
                page.evaluate(f"show('{dong}', {t})")
                shots[(kieu, dong)] = Image.open(BytesIO(page.screenshot(type="png"))).convert("RGB")
            print("xong", kieu)
        browser.close()

    label_h = 34
    top = 0
    mau = None
    if args.mau:
        mau = Image.open(args.mau).convert("RGB")
        mau = mau.resize((int(mau.width * 360 / mau.height), 360))
        top = 360 + label_h
    sheet = Image.new("RGB", (W * len(TU_THE), top + (H + label_h) * len(KIEU)), (12, 12, 14))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arialbd.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    if mau:
        draw.text((10, 6), "Video mau (TikTok Aztharion)", fill=(255, 154, 60), font=font)
        sheet.paste(mau, (0, label_h))
    for r, kieu in enumerate(KIEU):
        y = top + r * (H + label_h)
        draw.text((10, y + 6), TEN_KIEU[kieu], fill=(255, 154, 60), font=font)
        for c, (dong, _, ten) in enumerate(TU_THE):
            sheet.paste(shots[(kieu, dong)], (c * W, y + label_h))
            draw.text((c * W + (260 if c == 0 else 10), y + 6), ten, fill=(200, 200, 200), font=font)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print("đã lưu", out, sheet.size)


if __name__ == "__main__":
    main()
