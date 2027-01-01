# Đọc trước – Hand Magic

## Bản đồ học (đọc phần này trước tiên)

Thời lượng gợi ý: **1 tuần** (tuần 6 của `LO_TRINH_HOC.md`). Project có 3 tài liệu, đọc theo thứ tự:

| Thứ tự | Tài liệu | Nội dung | Thời gian |
| --- | --- | --- | --- |
| 1 | File này, **Phần A** (mục 1–7) | App cử chỉ tay v1: 21 điểm bàn tay, luật nhận cử chỉ, hạt sáng, đo độ chính xác | 1 buổi |
| 2 | File này, **Phần B** (mục 8–19) | **Lõi AI cho CV:** game vật lý, dữ liệu làm mẫu, behavior cloning, lỗi tích luỹ, DAgger, cách đọc `reports/ket_qua.md` | 3 buổi |
| 3 | `ROBOT_ROI.md` | Robot rối dây trong pymunk (phần 2, bản Python) | 1 buổi |
| 4 | `WEB_3D.md` | Bản web 3D (JavaScript): Web Worker, lọc One Euro, giật dây, đo hiệu năng | 1 buổi (tuỳ chọn cho DS / AI) |

**Mục tiêu khi học xong:** không nhìn code, bạn giải thích được (1) behavior cloning thực chất là phân loại có giám sát,
(2) vì sao độ chính xác 98% từng bước vẫn qua màn 2%, (3) vì sao **1 lượt mẫu nhất quán thắng 50 lượt mẫu lúc sớm lúc
muộn**, (4) lỗi tích luỹ (compounding error) và DAgger sửa nó thế nào.

### Role và kỹ năng project chứng minh

| Role | Kỹ năng | Ở đâu |
| --- | --- | --- |
| **ML Engineer** (chính) | PyTorch: tự train mạng nhỏ, lưu / nạp model, đánh giá có seed, reproducible | `src/runner/policy.py`, `experiment.py` |
| ML / Robotics | Imitation learning (behavior cloning, DAgger), dữ liệu kiểu LeRobot | `src/runner/episodes.py`, `policy.py` |
| Data Scientist | Thiết kế thí nghiệm có kiểm soát (cô lập nguyên nhân bằng đổi nhãn), phân tích lỗi theo thời điểm | `experiment.py`, `reports/*.csv` |
| Computer Vision | MediaPipe hand landmarks, cử chỉ bằng hình học, luồng riêng cho webcam | `src/gestures.py`, `tracker.py`, `runner/hand_input.py` |
| Frontend (phụ) | Three.js, Web Worker, lọc rung, tự kiểm tra bằng webcam giả | `web/` |

### Kiến thức nền cần học (theo thứ tự)

1. **Toạ độ ảnh, vector, khoảng cách, góc** giữa các điểm (đủ để hiểu cử chỉ từ 21 điểm bàn tay).
2. **MediaPipe Hand Landmarker** trả về gì (đọc trang Google AI Edge "Hand landmarks detection").
3. **Vật lý 2D cơ bản:** vận tốc, gia tốc, trọng lực; pymunk (body, shape, constraint).
4. **Mạng nơ-ron MLP + softmax + cross-entropy** trong PyTorch: `nn.Module`, `optimizer.step()`, vòng lặp train.
   (PyTorch tutorial "Learn the Basics"; 3Blue1Brown "Neural networks" chương 1–3)
5. **Supervised learning vs imitation learning vs reinforcement learning** — khác nhau ở đâu.
6. **Behavior cloning**, **distribution shift / compounding error**, **DAgger** (bài giảng CS285 Berkeley, lecture 2,
   phần đầu; hoặc bài gốc Ross et al. 2011, chỉ cần đọc phần giới thiệu).
7. **argmax vs bốc thăm (sampling)** từ phân phối xác suất; ngưỡng quyết định.
8. **Thí nghiệm có seed:** vì sao chạy 3 seed, báo cáo trung bình và thấp nhất–cao nhất.

### Bảng file (tất cả file code, theo nhóm)

**v1 – app cử chỉ tay (Phần A):**

