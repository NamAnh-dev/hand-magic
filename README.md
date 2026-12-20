# Hand Magic ✨ – dạy AI chơi game bằng cử chỉ tay

> Bạn làm mẫu bằng tay (webcam) hoặc bàn phím, mỗi lượt chơi được ghi lại như cách LeRobot ghi dữ liệu robot,
> rồi một mạng nơ-ron nhỏ học bắt chước và tự chơi những màn nó chưa thấy bao giờ.
> Bản v1 (hạt sáng điều khiển bằng 4 cử chỉ) vẫn còn nguyên ở cuối trang.

**In English:** A 2D physics runner (Pygame + pymunk) you can control with hand gestures (MediaPipe) or the keyboard.
Every run is recorded as an episode in a simplified LeRobot layout, and a small PyTorch policy is trained with
behavior cloning to play unseen levels. With scripted demonstrations, one consistent demo is enough to clear 100% of unseen levels, but demos with human-like timing noise make the policy jump late (52% of its jumps on harder levels are past the safe window) and going from 10 to 50 demos does not fix it. Relabeling the same states with consistent labels restores 100%, and a lower jump threshold (0.2–0.3) clears 95–100% of hard levels, so the policy "knows" when to jump but argmax waits too long. Results are measured on 100 + 100 unseen levels with 3 training seeds and reproduce exactly.
Python, 100 tests, runs on CPU, with a Streamlit web demo.

**Trạng thái:** phần 1 của v2 xong (20/12/2026). Phần 2 "robot rối dây" đang làm (xem mục "Phần 2" gần cuối trang). Game, ghi dữ liệu, train và đo đều chạy được. 100 test (gồm cả phần 2;
1 test cần model MediaPipe tự bỏ qua khi chưa tải), `ruff` sạch. Dữ liệu làm mẫu hiện do người chơi viết bằng code tạo ra; phần làm mẫu bằng tay thật qua webcam
(30–50 lượt) là bước tiếp theo, hướng dẫn ở mục "Làm mẫu bằng tay thật".

![AI tự chơi: nhân vật tím đang nhảy, khung bên phải là xác suất thật của mạng nơ-ron cho từng hành động](reports/anh_game.png)

## Kết quả

Câu chuyện chính: **người làm mẫu nhất quán quan trọng hơn số lượt làm mẫu.** Khi người làm mẫu lúc nhảy sớm
lúc nhảy muộn, AI học được "trung bình" của họ và nhảy muộn. Thêm từ 10 lên 50 lượt mẫu cũng không sửa được.

![Hai AI chơi cùng một màn: trên học từ người làm mẫu nhất quán và qua màn, dưới học từ người làm mẫu lúc sớm lúc muộn và chạm gai](reports/so_sanh.gif)

Mỗi AI được đo trên 100 màn "thường" và 100 màn "lạ" chưa thấy bao giờ, 3 lần train với seed khác nhau.
Số trong ngoặc là thấp nhất – cao nhất qua 3 lần.

| Người làm mẫu (bằng code) | Tự họ qua màn (thường / lạ) | AI học từ 1 lượt | 5 lượt | 10 lượt | 30 lượt | 50 lượt |
| --- | --- | --- | --- | --- | --- | --- |
| `chuan`: luôn nhảy giữa cửa sổ an toàn | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% |
| `hoi_lech`: lệch tối đa nửa cửa sổ | 100% / 86% | 92% / 66% | 97% / 70% | 100% / 95% | 100% / 100% | 100% / 100% |
| `giong_nguoi`: lúc sớm lúc muộn | 98% / 48% | 60% / 2% | 26% / 0% | 60% / 0% | 60% / 0% | 74% (24–100%) / 2% |

(Ô AI: % qua màn thường / màn lạ, trung bình 3 lần train.)

Những điều đo được:

- **Độ chính xác từng bước gần như vô nghĩa.** "Luôn chạy, không bao giờ nhảy" đã đúng 98,0% số bước và qua 0% số màn.
  AI học từ người làm mẫu `giong_nguoi` có độ chính xác 97–98% mà chỉ qua 26–74% màn thường.
- **Người làm mẫu nhất quán thì rất ít mẫu là đủ:** 1 lượt mẫu `chuan` đã qua 100% màn thường và màn lạ.
  Với `hoi_lech`, số lượt mẫu có tác dụng rõ: màn lạ từ 66% (1 lượt) lên 95% (10 lượt) và 100% (30 lượt).
  AI còn giỏi hơn người làm mẫu của nó (100% so với 86% ở màn lạ). Mình nghĩ là vì argmax luôn chọn thời điểm nhảy
  "phổ biến nhất", nên khử bớt độ lệch ngẫu nhiên của người làm mẫu.
