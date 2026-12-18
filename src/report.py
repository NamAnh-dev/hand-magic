"""Gộp kết quả đo của mọi người thử trong results/ và in báo cáo.

Chạy (từ thư mục hand-magic), sau khi vài người đã đo bằng phím "t" trong app:
    python -m src.report
"""

from src.app import RESULTS_DIR
from src.evaluation import accuracy_by_person, confusion_matrix, load_all_results, summarize


def main():
    records = load_all_results(RESULTS_DIR)
    if records.empty:
        print(f"Chưa có kết quả nào trong {RESULTS_DIR}. Mở app và bấm phím t để đo.")
        return

    print(f"Tổng: {records['participant'].nunique()} người, {len(records)} khung hình\n")
    print("Độ chính xác theo cử chỉ:")
    print(summarize(records).to_string(), "\n")
    print("Độ chính xác theo người:")
    print(accuracy_by_person(records).to_string(), "\n")
    print("Bảng nhầm lẫn (dòng = yêu cầu, cột = máy đoán):")
    print(confusion_matrix(records).to_string(), "\n")
    print(f"Độ trễ trung vị: {records['latency_ms'].median():.1f} ms / khung hình")


if __name__ == "__main__":
    main()
