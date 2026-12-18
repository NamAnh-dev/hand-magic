"""Đo độ chính xác của bộ nhận diện cử chỉ trên người thật.

Cách đo: màn hình yêu cầu "Hay lam: Nam tay", người thử làm theo trong vài giây.
Mỗi khung hình ghi 1 dòng: (người thử, cử chỉ được yêu cầu, cử chỉ máy đoán, độ trễ).
Cuối buổi lưu ra file CSV. Đo nhiều người xong thì gộp các file lại để phân tích.

Vì sao đo trên NGƯỜI KHÁC? Ngưỡng trong gestures.py được chỉnh trên tay của mình,
nên đo trên tay mình sẽ đẹp hơn thực tế. Người chưa từng thử mới cho số trung thực.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src.gestures import GESTURE_LABELS, GESTURES

PREP_SECONDS = 1.5     # thời gian chuẩn bị trước mỗi cử chỉ (không ghi)
RECORD_SECONDS = 3.0   # thời gian ghi mỗi cử chỉ


@dataclass
class MeasureSession:
    """Một buổi đo: lần lượt yêu cầu từng cử chỉ, ghi kết quả từng khung hình.

    Không tự đọc đồng hồ mà nhận thời gian `now` từ bên ngoài, để test có thể
    "giả" thời gian trôi qua mà không phải chờ thật.
    """

    participant: str
    start_time: float
    records: list[dict] = field(default_factory=list)

    @property
    def total_seconds(self) -> float:
        return len(GESTURES) * (PREP_SECONDS + RECORD_SECONDS)

    def is_finished(self, now: float) -> bool:
        return now - self.start_time >= self.total_seconds

    def update(self, now: float, predicted: str, latency_ms: float) -> str:
        """Gọi mỗi khung hình. Ghi kết quả nếu đang trong lúc ghi. Trả về dòng nhắc để hiện lên màn hình."""
        if self.is_finished(now):
            return ""

        elapsed = now - self.start_time
        step_length = PREP_SECONDS + RECORD_SECONDS
        step = int(elapsed // step_length)               # đang ở cử chỉ thứ mấy
        time_in_step = elapsed - step * step_length
        target = GESTURES[step]
        label = f"({step + 1}/{len(GESTURES)}) {GESTURE_LABELS[target]}"

        if time_in_step < PREP_SECONDS:
            return f"Chuan bi {label}"

        self.records.append({
            "participant": self.participant,
            "target": target,
            "predicted": predicted,
            "latency_ms": round(latency_ms, 1),
        })
        return f"Giu nguyen {label} - dang ghi"


def summarize(records: pd.DataFrame) -> pd.DataFrame:
    """Độ chính xác theo từng cử chỉ: n khung hình, số đúng, tỉ lệ đúng."""
    if records.empty:
        return pd.DataFrame(columns=["n", "correct", "accuracy"])
    correct = records["predicted"] == records["target"]
    table = correct.groupby(records["target"]).agg(n="size", correct="sum", accuracy="mean")
    return table.reindex(GESTURES).dropna(how="all").round(3)


def confusion_matrix(records: pd.DataFrame) -> pd.DataFrame:
    """Bảng nhầm lẫn: dòng = cử chỉ yêu cầu, cột = máy đoán, ô = số khung hình."""
    return pd.crosstab(records["target"], records["predicted"])


def accuracy_by_person(records: pd.DataFrame) -> pd.Series:
    """Độ chính xác của từng người thử. Chênh lệch lớn giữa các người = model chưa tổng quát."""
    correct = records["predicted"] == records["target"]
    return correct.groupby(records["participant"]).mean().round(3)


def save_records(records: list[dict], folder: Path, participant: str) -> Path:
    """Lưu kết quả một buổi đo ra results/<participant>.csv.

    Mã người thử chỉ giữ chữ, số, "_" và "-": tránh mã kiểu "../abc" ghi file ra ngoài thư mục.
    """
    folder.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^\w-]", "_", participant) or "nguoi_thu"
    path = folder / f"{safe_name}.csv"
    pd.DataFrame(records).to_csv(path, index=False)
    return path


def load_all_results(folder: Path) -> pd.DataFrame:
    """Gộp mọi file CSV trong thư mục kết quả thành một bảng."""
    files = sorted(Path(folder).glob("*.csv"))
    if not files:
        return pd.DataFrame(columns=["participant", "target", "predicted", "latency_ms"])
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
