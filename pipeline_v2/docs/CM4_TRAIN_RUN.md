# Chạy query case train tùy chọn

CLI dùng runtime local và helpers đã cấu hình. AG hoặc người dùng chạy inference, Codex kiểm offline.

## Lệnh vận hành

Chạy từ checkout có corpus, M3, tokenizer, .env và cache/HELPER_BINDINGS.json đã xác minh.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run train --query 024310 --name one-case
.\.venv\Scripts\python.exe -B -m pipeline_v2.run train --queries 024310 053591 016438 --name selected
.\.venv\Scripts\python.exe -B -m pipeline_v2.run train --query-file queries.txt --name selected-file
.\.venv\Scripts\python.exe -B -m pipeline_v2.run train --all --name train-full
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run selected
.\.venv\Scripts\python.exe -B -m pipeline_v2.run resume --run selected
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run selected
```

Chọn một cách cung cấp query case. File chứa một ID mỗi dòng. ID có thể kèm .txt. Danh sách được loại trùng và giữ thứ tự nhập. --all dùng toàn bộ 2.001 query case từ cohort train đã seal, đối chiếu inventory. Corpus có 7.708 file. Query case từng có exposure vẫn được chọn, cần giữ thông tin exposure khi báo chất lượng holdout. --dry-run kiểm lựa chọn trước inference.

## Trạng thái và phục hồi

Run lưu tại cache/cm4-runs/<name>. RUN.json đóng băng danh sách, code/config/helper bindings, source hash. Từng case có PLAN/PREFLIGHT, ledger, raw response và usage riêng. Một lệnh mới tự chuẩn bị và chạy tuần tự. Kiểm inventory và Qdrant từng case có chi phí đọc local đáng kể khi chọn toàn tập.

Resume bỏ qua case đã hoàn tất, tiếp tục case đang dở và chuẩn bị các case chưa chạy. Unknown và incomplete cần dừng để đối soát. Pause dừng ở boundary an toàn, HTTP/helper đã gửi vẫn cần theo dõi. Run name mới tạo lần chạy độc lập và lịch sử chi phí riêng.

Code/config/source drift chặn resume. Việc đổi runtime của run đã có inference cần continuation đã kiểm tương thích cùng provenance/cost. CLI hiện dùng quy trình phục hồi của dự án cho trường hợp này.

## Giám sát AG

Guard theo cấu hình hiện hành, mode stop, cycle 3/no-progress 6. Tổng operational limits unlimited, per-request caps theo cấu hình. AG đọc log/trace/ledger và tiến triển canonical need–candidate case mỗi 30–60 giây, kiểm requests/tokens/cost gồm retry và unknown. Khi ba physical transient attempts liên tiếp cho cùng request, pause và báo evidence. Khi telemetry không đổi 120 giây, kiểm timeout/phase/helper. Dừng khi unknown hoặc nguy cơ gửi trùng, đối soát đúng saved call ID trước bước tiếp theo.

Log và checkpoint nằm trong thư mục run/case theo output status. Giữ attempts/raw responses/receipts kể cả lượt lỗi. Gold được đọc offline. Thiếu result hoặc nhãn giữ metrics unknown và thiếu coverage trong báo cáo.

Áp dụng [quy trình giám sát AG](CM4_AG_MONITORING.md). Campaign lịch sử tiếp tục theo runbook riêng.
