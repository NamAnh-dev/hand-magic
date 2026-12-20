# Đọc trước: bản web 3D "robot rối dây"

Tài liệu để tự học lại code trong `web/` và trả lời được khi phỏng vấn. Đọc theo thứ tự, mỗi mục có
"thử ngay" để tự chạy và quan sát.

## 1. Bức tranh chung (một khung hình đi qua những đâu)

```
webcam ──► hand.js (chụp khung, thu nhỏ 480×270) ──► hand_worker.js (MediaPipe, luồng riêng)
                                                            │ 21 điểm bàn tay (0..1)
                                                            ▼
           hand.js: lọc One Euro ×2 (một bộ cho dây, một bộ cho cử chỉ) → đổi sang điểm ảnh màn hình
                                                            ▼
main.js mỗi khung vẽ (60 lần/giây):
   motion.js  đoán vị trí ngón tay giữa hai lần nhận tay → làm mượt hiển thị → vẽ dây (strings.js)
   gestures.js  độ gập 5 ngón → robot.setPull()      (giật dây liên tục)
                độ nghiêng so với mốc → robot.setMove()  (đi / chạy)
                hất tay + hình dạng tay → robot.play()  (nhảy / lộn / xoay / đấm / like)
   robot.js   trộn clip Mixamo + cộng góc giật dây lên xương → Three.js vẽ
   hud.js     thẻ AGENT, terminal
```

Nguyên tắc chia file: **hàm tính toán thuần** (không đụng trình duyệt) nằm ở `gestures.js` và `motion.js` nên test
được bằng Node; những file đụng webcam / WebGL thì mỏng, chỉ nối dây các phần lại.

**Thử ngay:** `python web/tools/chay_web.py`, mở http://localhost:8506, bấm **P** xem bảng đo.

## 2. Vì sao phải đo trước khi sửa

Bạn thấy "không mượt" nhưng có ít nhất 4 nguyên nhân khả dĩ (nhận tay chậm, webcam ít khung, bộ lọc trễ, động tác
khoá điều khiển). Mình viết công cụ `web/tools/thu_webcam_gia.py`: trình duyệt Edge dùng một **video bàn tay thật làm
webcam giả** (cờ `--use-file-for-fake-video-capture`), app ghi số liệu từng khung vào `app.debugLog`.

Số đo ban đầu: nhận tay 30 ms/lần **chạy trên cùng luồng với phần vẽ** → chỉ ~32 khung/giây. Phần vẽ 3D chỉ tốn ~2 ms.
Kết luận: thủ phạm là nhận tay, không phải nhân vật 147 nghìn đỉnh. Nếu không đo, rất dễ đi tối ưu nhầm chỗ
(giảm đa giác, tắt bóng đổ...).

Câu hỏi phỏng vấn hay gặp: *"Làm sao biết chỗ nào chậm?"* → đo phân vị p50 / p95 (không chỉ trung bình, vì giật là do
những khung chậm hiếm), tách thời gian từng phần, đo trước và sau mỗi thay đổi trên cùng một đầu vào.

## 3. Web Worker

Trình duyệt chạy JavaScript của trang trên **một luồng chính**. Việc gì nặng trên luồng này (MediaPipe 30 ms) thì
phần vẽ phải chờ. Web Worker là luồng riêng, nói chuyện với luồng chính bằng tin nhắn (`postMessage`).

Chi tiết trong `hand.js` / `hand_worker.js`:

- Gửi ảnh bằng `ImageBitmap` và **chuyển quyền sở hữu** (`postMessage(msg, [bitmap])`) để không phải sao chép.
- **Mỗi lúc chỉ một khung đang xử lý** (`busy`): khung đến khi Worker bận thì bỏ, tránh dồn hàng làm trễ tăng dần.
- Mốc thời gian lấy **lúc chụp khung**, không phải lúc Worker trả kết quả, để tính vận tốc tay cho đúng.
- Dự phòng: Worker lỗi thì chạy MediaPipe trên luồng chính như cũ (app chậm hơn nhưng không hỏng).

Kết quả: vẽ đều 60 khung/giây. Đổi lại nhận tay trong Worker (CPU) ~60 ms/lần, tức ~14 lần/giây → cần mục 4.

## 4. Đoán vị trí giữa hai lần đo (ngoại suy) và làm mượt

Nhận tay 14 lần/giây, vẽ 60 lần/giây: nếu chỉ vẽ vị trí đo gần nhất thì đầu dây đứng yên 4 khung rồi nhảy.

- `HandPredictor.at(now)`: vị trí = vị trí đo gần nhất + vận tốc × thời gian đã trôi qua, **giới hạn** không đoán
  xa hơn khoảng cách giữa hai lần đo (tay dừng đột ngột thì không "bay" quá xa), giới hạn cả vận tốc.