- **AI thua vì nhảy muộn, đúng như lý thuyết.** Mỗi lần AI bật nhảy, mình so khoảng cách lúc đó với cửa sổ an toàn.
  AI học từ `giong_nguoi` (chọn bằng argmax) không bao giờ nhảy sớm; 8% số lần nhảy ở màn thường và 52% ở màn lạ là nhảy muộn, quá điểm muộn nhất vẫn còn an toàn.
  AI học từ `chuan` nhảy trong cửa sổ 100% số lần. Bốc thăm thì lệch về cả hai phía (5% sớm, 6% muộn ở màn thường).
- **Kiểm chứng 1: thủ phạm là nhãn, không phải thiếu tình huống.** Giữ nguyên đúng những tình huống người làm mẫu
  `giong_nguoi` đã đi qua, chỉ thay nhãn bằng nhãn của người chơi chuẩn: AI lên 100% / 100% (cả 10 và 50 lượt mẫu,
  cả 3 lần train), so với 60% / 0% và 74% / 2% khi giữ nhãn gốc.
- **Kiểm chứng 2: AI "biết" lúc cần nhảy, argmax chờ quá lâu.** Xác suất "đứng" của mạng gần như bằng 0, nên argmax
  đúng là "nhảy khi xác suất nhảy vượt 50%". Nhìn trên màn đo (chỉ để phân tích), hạ ngưỡng xuống 0,2–0,3 thì cả 3 lần
  train qua 95–100% màn lạ thay vì 0–4%. Nhưng chọn ngưỡng một cách trung thực (trên màn kiểm định, chỉ có màn thường)
  thì chỉ cứu được lần train hỏng (màn thường 24% → 100%, màn lạ 0% → 88%); hai lần kia đã qua 100% màn kiểm định ở
  ngưỡng 50% nên không có tín hiệu để hạ. Muốn chọn đúng ngưỡng thì màn kiểm định phải đủ khó.
- **Bốc thăm theo xác suất thay vì argmax** cho kết quả ổn định hơn (49–64% màn thường ở mọi cỡ dữ liệu; từ 10 lượt
  mẫu trở lên, 3 lần train chỉ chênh nhau vài điểm) nhưng trung bình không tốt hơn, và vẫn kém xa người làm mẫu (98%).
- **Argmax rất "may rủi":** cùng 50 lượt mẫu `giong_nguoi`, 3 lần train cho 100%, 99% và 24% màn thường. Khi hai hành động
  có xác suất gần nhau, một thay đổi nhỏ của trọng số đủ đổi hẳn hành vi, nên train một lần rồi báo một con số là dễ sai.
- **Màn lạ: AI hỏng vì gai cao.** Đổi từng yếu tố một, AI học từ 50 lượt `giong_nguoi` qua 38% màn chỉ có gai cao hơn,
  66% màn chỉ có hố rộng hơn, 65% màn chỉ có vật cản sát nhau hơn, và 2% màn có cả ba. Người làm mẫu của nó qua
  95%, 90%, 66%. Gai cao làm cửa sổ nhảy hẹp lại, nên nhảy muộn vài pixel là chạm.
- **Lỗi tích luỹ:** AI qua từng vật cản với xác suất khoảng 94–95%, nhưng một màn có khoảng 10 vật cản nên chỉ qua cả màn
  53–74%. Công thức p^k (k = số vật cản) dự đoán khá sát: 53% so với 53% đo được (bốc thăm, 50 lượt mẫu).
- **DAgger** (AI tự chơi 10 màn, người chơi code chuẩn chấm lại hành động đúng ở những tình huống AI gặp) đưa AI từ 60% lên
  100% màn thường chỉ sau 1 vòng, và 100% màn lạ sau 2 vòng. Nhóm đối chứng thêm đúng bấy nhiêu màn làm mẫu chuẩn cần
  3 vòng mới tới 100% / 100%. Lợi thế của DAgger ở đây có thật nhưng nhỏ, vì nhãn chuẩn nhất quán đã giúp rất nhiều.

Số liệu đầy đủ (từng seed, từng kiểu thua): `reports/ket_qua.md` và các file CSV trong `reports/`.
Chạy lại: `python -m src.runner.experiment` (khoảng 20 phút trên CPU; chạy hai lần ra số giống hệt nhau).

