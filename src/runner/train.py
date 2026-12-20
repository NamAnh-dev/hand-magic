"""Train AI từ một bộ dữ liệu làm mẫu đã ghi (của người thật hoặc người chơi code), rồi đo luôn.

Chạy (từ thư mục hand-magic):
    python -m src.runner.train --demos data/demos/tay_nguoi_01 --out models/ai_tay.pt
    python -m src.runner.game --control ai --model models/ai_tay.pt      # xem AI vừa học chơi

Chỉ lượt QUA MÀN mới được dùng để dạy (lượt hỏng bị bỏ), nhưng vẫn được đếm và in ra.
"""

import argparse
from pathlib import Path

from src.runner.episodes import load_episodes
from src.runner.experiment import evaluate_both
from src.runner.policy import PolicyPlayer, accuracy, episodes_to_arrays, save_policy, train_policy


def main():
    parser = argparse.ArgumentParser(description="Train AI bắt chước dữ liệu làm mẫu")
    parser.add_argument("--demos", required=True, help="thư mục bộ dữ liệu, ví dụ data/demos/tay_nguoi_01")
    parser.add_argument("--out", default="models/ai_moi.pt", help="nơi lưu model")
    parser.add_argument("--n-test", type=int, default=100, help="số màn dùng để đo mỗi kiểu")
    args = parser.parse_args()

    episodes = load_episodes(Path(args.demos))
    good = [ep for ep in episodes if ep.success]
    print(f"{len(episodes)} lượt, {len(good)} lượt qua màn được dùng để dạy.")
    if not good:
        raise SystemExit("Chưa có lượt nào qua màn, chưa dạy được.")

    x, y = episodes_to_arrays(good)
    model = train_policy(x, y)
    save_policy(model, Path(args.out))
    print(f"Độ chính xác trên dữ liệu mẫu: {accuracy(model, x, y):.1%} "
          "(con số này dễ gây ảo tưởng, xem README)")

    result = evaluate_both(lambda seed: PolicyPlayer(model), args.n_test)
    print(f"Qua màn thường: {result['thuong_qua_man']:.0%}, qua màn lạ: {result['la_qua_man']:.0%}")
    print(f"Đã lưu model vào {args.out}")


if __name__ == "__main__":
    main()