- `smoothPoints`: điểm hiển thị tiến dần về điểm đoán theo giảm chấn mũ `1 − e^(−k·dt)`. Viết theo `dt` nên chạy
  giống nhau dù máy 30 hay 144 khung/giây.

Đánh đổi: đoán thì ít trễ nhưng có thể sai khi tay đổi hướng; làm mượt thì hết nhảy nhưng thêm chút trễ.

## 5. Bộ lọc One Euro (lọc rung mà ít trễ)

Lọc trung bình thường: lọc mạnh thì hết rung nhưng trễ, lọc nhẹ thì nhanh nhưng rung. One Euro tự đổi độ mạnh theo
tốc độ: tay đứng yên lọc mạnh, tay di chuyển nhanh lọc nhẹ. Hai tham số:
`minCutoff` (độ mượt khi đứng yên) và `beta` (tăng độ nhạy theo tốc độ).

Bài học: ban đầu `beta = 8` (chọn theo cảm tính). Với `beta` lớn, chỉ cần tay nhích nhanh một chút là ngưỡng lọc
tăng vọt, bộ lọc gần như tắt và dây rung theo nhiễu. Tham số này phụ thuộc **đơn vị** của toạ độ (ở đây là 0..1),
nên không chép số từ bài viết khác mà không đổi đơn vị. Sau đó tách hai bộ: dây (`minCutoff 1.2, beta 0.8`) và cử chỉ
(`minCutoff 3, beta 2`), vì hai mục đích cần hai đánh đổi khác nhau.

## 6. Cử chỉ từ 21 điểm bàn tay (hình học, không học máy)

- **Độ gập ngón** (`fingerCurls`): khoảng cách đầu ngón → cổ tay chia cho khớp gốc ngón → cổ tay (duỗi ~1,9, gập ~1).
  Chia tỉ lệ nên không phụ thuộc tay gần hay xa camera.
- **Độ nghiêng** (`handTilt`) so với **mốc riêng từng người** (`TiltCalibrator`): lấy trung vị 12 mẫu đầu làm mốc
  (trung vị chịu được vài mẫu lỗi tốt hơn trung bình), sau đó mốc trôi chậm theo tay khi tay đang để gần thẳng.
  Lỗi thật đã gặp: không có mốc thì bàn tay giơ tự nhiên (hơi ngả) làm robot cứ tự đi về một phía.
- **Hất tay** (`FlickDetector`): vận tốc đi lên, chia cỡ bàn tay, vượt ngưỡng; có **trễ kích hoạt** (phải chậm lại
  dưới nửa ngưỡng mới nhận lần sau) để một cú hất không bị đếm hai lần.

Vì sao chưa dùng mô hình học máy cho cử chỉ: luật hình học đủ cho 6 cử chỉ, dễ giải thích, không cần dữ liệu nhãn.
Bước tiếp theo hợp lý: thu dữ liệu người thật rồi so luật với một bộ phân loại nhỏ (k-NN / cây quyết định trên
các đặc trưng này).

## 7. Hoạt hình: trộn clip và "giật dây"

- **Trộn theo trọng số**: đứng / đi / chạy phát cùng lúc, trọng số theo tốc độ → chuyển dáng liền mạch.
- **Clip một lần** (nhảy, lộn...): cắt bỏ đoạn đứng chờ trong clip Mixamo (đo bằng độ cao hông theo thời gian), hiện
  dần 0,15 s; lệnh mới ngắt lệnh cũ nếu quan trọng hơn hoặc lệnh cũ đã qua phần chính (`decideAction`).
- **Giật dây**: sau khi clip đặt dáng, cộng thêm góc xoay lên xương (quanh trục thế giới, đổi sang không gian xương cha).
  Bẫy đã gặp:
  1. Bộ trộn clip của Three.js chỉ ghi góc khi giá trị đổi → góc cộng thêm bị cộng dồn mãi. Cách sửa: lưu dáng
     "thuần" của clip, mỗi khung trả xương về dáng thuần trước khi chạy clip.
  2. File Mixamo có xương phụ trùng tên → xoay nhầm xương không làm vỏ cử động. Cách sửa: lấy xương từ
     `skeleton.bones` của lưới đang biến dạng.

## 8. Câu hỏi tự kiểm tra

1. Vì sao 147 nghìn đỉnh không phải nguyên nhân giật? (Gợi ý: số đo "tính + vẽ 3D" ~2 ms.)
2. Nếu máy người dùng nhận tay chỉ 5 lần/giây thì cái gì xấu đi trước: dây, robot hay cử chỉ hất tay? Vì sao?
3. Vì sao mốc tay thẳng dùng trung vị chứ không dùng trung bình?
4. Bỏ giới hạn `span` trong `HandPredictor.at` thì chuyện gì xảy ra khi tay dừng đột ngột?
5. Muốn chứng minh "mượt hơn" cho người khác tin thì cần đo gì, trên đầu vào nào, so với cái gì?
