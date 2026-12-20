"""Đo: cần bao nhiêu lượt làm mẫu để AI qua màn? Đổi vật cản thì sao? Người làm mẫu thiếu nhất quán thì sao?

Chạy (từ thư mục hand-magic, khoảng 30 phút trên CPU):
    python -m src.runner.experiment

Kết quả ghi vào reports/: các file CSV (số liệu thô) và ket_qua.md (bảng tóm tắt).

Mọi màn dùng để đo đều KHÁC các màn dùng để làm mẫu (seed khác nhau):
    màn làm mẫu    seed 1000+   (kiểu "thuong")
    màn kiểm định  seed 3000+   (đo độ chính xác "trên giấy")
    màn DAgger     seed 2000+
    màn đo         seed 5000+   (100 màn "thuong" và 100 màn "la")
"""

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from src.runner.demo_player import ScriptedPlayer, expert_action, jump_window
from src.runner.episodes import Episode, play_episode
from src.runner.level import make_level
from src.runner.policy import (
    PolicyPlayer,
    accuracy,
    dagger_round,
    episodes_to_arrays,
    play_many,
    save_policy,
    train_policy,
)
from src.runner.world import FELL, HIT_SPIKE, JUMP, RUN, SUCCESS, TIMEOUT

ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = ROOT / "reports"
MODELS_DIR = ROOT / "models"

# Ba kiểu người làm mẫu bằng code: độ lệch thời điểm nhảy so với giữa "cửa sổ an toàn"
DEMO_STYLES = {
    "chuan": 0.0,        # luôn nhảy đúng giữa cửa sổ, như robot
    "hoi_lech": 0.5,     # lệch tối đa nửa cửa sổ
    "giong_nguoi": 1.0,  # lúc sớm lúc muộn trong cả cửa sổ, như người thật
}
DEMO_SEED, VALID_SEED, DAGGER_SEED, TEST_SEED = 1000, 3000, 2000, 5000


class AlwaysRun:
    """Mốc so sánh ngớ ngẩn nhất: không bao giờ nhảy."""

    def act(self, world) -> int:
        return RUN


# ---------------------------------------------------------------------------
# Sinh dữ liệu mẫu và đo
# ---------------------------------------------------------------------------

def make_demos(style: str, count: int, first_seed: int = DEMO_SEED) -> tuple[list[Episode], int]:
    """Cho người chơi bằng code làm mẫu tới khi đủ `count` lượt QUA MÀN.

    Lượt hỏng bị bỏ (giống khi người thật làm mẫu: chỉ giữ lượt chơi tốt).
    Trả về (các lượt tốt, số lượt bị bỏ).
    """
    kept, dropped, seed = [], 0, first_seed
    while len(kept) < count:
        episode = play_episode(ScriptedPlayer(DEMO_STYLES[style], seed=seed), seed, "thuong", source="code")
        if episode.success:
            kept.append(episode)
        else:
            dropped += 1
        seed += 1
    return kept, dropped


def code_player(make_player):
    """Cách chơi các màn đo của người chơi bằng code: make_player(seed) tạo người chơi mới cho mỗi màn."""
    def play_levels(seeds, kind):
        return [play_episode(make_player(seed), seed, kind, source="code") for seed in seeds]
    return play_levels


def ai_player(model, sample: bool = False, seed: int = 0):
    """Cách chơi các màn đo của AI: chơi mọi màn cùng lúc cho nhanh (xem play_many)."""
    def play_levels(seeds, kind):
        return play_many(model, seeds, kind, sample=sample, seed=seed)
    return play_levels


def ai_threshold_player(model, jump_threshold: float):
    """Như ai_player, nhưng chọn hành động bằng ngưỡng nhảy thay vì argmax."""
    def play_levels(seeds, kind):
        return play_many(model, seeds, kind, jump_threshold=jump_threshold)
    return play_levels