| File | Làm gì | Test bảo vệ |
| --- | --- | --- |
| `src/tracker.py` | Bọc MediaPipe: ảnh → 21 điểm mỗi bàn tay (tự tải model ~8 MB lần đầu) | `test_tracker_runs_on_blank_frame` |
| `src/gestures.py` | Luật hình học: đếm ngón duỗi, phân loại xoè / chỉ / nắm / chụm | `test_classify_gesture`, `test_hand_far_from_camera_gives_same_result`, `test_pinch_detection` |
| `src/particles.py` | Hệ thống hạt sáng (vị trí, vận tốc, tuổi thọ) | `test_particle_limit`, `test_attract_and_explode` |
| `src/evaluation.py` | Đo độ chính xác cử chỉ trên người thật (màn hình yêu cầu, người làm theo) | `test_accuracy_by_person_and_confusion`, `test_participant_name_cannot_escape_results_folder` |
| `src/report.py` | Gộp kết quả đo của nhiều người trong `results/` | `test_report_prints_summary` |
| `src/app.py` | Vòng lặp webcam: nhận tay → cử chỉ → hiệu ứng | `test_process_frame_with_fake_hands` |

**v2 – "Dạy AI bằng tay" (Phần B, lõi cho CV):**

| File | Làm gì | Test bảo vệ |
| --- | --- | --- |
| `src/runner/level.py` | Sinh màn chơi (gai, hố) theo seed; màn "thường" và màn "lạ" | `test_same_seed_gives_same_level`, `test_obstacles_follow_the_ranges_and_do_not_overlap` |
| `src/runner/world.py` | Thế giới vật lý pymunk, **quan sát 12 số**, cửa sổ nhảy an toàn; không vẽ gì (chạy nhanh khi train) | `test_observation_has_twelve_numbers_and_sees_the_next_obstacle`, `test_jump_only_works_from_the_ground`, `test_jump_window_is_not_empty_for_every_obstacle` |
| `src/runner/controls.py` | Phím / cử chỉ → hành động (đứng, chạy, nhảy) | `test_gestures_map_to_actions`, `test_keys_map_to_actions` |
| `src/runner/demo_player.py` | Người làm mẫu bằng code: kiểu "chuẩn", "hơi lệch", "giống người" (lúc sớm lúc muộn) | `test_clean_scripted_player_passes_every_level`, `test_noisy_player_jumps_at_different_moments` |
| `src/runner/episodes.py` | Ghi mỗi lượt chơi thành episode kiểu LeRobot; đổi sang mảng để train | `test_save_and_load_keeps_everything`, `test_episodes_to_arrays_shapes` |
| `src/runner/make_demos.py` | Cho người chơi code chơi nhiều lượt, **chỉ giữ lượt thành công** | `test_make_demos_keeps_only_successful_runs` |
| `src/runner/policy.py` | **Behavior cloning:** MLP nhỏ, train cross-entropy; argmax / bốc thăm / ngưỡng; DAgger | `test_always_run_already_has_high_accuracy`, `test_trained_model_copies_the_demos_and_plays`, `test_threshold_rule_jumps_earlier_than_argmax`, `test_dagger_round_labels_states_the_ai_visits` |
| `src/runner/train.py` | Train từ một bộ demo rồi đo luôn | – |
| `src/runner/experiment.py` | **Toàn bộ thí nghiệm** (~30 phút CPU): số lượt mẫu, màn lạ, kiểu người làm mẫu, đổi nhãn, ngưỡng, DAgger → `reports/` | `test_tiny_experiment_writes_a_report`, `test_jump_timer_flags_a_late_jump`, `test_relabeled_demos_keep_the_same_situations_but_consistent_labels` |
| `src/runner/hand_input.py` | Đọc cử chỉ webcam ở **luồng riêng** (MediaPipe ~30 ms/khung, không chặn game) | – (cần webcam) |
| `src/runner/game.py`, `visuals.py` | Cửa sổ Pygame và phần vẽ (chỉ đọc trạng thái, không sửa) | `test_renderer_draws_every_screen_without_a_window` |
| `src/runner/replay.py` | Cho AI chơi một màn, ghi "AI nghĩ gì" từng bước (cho app web) | `test_replay_returns_a_gif_and_one_row_per_step` |
| `src/runner/record_gif.py` | Quay GIF không cần mở cửa sổ (ảnh trong README) | – (công cụ) |
| `app/streamlit_app.py` | App web: chọn người làm mẫu, dạy AI vài giây, xem AI chơi + xác suất | `test_app_has_three_tabs`, `test_teach_tab_shows_accuracy_and_pass_rates` |

