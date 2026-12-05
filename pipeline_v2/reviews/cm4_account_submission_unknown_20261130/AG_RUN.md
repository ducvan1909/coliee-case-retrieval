# Lấy evidence lượt 28 sau account cutover — 30/11/2026

Chỉ đọc remote, ghi bản sao local. Không deploy, upload, submit CPU/model, retry inference, đổi profile, sửa Volume/Dict/owner/grant hay điều chỉnh budget. Tài khoản mới đã chạy thật; không lặp AG_CUTOVER hoặc upload lại18GB. Không dùng null global owner để cấp phép submit mới.

## 1. Kiểm local và đúng tài khoản

Chạy trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.reviews.cm4_account_submission_unknown_20261130.test_export pipeline_v2.reviews.cm4_account_submission_unknown_20261130.test_quickcollect pipeline_v2.reviews.cm4_account_submission_unknown_20261130.test_submission_boundary -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_account_submission_unknown_20261130.audit
```

Phải là `vanmmm400/main`, không có worker/call đang chạy. Nếu khác hoặc có hoạt động cạnh tranh thì dừng và báo lại; không tự cancel/chuyển profile. Collector kiểm effective profile, authenticated workspace/environment và bác credential environment override mà không in credential. Nếu override tồn tại thì báo tên biến, không báo giá trị và không sửa token.

## 2. Lấy evidence nhỏ trước rồi dừng

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_account_submission_unknown_20261130.quickcollect
```

Output mới: `cache/cm4-account-unknown-quick-20261130`. Source cố định:

- CPU `fc-01M8NKD0RB3AFSB1VXYZ7C71G6`, run `cpu-account-vanmmm400-20261130-01`.
- Gen88 SHA/seal `44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444`; source inventory5.140 files/1.149.283.953 byte.
- Request `31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5`, effect `000028-5ab037b4ec22e30e`.

Tool chỉ tải current effect28 markers, raw request/manifest nếu có, trace/stdout/stderr/native-result/cloud-spec/migration-ready nếu có; metadata gen84..88 và call graph của CPU cũ. Không tải toàn bộ DB/checkpoint. File đã tải được kiểm SHA/size; latest/seal kiểm trước và sau. Call graph không có/expired được ghi unavailable; không suy ra request chưa gửi.

Nếu lần tải bị ngắt, giữ nguyên mọi file. Sau khi kiểm nguyên nhân, chỉ tải tiếp thiếu bằng:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_account_submission_unknown_20261130.quickcollect --resume
```

`--resume` ở đây chỉ tiếp tục download read-only. File sai hash được giữ và làm tool dừng; không xóa/ghi đè để ép PASS. Pin source đổi thì dừng, không tự rebind. Không chạy lệnh full exporter mặc định ở bước này.

## 3. Báo lại và kết thúc

Báo `result-NNNN.json`, SHA gen, bytes/files đã lấy, reasons84..88; đọc effect28 `attempt.json`, `submission.json`/`returned.json`/`raw.json` nếu tồn tại, receipt/manifest và trace xung quanh lỗi. Báo call IDs/status từ graph nhưng không tự gán child cho request bằng thứ tự hoặc thời gian. Không dump toàn prompt/log dài vào chat.

Phân biệt rõ:

- Có submission marker và call ID: giữ nguyên, báo để Codex kiểm request/payload binding trước bước lấy same-call output.
- Không có marker: vẫn có thể lỗi trước SDK hoặc mất thông tin trong SDK; **không đủ để cho phép resend**.
- Metadata cho thấy thiếu `provider_attempt` checkpoint: hỗ trợ giả thuyết lỗi checkpoint nhưng chưa tự là chứng minh RPC không xảy ra; cần đối chiếu code/journal/log.

Giữ usage cuối2325 input/1024 output cap là unknown reserve, không reported tokens. Giữ hai unknown lịch sử `cjson1` và `dee22`, owner/grants, 10 cache ready/1 blocked và allowance903 controller/7 embedding/8 reranker. Không sửa receipt unknown thành success/zero-cost hoặc dispatch từ JSON thiếu/truncated. Kết quả này chưa phải lệnh resume/recovery và không đánh giá gold/F1.

Exporter toàn gen88 đã chuẩn bị trong `export_checkpoint.py`; chỉ dùng ở bước bảo toàn/audit đầy đủ tiếp theo khi đã xác định cần, không tải1GB/5.140files chỉ để chẩn đoán marker nhỏ.