def summarize(episodes: list[Episode]) -> dict:
    """% qua màn, % qua từng vật cản, và vì sao thua."""
    outcomes = [ep.outcome for ep in episodes]
    passed = sum(ep.obstacles_passed for ep in episodes)
    crashes = sum(outcome in (HIT_SPIKE, FELL) for outcome in outcomes)
    return {
        "qua_man": float(np.mean([o == SUCCESS for o in outcomes])),
        "qua_tung_vat_can": passed / (passed + crashes) if passed + crashes else 0.0,
        "cham_gai": outcomes.count(HIT_SPIKE),
        "roi_ho": outcomes.count(FELL),
        "het_gio": outcomes.count(TIMEOUT),
    }


def evaluate_kinds(play_levels, n_test: int, kinds: tuple[str, ...]) -> dict:
    """Chơi n màn đo chưa thấy bao giờ của từng kiểu màn. Gộp vào một dict, tên cột có tiền tố là kiểu màn."""
    seeds = list(range(TEST_SEED, TEST_SEED + n_test))
    row = {}
    for kind in kinds:
        for key, value in summarize(play_levels(seeds, kind)).items():
            row[f"{kind}_{key}"] = value
    return row


def evaluate_both(play_levels, n_test: int) -> dict:
    """Đo trên màn thường và màn lạ."""
    return evaluate_kinds(play_levels, n_test, ("thuong", "la"))


# ---------------------------------------------------------------------------
# Các thí nghiệm
# ---------------------------------------------------------------------------

def experiment_demo_count(n_demos: list[int], train_seeds: list[int], n_test: int, updates: int,
                          styles: list[str]) -> pd.DataFrame:
    """Thí nghiệm chính: số lượt làm mẫu x kiểu người làm mẫu x cách chọn hành động."""
    rows = []
    for style in styles:
        demos, dropped = make_demos(style, max(n_demos))
        valid, _ = make_demos(style, 20, first_seed=VALID_SEED)
        x_valid, y_valid = episodes_to_arrays(valid)
        for n in n_demos:
            x, y = episodes_to_arrays(demos[:n])
            for seed in train_seeds:
                model = train_policy(x, y, updates=updates, seed=seed)
                decodes = ["argmax", "boc_tham"] if style == "giong_nguoi" else ["argmax"]
                for decode in decodes:
                    sample = decode == "boc_tham"
                    row = {"kieu_mau": style, "so_luot_mau": n, "seed": seed, "chon_hanh_dong": decode,
                           "so_buoc_mau": len(y), "luot_mau_bi_bo": dropped,
                           "do_chinh_xac_train": accuracy(model, x, y),
                           "do_chinh_xac_kiem_dinh": accuracy(model, x_valid, y_valid)}
                    row.update(evaluate_both(ai_player(model, sample, seed), n_test))
                    rows.append(row)
                    print(f"  {style:12s} n={n:3d} seed={seed} {decode:8s} "
                          f"thuong={row['thuong_qua_man']:.0%} la={row['la_qua_man']:.0%}", flush=True)
    return pd.DataFrame(rows)


def experiment_baselines(n_test: int, styles: list[str]) -> pd.DataFrame:
    """Mốc so sánh: chính người làm mẫu bằng code, và 'luôn chạy không nhảy'."""
    rows = []
    for style in styles:
        row = {"nguoi_choi": f"code_{style}"}
        row.update(evaluate_both(code_player(lambda s, st=style: ScriptedPlayer(DEMO_STYLES[st], seed=s)),
                                 n_test))
        rows.append(row)
    valid, _ = make_demos("chuan", 20, first_seed=VALID_SEED)
    _, y_valid = episodes_to_arrays(valid)
    row = {"nguoi_choi": "luon_chay", "do_chinh_xac_kiem_dinh": float(np.mean(y_valid == RUN))}
    row.update(evaluate_both(code_player(lambda s: AlwaysRun()), n_test))
    rows.append(row)
    return pd.DataFrame(rows)


