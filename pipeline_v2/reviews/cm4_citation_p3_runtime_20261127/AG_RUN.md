# Bàn giao P3 runtime — local preflight, chưa model

> **Hướng dẫn này đã được thay thế sau blocker controller budget.** Không chốt budget/run từ checkpoint49tests. Dùng [AG_RUN bản sửa](../cm4_citation_p3_budgetfix_20261127/AG_RUN.md); P3 paid vẫn giữ, không inference trong bước sửa này.

Codex đã nối runtime; người dùng/AG thực hiện inference theo phân công repo. P2 vẫn chưa đạt semantic và vòng sửa đã đóng. Chạy P3 là đo toàn pipeline dưới giới hạn đã biết, không promote P2.

## 1. Kiểm local hiện tại

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-runtime-preflight-20261127
.venv/Scripts/python.exe -m pipeline_v2.reviews.cm4_citation_p3_runtime_20261127.validate_preparation
```

Mong đợi 20 prepared/0 submitted, native adapter passed, P2 `NOT_PASSED_CLOSED`, execution-ready=false. Inspect chỉ đọc; validator ghi báo cáo riêng và kiểm run gate (có thể tạo file khóa host), không admit request hay gọi provider/gold. Namespace này **không chạy model**; budget 1 request/job chỉ để kiểm construction/fit. Giữ nguyên manifest/spec đã seal.

## 2. Chốt cấu hình chạy thật rồi prepare namespace mới

File [runtime_config_preflight_only.json](runtime_config_preflight_only.json) minh họa đủ schema. Tạo file runtime config mới với budget controller/embedding/reranker và global caps đã được người dùng chốt; xác nhận cohort/baseline/config/ngân sách và việc chấp nhận giới hạn P2. Không tự chuyển tất cả confirmations sang true để vượt gate. Code không gửi model trong prepare kể cả config đã được duyệt.

Global reserve/job:

```text
requests = controller.max_requests + embedding.max_requests + reranker.max_requests
input = controller.max_input_tokens + embedding.max_input_tokens + reranker.max_reserved_tokens
output = controller.max_requests × controller.max_output_tokens
jobs = 1
```

Các mức này bị trừ chung cho hai arm; không release reservation sau job. Để đủ cả 20 jobs, global caps phải chứa được 20 envelope. Reranker reserve tối đa 8.192 token/cặp trước khi gọi. Controller giữ payload 8.500, output 1.024, max_retries=0; cùng cap/profile giữa arms. Không giới hạn cố định thời gian đợi GPU. Sampling trong app đã pin là temperature=0, enable_thinking=false; không tự thêm seed/top_p khác.

Ví dụ với đường dẫn config đã duyệt thực sự và namespace mới:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli prepare --root . --run-dir cache/cm4-citation-p3-approved-NEW --from-draft cache/cm4-citation-p3-infrastructure-draft-v2-20261127 --runtime-config PATH_TO_APPROVED_CONFIG.json
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-approved-NEW
```

Baseline từ draft cũ phải giữ Python hashes; common dependency JSON được pin lúc staging. Model/controller/reranker IDs như proposal; trước inference AG kiểm profile `aitestvip1`, deployment và function IDs đang đúng pin. Không deploy/đổi model để làm preflight pass. Tất cả local preflight phải đạt, confirmations đúng authorization và execution_ready=true trước bước 3.

## 3. Chạy có giới hạn và đọc receipt

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/cm4-citation-p3-approved-NEW --limit 2
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-approved-NEW
```

`--limit 2` là tối đa hai **job toàn query**, không phải hai controller calls; số call của một job do budget đã seal chặn. Thứ tự một query baseline rồi citation. Nếu complete/receipt/cost đầy đủ, không unknown và binding đúng, tiếp tục cùng namespace để bỏ qua completed jobs; mọi chi phí các lượt trước vẫn tính.

Dừng khi partial/failure/unknown hoặc budget không đủ. Không retry semantic, không xóa admission/result, không đổi prompt/cap/cohort để giấu kết quả lỗi. Chưa có kết quả thì không báo F1 hoặc tiết kiệm chi phí. STOP ở `jobs/<job_id>/native/STOP` dừng native với terminal reason, có thể partial; không hứa resume sau STOP. Đừng kill provider call để tạo lượt mới.

## 4. Phục hồi host bị ngắt

Log bền vững ở `jobs/<job_id>/native/worker_logs/`; native request/action/evidence/refs ở `native/session`, embedding/reranker receipts giữ call IDs. Job có worker còn sống hoặc provider/action chưa rõ bị chặn. Không có automatic resend hay tạo admission thứ hai.

Chỉ khi original job còn `admitted`, inspect native xác nhận không worker/in-flight/active action/unknown cost và chưa terminal, mới dùng:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli recover --run-dir cache/cm4-citation-p3-approved-NEW --job-id ORIGINAL_JOB_ID
```

Lệnh tự inspect trước, sau đó resume cùng spec/native ledger hoặc thu lại completed receipt. Nếu chưa rõ provider, giữ namespace và phục hồi receipt của **cùng call** riêng; runner hiện không tự poll lại orphan call hoặc sửa ledger. Không gọi `run` mới để thay call cũ.

## 5. Đánh giá offline

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli evaluate --run-dir cache/cm4-citation-p3-approved-NEW --gold PATH_TO_OFFLINE_TRAIN_GOLD_MAPPING.json --mode paired
```

Gold mapping `query_id -> [candidate_id,...]` chỉ vào evaluator, phải phủ đủ 10 query. Không đưa nhãn vào config/spec/model. Báo mẫu số đầy đủ, observed/partial/final tách riêng, coverage chưa giải quyết và chi phí cả failed/unknown. Đây là development cohort đã biết exposure, không clean holdout hay general superiority. Chưa đủ complete hai arm thì không final paired F1.
