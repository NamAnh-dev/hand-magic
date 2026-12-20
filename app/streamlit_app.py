"""App web "Dạy AI bằng tay": tự chọn người làm mẫu, dạy AI vài giây trên CPU, xem AI chơi và "AI nghĩ gì".

Chạy (từ thư mục hand-magic):
    python -m streamlit run app/streamlit_app.py

Bản web không dùng webcam (máy chủ không có camera của bạn). Người làm mẫu ở đây là người chơi viết bằng code;
muốn tự làm mẫu bằng tay thì chạy game trên máy: python -m src.runner.game --control tay --record ...
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))   # để import được src/ khi chạy bằng streamlit

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
import torch  # noqa: E402

from src.runner.demo_player import ScriptedPlayer  # noqa: E402
from src.runner.experiment import (  # noqa: E402
    DEMO_STYLES,
    TEST_SEED,
    VALID_SEED,
    ai_player,
    ai_threshold_player,
    code_player,
    evaluate_both,
    make_demos,
)
from src.runner.policy import accuracy, episodes_to_arrays, train_policy  # noqa: E402
from src.runner.replay import jump_summary, replay  # noqa: E402

REPORTS = ROOT / "reports"
REPO_URL = "https://github.com/NamAnh-dev/hand-magic"
UPDATES = int(os.environ.get("HAND_MAGIC_UPDATES", "3000"))   # test đặt nhỏ hơn cho nhanh
N_EVAL = int(os.environ.get("HAND_MAGIC_EVAL_LEVELS", "30"))  # số màn đo nhanh mỗi kiểu (bản đầy đủ: 100)
THRESHOLD = 0.25

TEACHERS = {
    "chuan": "Nhất quán: luôn nhảy giữa cửa sổ an toàn",
    "hoi_lech": "Hơi lệch: lệch tối đa nửa cửa sổ",
    "giong_nguoi": "Lúc sớm lúc muộn: nhảy ngẫu nhiên trong cả cửa sổ (giống người)",
}
DECISIONS = {
    "argmax": "Argmax: chọn hành động có xác suất cao nhất (cách thường dùng)",
    "nguong": f"Ngưỡng: nhảy khi xác suất nhảy ≥ {THRESHOLD:.2f}".replace(".", ","),
}

TEACHER_COLORS = alt.Scale(domain=["chuan", "hoi_lech", "giong_nguoi"],
                           range=["#35D6E8", "#F5C451", "#FF5D73"])   # cùng bảng màu với game

torch.set_num_threads(1)   # mạng rất nhỏ: 1 luồng CPU nhanh hơn


# ---------------------------------------------------------------------------
# Tính toán (có cache để bấm lại không phải chờ)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def teach(style: str, n_demos: int, seed: int):
    """Sinh n lượt làm mẫu, train mạng. Trả về (model, độ chính xác trên bộ kiểm định)."""
    demos, _ = make_demos(style, n_demos)
    x, y = episodes_to_arrays(demos)
    model = train_policy(x, y, updates=UPDATES, seed=seed)
    valid, _ = make_demos(style, 10, first_seed=VALID_SEED)
    x_valid, y_valid = episodes_to_arrays(valid)
    return model, accuracy(model, x_valid, y_valid)


@st.cache_data(show_spinner=False)
def teacher_score(style: str) -> dict:
    """Chính người làm mẫu tự chơi các màn đo."""
    return evaluate_both(code_player(lambda s: ScriptedPlayer(DEMO_STYLES[style], seed=s)), N_EVAL)


@st.cache_data(show_spinner=False)
def ai_score(style: str, n_demos: int, seed: int, decision: str) -> dict:
    model, _ = teach(style, n_demos, seed)
    play = ai_threshold_player(model, THRESHOLD) if decision == "nguong" else ai_player(model)
    return evaluate_both(play, N_EVAL)


@st.cache_data(show_spinner=False)
def ai_replay(style: str, n_demos: int, seed: int, decision: str, level_seed: int, kind: str):
    model, _ = teach(style, n_demos, seed)
    threshold = THRESHOLD if decision == "nguong" else None
    return replay(model, level_seed, kind, jump_threshold=threshold)


@st.cache_data
def read_report(name: str) -> pd.DataFrame | None:
    path = REPORTS / f"{name}.csv"
    return pd.read_csv(path) if path.exists() else None


# ---------------------------------------------------------------------------
# Biểu đồ
# ---------------------------------------------------------------------------

def thinking_chart(steps: pd.DataFrame, threshold: float | None) -> alt.Chart:
    """Xác suất nhảy theo từng bước, tô xanh lúc đang ở trong cửa sổ an toàn, chấm vàng = lúc bật nhảy."""
    data = steps.assign(bat_nhay=(steps["hanh_dong"] == 2) & steps["tren_dat"])
    base = alt.Chart(data).encode(x=alt.X("buoc:Q", title="Bước (30 bước = 1 giây)"))
    window = base.mark_rect(color="#78ffaa", opacity=0.25).encode(
        x2="buoc_sau:Q", y=alt.Y("day:Q", title="Xác suất nhảy", scale=alt.Scale(domain=[0, 1])), y2="dinh:Q",
    ).transform_filter("datum.trong_cua_so").transform_calculate(buoc_sau="datum.buoc + 1", day="0", dinh="1")
    line = base.mark_line(color="#F5C451").encode(
        y="p_nhay:Q", tooltip=["buoc", alt.Tooltip("p_nhay", format=".2f")])
    jumps = base.mark_point(color="#FFFFFF", size=60, filled=True).encode(y="p_nhay:Q").transform_filter(
        "datum.bat_nhay")
    half = pd.DataFrame({"y": [0.5]})
    rules = [alt.Chart(half).mark_rule(color="#A78BFA", strokeDash=[4, 4]).encode(y="y:Q")]
    if threshold is not None:
        rules.append(alt.Chart(pd.DataFrame({"y": [threshold]})).mark_rule(color="#35D6E8").encode(y="y:Q"))
    return alt.layer(window, line, jumps, *rules).properties(height=260)


def demo_count_chart(table: pd.DataFrame) -> alt.Chart:
    data = table[table["chon_hanh_dong"] == "argmax"].melt(
        id_vars=["kieu_mau", "so_luot_mau", "seed"], value_vars=["thuong_qua_man", "la_qua_man"],
        var_name="man", value_name="qua_man")
    data["man"] = data["man"].map({"thuong_qua_man": "Màn thường", "la_qua_man": "Màn lạ"})
    mean = data.groupby(["kieu_mau", "so_luot_mau", "man"], as_index=False)["qua_man"].mean()
    return alt.Chart(mean).mark_line(point=True).encode(
        x=alt.X("so_luot_mau:O", title="Số lượt làm mẫu"),
        y=alt.Y("qua_man:Q", title="% qua màn", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("kieu_mau:N", title="Người làm mẫu", scale=TEACHER_COLORS),
        column=alt.Column("man:N", title=None),
    ).properties(width=300, height=240)


def accuracy_chart(table: pd.DataFrame) -> alt.Chart:
    return alt.Chart(table[table["chon_hanh_dong"] == "argmax"]).mark_circle(size=90, opacity=0.8).encode(
        x=alt.X("do_chinh_xac_kiem_dinh:Q", title="Độ chính xác từng bước", scale=alt.Scale(domain=[0.96, 1]),
                axis=alt.Axis(format="%")),
        y=alt.Y("thuong_qua_man:Q", title="% qua màn thường", axis=alt.Axis(format="%")),
        color=alt.Color("kieu_mau:N", title="Người làm mẫu", scale=TEACHER_COLORS),
        tooltip=["kieu_mau", "so_luot_mau", "seed"],
    ).properties(height=280)


# ---------------------------------------------------------------------------
# Các tab
# ---------------------------------------------------------------------------

def tab_teach() -> None:
    st.markdown("Chọn ai làm mẫu và bao nhiêu lượt. Mỗi lần đổi lựa chọn, mạng nơ-ron học bắt chước lại "
                "trong vài giây trên CPU rồi tự chơi những màn nó chưa thấy bao giờ.")
    left, right = st.columns([1, 1])
    style = left.radio("Người làm mẫu", list(TEACHERS), format_func=TEACHERS.get, index=2)
    n_demos = left.select_slider("Số lượt làm mẫu", options=[1, 5, 10, 30, 50], value=50)
    decision = right.radio("Cách AI chọn hành động", list(DECISIONS), format_func=DECISIONS.get)
    seed = right.selectbox("Lần train (seed)", [0, 1, 2], help="Cùng dữ liệu, khởi tạo trọng số khác nhau")

    with st.spinner("Đang dạy AI và cho chơi thử..."):
        model_accuracy = teach(style, n_demos, seed)[1]
        ai = ai_score(style, n_demos, seed, decision)
        teacher = teacher_score(style)

    cols = st.columns(4)
    cols[0].metric("Độ chính xác từng bước", f"{model_accuracy:.1%}".replace(".", ","),
                   help="Bao nhiêu % bước AI chọn giống người làm mẫu. 'Luôn chạy' đã được khoảng 98%.")
    cols[1].metric("AI qua màn thường", f"{ai['thuong_qua_man']:.0%}",
                   delta=f"{ai['thuong_qua_man'] - teacher['thuong_qua_man']:+.0%}")
    cols[2].metric("AI qua màn lạ", f"{ai['la_qua_man']:.0%}",
                   delta=f"{ai['la_qua_man'] - teacher['la_qua_man']:+.0%}")
    cols[3].metric("Người làm mẫu tự qua", f"{teacher['thuong_qua_man']:.0%} / {teacher['la_qua_man']:.0%}",
                   help="Màn thường / màn lạ")
    st.caption(f"Mũi tên: hơn / kém chính người làm mẫu. Đo nhanh trên {N_EVAL} màn thường và {N_EVAL} màn "
               "lạ chưa thấy; số đầy đủ (100 + 100 màn, 3 lần train) ở tab Kết quả đầy đủ.")

    st.subheader("Xem AI chơi một màn và 'AI nghĩ gì'")
    a, b = st.columns([1, 1])
    kind_names = {"thuong": "Màn thường", "la": "Màn lạ (khó hơn)"}
    kind = a.radio("Kiểu màn", ["la", "thuong"], format_func=kind_names.get, horizontal=True)
    level = b.number_input("Màn số", min_value=TEST_SEED, max_value=TEST_SEED + 99, value=TEST_SEED + 2)
    with st.spinner("Đang quay lại lượt chơi..."):
        result = ai_replay(style, n_demos, seed, decision, int(level), kind)
    gif_col, chart_col = st.columns([1.15, 1])
    gif_col.image(result.gif, caption=f"Vượt {result.obstacles_passed}/{result.obstacles_total} vật cản",
                  width="stretch")
    summary = jump_summary(result.steps)
    chart_col.altair_chart(thinking_chart(result.steps, THRESHOLD if decision == "nguong" else None),
                           width="stretch")
    chart_col.markdown(
        "Đường vàng: xác suất nhảy AI đưa ra ở mỗi bước. Cột xanh: lúc nhảy là chắc chắn qua "
        "(cửa sổ an toàn). "
        f"Chấm trắng: lúc AI bật nhảy ({summary['nhay_trong_cua_so']}/{summary['so_lan_nhay']} lần nằm trong "
        "cửa sổ). Vạch tím 50%: argmax chỉ nhảy khi vượt vạch này (xác suất 'đứng' gần như bằng 0).")


def tab_results() -> None:
    st.markdown("Kết quả chạy `python -m src.runner.experiment`: mỗi cấu hình đo trên 100 màn thường "
                "+ 100 màn lạ chưa thấy, 3 lần train. Chạy lại hai lần cho ra số giống hệt.")
    gif = REPORTS / "so_sanh.gif"
    if gif.exists():
        st.image(str(gif), width=640, caption="Cùng một màn: AI học từ người làm mẫu nhất quán (trên) "
                                              "và lúc sớm lúc muộn (dưới)")
    demo_count = read_report("so_luot_mau")
    if demo_count is None:
        st.info("Chưa có reports/. Chạy `python -m src.runner.experiment` để tạo.")
        return
    st.subheader("Người làm mẫu nhất quán quan trọng hơn số lượt làm mẫu")
    st.altair_chart(demo_count_chart(demo_count))
    st.subheader("Độ chính xác từng bước gần như không nói lên gì")
    st.altair_chart(accuracy_chart(demo_count), width="stretch")
    relabel = read_report("doi_nhan")
    if relabel is not None:
        st.subheader("Kiểm chứng: giữ nguyên tình huống, chỉ đổi sang nhãn nhất quán")
        means = relabel.groupby(["nhan", "so_luot_mau"], as_index=False)[["thuong_qua_man", "la_qua_man"]]
        st.dataframe(means.mean(), hide_index=True)
    curve = read_report("duong_nguong")
    if curve is not None:
        st.subheader("Hạ ngưỡng nhảy: AI 'biết' lúc cần nhảy, argmax chờ quá lâu")
        st.caption("Đo trên màn đo, chỉ để phân tích (không dùng để chọn ngưỡng).")
        st.altair_chart(alt.Chart(curve).mark_line(point=True).encode(
            x=alt.X("nguong:Q", title="Ngưỡng nhảy"), y=alt.Y("la_qua_man:Q", title="% qua màn lạ",
                                                               axis=alt.Axis(format="%")),
            color="seed:N").properties(height=240), width="stretch")
    st.markdown(f"Bảng đầy đủ: [reports/ket_qua.md]({REPO_URL}/blob/main/reports/ket_qua.md)")


def tab_how() -> None:
    st.markdown(f"""