**Phần 2 – robot rối dây (đọc `ROBOT_ROI.md`):** `src/puppet/robot.py` (thân robot + 5 dây trong pymunk),
`controls.py` (bàn tay → 5 điểm điều khiển), `world.py` (thử thách tới cờ, né đá), `hand_points.py` (vị trí từng đầu
ngón, luồng riêng), `episodes.py`, `make_demos.py`, `robot_art.py` (ghép hình vẽ vào khung vật lý), `visuals.py`,
`hud.py` (thẻ AGENT, khung log), `game.py`, `record_gif.py`. Test: `tests/test_puppet.py` (24 test, ví dụ
`test_slack_strings_robot_collapses_without_assist_but_stands_with_assist`, `test_strings_only_pull_and_never_stretch_much`).

**Bản web 3D (đọc `WEB_3D.md`):** `web/js/main.js` (vòng lặp), `hand.js` + `hand_worker.js` (MediaPipe ở Web Worker),
`gestures.js` (độ gập ngón, mốc tay thẳng, lọc One Euro), `motion.js` (đoán vị trí giữa hai lần đo, làm mượt),
`robot.js` + `nhan_vat.js` (nhân vật Mixamo, trộn clip), `strings.js` (vẽ dây), `hud.js`. Công cụ trong `web/tools/`:
`chay_web.py` (server không cache), `thu_webcam_gia.py` (tự kiểm tra bằng video bàn tay thật làm webcam giả),
`quay_gif.py` / `quay_giat_day.py` (quay GIF bằng Playwright), `so_sanh_kieu.py` (ảnh so sánh 3 kiểu nhân vật).
Test: `node --test web/tests/*.test.mjs` (34 test).

### Chạy lại từ đầu

```powershell
cd hand-magic   # thu muc da clone
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q                                  # 103 test Python
python -m src.runner.experiment --quick              # thử nhanh vài giây, không ghi đè reports/
python -m src.runner.experiment                      # toàn bộ thí nghiệm, ~30 phút CPU, ghi reports/
python -m src.runner.make_demos --style chuan --count 10
python -m src.runner.train --demos data/demos/code_chuan --out models/ai_chuan.pt
python -m src.runner.game --control ai --model models/ai_chuan.pt
python -m src.runner.game --control tay              # chơi bằng cử chỉ tay qua webcam
python -m streamlit run app/streamlit_app.py
python web/tools/chay_web.py                         # bản web 3D, mở http://localhost:8506
```

Bản web 3D đang chạy công khai: https://namanh-dev.github.io/hand-magic/

### Giới hạn (nói thẳng khi phỏng vấn)

- Dữ liệu làm mẫu của v2 do **người chơi bằng code** tạo (có mô phỏng "giống người"), **chưa có người thật** làm mẫu qua webcam.
- Là mô phỏng 2D với **12 số quan sát**, không phải robot thật, không học từ ảnh.
- v1 chưa đo độ chính xác cử chỉ trên đủ nhiều người thật.
- Ngưỡng 0,2–0,3 nhìn trên màn đo; ngưỡng chọn trung thực trên màn kiểm định chỉ cứu 1/3 lần train.
- Bản web 3D chưa có phần AI; mới tự kiểm tra bằng một video bàn tay thật làm webcam giả.

### Dòng CV mẫu (tiếng Anh)

> **Hand Magic v2 – teaching an AI to play by hand demonstrations** (PyTorch, behavior cloning, DAgger, pymunk, MediaPipe, Streamlit)
> - Built a 2D physics runner controlled by hand gestures (MediaPipe), recorded every run as a LeRobot-style episode
>   dataset and trained an MLP policy by behavior cloning; evaluated on 100 + 100 unseen levels with 3 seeds.
> - Showed demonstration consistency matters more than quantity: 1 consistent demo cleared 100% of unseen levels, while
>   50 demos with human-like timing noise reached only 74% / 2% despite 98% per-step accuracy; relabeling the same states
>   with consistent labels restored 100%, isolating multimodal labels as the cause.
> - Traced failures to late jumps (52% of jumps on hard levels past the safe window); a 0.2–0.3 threshold cleared
>   95–100% of hard levels. DAgger reached 100% / 100% in 2 rounds vs 3 for a matched-data control. 79 tests, CI.

