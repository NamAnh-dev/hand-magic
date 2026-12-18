# Đọc trước – Hand Magic

Đọc theo thứ tự: `gestures.py` → `particles.py` → `evaluation.py` → `tracker.py` → `app.py`. Khoảng 40 phút.
Mở kèm file test tương ứng trong `tests/`: mỗi test là một ví dụ "đầu vào → kết quả mong đợi".

---

## 1. 21 điểm trên bàn tay

MediaPipe trả về 21 điểm cho mỗi bàn tay, x và y nằm trong khoảng 0..1 (tỉ lệ so với khung hình):

```
            8   12  16  20      ← đầu ngón
            |   |   |   |
            7   11  15  19
            |   |   |   |
     4      6   10  14  18      ← khớp giữa
      \     |   |   |   |
       3    5---9---13--17      ← gốc ngón
        \   |
         2  |
          \ |
           1|
            0                   ← cổ tay
```

## 2. Luật nhận diện trong `gestures.py`

**Ngón duỗi hay gập?** So khoảng cách tới cổ tay:
- Duỗi: đầu ngón (8) xa cổ tay hơn khớp giữa (6).
- Gập: đầu ngón quặp vào lòng bàn tay, nên gần cổ tay hơn khớp giữa.

**Chụm tay?** Khoảng cách đầu ngón cái (4) và đầu ngón trỏ (8) rất nhỏ.

**Vì sao chia cho `hand_size`?** Tay ở xa camera thì mọi khoảng cách đều nhỏ đi.
Nếu dùng ngưỡng cố định như "khoảng cách < 0.05", tay ở xa sẽ luôn bị coi là đang chụm.
Chia cho kích thước tay (cổ tay → gốc ngón giữa) thì ra một **tỉ lệ**, không phụ thuộc khoảng cách.
Đây là ý tưởng **chuẩn hoá** (normalization), giống StandardScaler trong ML.

**Vì sao kiểm tra "chụm" trước?** Lúc chụm, ngón trỏ cong một nửa, dễ bị đếm là "gập".
Thứ tự `if` quyết định ưu tiên.

## 3. Hệ thống hạt trong `particles.py`

Mỗi khung hình (khoảng 30–60 lần mỗi giây):
1. Vận tốc nhân 0.96 (ma sát, hạt chậm dần)
2. Vị trí cộng vận tốc
3. Tuổi thọ giảm 0.015, hết thì xoá

Vẽ: hạt được vẽ lên một lớp đen riêng rồi **cộng** (`cv2.add`) vào khung hình, nên chỗ nhiều hạt chồng
lên nhau sẽ sáng hơn. Lưu ý OpenCV dùng màu theo thứ tự **BGR**, không phải RGB.

"Hút" = cộng thêm vận tốc hướng về một điểm. "Nổ" = hút với lực âm.

## 4. Đo đạc trong `evaluation.py`

`MeasureSession` không tự đọc đồng hồ mà nhận thời gian `now` từ ngoài vào. Nhờ vậy test có thể "giả"
thời gian trôi qua (xem `test_session_moves_through_all_gestures_and_finishes`) mà không phải chờ thật.


- **Độ chính xác theo cử chỉ**: trong các khung hình được yêu cầu "nắm tay", bao nhiêu % máy đoán đúng.
- **Bảng nhầm lẫn**: "nắm tay" bị nhầm thành gì nhiều nhất? Từ đó biết luật nào cần sửa.
- **Trung vị độ trễ**: dùng trung vị thay vì trung bình, vì vài khung hình chậm bất thường
  (ví dụ lúc máy bận) sẽ kéo trung bình lên rất nhiều.

## 5. Hai chi tiết kỹ thuật trong `tracker.py` và `app.py`

- OpenCV đọc ảnh theo **BGR**, MediaPipe cần **RGB**: phải `cv2.cvtColor` trước khi nhận diện.
- Ảnh được lật ngang (`cv2.flip(frame, 1)`) **trước** khi nhận diện, nên toạ độ trả về đã khớp
  với hình soi gương, không cần đổi `x` thành `1 - x` nữa.

## 6. Bài tập nhỏ

1. Thêm cử chỉ "peace ✌️" (trỏ và giữa duỗi, hai ngón kia gập). Viết test trước rồi mới viết code.
2. Đổi `PINCH_RATIO` thành 0.2 rồi chạy `python -m pytest`. Test nào hỏng? Vì sao?
3. Tự chạy chế độ kiểm tra trên tay mình, rồi nhờ 1 người bạn chạy. Độ chính xác khác nhau không?

## 7. Câu hỏi phỏng vấn có thể gặp

- *Vì sao em dùng luật mà không train model?* Bắt đầu bằng luật để có baseline dễ hiểu.
  Bước sau mới train model nhỏ trên 21 điểm và so trên người chưa thấy.
- *Em đo độ chính xác thế nào cho trung thực?* Đo trên người khác, không phải người đã chỉnh ngưỡng.
