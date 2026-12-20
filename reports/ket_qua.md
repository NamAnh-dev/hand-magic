# Kết quả đo: dạy AI chơi bằng dữ liệu làm mẫu

Sinh tự động bởi `python -m src.runner.experiment`. Dữ liệu mẫu do người chơi bằng code tạo ra,
chưa có người thật làm mẫu qua webcam.

Cài đặt: {'n_demos': [1, 5, 10, 30, 50], 'train_seeds': [0, 1, 2], 'n_test': 100, 'updates': 3000, 'dagger_rounds': 4, 'dagger_per_round': 10}

## Mốc so sánh (người chơi bằng code tự chơi, và 'luôn chạy')

| nguoi_choi       |   thuong_qua_man |   thuong_qua_tung_vat_can |   thuong_cham_gai |   thuong_roi_ho |   thuong_het_gio |   la_qua_man |   la_qua_tung_vat_can |   la_cham_gai |   la_roi_ho |   la_het_gio |   do_chinh_xac_kiem_dinh |
|:-----------------|-----------------:|--------------------------:|------------------:|----------------:|-----------------:|-------------:|----------------------:|--------------:|------------:|-------------:|-------------------------:|
| code_chuan       |            1.000 |                     1.000 |                 0 |               0 |                0 |        1.000 |                 1.000 |             0 |           0 |            0 |                  nan     |
| code_hoi_lech    |            1.000 |                     1.000 |                 0 |               0 |                0 |        0.860 |                 0.988 |            11 |           3 |            0 |                  nan     |
| code_giong_nguoi |            0.980 |                     0.998 |                 2 |               0 |                0 |        0.480 |                 0.944 |            41 |          11 |            0 |                  nan     |
| luon_chay        |            0.000 |                     0.000 |                61 |              39 |                0 |        0.000 |                 0.000 |            57 |          43 |            0 |                    0.980 |

## Số lượt làm mẫu so với % qua màn (trung bình, trong ngoặc: thấp nhất–cao nhất qua các seed)

| kieu_mau    | chon_hanh_dong   |   so_luot_mau | chinh_xac_kiem_dinh   | qua_man_thuong   | qua_man_la       |
|:------------|:-----------------|--------------:|:----------------------|:-----------------|:-----------------|
| chuan       | argmax           |             1 | 99.2%                 | 100% (100%–100%) | 100% (100%–100%) |
| chuan       | argmax           |             5 | 99.5%                 | 100% (100%–100%) | 100% (100%–100%) |
| chuan       | argmax           |            10 | 99.4%                 | 100% (100%–100%) | 100% (100%–100%) |
| chuan       | argmax           |            30 | 99.8%                 | 100% (100%–100%) | 100% (100%–100%) |
| chuan       | argmax           |            50 | 99.8%                 | 100% (100%–100%) | 100% (100%–100%) |
| hoi_lech    | argmax           |             1 | 98.0%                 | 92% (75%–100%)   | 66% (40%–91%)    |
| hoi_lech    | argmax           |             5 | 98.1%                 | 97% (91%–100%)   | 70% (44%–99%)    |
| hoi_lech    | argmax           |            10 | 98.2%                 | 100% (100%–100%) | 95% (89%–99%)    |
| hoi_lech    | argmax           |            30 | 98.1%                 | 100% (100%–100%) | 100% (100%–100%) |
| hoi_lech    | argmax           |            50 | 98.2%                 | 100% (100%–100%) | 100% (100%–100%) |
| giong_nguoi | argmax           |             1 | 97.2%                 | 60% (22%–94%)    | 2% (0%–3%)       |
| giong_nguoi | boc_tham         |             1 | 97.2%                 | 64% (42%–89%)    | 1% (0%–3%)       |
| giong_nguoi | argmax           |             5 | 97.8%                 | 26% (2%–43%)     | 0% (0%–0%)       |
| giong_nguoi | boc_tham         |             5 | 97.8%                 | 55% (49%–65%)    | 2% (0%–4%)       |
| giong_nguoi | argmax           |            10 | 98.0%                 | 60% (48%–67%)    | 0% (0%–0%)       |
| giong_nguoi | boc_tham         |            10 | 98.0%                 | 49% (44%–54%)    | 2% (0%–4%)       |
| giong_nguoi | argmax           |            30 | 98.0%                 | 60% (23%–91%)    | 0% (0%–0%)       |
| giong_nguoi | boc_tham         |            30 | 98.0%                 | 50% (35%–66%)    | 1% (0%–2%)       |
| giong_nguoi | argmax           |            50 | 98.0%                 | 74% (24%–100%)   | 2% (0%–4%)       |
| giong_nguoi | boc_tham         |            50 | 98.0%                 | 53% (50%–54%)    | 4% (3%–7%)       |

