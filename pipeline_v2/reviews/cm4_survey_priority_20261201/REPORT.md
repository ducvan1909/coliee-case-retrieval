# Triển khai phần khảo sát đã duyệt — 01/12/2026

Đã triển khai local nền cơ học, hàng đợi ưu tiên, BM25 cục bộ, đóng gói nhiều span và sửa ranh giới/đọc nối tiếp câu dài theo [kế hoạch](../../docs/plan/CM4_PASSAGE_PRIORITY_SURVEY_PROPOSAL_20261201.md). Chưa deploy, gọi inference hoặc thay cấu hình một run đang tồn tại. Các lựa chọn mới phải bật rõ trong namespace mới; mặc định legacy vẫn giữ.

## Thay đổi so với hiện tại

| Phần được duyệt | Hành vi cũ | Đã triển khai | Giới hạn còn lại |
| --- | --- | --- | --- |
| Chấm điểm cơ học | Tự đọc vùng pending theo thứ tự nguồn | Index theo hash nguồn; heading 2, citation 2, quotation 1, enumeration 1. Mỗi loại chỉ tính một lần; lưu span khớp và fingerprint quy tắc. | Dấu hiệu hình thức không xác định đúng/sai hoặc tầm quan trọng pháp lý. |
| Chọn vùng đọc | Vùng đầu tiên còn pending | Chọn điểm cao trước, cùng điểm giữ thứ tự nguồn. Tái dùng index, refs, raw offsets và coverage; vùng điểm 0 vẫn còn trong hàng đợi. | Đổi thứ tự không chứng minh giảm token hoặc khám phá đủ vấn đề. |
| BM25 cục bộ | Retrieval tìm B, chưa xếp A theo needs | Chỉ lấy approved needs đúng source hash, chưa deferred; query theo adapter source gate. Nhóm cố định tối đa 3 đơn vị cùng điểm; BM25 chỉ đổi thứ tự trong nhóm đó. Có mode observe giữ thứ tự cơ học. | Không phát hiện issue đầu tiên. Approved need có thể sai; không dùng gold hoặc model tiền xử lý. |
| Gộp đọc/đánh giá | Batch assessment có sẵn; mỗi lượt tự đọc một window | Ban đầu tối đa 2 primary windows cùng tầng ưu tiên, fit request render đầy đủ bằng tokenizer hiện hành. Không fit thì giảm về một. Batch vẫn tối đa 3 items; kiểm toàn batch trước khi ghi quyết định. | Có thể giảm prompt/requests lặp; chưa đo tiết kiệm trên model thật. |
| Ranh giới nguồn | Cửa sổ cứng 1.024 byte; segment có thể tách reporter xuống dòng | 1.024 byte thành mục tiêu mềm; giữ nguyên câu khi fit. Dùng chung boundary index cho window và sentence selectors; bảo vệ reporter/citation, giữ UTF-8, hash và offsets gốc. | Parser là heuristic; không nhận diện đầy đủ mọi cách viết citation hoặc quotation. |
| Câu quá dài | Cần thêm cơ chế fit/tiếp tục có giới hạn | Thử câu nguyên vẹn với menu tối thiểu trước khi chia. Nếu vẫn không fit: mệnh đề trước, từ sau; flags thiếu đầu/cuối, cursor và overlap/lead-in nguyên văn. Draft giới hạn 240 ký tự, tối đa 3 điều kiện × 96 ký tự và 4 raw refs. | Ghi chú do model tạo có thể thiếu nghĩa; không thay nguyên văn và không tự tạo coverage. |
| Không tiến triển | Có thể lặp đọc cùng vùng | Ba lần lặp accepted actions không thêm bytes/assessment/cursor thì hoãn riêng scope, giữ unresolved và đọc việc khác. Model cũng có thể park; mở lại bằng đường reopen. Một từ/citation nguyên khối vượt ngân sách được hoãn cục bộ, không gửi request tràn. | Hoãn có thể dẫn đến kết quả partial; không được tính thành hoàn thành hoặc tiết kiệm thành công. |

Giữ pha **khảo sát A → đóng khảo sát → tìm B**. Không thêm sampling, classifier ngữ nghĩa, embedding/reranker cho A, summary toàn án hoặc policy dừng sớm mới. Không đổi model, corpus, chunk/reranker B hoặc context/output caps. Hai action `continue_long_source`/`park_long_source` là điều khiển đọc câu dài, không phải tìm kiếm trong survey.

## Code và cách bật

Các module mới: `source_boundaries.py`, `survey_priority.py`, `survey_need_priority.py`, `survey_packet.py` trong `pipeline_v2/experiments/context_manager_v2/`.

Tích hợp ở `engine.py`, `source_gate.py`, `survey_policy.py`, `survey_budget.py`, `live.py`; hai worker `cm4_citation_p3/worker.py` và `cm4_modal_runtime/worker.py` chuyển tiếp options từ cấu hình đã pin. Worker không thêm kwargs mới cho snapshot cũ không có keys này. Validator và Engine từ chối bật chế độ mới ngoài `model_controlled_v1`.

Các options bổ sung cho bước **prepare của một run mới**:

| Flag | Giá trị và ý nghĩa |
| --- | --- |
| `--survey-completion-policy` | `model_controlled_v1` là điều kiện bật các phần mới. |
| `--survey-read-order` | `source_order` (đối chứng), `mechanical_priority_v1`, `mechanical_need_observe_v1`, `mechanical_need_local_v1`. |
| `--survey-pack-mode` | `single_v1` hoặc `multi_span_v1`. |
| `--survey-boundary-policy` | `legacy_v1` hoặc `sentence_v1`. Priority/multi-span tự dùng `sentence_v1`; có thể bật riêng boundary với source-order. |
| `--survey-priority-group-size` | Mặc định 3; giới hạn 1–3, membership theo source/score, không chia lại theo pending. |
| `--survey-max-primary-windows` | Mặc định 2; giới hạn 1–3; độc lập với assessment cap 3. |

Cấu hình khởi đầu cho phần đã duyệt: `model_controlled_v1`, `mechanical_priority_v1`, `multi_span_v1`, `sentence_v1`, group 3, windows 2. Khi so BM25: dùng `mechanical_need_observe_v1` trước, rồi `mechanical_need_local_v1` trong namespace riêng. Để so riêng selector, giữ pack/boundary như nhau; để so single/multi, giữ selector/boundary như nhau.

Options được pin khi prepare; lệnh run không được override. Code binding có các module mới nên không dùng sealed plan/bundle cũ để chạy code mới. Không sửa artifacts hoặc kết quả run 053591 trước đó. Báo cáo này không tạo/deploy bundle hoặc submit một run mới.

## Kiểm tra local

Lệnh tái hiện từ repo root:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B pipeline_v2/reviews/cm4_survey_priority_20261201/validate.py
.\.venv\Scripts\python.exe -X utf8 -B pipeline_v2/reviews/cm4_survey_priority_20261201/audit_source.py
```

[validation.json](validation.json) và [validation.log](validation.log) là kết quả của lần kiểm cuối; có số test, skip reasons, thời gian và hashes code được kiểm. Runner cấm `socket.connect/connect_ex`; không phát sinh kết nối hoặc model generation. Test tokenizer dùng assets Qwen đã có local, không dùng bộ đếm giả để kết luận rendered fit.

Kết quả cuối: **139 tests, 0 failure, 0 error, 2 skip entries**, thời gian runner **58,65 giây**. Không quy hai mục skip thành PASS.

Phạm vi kiểm gồm scorer/group/BM25 và fallback; batch atomic; assessed khác received; peer chưa đánh giá còn sau restore; preview không ghi ledger; câu vượt 1.024 byte vẫn nguyên khi fit; reporter gốc; continuation/raw refs/park/reopen; no-progress; atomic unit quá lớn; frozen input + output reservation; CLI và hai worker; regressions source gate/survey/navigation/runtime snapshot.

Hai skip entries là artifact pilot lịch sử thiếu: một test ở `test_survey_read_fit_acceptance` và `setUpClass` của `test_context_request_progress`. Không coi là PASS hai mục đó. Fixture completion cũ trong `test_model_controlled_survey` được cập nhật để kết luận các candidate đang pending trước khi đóng query theo guard đã có; không nới completion policy production.

Test câu dài tổng hợp chỉ kiểm cơ chế fit/state. Test án gốc kiểm nguyên văn và ranh giới; không chứng minh attribution hoặc A→B đúng ngữ nghĩa. Implementer/tester đã tham gia nhưng hết usage trước nghiệm thu độc lập cuối; Main sửa các lỗi phát hiện và chạy lại bộ kiểm trên code cuối.

## Đo nguồn thật và chi phí host

[source_audit.json](source_audit.json) dùng án gốc `053591.txt`, SHA-256 `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989`, 13.312 byte. Audit lấy 29 vùng theo marker nguyên văn, không import metadata/decisions từ ledger đã seal. Engine fixture dùng alias A cho chính văn bản này; không thay nội dung nguồn. Có một query literal fixture từ đoạn [21] để đo BM25, không phải quyết định approved thật của model và không phải gold.

- Đoạn [21], start 8591: cửa sổ cũ kết thúc 9615 tại `risk s`; cửa sổ mới kết thúc 9212 ở cuối câu. Reporter raw `[10627,10646)` chứa `D.L\r\n.\r\nR (4th) 139`, không có sentence cut bên trong.
- Build một lần, 30 mẫu: scorer median **1,71 ms**, boundary **11,15 ms**, BM25 index **0,94 ms**.
- Chọn từ cùng pending state, 200 mẫu: source-order median **0,066 ms**, cơ học **0,068 ms**, BM25 local **0,071 ms**. Query fixture recompute median **2,75 ms**, cache reuse **0,018 ms** (100 mẫu).
- Prepare preview với tokenizer thật, mỗi mode 10 mẫu sau cold: source-order median **53,83 ms**, cơ học **60,61 ms**, observe **59,01 ms**, local **60,57 ms**. Cold được ghi riêng. Không có approved need lúc khởi đầu nên observe/local chọn cùng window với cơ học; phép này chưa đo Engine reorder sau model approval.
- Request đầu source-order **3.677 input tokens**, cơ học/observe/local **4.439**, do chọn khác đoạn. Đây không phải số tiết kiệm token. Tổng chi phí một run, retry, model latency, memory/RSS và mức bỏ sót ngữ nghĩa chưa đo.

Các con số là microbenchmark local trên một nguồn, không suy thành tốc độ cloud hoặc hiệu quả COLIEE. Muốn kết luận ít token/ít requests/ít bỏ sót cần thử model theo mục 9.3 của kế hoạch và báo cả partial, lỗi, retry; chưa thực hiện vì phạm vi hiện hành chỉ cho chuẩn bị code và kiểm local.