## Demo web: tự dạy AI ngay trên trình duyệt

`app/streamlit_app.py` (link chạy thật sẽ thêm khi đưa lên Streamlit Community Cloud). Chọn người làm mẫu (nhất quán,
hơi lệch, lúc sớm lúc muộn), số lượt làm mẫu và cách AI chọn hành động (argmax hoặc ngưỡng nhảy 0,25). App dạy mạng
nơ-ron vài giây trên CPU, đo nhanh trên 30 màn thường + 30 màn lạ chưa thấy, rồi cho xem AI chơi một màn kèm biểu đồ
"AI nghĩ gì": xác suất nhảy ở từng bước, tô xanh lúc đang ở trong cửa sổ an toàn, chấm trắng lúc AI bật nhảy. Nhìn
biểu đồ là thấy AI học từ người làm mẫu lúc sớm lúc muộn nhảy muộn ra sao, và hạ ngưỡng thì sửa được thế nào.
Bản web không dùng webcam; muốn tự làm mẫu bằng tay thì chạy game trên máy.

```powershell
python -m streamlit run app/streamlit_app.py
```

## Cách hoạt động

```
Người làm mẫu ──► game (pymunk) ──► episode: (12 số quan sát, hành động) mỗi bước + kết quả ──► data/demos/
(tay qua webcam,                                                                                   │
 bàn phím, hoặc                                                                                    ▼
 người chơi code)       AI tự chơi màn mới ◄── mạng 2 lớp ẩn (PyTorch, CPU) ◄── behavior cloning
                               │
                               └──► đo trên 100 màn thường + 100 màn "lạ" chưa thấy bao giờ
```

- **Thế giới:** nhân vật chạy sang phải, nhảy qua khối gai (chạm là thua) và hố (rơi là thua). Màn sinh ngẫu
  nhiên từ seed. Màn "lạ" có gai cao và rộng hơn, hố rộng hơn, vật cản sát nhau hơn (phần lớn nằm ngoài những gì AI
  thấy lúc học). Thêm ba kiểu màn chỉ đổi một yếu tố (`gai_cao`, `ho_rong`, `sat_nhau`) để biết AI hỏng vì đâu.
- **AI nhìn gì:** 12 con số (vận tốc, có đứng trên đất không, và khoảng cách, chiều cao, bề rộng của 2 vật cản
  sắp tới). Khoảng cách là tương đối nên học ở màn này dùng được ở màn khác.
- **Hành động:** đứng / chạy / nhảy. Cử chỉ tay: ✋ xoè = chạy, ☝️ chỉ = nhảy, ✊ nắm = đứng.
  Bàn phím: giữ → để chạy, Space để nhảy.
- **Người chơi bằng code:** tính "cửa sổ an toàn" từ công thức vật lý (lúc nào nhảy thì chắc chắn qua).
  Có ba kiểu: `chuan` (luôn nhảy giữa cửa sổ), `hoi_lech`, `giong_nguoi` (lúc sớm lúc muộn trong cả cửa sổ).
- **DAgger:** cho AI tự chơi, người chơi code chấm lại hành động đúng ở đúng những tình huống AI gặp, train lại.
- **Đồ hoạ:** vẽ hoàn toàn bằng code, kiểu "neural arcade": nền nhiều lớp (sao, mạng nơ-ron mờ, dãy nhà), nhân vật có
  hoạt ảnh, bụi, mảnh vỡ, rung màn hình. Khi AI chơi: khung "AI đang quyết định" hiện xác suất thật của mạng ở từng
  bước, có vạch 50% trên thanh "nhảy" (argmax chỉ nhảy khi vượt vạch), và tia chấm chấm cho thấy AI đang "nhìn" khoảng
  cách tới 2 vật cản nào. Dải xanh là cửa sổ nhảy an toàn (bật / tắt bằng phím C). Phần vẽ nằm riêng trong
  `visuals.py`, không đụng tới vật lý.

Giải thích chi tiết (công thức cửa sổ nhảy, vì sao AI nhảy muộn, lỗi tích luỹ): `study_vi/DOC_TRUOC.md`, phần B.

## Chạy thử

```powershell
cd hand-magic
pip install -r requirements.txt
python -m pytest -q
```

Chơi và xem:

