# Tải nốt gen 88, không chạy model — 30/11/2026

Hướng dẫn này thay quickcollect đã hoàn tất. Không chạy lại cutover, deploy, upload 18 GB, CPU submit, inference, retry, cancel hoặc sửa owner/grants/receipt/budget.

## 1. Kiểm trạng thái và bản prefill local

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
Get-Content cache/cm4-account-unknown-gen88-20261130/prefill-result.json
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_checkpoint_failure_diagnostics_20261130.audit_evidence
```

Phải đúng `vanmmm400/main`, 0 task/container, không có worker/operator khác. Nếu khác thì dừng và báo; không tự chuyển profile hoặc cancel. Không in token/env credentials. Profile, workspace/environment và source tip được exporter kiểm lại.

Prefill đã được Codex thực hiện local: **4.755 files / 757.595.930 byte** được sao chép từ bản gen 300 và quickcollect sau kiểm SHA/size. Chỉ còn **385 files / 391.688.023 byte** cần tải. Không chạy lại seed_export; không xóa folder để tải lại toàn bộ. Prefill chưa phải full backup PASS.

## 2. Tải phần thiếu từ sealed gen 88

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint --resume
```

Đây là **resume download**, không phải resume solver. Source pin:

- Profile/workspace `vanmmm400`, environment `main`.
- Run `cpu-account-vanmmm400-20261130-01`, CPU call `fc-01M8NKD0RB3AFSB1VXYZ7C71G6`.
- Gen 88 SHA/seal `44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444`.
- Tổng **5.140 files / 1.149.283.953 byte**, output `cache/cm4-account-unknown-gen88-20261130`.

Exporter kiểm file prefill, bỏ qua file đúng, tải thiếu bằng tối đa 4 workers, kiểm hash/size, kiểm source latest/seal trước và sau. Nếu có file sai hash, lỗi tải hoặc source thay đổi: giữ mọi admission/failure/partial file và dừng; không ghi đè/xóa/rebind để ép PASS. Chỉ dùng lại cùng lệnh `--resume` khi đã kiểm nguyên nhân ngắt và file partial không bị corrupt; tool tự bác corrupt file. Không tạo namespace mới rồi chạy model.

## 3. Báo cáo rồi dừng

Báo latest `resume-result-NNNN.json` hoặc failure receipt: tổng files/bytes, verified-existing và downloaded, wall time, source SHA/seal, lỗi nếu có. Nếu thành công phải là `EXPORTED_SEALED_GEN88_ALL_FILES`, không phải kết luận safe_to_resume.

Gửi lại Codex để audit DB 1.696 events, replay/progress, request cuối, cache consume và chuẩn bị successor. Chưa có lệnh deploy bản sửa hoặc chạy tiếp. Giữ unknown reserve 2.325/1.024, hai unknown cũ, grants, 10 cache ready/1 blocked và allowance 903 controller/7 embedding/8 reranker. 0 model call/token mới ở bước này; billing cũ vẫn chưa biết.