### Tự kiểm tra trước khi sang ViScamBench

- ☐ Giải thích được 12 số quan sát và 3 hành động; vì sao "luôn chạy" đã có độ chính xác 98%.
- ☐ Đọc được bảng "Số lượt làm mẫu so với % qua màn" và giải thích hàng `giong_nguoi`.
- ☐ Giải thích được thí nghiệm đổi nhãn chứng minh nguyên nhân là nhãn thiếu nhất quán (không phải thiếu dữ liệu).
- ☐ Giải thích được công thức lỗi tích luỹ p^k và DAgger bằng lời.
- ☐ Làm xong bài tập ở mục 18; trả lời trôi các câu ở mục 19.
- ☐ Nói pitch 30 giây bằng tiếng Anh.

---

File này có hai phần:

- **Phần A** (mục 1–7): app cử chỉ tay v1. Đọc trước vì phần B dùng lại cử chỉ tay.
- **Phần B** (mục 8–19): v2 "Dạy AI bằng tay": thế giới vật lý, dữ liệu làm mẫu, behavior cloning, lỗi tích luỹ, DAgger.

## Phần A: app cử chỉ tay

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

---

## Phần B: Dạy AI bằng tay (v2)

## 8. Bức tranh chung

```
Người làm mẫu ──► game (pymunk) ──► episode (quan sát, hành động, kết quả) ──► data/demos/<bộ>/
(bàn phím, tay,                                                                       │
 hoặc người chơi code)                                                                ▼
                     AI tự chơi màn mới ◄── mạng nơ-ron nhỏ (PyTorch) ◄── behavior cloning
                            │
                            └──► đo: % qua màn, % qua từng vật cản, thua vì sao
```

Đọc code theo thứ tự: `src/runner/level.py` → `world.py` → `demo_player.py` → `episodes.py` → `policy.py`
→ `experiment.py` → `game.py`. Khoảng 1 giờ. Mở kèm `tests/test_runner_world.py` và `tests/test_runner_learning.py`.

## 9. Thế giới vật lý (`world.py`)

- pymunk là thư viện vật lý 2D: ta khai báo trọng lực, vật thể, hình dạng; mỗi lần `space.step(dt)` nó tính
  vị trí mới và xử lý va chạm. Trục y của pymunk hướng **lên**, còn màn hình Pygame thì y hướng **xuống**,
  nên lúc vẽ phải đổi `y_màn_hình = GROUND_Y - y`.
- Mặt đất là các khối tĩnh, hố là khoảng trống giữa hai khối. Gai không phải vật thể trong pymunk: chạm là thua
  luôn, nên chỉ cần so hình chữ nhật của nhân vật với hình chữ nhật của khối gai. Bản đầu mình hỏi pymunk
  ở mỗi bước vật lý và thí nghiệm chạy chậm gấp mấy lần; đo bằng `cProfile` mới thấy chỗ chậm nằm ở đây.
- Mỗi lần điều khiển là 1/30 giây, chia thành 4 bước vật lý nhỏ. Bước càng nhỏ thì va chạm càng chính xác.
- Nhân vật có `moment = inf` để không bị lật nghiêng khi va vào cạnh.

**Cửa sổ an toàn (`demo_player.py`).** Sau khi bật nhảy t giây, chân nhân vật cao

```
y(t) = v0·t − g·t²/2        (v0 = 600, g = 1500 pixel/giây²)
```

và đã đi ngang thêm `200·t` pixel. Muốn qua khối gai cao h, rộng w thì chân phải cao hơn h trong suốt
lúc nhân vật ở trên gai. Giải phương trình bậc hai `y(t) = h` ra hai thời điểm t1 < t2, đổi ra khoảng cách:
nhảy khi khoảng cách tới gai nằm trong `[200·t1, 200·t2 − w − bề_rộng_nhân_vật]` là chắc chắn qua.
Khối gai càng cao, càng rộng thì cửa sổ càng hẹp. Màn "lạ" có gai cao 50–65 pixel, cửa sổ chỉ còn khoảng 3 bước điều khiển.

## 10. Quan sát và hành động

