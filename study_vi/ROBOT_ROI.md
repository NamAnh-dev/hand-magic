# Đọc trước – Robot rối dây (Hand Magic phần 2)

Đọc theo thứ tự: `robot.py` → `world.py` → `controls.py` → `episodes.py` → `robot_art.py` → `visuals.py` → `game.py`
(tất cả trong `src/puppet/`). Mở kèm `tests/test_puppet.py`: mỗi test là một ví dụ "làm thế này → phải thấy thế kia".

## 1. Vì sao lại là con rối?

Robot thật (và robot hình người) thường được dạy bằng **teleoperation**: người điều khiển từ xa, mỗi lần điều khiển
được ghi lại thành dữ liệu, rồi AI học bắt chước. Con rối là một phiên bản 2D, chạy trên laptop, của đúng bài toán đó:

- Cơ thể có nhiều khớp nhưng **không có động cơ ở khớp**: chỉ kéo được từ trên xuống bằng 5 sợi dây.
  Kiểu cơ thể "thiếu cơ cấu chấp hành" này khó điều khiển, giống robot thật khó giữ thăng bằng.
- Người điều khiển bằng 5 đầu ngón tay, qua webcam (có độ trễ và rung), giống teleop thật qua camera.

## 2. Bốn khái niệm vật lý cần biết (pymunk)

| Khái niệm | Dùng ở đâu | Ý nghĩa |
| --- | --- | --- |
| `PivotJoint` + `RotaryLimitJoint` | khớp vai, khuỷu, hông, gối, cổ | hai bộ phận xoay quanh một điểm chung, góc bị giới hạn (gối không gập ngược) |
| `SlideJoint(min=0, max=L)` | 5 sợi dây | khoảng cách hai điểm chỉ được từ 0 tới L: kéo được, không đẩy được, như sợi dây thật |
| Vật thể `KINEMATIC` | 5 điểm điều khiển | không bị trọng lực hay va chạm tác động, chỉ đi đúng theo vận tốc mình đặt |
| `DampedRotarySpring` | lò xo ở khớp khi bật tự giữ thăng bằng | kéo khớp về góc lúc đứng thẳng, có giảm chấn để không rung mãi |

Vì sao điểm điều khiển được đặt **vận tốc** chứ không gán thẳng vị trí: pymunk cần biết dây đang bị giật nhanh hay chậm
để tính lực cho đúng. Tốc độ bị chặn ở 450 pixel / giây, nên tay giật quá mạnh cũng không làm robot bay vèo.

## 3. Tự giữ thăng bằng = "người lo ý định, máy lo đứng vững"

Khi bật (`assist = 1`), mỗi bước vật lý có thêm:

1. Lực nâng thân bằng 35% trọng lượng cả robot (như một sợi dây vô hình đỡ bớt).
2. Mô-men kéo thân về thẳng đứng: `mô-men = -Kp x góc nghiêng - Kd x tốc độ quay` (bộ điều khiển PD,
   Kd để không lắc qua lắc lại).
3. Lò xo xoay ở hông, gối, khuỷu.

Robot hình người thật cũng chia việc như vậy: người điều khiển ra ý định, bộ điều khiển bên dưới giữ thăng bằng.
Câu hỏi thí nghiệm ở giai đoạn 2: bật / tắt phần này thì người làm mẫu đều tay hơn bao nhiêu, AI học tốt hơn bao nhiêu.

## 4. Từ bàn tay ra 5 điểm điều khiển (controls.py)

1. Tâm lòng bàn tay = trung bình cổ tay và 4 gốc ngón (điểm 0, 5, 9, 13, 17). Chỉ dùng vùng giữa 60% ảnh webcam,
   nên không cần với tay ra tận mép.
2. Mỗi đầu ngón (điểm 4, 8, 12, 16, 20): điểm điều khiển = tâm + 520 x (đầu ngón − tâm). Nhân thêm 4/3 cho trục x
   vì ảnh webcam 640 x 480 không vuông.
3. Hiệu chỉnh (phím K): ghi nhớ dáng tay thả lỏng của bạn, từ đó dáng đó ứng với robot đứng yên.
   Mỗi người có bàn tay và thói quen giơ tay khác nhau, nên không có bước này thì người này thấy dây căng, người kia thấy dây chùng.
4. Lọc rung EMA: `mới = 0,5 x đo được + 0,5 x cũ`. Mượt hơn nhưng trễ thêm khoảng 1 khung hình.

## 5. Ghép hình vẽ vào khung vật lý (robot_art.py)

Mỗi bộ phận là một hình PNG nền trong suốt, vẽ thẳng đứng. Trên mỗi hình, mình đo sẵn khớp trên và khớp dưới nằm ở
bao nhiêu phần chiều cao (ví dụ cánh tay: vai ở 0,18, khuỷu ở 0,72). Sau đó:

1. Phóng / thu hình sao cho khoảng cách hai khớp trên hình bằng chiều dài khúc tay đó trong pymunk.
2. Mỗi khung hình: xoay hình theo góc của bộ phận (`body.angle`), dán sao cho khớp trên của hình trùng khớp trên thật.

Hình được thu sẵn ở cỡ gấp đôi rồi mỗi khung xoay + thu nhỏ một nửa (`rotozoom` có làm mượt) để viền không răng cưa.
Tay chân bị bóp hẹp bề ngang một chút cho dáng thon. Bên phải dùng hình bên trái lật ngang.

## 6. Dữ liệu ghi lại (episodes.py)

Giống phần 1, theo bố cục LeRobot: mỗi lượt là một file parquet, mỗi dòng một bước (1/30 giây).

- Quan sát: 36 số. Vị trí các bộ phận và 5 điểm điều khiển tính **so với thân**, để AI học "dáng" chứ không học thuộc
  toạ độ trên màn hình.
- Hành động: 10 số = toạ độ 5 điểm điều khiển chia cho kích thước màn chơi (khoảng 0..1).
  Khác phần 1 (3 hành động rời rạc, bài toán phân loại), ở đây AI phải đưa ra 10 số liên tục: bài toán **hồi quy**.

## 7. Kế hoạch

| Giai đoạn | Việc | Câu hỏi đo được |
| --- | --- | --- |
| 1 (đã làm thử) | robot, dây, tự giữ thăng bằng, thử thách "tới cờ, né đá", ghi demo | người chơi code tới cờ 20/20 lượt |
| 2 | AI học giật dây (hồi quy 10 số) từ demo; DAgger | cần bao nhiêu lượt mẫu? tự giữ thăng bằng giúp bao nhiêu? nhất quán có quan trọng hơn số lượt? |
| 3 | đấu 1 vs 1: 2–3 đòn, bot viết tay, "bóng của bạn" (AI học từ các trận bạn đánh) | "bóng" thắng bot bao nhiêu %? |
| Thêm | xoay lộn, combo, nhiều quái, RL tự đấu, hiệu ứng | |
