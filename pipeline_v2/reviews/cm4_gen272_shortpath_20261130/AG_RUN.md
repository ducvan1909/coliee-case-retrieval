# Tiếp tục lấy gen272 sau lỗi MAX_PATH — 30/11/2026

Thay hướng dẫn tải vào prefix dài của `cm4_gen272_stopped_20261130/AG_RUN.md`. Lỗi trước là local Win32 MAX_PATH, chưa export/RPC/model/deploy. Giữ nguyên `cache/cm4-gen272-evidence-20261130/checkpoint`, kể cả admission và 1.123 file partial. Không sửa registry, không di chuyển/xóa dữ liệu cũ.

Tool vẫn là `pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint`, nay ghi trực tiếp vào **`cache/g272`**, không thêm cấp `checkpoint`. Tất cả 7.046 paths được kiểm trước copy/export; đường dẫn file tối đa247 UTF16 units tại checkout hiện tại, thay282. Key tương đối, inventory SHA và provenance giữ nguyên; đây chỉ là đổi nơi chứa backup local.

## 1. Kiểm tra

Trong `G:\Git\coliee-case-retrieval`, chạy tuần tự:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.reviews.cm4_gen272_stopped_20261130.test_collect pipeline_v2.reviews.cm4_account_submission_unknown_20261130.test_export pipeline_v2.reviews.cm4_checkpoint_failure_diagnostics_20261130.test_seed_export -q
```

Yêu cầu `vanmmm400/main`, không env token override hoặc operator cạnh tranh, apps tasks0/containers rỗng, tests PASS. Không in token. Không đổi profile tự động nếu khác.

Bản cuối đã có23testsPASS bởi Main và tester, gồm copy/hash longest relativekey trên Windows và fakeVolume export. Đây chưa phải remote seal/replay PASS.

## 2. Kiểm bản prefill ngắn rồi export

**Main đã chạy thành công prefill thực tế:** `cache/g272/prefill-result.json`, 5.767files/1.391.795.430byte đã copy và kiểm hash; còn1.279files/618.235.908byte. Trên máy bàn giao hiện tại chỉ kiểm receipt rồi chạy export, không prefill lại.

Nếu `cache/g272/prefill-result.json` đã có với `PREFILLED_LOCAL_GEN272_BACKUP_REMOTE_REMAINDER_PENDING`, source SHA bên dưới và generation metadata tương ứng: **bỏ qua prefill**. Export sẽ tự hash lại mọi file hiện có trước tải.

Chỉ nếu toàn bộ `cache/g272` chưa tồn tại mới chạy:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint prefill
```

Nếu folder đã tồn tại nhưng thiếu result hoặc metadata/source SHA khác: dừng báo, không xóa/ghi đè/reset hoặc tự tạo namespace. Prefill kiểm hash và copy từ partial cũ + gen88/gen300, không hardlink hoặc thay đổi nguồn.

Sau prefill hợp lệ:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint export
```

Export kiểm authenticated identity và terminal graph CPUcall cũ, latest generation và seal trước/sau tải. Dùng tối đa4 read workers, chỉ tải phần thiếu. Dự kiến 1.279file/618.235.908byte; báo số thực tế, không suy từ dự kiến. Source:

- Run `cpu-pre-effect-20261130-01`, CPUcall `fc-01M8NZKJ9X62A5AVXFSWJPQEBH`, input `in-01M8NZKJBB1RTYZ8GZR4KMVTK5`.
- Gen272 V1, 7.046files/2.010.031.338byte, SHA `9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11`.
- Bundle SHA `c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6`; Volume `coliee-cm4-runtime-state-v1`, environment main.

Giữ `cache/g272/terminal.json`, `resume-admission-NNNN.json`, `resume-result-NNNN.json` hoặc failure. Nếu export bị ngắt, chỉ chạy lại export để kiểm/skip file đã hợp lệ; nếu file partial/corrupt thì giữ nguyên và báo path, không tự xóa hay overwrite. Source latest không phải272 hoặc seal/identity/terminal proof khác đều dừng, không rebind.

## 3. Báo lại rồi dừng

Chỉ `EXPORTED_SEALED_GEN272_ALL_FILES` mới xác nhận đủ backup. Báo result paths, source SHA/seal/latest, terminal status, file/byte reuse/download, elapsed và app/container cuối. Chưa replay/semantic/gold/F1 PASS.

Không deploy/upload/submit/cancel/model/solver/GPU hoặc thay scaler/Volume/Dict/owner/grant; giữ unknown receipts, reserve2325/1024 và cumulative budgets. Không chạy delta plan từgen88. Read RPC/Volume egress có thể có phí, không báo tổng chi phí0. Sau backup, Codex audit DB/receipts/cost/cache rồi chuẩn bị delta successor từgen272; chưa tự giải phóng owner hoặc gửi lại call.