AI không nhìn ảnh mà nhìn **12 con số** (`OBS_NAMES` trong `world.py`): vận tốc, có đang đứng trên đất không,
độ cao, và với 2 vật cản sắp tới: cách bao xa, bao giờ hết, cao bao nhiêu, có phải hố không.
Mọi số đều chia cho một hằng số để nằm quanh khoảng −1..6, giúp mạng nơ-ron học dễ hơn (giống chuẩn hoá ở phần A).

Vì quan sát là khoảng cách **tương đối** (vật cản cách mình bao xa) chứ không phải toạ độ tuyệt đối, AI học ở
màn này vẫn dùng được ở màn khác. Đây là lựa chọn thiết kế quan trọng nhất của project.
Nếu dùng toạ độ tuyệt đối, AI sẽ chỉ "thuộc bài" một màn.

Hành động: 0 = đứng, 1 = chạy, 2 = nhảy (vừa chạy vừa nhảy). Bàn phím, cử chỉ tay, người chơi code và AI
đều dùng chung 3 hành động này, nên dữ liệu từ nguồn nào cũng train được.

## 11. Episode và cách LeRobot lưu dữ liệu (`episodes.py`)

LeRobot (thư viện robot học của Hugging Face) lưu mỗi bộ dữ liệu làm mẫu thành một thư mục: `meta/info.json`
(fps, tên và kích thước từng trường), `meta/episodes.jsonl` (mỗi dòng một episode), và các file parquet,
mỗi dòng một bước với `episode_index`, `frame_index`, `timestamp`, `observation.state`, `action`.
Project này làm theo bố cục đó nhưng ít trường hơn (không có video, không có thống kê chuẩn hoá).

Vì sao nên theo một chuẩn có sẵn: sau này muốn thử model của LeRobot (ví dụ ACT) thì chỉ cần chuyển đổi
nhỏ, và người đọc code đã quen LeRobot nhìn là hiểu.

Dữ liệu giữ **cả lượt thua** (có trường `outcome`). Lúc train chỉ lấy lượt qua màn, nhưng lượt thua vẫn có ích:
đếm xem người làm mẫu hỏng bao nhiêu, và sau này có thể dùng cho các cách học khác.

## 12. Behavior cloning (`policy.py`)

Behavior cloning chỉ là **phân loại có giám sát**: đầu vào là 12 số ở một bước, nhãn là hành động người làm
mẫu đã chọn ở bước đó. Train bằng cross-entropy và Adam như mọi bài phân loại.

Khác biệt nằm ở lúc dùng: mạng **tự chơi**, và quyết định của nó quyết định nó sẽ thấy gì ở bước sau.
Trong phân loại ảnh, đoán sai một ảnh không làm ảnh sau khó hơn. Ở đây, nhảy muộn một bước là chạm gai.

**Train theo số lần cập nhật cố định, không theo số epoch.** Bản đầu tiên mình train 40 epoch. Kết quả: 5 lượt
mẫu thì AI không bao giờ nhảy, 10 lượt thì qua 100%. Tưởng là "cần ít nhất 10 lượt mẫu", hoá ra 5 lượt mẫu
chỉ được cập nhật trọng số khoảng 440 lần (5 lượt × ~530 bước / 256 mỗi mẻ × 40 epoch), còn 10 lượt được gấp đôi.
Sau khi cố định 3.000 lần cập nhật cho mọi cỡ dữ liệu, chỉ 1 lượt mẫu chuẩn đã đủ.
Bài học: khi so sánh "nhiều dữ liệu hơn thì tốt hơn", phải giữ các thứ khác như nhau.

## 13. Vì sao không tin độ chính xác

Nhân vật chạy khoảng 500 bước mỗi màn nhưng chỉ nhảy khoảng 10 lần, nên **"không bao giờ nhảy" đã đúng khoảng
98% số bước**. Model như vậy có độ chính xác 98% và qua 0% số màn. Vì vậy project đo trực tiếp bằng cách cho
AI tự chơi những màn chưa thấy bao giờ (% qua màn), giống như đo một robot bằng việc nó làm xong việc hay không,
chứ không phải bằng việc nó bắt chước từng cử động giống đến đâu.

## 14. Người làm mẫu thiếu nhất quán: vì sao AI nhảy muộn

