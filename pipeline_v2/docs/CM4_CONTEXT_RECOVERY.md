# Phục hồi survey thiếu ngữ cảnh nguồn

Điểm dừng nguồn là run `selected10-releasefix-20261212`, query case thứ ba `016438.txt`, request `9249ed699e2f7fab1254f4c73648a997ae611fea816bc8e585941aad91cd5295`, receipt 23. Đoạn `[7872,7978]` có hai FRAGMENT_SUPPRESSED. Model lặp need_more_context trên evidence không đổi, tới failures=3 thì pause generation_recovery_exhausted.

## Contract phục hồi

Khi paragraph primary đã hiển thị hết, runtime cấp ngữ cảnh query case lân cận với nguồn, hash và offsets. Các vùng này có vai trò read-only, không tự tạo assessed coverage hoặc quyết định source need. Payload vẫn phải nằm trong ngân sách đã cấu hình.

Yêu cầu lặp được kiểm trên source hash, span và evidence binding. Đổi selector từ ref sang literal quote cùng vùng không tạo bằng chứng mới. Yêu cầu đã skip chủ động tiếp tục được giữ đúng trạng thái.

Action source_context_unavailable chỉ được đưa ra khi primary và vùng ngữ cảnh yêu cầu đã có trong evidence của request. Model ghi lý do nguồn vẫn thiếu, host kiểm lineage và ghi unresolved record. Span này vẫn thuộc unassessed coverage và có thống kê riêng. Survey có thể tiếp tục phần còn lại. Kết quả partial_source_context yêu cầu ledger có action thành công tương ứng, không có search query hoặc candidate pair đang dở và không dùng fallback.

## Bảo toàn vận hành

Run con đã nghiệm thu là `selected10-contextfix-v3-20261212`. CONTEXT_IMPORTED và CONTEXT_REHEARSAL đã seal, rehearsal PASS_OFFLINE_READY với 0 provider/Modal calls mới, request 8 là `ba3de859abfcf48d4ad18df150245279549c680e33ce964aafa937582705ac16`. Query case thứ ba giữ 7 requests / 4 actions, 37.937 input / 1.697 output tokens. Hai query case đầu vẫn COMPLETE, drift rỗng. Các target contextfix và contextfix-v2 là giao dịch chuẩn bị dở, giữ để đối soát.

Đã chạy 73 tests regression PASS và 2 tests boundary PASS. Bao gồm dữ liệu masked thật, readonly neighbor dưới cap, selector ref/quote, partial closure/reopen và từ chối partial được chấp nhận khi còn vùng khác chưa xử lý. Hai subagent bị giới hạn usage, Main tiếp quản và hoàn tất kiểm local. Đường chuẩn bị thật đã kiểm thêm dependency journal và Windows extended paths.

```powershell
Set-Location E:\Git\coliee-case-retrieval
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected10-contextfix-v3-20261212
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run selected10-contextfix-v3-20261212
```

Trước chạy, yêu cầu drift/artifact_errors rỗng, Qdrant hoạt động và credentials local sẵn sàng. Theo dõi log mỗi 30–60 giây. Mốc đầu là request 8 của query case 016438, kiểm neighbor evidence và bước quyết định/ghi unavailable thay vì lặp. Kiểm kết quả partial cùng unassessed coverage nếu nguồn vẫn thiếu. Tiếp tục các query case còn lại theo manifest.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run selected10-contextfix-v3-20261212
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run selected10-contextfix-v3-20261212
```

STATUS.json trong thư mục run dẫn tới log. Mỗi query case giữ work/native/trace.jsonl, work/native/session/events.sqlite3, work/checkpoints.jsonl, work/native/openrouter_requests/, work/helper-rpc/ và work/waves/. AG lưu báo cáo và monitoring trong run con. Lỗi, unknown, source/model mismatch hay nguy cơ gửi trùng cần pause và bàn giao Codex. Sau ngưỡng guard, kiểm tối đa hai lượt cùng canonical need–candidate case trước quyết định dừng do lặp. Ba transient attempts liên tiếp cho một request cần pause, telemetry đứng 120 giây cần kiểm phase/timeout. Mỗi request tối đa 8.500 input / 1.024 output, tổng request/token/cost và helper allowances hiện unlimited.

Hai query case đã COMPLETE trong run nguồn phải được bảo toàn RESULT/PLAN và usage. Query case thứ ba kế thừa đủ 7 requests và toàn bộ receipts lỗi. Bảy query case chưa chạy giữ đúng tập đã chọn. Runtime đã đổi cần continuation với pins mới. Chỉ giao lệnh AG sau khi run con qua import, reopen và non-admitting rehearsal.

Baseline toàn lineage trong báo cáo AG là 634 controller requests, 2.585.786 input / 55.714 output, known USD 0,21210659480. Có một controller unknown cost, reserved USD 0,0069021696. Bảy embedding calls lịch sử và Modal billing còn unknown. Báo cáo mới tính inherited receipts một lần và giữ unknown riêng.

AG tuân thủ [quy trình giám sát](CM4_AG_MONITORING.md). Guard stop, cycle 3, no-progress 6 theo workload nguồn. Caps thực phải đối chiếu PLAN run con trước chạy. Codex chỉ kiểm local và chuẩn bị artifact, AG chạy inference.