def experiment_dagger(start_demos: int, rounds: int, per_round: int, train_seeds: list[int],
                      n_test: int, updates: int) -> pd.DataFrame:
    """Bắt đầu từ dữ liệu 'giống người', so hai cách thêm dữ liệu mỗi vòng:

    dagger:    AI tự chơi `per_round` màn, người chơi mẫu chuẩn chấm lại hành động
               ở đúng những tình huống AI gặp.
    them_mau:  thêm `per_round` lượt làm mẫu của người chơi chuẩn
               (tình huống do người mẫu gặp, không phải AI).
    Cùng số màn thêm vào, nên khác biệt (nếu có) là do dữ liệu nằm ở tình huống của ai.
    """
    rows = []
    human_like, _ = make_demos("giong_nguoi", start_demos)
    extra_clean, _ = make_demos("chuan", rounds * per_round, first_seed=DAGGER_SEED)
    for seed in train_seeds:
        for method in ("dagger", "them_mau"):
            x, y = episodes_to_arrays(human_like)
            model = train_policy(x, y, updates=updates, seed=seed)
            for round_index in range(rounds + 1):
                if round_index > 0:
                    if method == "dagger":
                        first = DAGGER_SEED + (round_index - 1) * per_round
                        new_x, new_y = dagger_round(model, list(range(first, first + per_round)))
                    else:
                        batch = extra_clean[(round_index - 1) * per_round: round_index * per_round]
                        new_x, new_y = episodes_to_arrays(batch)
                    x, y = np.concatenate([x, new_x]), np.concatenate([y, new_y])
                    model = train_policy(x, y, updates=updates, seed=seed)
                row = {"cach": method, "vong": round_index, "seed": seed, "so_buoc": len(y)}
                row.update(evaluate_both(ai_player(model), n_test))
                rows.append(row)
                print(f"  {method:8s} vong={round_index} seed={seed} thuong={row['thuong_qua_man']:.0%}",
                      flush=True)
    return pd.DataFrame(rows)


def experiment_new_obstacles(n_test: int, updates: int, train_seeds: list[int]) -> pd.DataFrame:
    """Màn lạ đổi 3 yếu tố cùng lúc. Ở đây đổi từng yếu tố một để biết AI thua vì yếu tố nào.

    Đo người chơi code (để chắc màn vẫn qua được) và vài AI tiêu biểu, đều học từ 50 lượt mẫu.
    """
    kinds = ("thuong", "gai_cao", "ho_rong", "sat_nhau", "la")
    rows = []
    for style in DEMO_STYLES:
        row = {"nguoi_choi": f"code_{style}", "seed": 0}
        row.update(evaluate_kinds(code_player(lambda s, st=style: ScriptedPlayer(DEMO_STYLES[st], seed=s)),
                                  n_test, kinds))
        rows.append(row)
    setups = [("chuan", 5, False), ("chuan", 50, False), ("hoi_lech", 50, False),
              ("giong_nguoi", 50, False), ("giong_nguoi", 50, True)]
    for style, n, sample in setups:
        demos, _ = make_demos(style, n)
        x, y = episodes_to_arrays(demos)
        for seed in train_seeds:
            model = train_policy(x, y, updates=updates, seed=seed)
            name = f"ai_{style}_{n}" + ("_boc_tham" if sample else "")
            row = {"nguoi_choi": name, "seed": seed}
            row.update(evaluate_kinds(ai_player(model, sample, seed), n_test, kinds))
            rows.append(row)
            print(f"  {name:28s} seed={seed} " + " ".join(f"{k}={row[f'{k}_qua_man']:.0%}" for k in kinds),
                  flush=True)
    return pd.DataFrame(rows)


class JumpTimer:
    """Bọc một người chơi: mỗi lần bật nhảy từ mặt đất, ghi lại nhảy sớm / đúng / muộn
    so với cửa sổ an toàn.
    """

    def __init__(self, player):
        self.player = player
        self.timing: list[str] = []

    def act(self, world) -> int:
        action = self.player.act(world)
        upcoming = world.upcoming_obstacles(1)
        if action == JUMP and world.on_ground() and upcoming:
            latest, earliest = jump_window(upcoming[0])
            distance = upcoming[0].x - world.front
            if distance > earliest:
                self.timing.append("som")
            elif distance < latest:
                self.timing.append("muon")
            else:
                self.timing.append("dung")
        return action