Hãy tưởng tượng người làm mẫu nhảy ở một thời điểm ngẫu nhiên trong cửa sổ an toàn (có lúc sớm, có lúc muộn).
Ở một khoảng cách d nào đó trong cửa sổ, dữ liệu có cả nhãn "chạy" (những lần người đó định nhảy muộn hơn) lẫn
"nhảy". Mạng học được **xác suất** nhảy ở khoảng cách d: ở đầu cửa sổ xác suất nhỏ, càng về cuối cửa sổ càng lớn
(vì những ai chưa nhảy thì sắp phải nhảy).

Chọn hành động bằng **argmax** nghĩa là chỉ nhảy khi xác suất nhảy > 50%, tức là ở gần cuối cửa sổ, ngay sát
mép nguy hiểm. Chỉ cần lệch thêm một bước là chạm gai. Thêm dữ liệu không giúp: dữ liệu càng nhiều, mạng càng
ước lượng đúng xác suất đó, và argmax càng đều đặn chọn đúng thời điểm muộn đó.

Trong bài giảng CS 285 (Sergey Levine), hiện tượng này thuộc nhóm "hành vi đa phương thức" (multimodal behavior):
cùng một tình huống, người làm mẫu có nhiều cách làm đều đúng, nhưng model chỉ chọn một đáp án thì sẽ ra một
"trung bình" không giống cách nào. Cách sửa được nhắc tới:

- **Bốc thăm theo xác suất** thay vì argmax: AI nhảy lúc sớm lúc muộn giống người làm mẫu. Trên lý thuyết sẽ hỏng
  ngang người làm mẫu; trong thí nghiệm thì ổn định hơn argmax nhưng trung bình không tốt hơn và kém xa người làm mẫu
  (khoảng 53% so với 98%), vì mạng ước lượng xác suất nhảy ở hai mép cửa sổ chưa chuẩn nên có cả nhảy sớm lẫn muộn.
- **Action chunking** (ACT, model LeRobot hay dùng): dự đoán cả chuỗi hành động sắp tới một lần, nên "nhảy ở
  bước nào" được quyết định một lần cho cả đoạn, không bị chia nhỏ thành nhiều quyết định độc lập.
- **Hạ ngưỡng nhảy** (nhảy khi xác suất nhảy ≥ 0,25 thay vì cao nhất): trong thí nghiệm, cách này sửa gần hết lỗi
  nhảy muộn, nhưng phải chọn ngưỡng trên dữ liệu kiểm định đủ khó (xem mục 17).
- **Model sinh** (diffusion policy, hỗn hợp Gauss): biểu diễn được nhiều cách làm cùng lúc.
- **Làm mẫu nhất quán hơn**: với người thật, đây là cách rẻ nhất.

## 15. Lỗi tích luỹ (compounding error)

Nếu AI qua mỗi vật cản với xác suất p, một màn có k vật cản chỉ qua được với xác suất khoảng **p^k**.
p = 0,97 nghe rất tốt, nhưng 0,97^10 ≈ 0,74: cứ 4 màn thì hỏng 1. Màn càng dài, lỗi nhỏ càng cộng dồn.

Phân tích của Ross & Bagnell (2010–2011) còn chỉ ra điều tệ hơn: khi AI đã lệch khỏi những tình huống có trong
dữ liệu mẫu, nó gặp tình huống lạ, dễ sai tiếp, nên lỗi tăng theo **bình phương** độ dài (T²·ε) thay vì
tuyến tính (T·ε). Hiện tượng "tình huống lúc AI tự chạy khác tình huống trong dữ liệu mẫu" gọi là
**lệch phân phối** (distribution shift / covariate shift).

Trong game này, nhảy muộn thường làm chạm gai **ngay**, nên ít có chuyện "đi lạc rồi sai tiếp". Lỗi tích luỹ ở đây
chủ yếu là kiểu p^k. Bảng "Lỗi tích luỹ" trong `reports/ket_qua.md` so p^k dự đoán với % qua màn đo thật.

## 16. DAgger

DAgger (Dataset Aggregation, Ross, Gordon & Bagnell 2011) sửa lệch phân phối bằng cách thu dữ liệu **ở đúng
những tình huống AI tự đi tới**:

1. Train AI từ dữ liệu mẫu ban đầu.
2. Cho AI tự chơi vài màn. Ở mỗi bước, hỏi người làm mẫu: "ở đây đúng ra phải làm gì?" (AI vẫn cầm lái).
3. Gộp các cặp (tình huống AI gặp, hành động đúng) vào dữ liệu, train lại. Lặp lại.