**Game.** Nhân vật chạy sang phải, nhảy qua khối gai và hố. Vật lý viết bằng pymunk,
mỗi màn sinh ngẫu nhiên từ seed.

**AI nhìn gì.** 12 con số: vận tốc, có đứng trên đất không, và khoảng cách, chiều cao, bề rộng của 2 vật cản
sắp tới. Hành động: đứng, chạy, nhảy.

**Học thế nào.** Behavior cloning: phân loại có giám sát, đầu vào là 12 số, nhãn là hành động người làm mẫu
đã chọn. Mạng 2 lớp ẩn 64 nơ-ron, PyTorch, CPU.

**Vì sao người làm mẫu lúc sớm lúc muộn làm hỏng AI.** Cùng một tình huống, dữ liệu có lúc "chạy" lúc "nhảy".
AI học được xác suất nhảy tăng dần trong cửa sổ an toàn, và argmax chỉ nhảy khi xác suất vượt 50%, tức là ở
cuối cửa sổ. Cửa sổ hẹp (gai cao) thì như vậy đã muộn.

**Trên máy của bạn** có thể chơi bằng cử chỉ tay qua webcam và tự làm mẫu cho AI: xem README ở
[{REPO_URL}]({REPO_URL}).
""")


def main() -> None:
    st.set_page_config(page_title="Dạy AI bằng tay", page_icon="🤖", layout="wide")
    st.title("Dạy AI bằng tay")
    st.caption("Behavior cloning trên một game chạy nhảy vật lý 2D: "
               "người làm mẫu → dữ liệu → AI tự chơi màn mới")
    teach_tab, results_tab, how_tab = st.tabs(["Tự dạy AI", "Kết quả đầy đủ", "Cách hoạt động"])
    with teach_tab:
        tab_teach()
    with results_tab:
        tab_results()
    with how_tab:
        tab_how()


main()