```powershell
python -m src.runner.game                       # chơi bằng bàn phím
python -m src.runner.game --control tay         # chơi bằng cử chỉ tay qua webcam
python -m src.runner.game --control code        # xem người chơi bằng code
python -m src.runner.game --kind la             # màn "lạ", khó hơn
```

Trong game: Space (hoặc giữ tay xoè) = bắt đầu, R = chơi lại màn, N = sang màn khác, C = bật / tắt cửa sổ nhảy
an toàn, Esc = thoát. Sau khi chạy thí nghiệm, xem hai AI đã học: `python -m src.runner.game --control ai`
(mặc định `models/ai_chuan_50.pt`) hoặc thêm `--model models/ai_giong_nguoi_50.pt --kind la` để xem AI nhảy muộn.

Dạy AI rồi xem nó chơi (khoảng 1 phút):

```powershell
python -m src.runner.make_demos --style chuan --count 10
python -m src.runner.train --demos data/demos/code_chuan --out models/ai_chuan.pt
python -m src.runner.game --control ai --model models/ai_chuan.pt
```

Chạy lại toàn bộ thí nghiệm (ghi vào `reports/`): `python -m src.runner.experiment`.
Thử nhanh vài giây để xem code chạy (không ghi đè `reports/`): `python -m src.runner.experiment --quick`.

## Làm mẫu bằng tay thật

Đây là phần mình sẽ tự làm, cần webcam và khoảng 30–45 phút:

1. Ngồi chỗ đủ sáng, chỉ để một tay trong khung hình. Chơi thử vài màn không ghi để quen:
   `python -m src.runner.game --control tay`
2. Ghi 30–50 lượt vào một bộ dữ liệu riêng (mỗi lượt tự lưu khi qua màn hoặc thua, kể cả lượt thua):
   `python -m src.runner.game --control tay --record data/demos/tay_nguoi_01`
3. Train và đo trên 100 màn thường + 100 màn lạ: `python -m src.runner.train --demos data/demos/tay_nguoi_01 --out models/ai_tay.pt`
4. Xem AI học từ tay mình chơi: `python -m src.runner.game --control ai --model models/ai_tay.pt`
5. Để so công bằng với người chơi code, train thêm với 5, 10, 30 lượt đầu (chép một phần thư mục ra bộ mới) và
   ghi số vào bảng kết quả. Làm thêm một bộ bằng bàn phím (`--control ban_phim`) để so tay với phím.

Điều đáng xem: người thật thiếu nhất quán hơn người chơi code "giong_nguoi" nhiều (và có độ trễ của webcam,
khoảng 30 ms nhận diện tay), nên rất có thể AI học từ tay sẽ dính đúng lỗi "nhảy muộn" ở bảng trên.

## Cấu trúc

| File | Làm gì |
| --- | --- |
| `src/runner/level.py` | Sinh màn chơi từ seed: gai và hố, kiểu "thuong" và "la". |
| `src/runner/world.py` | Thế giới pymunk: chạy, nhảy, va chạm, thắng / thua, 12 số quan sát. Không vẽ gì. |
| `src/runner/demo_player.py` | Người chơi bằng code: tính cửa sổ nhảy an toàn; `expert_action` để chấm DAgger. |
| `src/runner/episodes.py` | Ghi lượt chơi thành episode, lưu / đọc theo bố cục LeRobot (parquet + jsonl). |
| `src/runner/policy.py` | Mạng nơ-ron, train behavior cloning, cho AI chơi (từng màn hoặc nhiều màn cùng lúc), DAgger. |
| `src/runner/experiment.py` | Các thí nghiệm, ghi `reports/`. |
| `src/runner/make_demos.py`, `train.py` | Sinh bộ dữ liệu mẫu bằng code; train từ một bộ dữ liệu bất kỳ. |
| `src/runner/controls.py` | Phím / cử chỉ → hành động (hàm thuần, test được). |
| `src/runner/hand_input.py` | Đọc webcam + MediaPipe ở luồng riêng để game không bị giật. |
| `src/runner/game.py` | Cửa sổ Pygame: ai điều khiển, khi nào ghi dữ liệu. |
| `src/runner/visuals.py` | Toàn bộ phần vẽ: nền, nhân vật, hiệu ứng, bảng thông tin, màn hình đầu, bảng kết quả. |
| `src/runner/record_gif.py` | Quay GIF không cần mở cửa sổ, ghép hai AI cùng một màn để so sánh. |
| `src/runner/replay.py` | Cho AI chơi một màn, vừa quay GIF vừa ghi xác suất từng bước (cho app web). |
| `app/streamlit_app.py` | App web: tự dạy AI, xem AI chơi và "AI nghĩ gì", xem kết quả đầy đủ. |
| `src/gestures.py`, `src/tracker.py` | Từ v1: 21 điểm bàn tay → cử chỉ; bọc MediaPipe. |
| `tests/` | 79 test pytest, không cần webcam, không mở cửa sổ. |