Với người chơi bằng code, bước 2 miễn phí (`expert_action` trong `demo_player.py`). Với người thật thì rất đắt:
phải ngồi chấm từng bước AI chơi. Các biến thể thực tế như HG-DAgger cho người cầm lái thay AI chỉ khi AI sắp hỏng,
và chỉ ghi lại đoạn người sửa.

Thí nghiệm trong `experiment.py` so DAgger với một nhóm đối chứng: thêm **đúng bấy nhiêu màn** làm mẫu của người
chơi chuẩn. Nếu cả hai cùng tốt lên như nhau, thì cái giúp là "nhãn nhất quán hơn", không phải "dữ liệu nằm ở
tình huống AI gặp". Đọc số liệu thật ở mục 17 để biết trường hợp nào xảy ra.

## 17. Số liệu thật và cách đọc

Toàn bộ số nằm trong `reports/ket_qua.md` (sinh lại bằng `python -m src.runner.experiment`). Cách đọc từng bảng:

1. **Mốc so sánh.** Đọc trước tiên: chính người làm mẫu bằng code qua bao nhiêu màn. `chuan` qua 100% cả màn thường
   lẫn màn lạ, nên màn lạ không phải bất khả thi. `giong_nguoi` qua 98% màn thường nhưng chỉ 48% màn lạ (cửa sổ nhảy hẹp,
   nhảy ngẫu nhiên dễ trượt). "Luôn chạy" đúng 98,0% số bước mà qua 0% màn: lý do không tin độ chính xác.
2. **Số lượt làm mẫu.** Ba hàng ứng với ba mức nhất quán của người làm mẫu. Nhìn theo hàng ngang để thấy tác dụng của
   số lượt mẫu, theo cột dọc để thấy tác dụng của độ nhất quán. Kết luận: độ nhất quán quan trọng hơn hẳn.
   Chú ý khoảng (thấp nhất – cao nhất): với `giong_nguoi`, cùng 50 lượt mẫu mà 3 lần train cho 24% đến 100%.
   Khi argmax phải chọn giữa hai hành động có xác suất gần nhau, một thay đổi nhỏ của trọng số đủ đổi hẳn hành vi.
   Vì vậy chỉ train một lần rồi báo một con số là rất dễ sai.
3. **Thời điểm nhảy.** Mỗi lần AI bật nhảy, `JumpTimer` so khoảng cách lúc đó với cửa sổ an toàn của vật cản sắp tới.
   AI học từ `giong_nguoi` bằng argmax: 0% sớm, 8% muộn ở màn thường, 52% muộn ở màn lạ. Không bao giờ sớm, chỉ muộn,
   đúng như phân tích ở mục 14 (argmax chỉ nhảy khi xác suất nhảy vượt 50%, tức là ở cuối cửa sổ). Bốc thăm thì lệch
   cả hai phía (5% sớm, 6% muộn ở màn thường), vì nó bắt chước cả những lần nhảy sớm lẫn muộn của người làm mẫu.
   AI học từ `chuan` nhảy trong cửa sổ 100% số lần.
4. **Lỗi tích luỹ.** So cột `thuong_qua_man` với `du_doan_p_mu_k`. Hai cột gần nhau nghĩa là các vật cản gần như
   độc lập: mỗi vật cản là một lần "tung đồng xu" với xác suất trượt khoảng 5%, và 10 lần tung liên tiếp thì khó thoát.
5. **DAgger.** So từng vòng của `dagger` với `them_mau` (cùng số màn thêm vào). DAgger tới 100% sớm hơn 1–2 vòng với ít
   bước dữ liệu hơn. Nhưng cả hai cuối cùng đều tới 100%, vì nhãn của người chơi code chuẩn rất nhất quán.
   Bài học chính ở đây là "nhãn nhất quán", còn "dữ liệu ở đúng tình huống AI gặp" chỉ giúp thêm một chút.
6. **Kiểm chứng 1 (đổi nhãn).** Cùng các tình huống người làm mẫu `giong_nguoi` đã đi qua, chỉ đổi nhãn sang nhãn
   nhất quán: 100% / 100% thay vì 74% / 2%. Đây là thí nghiệm "giữ nguyên mọi thứ, chỉ đổi một yếu tố": nó loại trừ
   giả thuyết "AI kém vì thiếu tình huống" và chỉ ra thủ phạm là nhãn thiếu nhất quán.
