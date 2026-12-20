"""Cho người chơi bằng code làm mẫu và lưu thành bộ dữ liệu (định dạng giống khi người thật làm mẫu).

Chạy (từ thư mục hand-magic):
    python -m src.runner.make_demos --style giong_nguoi --count 50
    -> data/demos/code_giong_nguoi/
"""

import argparse
from pathlib import Path

from src.runner.episodes import DEMOS_DIR, save_episode
from src.runner.experiment import DEMO_STYLES, make_demos


def main():
    parser = argparse.ArgumentParser(description="Sinh dữ liệu làm mẫu bằng người chơi code")
    parser.add_argument("--style", default="giong_nguoi", choices=list(DEMO_STYLES))
    parser.add_argument("--count", type=int, default=50, help="số lượt qua màn cần có")
    parser.add_argument("--out", default=None, help="thư mục lưu (mặc định data/demos/code_<style>)")
    args = parser.parse_args()

    folder = Path(args.out) if args.out else DEMOS_DIR / f"code_{args.style}"
    if folder.exists():
        raise SystemExit(f"{folder} đã có dữ liệu. Xoá thư mục đó hoặc chọn --out khác.")
    demos, dropped = make_demos(args.style, args.count)
    for episode in demos:
        save_episode(folder, episode)
    print(f"Đã lưu {len(demos)} lượt vào {folder} (bỏ {dropped} lượt không qua màn).")


if __name__ == "__main__":
    main()