def experiment_jump_timing(n_test: int, updates: int, train_seeds: list[int]) -> pd.DataFrame:
    """AI thua vì nhảy sớm hay nhảy muộn?

    Đếm mọi lần bật nhảy trên màn đo (n_test màn thường + n_test màn lạ).
    """
    setups = [("chuan", False), ("hoi_lech", False), ("giong_nguoi", False), ("giong_nguoi", True)]
    rows = []
    for style, sample in setups:
        demos, _ = make_demos(style, 50)
        x, y = episodes_to_arrays(demos)
        for seed in train_seeds:
            model = train_policy(x, y, updates=updates, seed=seed)
            for kind in ("thuong", "la"):
                timers = [JumpTimer(PolicyPlayer(model, sample, level_seed))
                          for level_seed in range(TEST_SEED, TEST_SEED + n_test)]
                for timer, level_seed in zip(timers, range(TEST_SEED, TEST_SEED + n_test), strict=True):
                    play_episode(timer, level_seed, kind, source="ai")
                timing = [label for timer in timers for label in timer.timing]
                row = {"ai_hoc_tu": style, "chon_hanh_dong": "boc_tham" if sample else "argmax",
                       "seed": seed, "kieu_man": kind, "so_lan_nhay": len(timing)}
                for label in ("som", "dung", "muon"):
                    row[f"ti_le_{label}"] = timing.count(label) / len(timing) if timing else 0.0
                rows.append(row)
        print(f"  {style:12s} {'boc_tham' if sample else 'argmax'} xong", flush=True)
    return pd.DataFrame(rows)


class RelabelRecorder:
    """Người chơi code (có lệch) cầm lái; ở mỗi bước ghi thêm hành động người chơi chuẩn SẼ chọn."""

    def __init__(self, player):
        self.player = player
        self.expert_labels: list[int] = []

    def act(self, world) -> int:
        self.expert_labels.append(expert_action(world))
        return self.player.act(world)


def make_relabeled_demos(style: str, count: int, first_seed: int = DEMO_SEED) -> list[Episode]:
    """Đúng các lượt của make_demos (cùng màn, cùng tình huống), nhưng nhãn là của người chơi chuẩn."""
    kept, seed = [], first_seed
    while len(kept) < count:
        recorder = RelabelRecorder(ScriptedPlayer(DEMO_STYLES[style], seed=seed))
        episode = play_episode(recorder, seed, "thuong", source="code")
        if episode.success:
            episode.actions = recorder.expert_labels
            kept.append(episode)
        seed += 1
    return kept


def experiment_label_consistency(n_demos: list[int], train_seeds: list[int], n_test: int,
                                 updates: int) -> pd.DataFrame:
    """Kiểm chứng: AI kém vì nhãn thiếu nhất quán, hay vì thiếu tình huống?

    Giữ nguyên các tình huống người làm mẫu 'giong_nguoi' đã đi qua, chỉ thay nhãn bằng nhãn nhất quán.
    Nếu AI tốt lên hẳn thì thủ phạm là nhãn (hành vi đa phương thức), không phải độ phủ tình huống.
    """
    rows = []
    for n in n_demos:
        original, _ = make_demos("giong_nguoi", n)
        relabeled = make_relabeled_demos("giong_nguoi", n)
        for labels, demos in (("goc", original), ("nhat_quan", relabeled)):
            x, y = episodes_to_arrays(demos)
            for seed in train_seeds:
                model = train_policy(x, y, updates=updates, seed=seed)
                row = {"nhan": labels, "so_luot_mau": n, "seed": seed, "so_nhan_nhay": int((y == JUMP).sum())}
                row.update(evaluate_both(ai_player(model), n_test))
                rows.append(row)
                print(f"  nhãn {labels:9s} n={n:3d} seed={seed} thuong={row['thuong_qua_man']:.0%} "
                      f"la={row['la_qua_man']:.0%}", flush=True)
    return pd.DataFrame(rows)


THRESHOLDS = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]