## Lỗi tích luỹ: % qua từng vật cản (p) và % qua cả màn

| kieu_mau    | chon_hanh_dong   |   so_luot_mau |   thuong_qua_tung_vat_can |   thuong_qua_man |   du_doan_p_mu_k |   so_vat_can_tb |
|:------------|:-----------------|--------------:|--------------------------:|-----------------:|-----------------:|----------------:|
| chuan       | argmax           |             1 |                     1.000 |            1.000 |            1.000 |          10.250 |
| chuan       | argmax           |             5 |                     1.000 |            1.000 |            1.000 |          10.250 |
| chuan       | argmax           |            10 |                     1.000 |            1.000 |            1.000 |          10.250 |
| chuan       | argmax           |            30 |                     1.000 |            1.000 |            1.000 |          10.250 |
| chuan       | argmax           |            50 |                     1.000 |            1.000 |            1.000 |          10.250 |
| giong_nguoi | argmax           |             1 |                     0.953 |            0.600 |            0.613 |          10.250 |
| giong_nguoi | argmax           |             5 |                     0.861 |            0.263 |            0.220 |          10.250 |
| giong_nguoi | argmax           |            10 |                     0.949 |            0.603 |            0.583 |          10.250 |
| giong_nguoi | argmax           |            30 |                     0.937 |            0.597 |            0.515 |          10.250 |
| giong_nguoi | argmax           |            50 |                     0.954 |            0.743 |            0.615 |          10.250 |
| giong_nguoi | boc_tham         |             1 |                     0.958 |            0.637 |            0.648 |          10.250 |
| giong_nguoi | boc_tham         |             5 |                     0.942 |            0.553 |            0.541 |          10.250 |
| giong_nguoi | boc_tham         |            10 |                     0.932 |            0.493 |            0.487 |          10.250 |
| giong_nguoi | boc_tham         |            30 |                     0.934 |            0.503 |            0.501 |          10.250 |
| giong_nguoi | boc_tham         |            50 |                     0.939 |            0.527 |            0.527 |          10.250 |
| hoi_lech    | argmax           |             1 |                     0.992 |            0.917 |            0.920 |          10.250 |
| hoi_lech    | argmax           |             5 |                     0.997 |            0.970 |            0.970 |          10.250 |
| hoi_lech    | argmax           |            10 |                     1.000 |            1.000 |            1.000 |          10.250 |
| hoi_lech    | argmax           |            30 |                     1.000 |            1.000 |            1.000 |          10.250 |
| hoi_lech    | argmax           |            50 |                     1.000 |            1.000 |            1.000 |          10.250 |

## DAgger so với thêm lượt mẫu (bắt đầu từ dữ liệu 'giống người')

| cach     |   vong |   so_buoc |   thuong_qua_man |   la_qua_man |
|:---------|-------:|----------:|-----------------:|-------------:|
| dagger   |      0 |   5207.00 |             0.60 |         0.00 |
| dagger   |      1 |   8922.33 |             1.00 |         0.33 |
| dagger   |      2 |  14281.33 |             1.00 |         1.00 |
| dagger   |      3 |  19209.33 |             1.00 |         1.00 |
| dagger   |      4 |  24195.33 |             1.00 |         1.00 |
| them_mau |      0 |   5207.00 |             0.60 |         0.00 |
| them_mau |      1 |  10265.00 |             0.75 |         0.00 |
| them_mau |      2 |  15624.00 |             0.97 |         0.67 |
| them_mau |      3 |  20552.00 |             1.00 |         1.00 |
| them_mau |      4 |  25538.00 |             1.00 |         1.00 |

## Thời điểm nhảy so với cửa sổ an toàn (AI học từ 50 lượt mẫu, trung bình các seed)