## An toàn và riêng tư

Hình ảnh webcam chỉ dùng để nhận cử chỉ, không lưu và không gửi đi đâu. Episode chỉ chứa 12 con số mỗi bước,
hành động và kết quả, không có ảnh. Thư mục `data/` không được đưa lên GitHub.

## Giới hạn

- Đây là mô phỏng 2D, không phải robot thật. AI nhìn 12 con số đã tính sẵn chứ không nhìn ảnh, nên bài toán
  dễ hơn nhiều so với robot thật (không có nhiễu cảm biến, không phải tự nhận ra vật cản).
- Mọi số liệu hiện tại đến từ người chơi viết bằng code. Độ "giống người" của kiểu `giong_nguoi` chỉ là giả định
  (nhảy ngẫu nhiên đều trong cửa sổ an toàn); người thật còn có độ trễ, mỏi tay, nhận nhầm cử chỉ.
- Nhân vật chỉ chạy sang phải với tốc độ cố định, nên "đứng" gần như không bao giờ cần. Game đơn giản có chủ ý
  để thấy rõ từng hiện tượng.
- DAgger ở đây dùng người chơi code làm chuyên gia chấm điểm (miễn phí, nhất quán tuyệt đối). Với người thật,
  chấm từng bước rất tốn công.
- Lượt làm mẫu bị hỏng bị bỏ khi train (giống cách thường làm với dữ liệu người thật), nên dữ liệu thiếu đúng những ca
  sát biên. Với `giong_nguoi` chỉ 2 trong 52 lượt bị bỏ, nhưng với người thật con số này sẽ lớn hơn.
- 3 lần train là ít khi kết quả dao động mạnh như argmax ở trên; khoảng thấp nhất – cao nhất trong bảng nên đọc kèm.
- Trong lúc thử nghiệm đầu, mình đã nhìn kết quả trên các màn đo khi quyết định train theo số lần cập nhật cố định thay vì
  theo số epoch (để so công bằng giữa các cỡ dữ liệu). Ngoài quyết định đó, không tham số nào được chỉnh theo màn đo.

## Bước tiếp theo

1. Làm mẫu bằng tay thật 30–50 lượt (mục ở trên), so với bàn phím và với người chơi code.
2. Thử action chunking: dự đoán cả đoạn hành động sắp tới, xem có sửa được lỗi "nhảy muộn" khi dữ liệu thiếu nhất quán.
3. Thử HG-DAgger với người thật: AI chơi, người giơ tay cầm lái lại khi thấy AI sắp hỏng, chỉ ghi đoạn người sửa.
4. Quay GIF người chơi bằng tay thật qua webcam (GIF hiện tại là AI chơi, quay bằng `record_gif.py`).

## Phần 2 (đang làm): robot rối dây điều khiển bằng 5 ngón tay

![Robot giáp đỏ treo trên 5 sợi dây phát sáng, đang đi tới cờ và né đá rơi](reports/robot_roi.gif)

Ý tưởng: bàn tay bạn là người giật dây, robot là con rối. Mỗi đầu ngón tay (MediaPipe) giữ một sợi dây:
ngón cái → tay trái, ngón trỏ → gối trái, ngón giữa → đầu, ngón áp út → gối phải, ngón út → tay phải.
Đưa cả bàn tay lên cao thì robot bay lên, sang ngang thì robot bị kéo đi, giơ / gập từng ngón thì nhấc / thả từng tay
chân. Mục tiêu cuối: **AI học cách giật dây từ cách bạn giật dây**, rồi đấu 1 vs 1 với "bóng" của chính bạn.

Đã có (giai đoạn 1, làm thử):

- Thế giới vật lý pymunk: robot 9 bộ phận nối bằng khớp xoay có giới hạn góc; 5 dây là `SlideJoint` (chỉ kéo, không
  đẩy, lực tối đa có giới hạn để mô phỏng không "nổ"); điểm điều khiển là vật thể kinematic, chạy tối đa 450 pixel / giây.
