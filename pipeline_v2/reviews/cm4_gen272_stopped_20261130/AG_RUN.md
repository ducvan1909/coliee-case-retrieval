# Lấy mốc dừng gen272 để chuẩn bị nối delta — 30/11/2026

> Đã thay bằng [AG_RUN sửa MAX_PATH](../cm4_gen272_shortpath_20261130/AG_RUN.md). Không chạy lại prefill vào prefix dài bên dưới; giữ bản partial làm evidence và nguồn reuse. Tool hiện dùng `cache/g272` trực tiếp.

Run cũ đã TERMINATED do người dùng hủy. Không thể tiếp tục bằng collect; không submit lại run cũ hoặc dùng successor delta được chuẩn bị từ gen88. Phạm vi lần này: xác nhận terminal và tải checkpoint gen272 có kiểm hash, tái dùng dữ liệu local. Chưa chạy solver/model. Đây là backup một lần trước chuyển sang delta; không phải thiết kế tải full mỗi checkpoint.

## 1. Kiểm tra

Chạy tuần tự trong `G:\Git\coliee-case-retrieval`, không chạy nền song song:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.reviews.cm4_gen272_stopped_20261130.test_collect pipeline_v2.reviews.cm4_account_submission_unknown_20261130.test_export pipeline_v2.reviews.cm4_checkpoint_failure_diagnostics_20261130.test_seed_export -q
```

Yêu cầu profile `vanmmm400`, workspace/environment `vanmmm400/main`, apps tasks0 và containers rỗng; không có operator khác đang tiếp tục run. Script kiểm lại authenticated identity, không chấp nhận env token override. Không in credential. Local tests phải PASS (19 tests tại thời điểm bàn giao).

## 2. Tái dùng local và tải phần thiếu

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint prefill
```

Chỉ chạy prefill một lần khi `cache/cm4-gen272-evidence-20261130/checkpoint` chưa tồn tại. Nó kiểm hash rồi copy từ hai backup gen88/gen300, không hardlink, không sửa nguồn. Dự kiến tái dùng 5.767 file / 1.391.795.430 byte, còn 1.279 file / 618.235.908 byte cần tải. Đây là ước tính từ inventories; báo số thực tế trong `prefill-result.json`. Cần đủ chỗ cho toàn bộ bản 2.010.031.338 byte cộng margin; không xóa evidence để lấy chỗ.

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint export
```

Tool đọc terminal graph đúng CPU call `fc-01M8NZKJ9X62A5AVXFSWJPQEBH`, input `in-01M8NZKJBB1RTYZ8GZR4KMVTK5`; không dùng việc thiếu child trong graph để suy ra chưa gọi model. Sau đó kiểm latest generation và remote seal trước/sau tải, tối đa 4 read workers. Source:

- Run `cpu-pre-effect-20261130-01`, generation272, V1 full snapshot, 7.046 files / 2.010.031.338 byte.
- Generation SHA `9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11`.
- Bundle SHA `c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6`.
- Volume `coliee-cm4-runtime-state-v1`, environment `main`.

Metadata pin local lấy từ bản AG đã đọc, chưa tự chứng minh remote seal; exporter phải xác minh seal thật. Kết quả lưu `cache/cm4-gen272-evidence-20261130/terminal.json` và `checkpoint/resume-result-NNNN.json`. Chỉ `EXPORTED_SEALED_GEN272_ALL_FILES` mới là đủ backup. Nếu export ngắt, giữ mọi file và receipts; có thể chạy lại **export** để kiểm và bỏ qua file hợp lệ. Nếu thấy file partial/corrupt, dừng báo path, không tự xóa/ghi đè hay tạo namespace để né lỗi. Prefill ngắt cũng dừng báo, không tự prefill lại.

## 3. Báo lại rồi dừng

Báo source terminal status, profile/workspace/environment, SHA/seal/latest, số file/byte tái dùng và tải mới, elapsed, result/failure paths, app/container trạng thái cuối. Không dump trace/prompt dài. Nếu latest khác272, identity/seal đổi, terminal proof thiếu hoặc lỗi khác: giữ evidence và báo, không rebind/rewind/retry submission.

Không deploy/upload/submit/cancel, không solver/model/GPU calls, không đổi scaler hoặc Volume/Dict/owner/grant. Giữ global owner và hai grant cũ, unknown receipts/reserves cùng budget. Read-only RPC và tải Volume vẫn có thể có chi phí; không báo toàn bộ chi phí bằng0.

Sau backup, Codex audit DB và receipts request cuối #89: xác minh seq2053, pending/active/inflight, chênh +89 requests/+88 actions, cache consumption, cumulative usage/allowances/prediction. AG báo input/output mới376.952/7.253, provider latency mới860.151,77ms, transport mới8.067.825,71ms; đây là số trace chưa đối soát DB, billing chưa biết. Giữ reserve cũ2325/1024. Chưa gold/F1/whole_case_complete.

Chỉ sau audit mới cập nhật source contract và bundle delta sang gen272, chạy CPU Volume gate rồi cấp lệnh successor. Không dùng `cache/cm4-delta-run-20261130-final` dựa gen88 để chạy tiếp hiện tại.
