# Hand Magic ✨ – điều khiển hạt sáng bằng cử chỉ tay

> Ứng dụng Python dùng webcam để nhận diện bàn tay (MediaPipe), phân loại 4 cử chỉ
> và biến chúng thành hiệu ứng hạt sáng. Có chế độ **đo độ chính xác trên người thật**.

**In English:** A webcam app that tracks hands with MediaPipe, classifies 4 gestures with geometric rules and turns them into particle effects (about 30 ms per frame on the dev machine). It has a measurement mode to evaluate gesture accuracy and latency on real people; that study has not been run yet. Python, 32 tests.

**Trạng thái:** bản 0.2, viết hoàn toàn bằng Python. Đã kiểm tra: model MediaPipe tải và chạy được
(khoảng 30 ms mỗi khung hình trên máy phát triển), 32 test đều qua, `ruff` không báo lỗi.
**Chưa thử với webcam và tay thật**, nên chưa có số độ chính xác.

| Cử chỉ | Hiệu ứng |
| --- | --- |
| ✋ Xoè tay | Phun hạt xanh từ lòng bàn tay |
| ☝️ Chỉ tay | Vẽ vệt vàng theo đầu ngón trỏ |
| 🤏 Chụm tay | Hút mọi hạt về chỗ chụm |
| ✊ Nắm tay | Nổ tung (một lần, lúc vừa nắm) |

## Kết quả: đang chờ đo trên người thật

| Đã đo | Giá trị |
| --- | ---: |
| Thời gian MediaPipe xử lý một khung hình (máy phát triển) | khoảng 30 ms |
| Độ chính xác cử chỉ trên người thật | **chưa đo** |

Phần "nghiêm túc" của project là đo trên người thật, theo kế hoạch ở mục "Bước tiếp theo".
Chưa có số thì mình ghi là chưa có, không ước đoán.

## Cách hoạt động

```
Webcam ──► tracker.py ──► 21 điểm / bàn tay ──► gestures.py ──► particles.py ──► cửa sổ OpenCV
           (MediaPipe)                           (luật hình học)   (hiệu ứng)
                                                        │
                                                        └──► evaluation.py (khi bấm t) ──► results/*.csv
```

Điểm đáng chú ý: mọi khoảng cách đều được **chia cho kích thước bàn tay**, nên tay ở gần hay xa camera
thì cử chỉ vẫn được nhận như nhau (có test kiểm tra điều này).

## Chạy thử

```powershell
cd hand-magic
pip install -r requirements.txt
python -m src.app
```

Lần đầu chạy sẽ tự tải model nhận diện tay (khoảng 8 MB) vào `models/`.
Cửa sổ webcam hiện lên. Phím tắt: **t** = bắt đầu đo độ chính xác (dùng một tay), **q** hoặc nút X = thoát.

Đo cho nhiều người (mỗi người một mã ẩn danh), rồi gộp kết quả:

```powershell
python -m src.app --participant nguoi_02
python -m src.report
```

Chạy test (không cần webcam):

```powershell
python -m pytest -v
```

## Cấu trúc

| File | Làm gì |
| --- | --- |
| `src/gestures.py` | Từ 21 điểm, quyết định cử chỉ bằng luật hình học (ngón nào duỗi, có chụm không). |
| `src/particles.py` | Hệ thống hạt: phun, hút, nổ, mờ dần; vẽ bằng OpenCV. |
| `src/tracker.py` | Bọc MediaPipe HandLandmarker, tự tải model lần đầu. |
| `src/evaluation.py` | Buổi đo (4 cử chỉ × 3 giây), độ chính xác, bảng nhầm lẫn, lưu / gộp CSV. |
| `src/app.py` | `process_frame`: cử chỉ → hiệu ứng → ghi kết quả đo (test được không cần webcam); `main`: vòng lặp webcam. |
| `src/report.py` | Gộp kết quả đo của mọi người, in báo cáo. |
| `tests/` | 32 test pytest, dùng bàn tay giả nên không cần webcam. |

## Nguyên tắc an toàn và riêng tư

Hình ảnh từ camera chỉ được xử lý trên máy, không lưu và không gửi đi đâu.
File CSV kết quả chỉ chứa mã người thử ẩn danh, cử chỉ và độ trễ.

## Giới hạn đã biết

- Ngưỡng trong `gestures.py` chọn bằng tay giả và ước lượng, chưa chỉnh trên tay thật.
- Ngón cái chưa được dùng để phân loại (trừ cử chỉ chụm).
- Khi tay nghiêng ngang hoặc quay mu bàn tay về camera, luật có thể nhầm.
- Khi có 2 tay, thứ tự tay MediaPipe trả về có thể đổi giữa các khung hình, nên hiệu ứng "nổ" đôi khi
  bị lặp. Chế độ đo chỉ dùng tay đầu tiên, vì vậy nên đo với một tay.
- Buổi đo bị ngắt giữa chừng (bấm q) thì không lưu, để kết quả không bị lệch vì thiếu cử chỉ.
- Chữ trên cửa sổ OpenCV không có dấu, vì hàm vẽ chữ của OpenCV không hỗ trợ tiếng Việt.
- Bạn bè phải chạy trên máy (không mở link là chơi được như bản web). Để khoe, quay video demo.

## Bước tiếp theo

1. Mời 5–10 người chưa từng thử, mỗi người chạy một buổi đo (phím **t**) với mã ẩn danh riêng.
2. `python -m src.report`: độ chính xác theo cử chỉ và theo người, bảng nhầm lẫn, độ trễ trung vị.
3. Xem cử chỉ nào hay bị nhầm với cử chỉ nào, vì sao, chỉnh ngưỡng rồi đo lại **trên người mới**.
4. Thay luật bằng một model nhỏ học từ 21 điểm, so với luật trên người chưa thấy.

## Giấy phép

Code dùng giấy phép [MIT](LICENSE). Dữ liệu và model bên thứ ba giữ giấy phép riêng của nguồn gốc.