- **Tự giữ thăng bằng** (bật / tắt được): lực nâng nhẹ ở thân + mô-men giữ thân thẳng (kiểu PD) + lò xo xoay ở khớp.
  Tắt đi thì thả dây là robot sụp như rối thật. Đây sẽ là một biến trong thí nghiệm: người lo ý định, máy lo đứng vững.
- Hình robot giáp đỏ: 6 bộ phận vẽ sẵn (PNG nền trong suốt, tạo bằng công cụ tạo ảnh rồi tách nền, ở `src/puppet/art/`).
  Mỗi khung hình, từng bộ phận được xoay theo góc của nó trong pymunk và đặt sao cho khớp trên hình trùng khớp thật,
  nên hình luôn bám đúng khung vật lý (`src/puppet/robot_art.py`).
- Thử thách 1 "Tới cờ, né đá rơi": đá được báo trước 1 giây rồi mới rơi, trúng đầu / thân mất 1 trong 3 mạng, 45 giây.
- Chơi bằng tay: ảnh webcam trải kín màn hình, 5 sợi dây cam phát sáng đi ra từ đúng 5 đầu ngón tay của bạn.
  Thấy tay là dây tự buộc vào ngón tay rồi tự thu ngắn cho tới khi robot đứng dưới bàn tay (bấm K để buộc lại).
  Có thẻ AGENT / STATUS cạnh đầu robot và khung log kiểu terminal ghi sự kiện thật (thấy tay, đá sắp rơi, bị trúng).
- Điều khiển bằng chuột + phím A S D F G,
  hoặc người chơi bằng code (đi tới cờ, chạy nhanh khi thấy đá sắp rơi: tới cờ 20/20 lượt thử).
- Ghi episode kiểu LeRobot: 36 số quan sát (dáng robot so với thân, điểm điều khiển, viên đá gần nhất, khoảng cách tới cờ),
  hành động là 10 số (toạ độ 5 điểm điều khiển).

Chạy thử:

```bash
python -m src.puppet.game                       # chuột + phím
python -m src.puppet.game --control tay         # 5 ngón tay qua webcam (giơ tay phải, lòng bàn tay vào camera)
python -m src.puppet.game --control code        # xem người chơi bằng code
python -m src.puppet.game --assist 0            # tắt tự giữ thăng bằng
python -m src.puppet.game --control tay --record data/puppet/tay_01   # vừa chơi vừa ghi demo
python -m src.puppet.make_demos --count 20      # ghi 20 lượt của người chơi code
python -m src.puppet.record_gif                 # quay lại GIF ở trên
```

Chưa có: AI học giật dây (giai đoạn 2), đấu 1 vs 1 (giai đoạn 3), số liệu với người thật. Thiết kế và các câu hỏi thí
nghiệm ở `study_vi/ROBOT_ROI.md`.

## Phần 1: app hạt sáng bằng cử chỉ tay (v1)

Chạy: `python -m src.app`. Webcam nhận diện tay (MediaPipe, khoảng 30 ms mỗi khung hình trên máy phát triển),
phân loại 4 cử chỉ bằng luật hình học và biến thành hiệu ứng hạt sáng. Phím t = đo độ chính xác cử chỉ,
q = thoát. Độ chính xác trên người thật **chưa đo** (cần 5–10 người, mỗi người một mã ẩn danh:
`python -m src.app --participant nguoi_02`, rồi `python -m src.report`).

| Cử chỉ | Hiệu ứng | Trong game v2 |
| --- | --- | --- |
| ✋ Xoè tay | Phun hạt xanh từ lòng bàn tay | Chạy |
| ☝️ Chỉ tay | Vẽ vệt vàng theo đầu ngón trỏ | Nhảy |
| 🤏 Chụm tay | Hút mọi hạt về chỗ chụm | Đứng |
| ✊ Nắm tay | Nổ tung (một lần, lúc vừa nắm) | Đứng |

Giới hạn đã biết của v1: ngưỡng trong `gestures.py` chọn bằng tay giả, chưa chỉnh trên tay thật; ngón cái chưa
dùng (trừ cử chỉ chụm); tay nghiêng ngang hoặc quay mu bàn tay về camera có thể bị nhầm; chữ trên cửa sổ
OpenCV không có dấu. Chi tiết: `study_vi/DOC_TRUOC.md`, phần A.

## Giấy phép

Code dùng giấy phép [MIT](LICENSE). Dữ liệu và model bên thứ ba giữ giấy phép riêng của nguồn gốc.