7. **Kiểm chứng 2 (ngưỡng nhảy).** `p_dung_trung_binh` gần 0 nghĩa là argmax đúng là "nhảy khi vượt 50%". Đường cong
   trên màn đo cho thấy ngưỡng 0,2–0,3 qua gần hết màn lạ: mạng đã "biết" lúc cần nhảy, chỉ là chưa đủ chắc chắn.
   Nhưng đường cong đó nhìn trên màn đo nên không được dùng để chọn ngưỡng. Chọn trên màn kiểm định (toàn màn thường)
   thì hai trong ba lần train vẫn chọn 0,5, vì màn thường quá dễ để phân biệt các ngưỡng. Bài học: tập kiểm định phải
   giống điều kiện mình quan tâm, nếu không nó không chọn được tham số đúng.
8. **Màn lạ, đổi từng yếu tố.** AI học từ `giong_nguoi` hỏng nặng nhất khi gai cao hơn (cửa sổ nhảy hẹp lại), trong khi
   người làm mẫu của nó hỏng nặng nhất khi vật cản sát nhau. AI và người làm mẫu hỏng ở chỗ khác nhau. Đây là ví dụ cho việc
   AI không học "kỹ năng" của người làm mẫu, mà học một quy tắc khác cho ra hành động giống người làm mẫu trên dữ liệu đã thấy.

## 18. Bài tập nhỏ

1. Trong `level.py`, đổi `gap` của màn "thuong" thành (120, 200), chạy `python -m src.runner.experiment --quick`.
   Người chơi code còn qua hết không? Vì sao (gợi ý: sau khi chạm đất cần bao xa để kịp nhảy tiếp)?
2. Bỏ hai số `vat2_*` khỏi quan sát (chỉ thấy 1 vật cản). Màn nào sẽ khó hơn?
3. Thay argmax bằng "nhảy khi xác suất nhảy > 0,2". AI học từ người làm mẫu "giong_nguoi" có qua nhiều màn hơn
   không? Ngưỡng này nên chọn trên màn nào để không gian lận?
4. Tự chơi 10 màn bằng bàn phím với `--record`, train bằng `src.runner.train`, so với AI học từ người chơi code.

## 19. Câu hỏi phỏng vấn có thể gặp

- *Behavior cloning khác phân loại thường ở đâu?* Lúc dùng, đầu ra của model quyết định đầu vào tiếp theo,
  nên dữ liệu không còn độc lập; lỗi nhỏ cộng dồn và đưa model tới tình huống chưa thấy.
- *Model có độ chính xác 98% mà không qua màn nào, sao lại thế?* Lớp "nhảy" rất hiếm; luôn chạy đã đúng 98%.
  Phải đo bằng kết quả cuối (% qua màn), giống đo robot bằng việc làm xong hay không.
- *DAgger là gì, nhược điểm?* Thu nhãn của chuyên gia ở tình huống do model tự đi tới. Nhược: cần chuyên gia trực
  liên tục; với người thật thì đắt và người khó chấm từng bước khi không tự cầm lái.
- *Vì sao dữ liệu nhiều hơn lại không giúp?* Khi người làm mẫu không nhất quán, model học đúng xác suất của họ,
  và argmax biến xác suất đó thành một quyết định muộn. Cần đổi cách chọn hành động hoặc làm dữ liệu nhất quán hơn.
- *Làm sao em biết nguyên nhân là nhãn thiếu nhất quán chứ không phải thiếu dữ liệu?* Em giữ nguyên các tình huống
  trong dữ liệu, chỉ thay nhãn bằng nhãn nhất quán: AI từ 74% lên 100%. Chỉ đổi đúng một yếu tố thì mới dám nói nhân quả.
- *Sao không hạ ngưỡng nhảy luôn cho xong?* Hạ ngưỡng sửa được, nhưng ngưỡng phải chọn trên tập kiểm định; tập kiểm
  định của em toàn màn dễ nên không chọn ra ngưỡng tốt. Chọn theo màn đo là gian lận.
- *Kết quả này có dùng cho robot thật không?* Ý tưởng thì có (LeRobot, ACT dùng chính các bài học này), nhưng
  đây là mô phỏng 2D với quan sát là 12 con số. Robot thật nhìn bằng camera, có nhiễu và độ trễ.