| ai_hoc_tu   | chon_hanh_dong   | kieu_man   |   so_lan_nhay |   ti_le_som |   ti_le_dung |   ti_le_muon |
|:------------|:-----------------|:-----------|--------------:|------------:|-------------:|-------------:|
| chuan       | argmax           | thuong     |      1025.000 |       0.000 |        1.000 |        0.000 |
| chuan       | argmax           | la         |      1235.000 |       0.000 |        1.000 |        0.000 |
| hoi_lech    | argmax           | thuong     |      1025.000 |       0.000 |        1.000 |        0.000 |
| hoi_lech    | argmax           | la         |      1235.000 |       0.000 |        0.999 |        0.001 |
| giong_nguoi | argmax           | thuong     |       860.000 |       0.000 |        0.916 |        0.084 |
| giong_nguoi | argmax           | la         |       335.000 |       0.000 |        0.476 |        0.524 |
| giong_nguoi | boc_tham         | thuong     |       830.000 |       0.052 |        0.884 |        0.064 |
| giong_nguoi | boc_tham         | la         |       464.667 |       0.145 |        0.681 |        0.174 |

## Kiểm chứng 1: giữ nguyên tình huống của 'giong_nguoi', chỉ đổi sang nhãn nhất quán

| nhan      |   so_luot_mau |   so_nhan_nhay |   thuong_qua_man |   la_qua_man |
|:----------|--------------:|---------------:|-----------------:|-------------:|
| goc       |            10 |         113.00 |             0.60 |         0.00 |
| nhat_quan |            10 |         196.00 |             1.00 |         1.00 |
| goc       |            50 |         557.00 |             0.74 |         0.02 |
| nhat_quan |            50 |        1115.00 |             1.00 |         1.00 |

## Kiểm chứng 2: ngưỡng nhảy chọn trên màn kiểm định thay argmax (AI học từ 50 lượt 'giong_nguoi')

|   seed |   nguong_chon |   kiem_dinh_qua_man |   kiem_dinh_argmax |   argmax_thuong |   argmax_la |   nguong_thuong |   nguong_la |   p_dung_trung_binh |   ti_le_buoc_p_dung_tren_5pt |
|-------:|--------------:|--------------------:|-------------------:|----------------:|------------:|----------------:|------------:|--------------------:|-----------------------------:|
|      0 |         0.500 |               1.000 |              1.000 |           1.000 |       0.030 |           1.000 |       0.030 |               0.000 |                        0.000 |
|      1 |         0.500 |               1.000 |              1.000 |           0.990 |       0.040 |           0.990 |       0.040 |               0.000 |                        0.000 |
|      2 |         0.350 |               1.000 |              0.280 |           0.240 |       0.000 |           1.000 |       0.880 |               0.000 |                        0.000 |

Đường cong trên màn ĐO (chỉ để phân tích, không dùng để chọn ngưỡng): % qua màn ở từng ngưỡng.

|   nguong |   ('thuong_qua_man', 0) |   ('thuong_qua_man', 1) |   ('thuong_qua_man', 2) |   ('la_qua_man', 0) |   ('la_qua_man', 1) |   ('la_qua_man', 2) |
|---------:|------------------------:|------------------------:|------------------------:|--------------------:|--------------------:|--------------------:|
|      0.1 |                       1 |                    1    |                    1    |                0.08 |                0.03 |                0.57 |
|      0.2 |                       1 |                    1    |                    1    |                1    |                0.95 |                1    |
|      0.3 |                       1 |                    1    |                    1    |                0.99 |                1    |                1    |
|      0.4 |                       1 |                    1    |                    0.96 |                0.83 |                0.99 |                0.33 |
|      0.5 |                       1 |                    0.99 |                    0.24 |                0.03 |                0.04 |                0    |

## Màn lạ: đổi từng yếu tố một (% qua màn, trung bình các seed)

| nguoi_choi                 |   thuong_qua_man |   gai_cao_qua_man |   ho_rong_qua_man |   sat_nhau_qua_man |   la_qua_man |
|:---------------------------|-----------------:|------------------:|------------------:|-------------------:|-------------:|
| code_chuan                 |             1.00 |              1.00 |              1.00 |               1.00 |         1.00 |
| code_hoi_lech              |             1.00 |              1.00 |              0.99 |               1.00 |         0.86 |
| code_giong_nguoi           |             0.98 |              0.95 |              0.90 |               0.66 |         0.48 |
| ai_chuan_5                 |             1.00 |              1.00 |              1.00 |               1.00 |         1.00 |
| ai_chuan_50                |             1.00 |              1.00 |              1.00 |               1.00 |         1.00 |
| ai_hoi_lech_50             |             1.00 |              1.00 |              1.00 |               1.00 |         1.00 |
| ai_giong_nguoi_50          |             0.74 |              0.38 |              0.66 |               0.65 |         0.02 |
| ai_giong_nguoi_50_boc_tham |             0.53 |              0.19 |              0.40 |               0.51 |         0.04 |