def experiment_jump_threshold(n_test: int, updates: int, train_seeds: list[int]
                              ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Kiểm chứng: AI 'giong_nguoi' nhảy muộn có phải do cách chọn hành động (argmax)?

    Thay argmax bằng "nhảy khi xác suất nhảy >= ngưỡng". Ngưỡng được chọn trên các màn KIỂM ĐỊNH (seed 3000+),
    rồi mới đo trên màn đo (seed 5000+), để không chỉnh theo chính màn dùng để báo kết quả.
    Ghi thêm xác suất "đứng" trung bình: nó gần 0 thì argmax gần như là "nhảy khi xác suất nhảy > 50%".

    Trả về (bảng chính, đường cong). Đường cong = % qua màn ĐO ở từng ngưỡng: chỉ để phân tích xem AI có
    "biết" lúc cần nhảy hay không, KHÔNG dùng để chọn ngưỡng (chọn theo màn đo là gian lận).
    """
    demos, _ = make_demos("giong_nguoi", 50)
    x, y = episodes_to_arrays(demos)
    valid_seeds = list(range(VALID_SEED, VALID_SEED + n_test))
    rows, curve = [], []
    for seed in train_seeds:
        model = train_policy(x, y, updates=updates, seed=seed)
        for threshold in (0.1, 0.2, 0.3, 0.4, 0.5):
            point = {"seed": seed, "nguong": threshold}
            point.update(evaluate_both(ai_threshold_player(model, threshold), n_test))
            curve.append({k: point[k] for k in ("seed", "nguong", "thuong_qua_man", "la_qua_man")})
        valid_scores = {}
        for threshold in THRESHOLDS:
            episodes = play_many(model, valid_seeds, "thuong", jump_threshold=threshold)
            valid_scores[threshold] = summarize(episodes)["qua_man"]
        best = max(THRESHOLDS, key=lambda th: (valid_scores[th], th))    # hoà thì lấy ngưỡng cao (gần argmax)
        argmax_row = evaluate_both(ai_player(model), n_test)
        threshold_row = evaluate_both(ai_threshold_player(model, best), n_test)
        test_steps = play_many(model, list(range(TEST_SEED, TEST_SEED + n_test)), "thuong")
        obs = torch.tensor([o for ep in test_steps for o in ep.observations], dtype=torch.float32)
        with torch.no_grad():
            p_stand = torch.softmax(model(obs), dim=1)[:, 0]
        rows.append({
            "seed": seed, "nguong_chon": best, "kiem_dinh_qua_man": valid_scores[best],
            "kiem_dinh_argmax": summarize(play_many(model, valid_seeds, "thuong"))["qua_man"],
            "argmax_thuong": argmax_row["thuong_qua_man"], "argmax_la": argmax_row["la_qua_man"],
            "nguong_thuong": threshold_row["thuong_qua_man"], "nguong_la": threshold_row["la_qua_man"],
            "p_dung_trung_binh": float(p_stand.mean()),
            "ti_le_buoc_p_dung_tren_5pt": float((p_stand > 0.05).float().mean()),
        })
        print(f"  seed={seed} ngưỡng={best} thuong {argmax_row['thuong_qua_man']:.0%} -> "
              f"{threshold_row['thuong_qua_man']:.0%}, la {argmax_row['la_qua_man']:.0%} -> "
              f"{threshold_row['la_qua_man']:.0%}", flush=True)
    return pd.DataFrame(rows), pd.DataFrame(curve)


def compounding_check(models_table: pd.DataFrame, n_test: int) -> pd.DataFrame:
    """Lỗi tích luỹ: nếu qua mỗi vật cản với xác suất p, màn có k vật cản chỉ qua được với xác suất p^k.

    So % qua màn đo thật với p^k dự đoán (k = số vật cản của từng màn đo).
    """
    counts = [len(make_level(seed, "thuong").obstacles) for seed in range(TEST_SEED, TEST_SEED + n_test)]
    table = models_table.groupby(["kieu_mau", "chon_hanh_dong", "so_luot_mau"], as_index=False)[
        ["thuong_qua_tung_vat_can", "thuong_qua_man"]].mean()
    table["du_doan_p_mu_k"] = [float(np.mean([p**k for k in counts]))
                               for p in table["thuong_qua_tung_vat_can"]]
    table["so_vat_can_tb"] = float(np.mean(counts))
    return table


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def demo_count_table(table: pd.DataFrame) -> pd.DataFrame:
    """Gộp các seed: trung bình (thấp nhất – cao nhất) của % qua màn."""
    def fmt(values):
        return f"{values.mean():.0%} ({values.min():.0%}–{values.max():.0%})"

    grouped = table.groupby(["kieu_mau", "chon_hanh_dong", "so_luot_mau"], sort=False)
    return grouped.agg(
        chinh_xac_kiem_dinh=("do_chinh_xac_kiem_dinh", lambda v: f"{v.mean():.1%}"),
        qua_man_thuong=("thuong_qua_man", fmt),
        qua_man_la=("la_qua_man", fmt),
    ).reset_index()


def write_report(results: dict[str, pd.DataFrame], settings: dict, folder: Path) -> Path:
    """Ghi CSV (số liệu thô) và một file markdown tóm tắt."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in results.items():
        table.to_csv(folder / f"{name}.csv", index=False)
    return write_markdown(results, settings, folder)


def write_markdown(results: dict[str, pd.DataFrame], settings: dict, folder: Path) -> Path:
    """Chỉ ghi ket_qua.md từ các bảng (không đụng tới CSV), dùng khi chỉ sửa cách trình bày."""
    lines = [
        "# Kết quả đo: dạy AI chơi bằng dữ liệu làm mẫu",
        "",
        "Sinh tự động bởi `python -m src.runner.experiment`. Dữ liệu mẫu do người chơi bằng code tạo ra,",
        "chưa có người thật làm mẫu qua webcam.",
        "",
        f"Cài đặt: {settings}",
        "",
        "## Mốc so sánh (người chơi bằng code tự chơi, và 'luôn chạy')",
        "",
        results["moc_so_sanh"].to_markdown(index=False, floatfmt=".3f"),
        "",
        "## Số lượt làm mẫu so với % qua màn (trung bình, trong ngoặc: thấp nhất–cao nhất qua các seed)",
        "",
        demo_count_table(results["so_luot_mau"]).to_markdown(index=False),
        "",
        "## Lỗi tích luỹ: % qua từng vật cản (p) và % qua cả màn",
        "",
        results["loi_tich_luy"].to_markdown(index=False, floatfmt=".3f"),
        "",
        "## DAgger so với thêm lượt mẫu (bắt đầu từ dữ liệu 'giống người')",
        "",
        results["dagger"].groupby(["cach", "vong"])[["so_buoc", "thuong_qua_man", "la_qua_man"]].mean()
        .reset_index().to_markdown(index=False, floatfmt=".2f"),
        "",
        "## Thời điểm nhảy so với cửa sổ an toàn (AI học từ 50 lượt mẫu, trung bình các seed)",
        "",
        results["thoi_diem_nhay"].groupby(["ai_hoc_tu", "chon_hanh_dong", "kieu_man"], sort=False)[
            ["so_lan_nhay", "ti_le_som", "ti_le_dung", "ti_le_muon"]]
        .mean().reset_index().to_markdown(index=False, floatfmt=".3f"),
        "",
        "## Kiểm chứng 1: giữ nguyên tình huống của 'giong_nguoi', chỉ đổi sang nhãn nhất quán",
        "",
        results["doi_nhan"].groupby(["nhan", "so_luot_mau"], sort=False)[
            ["so_nhan_nhay", "thuong_qua_man", "la_qua_man"]].mean()
        .reset_index().to_markdown(index=False, floatfmt=".2f"),
        "",
        "## Kiểm chứng 2: ngưỡng nhảy chọn trên màn kiểm định thay argmax (AI học từ 50 lượt 'giong_nguoi')",
        "",
        results["nguong_nhay"].astype({"seed": str}).to_markdown(index=False, floatfmt=".3f"),
        "",
        "Đường cong trên màn ĐO (chỉ để phân tích, không dùng để chọn ngưỡng): % qua màn ở từng ngưỡng.",
        "",
        results["duong_nguong"].pivot(index="nguong", columns="seed", values=["thuong_qua_man", "la_qua_man"])
        .round(2).to_markdown(),
        "",
        "## Màn lạ: đổi từng yếu tố một (% qua màn, trung bình các seed)",
        "",
        results["vat_can_moi"].groupby("nguoi_choi", sort=False)[
            [c for c in results["vat_can_moi"].columns if c.endswith("_qua_man")]]
        .mean().reset_index().to_markdown(index=False, floatfmt=".2f"),
        "",
    ]
    path = folder / "ket_qua.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def save_demo_models(updates: int, n: int = 50) -> None:
    """Lưu 2 model để xem AI chơi trong game: học từ người chơi 'chuan' và 'giong_nguoi' (n lượt mẫu)."""
    for style in ("chuan", "giong_nguoi"):
        demos, _ = make_demos(style, n)
        x, y = episodes_to_arrays(demos)
        save_policy(train_policy(x, y, updates=updates, seed=0), MODELS_DIR / f"ai_{style}_{n}.pt")


def main():
    parser = argparse.ArgumentParser(description="Đo số lượt làm mẫu so với % qua màn")
    parser.add_argument("--quick", action="store_true", help="chạy rất ít để thử (không ghi đè reports/)")
    args = parser.parse_args()
    # Mạng rất nhỏ: chia cho nhiều luồng CPU tốn công phối hợp hơn là lợi (đo: 1 luồng nhanh gấp đôi)
    torch.set_num_threads(1)

    if args.quick:
        settings = {"n_demos": [1, 5], "train_seeds": [0], "n_test": 5, "updates": 300,
                    "dagger_rounds": 1, "dagger_per_round": 2}
        folder = ROOT / "reports" / "thu_nhanh"
    else:
        settings = {"n_demos": [1, 5, 10, 30, 50], "train_seeds": [0, 1, 2], "n_test": 100,
                    "updates": 3000, "dagger_rounds": 4, "dagger_per_round": 10}
        folder = REPORTS_DIR

    start = time.time()
    styles = list(DEMO_STYLES)
    print("1/8 Mốc so sánh")
    baselines = experiment_baselines(settings["n_test"], styles)
    print("2/8 Số lượt làm mẫu")
    demo_count = experiment_demo_count(settings["n_demos"], settings["train_seeds"], settings["n_test"],
                                       settings["updates"], styles)
    print("3/8 DAgger")
    dagger = experiment_dagger(10, settings["dagger_rounds"], settings["dagger_per_round"],
                               settings["train_seeds"], settings["n_test"], settings["updates"])
    print("4/8 Màn lạ: đổi từng yếu tố")
    new_obstacles = experiment_new_obstacles(settings["n_test"], settings["updates"], settings["train_seeds"])
    print("5/8 Thời điểm nhảy")
    jump_timing = experiment_jump_timing(settings["n_test"], settings["updates"], settings["train_seeds"])
    print("6/8 Kiểm chứng: đổi nhãn nhất quán")
    relabel = experiment_label_consistency([10, 50] if not args.quick else [1], settings["train_seeds"],
                                           settings["n_test"], settings["updates"])
    print("7/8 Kiểm chứng: ngưỡng nhảy")
    threshold, threshold_curve = experiment_jump_threshold(settings["n_test"], settings["updates"],
                                                           settings["train_seeds"])
    print("8/8 Lưu model để xem AI chơi")
    if not args.quick:
        save_demo_models(settings["updates"])

    results = {
        "moc_so_sanh": baselines,
        "so_luot_mau": demo_count,
        "loi_tich_luy": compounding_check(demo_count, settings["n_test"]),
        "dagger": dagger,
        "vat_can_moi": new_obstacles,
        "thoi_diem_nhay": jump_timing,
        "doi_nhan": relabel,
        "nguong_nhay": threshold,
        "duong_nguong": threshold_curve,
    }
    path = write_report(results, settings, folder)
    print(f"Xong sau {(time.time() - start) / 60:.1f} phút. Báo cáo: {path}")


if __name__ == "__main__":
    main()
