# AG — chạy nốt một án 065831 và đánh giá offline

> **ĐÃ CHẠY VÀ BỊ DỪNG GIỮA ACTION — KHÔNG DÙNG LẠI LỆNH RUN/RECOVER BÊN DƯỚI.** Tại29/11/2026,c3full có870events,91controller mới success và active search seq870, một embedding started chưa receipt/callID. Outer admitted, chưa result/final. [Audit hậu dừng](../cm4_citation_completion_interrupted_20261129/REPORT.md). Giữ toàn bộ admission/reservations/unknown; validator pre-first-run không còn áp dụng. Phần dưới là quy trình lịch sử đã thực thi, không cấp quyền resend hoặc replacement.

Phạm vi mới được người dùng giao “làm đi”, rồi “tiếp tục”: chạy **một citation job** từ checkpoint c3c2 trong **`cache/c3full`**, với allowance bổ sung đã ghi. Codex chuẩn bị code/preflight, AG thực hiện inference. Không deploy, thêm canary, chạy baseline hay đổi model/prompt/evidence.

## 1. Preflight trước lần chạy đầu

Trong `G:\Git\coliee-case-retrieval`, đọc [REPORT.md](REPORT.md) và [validation.json](validation.json). Namespace đã prepare; **không prepare lại**. Không chạy test RPC giả trên c3full. Dừng nếu có admission/result hoặc provider đang hoạt động; không gửi thêm theo lệnh này.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_citation_completion_20261128.validate
if ($LASTEXITCODE -ne 0) { throw 'Pre-first-run validation failed; do not submit.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/c3full
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not submit.' }
```

Kiểm profile `aitestvip1`; controller app `coliee-qwen36-27b-fp8-l40s` deployed v3 (module `pipeline_v2.deployments.modal_qwen36_27b.app`, không file-path deploy); giữ các function pins:

- Controller `fu-sCh7xIUzGXV26SRHi0gRBi` — `Qwen.generate`.
- Embedder `fu-kux9tS4zahyx6OgQXrhfN5`.
- Reranker `fu-iyM7JdEhLXeZ7H2d7LqDN9`.

Hydrate đúng remote classes/methods như các lần preflight trước và đối chiếu spec; hydrate không phải inference. Qdrant local collection `coliee_m3_full_ef2f4d6950a5b9fd` phải green/ready với 415.693 points. Mismatch hoặc deployment thay đổi: báo lại, không tự deploy/đổi pin.

```powershell
@'
import json
from pathlib import Path
import modal
from pipeline_v2.agent_harness.modal_qwen import APP_NAME
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME as RANK_APP
profile=json.loads(Path('pipeline_v2/configs/m3_full.json').read_bytes())['embedding']
methods=[('controller',modal.Cls.from_name(APP_NAME,'Qwen')().generate,'fu-sCh7xIUzGXV26SRHi0gRBi'),
         ('embedder',modal.Cls.from_name(profile['modal_app'],profile['modal_class'])().encode,'fu-kux9tS4zahyx6OgQXrhfN5'),
         ('reranker',modal.Cls.from_name(RANK_APP,'Reranker')().score,'fu-iyM7JdEhLXeZ7H2d7LqDN9')]
for name,method,expected in methods:
    actual=method.hydrate().object_id
    print(name,actual,'match',actual==expected)
    assert actual==expected,name
'@ | .venv/Scripts/python.exe -B -X utf8 -
if ($LASTEXITCODE -ne 0) { throw 'Remote function pin mismatch; do not submit.' }
$qdrantCheck = Invoke-RestMethod -Uri 'http://localhost:6333/collections/coliee_m3_full_ef2f4d6950a5b9fd'
if ($qdrantCheck.result.status -ne 'green' -or $qdrantCheck.result.points_count -ne 415693) { throw 'Qdrant is not ready; do not submit.' }
```

Kết quả local mong đợi: `PASS_COMPLETION_PRE_FIRST_RUN`, execution_ready; 0 fresh admission/request/cost, 129 requests/124 actions kế thừa; 507 seed events, 31 decisions, full survey 21.403 bytes nội dung, 4 query/39 cặp. Payload đầu 2.254 input tokens. Validator chỉ dùng trước lần run đầu; sau run không áp dụng các assertion 0 admission.

Snapshot solver và baseline **giống hệt c3c2**. Worker kiểm từng response đúng compact JSON policy: xgrammar/disable_any_whitespace=true, xgrammar `0.1.33`, app SHA `f75ce64a5c39a58660b0bcb8c64fc59f405a6a40207120a78efe09d9c22b887e`. Function ID giữ nguyên không tự chứng minh policy đang đúng; response attestation vẫn bắt buộc.

## 2. Chạy đúng một job

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/c3full --limit 1
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/c3full
```

`--limit 1` là một job toàn ca, **không phải một controller call**. Trần mới: **1.200 controller / 32 embedding / 32 rerank**. Payload 8.500/output 1.024/retry 0 giữ nguyên. Xem [allowance.json](allowance.json) và [cơ sở đo ngân sách](../../docs/plan/CM4_CITATION_SINGLE_CASE_COMPLETION_20261128.md). Đây là allowance thêm mới sau cap cũ đã hết; không cộng thêm 11/4 helper allowance cũ vào 32/32.

Giữ cùng process/call khi chờ GPU, không fixed host deadline hoặc kill/resend theo thời gian. Nếu length/invalid/policy mismatch/unknown/error/budget stop: giữ admission/receipt/raw, báo lại; không tăng cap, retry/recover/fork hoặc sửa prompt. Không chạy lại c3c2 hay bất kỳ namespace cũ.

## 3. Đánh giá offline sau terminal

Sau run, kiểm terminal và không còn inflight/pending/active. Nếu unknown hoặc thiếu receipt/result: dừng báo bằng chứng trước, không ép thành negative hay sửa JSON. Với complete hoặc partial terminal yên trạng thái, chạy:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_citation_completion_20261128.evaluate_postrun --run-dir cache/c3full --gold data/task1_train_files_2026/clean_task1_train_labels_2026.json --out-dir cache/c3full-eval
```

Out-dir phải chưa tồn tại; không ghi đè evaluation hoặc runtime namespace. Chỉ lệnh offline này mở gold sau terminal; không đưa gold vào request/settings/manifest. Nếu evaluator báo lỗi, giữ receipts rồi gửi lỗi, không tự thay label hoặc giảm denominator.

Output gồm metrics P/R/F1 full denominator, funnel retrieval union/pool/scored/shortlist/raw/decision/selection, trạng thái từng query, source refs/hash/offsets và cost campaign. Partial có observed metrics, **không có final_micro**; không gọi một án là G5 nhiều query hoặc tốt hơn baseline.

## 4. Báo kết quả

- Status, stop detail/error, native_final/whole_case_complete, fresh requests/actions/helpers và cumulative riêng. Giữ 26 unresolved cũ đúng trạng thái; model có thể tiếp tục kết luận unresolved.
- Source needs đã search/chưa search/deferred, query partial closures, pending pairs, decisions theo ba nhãn, unique prediction, gold loss funnel và P/R/F1 theo full denominator. Chỉ report reasoning, không sửa pipeline theo gold trong lượt này.
- Trước child: **199 known controller + 1 unknown = 200 charged**, 5 embedding, 4 rerank; known **1.092.647 input/34.120 output/7.351.790,802041 ms**. Cjson1 usage vẫn null, reservation 1/max6.717 input/1.024 output, không release.
- Campaign sau child = floor trên **+ fresh delta**, không cộng cumulative_native lần hai. Trần mới **1.400 controller/37 embedding/36 rerank = 1.473 component slots**. Báo mọi lỗi/unknown, provider latency/client RPC/transport/tool/wall time riêng, không cộng chồng.

Gửi báo cáo về Codex; không tự mở run khác dù còn allowance. Một job có thể dừng partial do model hoặc cap; không hứa whole-case complete.
