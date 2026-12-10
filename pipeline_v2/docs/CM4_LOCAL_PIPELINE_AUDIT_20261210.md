# Rà soát CM4 local ngày 10/12/2026

## Phạm vi và artifact

Đã đối chiếu entry full_case_v1, campaign khóa 10 query case, PLAN/PREFLIGHT, dữ liệu nguồn, Qdrant local, luồng survey, retrieval, quyết định citation và kết quả terminal. Campaign cha nằm ở `cache/cm4-fresh-10cases`. Tại thời điểm kiểm, các PLAN/PREFLIGHT khớp hash của READY. Rehash 7.919 file riêng biệt trong inventory của 10 PLAN cho thấy 3 file Python khác pin ở checkout đang phục hồi (`plan.py`, `runner.py`, `survey_progress.py`), các file còn lại khớp. Preflight chỉ đọc của Qdrant kiểm được schema, phiên bản và 415.693 điểm.

Query case `024310.txt` dừng ở survey sau 3 request và 3 action, 16.442 input tokens, 829 output tokens, 0 retry, 0 helper, chi phí controller ghi nhận $0.001595278. Transport ghi 28,394 giây tổng thời gian quan sát. Provider thiếu số liệu latency cho cả 3 request. Cả 10 query case chưa có RESULT cuối trong campaign cha. Lượt audit chỉ chạy local.

## Phát hiện ảnh hưởng chất lượng

- Writer context đóng băng các đoạn đã nhận trong `rows`. Grounding trước đây đọc `excerpts`, có thể đánh dấu sai citation hợp lệ và bỏ nhánh retrieval_query. Kiểm thử hồi quy dùng context thật được freeze, kiểm source bytes và trường hợp sửa nội dung sau freeze.
- Snapshot terminal ghi trực tiếp prediction, survey_scope, review_status và counters vào `state`. Đọc qua `state.final` làm mất thông tin và có thể chặn campaign ở kết quả `partial_deferred_searches`. Kiểm bằng RunState.snapshot và giữ bất định ngữ nghĩa trong báo cáo.
- Trong action thứ ba của `024310.txt`, quyết định no_search_needed ở byte `[1727,1854)` cho rằng chú thích 1 mang tính biên tập. Đoạn [3] của query case dẫn trực tiếp tới chú thích này sau khi nêu bốn nguyên tắc. Cần đối chiếu việc xử lý dẫn chiếu khi đánh giá kết quả cuối. Ở campaign con, hai nhu cầu tìm kiếm ở đoạn [3] đã bao phủ các nguyên tắc này. Ảnh hưởng tới recall cuối chưa xác định.
- Run lịch sử của `053591.txt` ghi nhận 4/4 gold candidate case trong pool gộp, 2/4 trong shortlist, 1/4 trong dự đoán cuối. Kết quả thuộc run và cấu hình lịch sử. [Phân tích theo từng search query](../reviews/cm4_missing_gold_deep_20261203/REPORT.md)

## Lần chạy tiếp theo của AG

Campaign con `cm4-spanfix-10cases-20261210` đã hoàn tất survey trên 1.844/1.844 byte trong phạm vi. Ledger có 53 events, 4 nhu cầu tìm kiếm được duyệt và 14 quyết định sàng lọc. Khi thu kết quả embedding đầu tiên, code thiếu khóa `pipeline_v2/deployments/modal_opt_v2/engine.py`. Standalone cần lấy hai code pin từ `implementation` ở cấp ngoài của full manifest M3 và kiểm chúng trước khi gửi helper.

Cộng cả phần kế thừa, controller có 13 requests và 13 actions, 74.020 input tokens, 2.579 output tokens, 0 retry, chi phí ghi nhận $0.005740430. Transport ghi 159,793 giây tổng latency quan sát. Latency phía provider chưa biết. Có 8 embedding calls đã gửi. Một raw response đã lưu, receipt lịch sử mang trạng thái invalid. Bảy call ID còn lại chưa thu kết quả. Billing của Modal chưa biết, reranker có 0 calls. ID, log và ledger nằm trong `cache/cm4-spanfix-10cases-20261210/AG_REPORT.md`. Campaign đang BLOCKED. Phục hồi cần thu đúng call ID đã gửi và giữ nguyên lịch sử.

## Kiểm tra khả năng chạy

Resume có thể xuất RESULT từ ledger đã terminal sau khi tiến trình dừng trước khi tạo RESULT và seal. Runner đọc lại attempt để tính chi phí, trả mã thoát 2 khi pause hoặc chờ đối soát. Phần đóng gói tokenizer đọc cấu hình model mà local entry trỏ đến và kiểm pin của từng asset.

Hai lượt kiểm rộng đã chạy 538 và 459 test. Một số test cần fixture lịch sử và tokenizer Qwen3.6 đang thiếu. Ba lỗi import xuất phát từ cách gọi unittest discovery. Chạy lại theo tên package có 14/14 test đạt. Hai test inventory tokenizer đã được sửa và kiểm lại.

## Chấm kết quả đã lưu

Chạy từ checkout chứa bản sửa. Tham số campaign có thể trỏ tới thư mục tuyệt đối của campaign đã seal.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.evaluate_local_campaign --campaign-dir cache/cm4-fresh-10cases --labels data/task1_train_files_2026/clean_task1_train_labels_2026.json
```

Bộ chấm đọc PLAN và RESULT đã seal, đối chiếu prediction với các quyết định citation và kiểm evidence dương theo query case/candidate case, ref đã nhận, source hash và bytes gốc. Mỗi query case có trạng thái riêng cùng false positives và false negatives khi có gold. Micro-F1 của campaign chỉ xuất khi đủ kết quả có thể chấm cho cả 10 query case. Số query case ACCEPTED_PARTIAL đi cùng chỉ số để người đọc thấy phần tìm kiếm bị hoãn. Gold train hiện thiếu trên checkout, file nhãn test không có query case nào trong tập 10.

Nhánh audit có thay đổi runtime ngoài phạm vi continuation sửa survey span. Việc đưa các thay đổi vào một lượt inference cần campaign riêng với code pins mới, kế thừa ledger, provenance và usage đã phát sinh. [Quy trình giám sát AG](CM4_AG_MONITORING.md)
