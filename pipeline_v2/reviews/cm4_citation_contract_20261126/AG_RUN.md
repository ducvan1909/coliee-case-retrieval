# AG — thử citation_v1 bằng model thật

**Lệnh hiện hành đã chuyển sang [P0 citation_v2](../cm4_citation_v2_20261126/AG_RUN.md).** V1 đã hoàn tất 74 calls, protocol PASS nhưng chưa đạt semantic acceptance; native 290 pairs giữ chưa chạy. Các lệnh v1 dưới đây lưu làm lịch sử, không resume/run lại bằng code mới. Xem [audit và điều chỉnh kết luận](../cm4_citation_v2_20261126/REPORT.md): 5 Q58 controls PASS, 32 ca chưa có binary label; tăng positive không tự là false-positive metric.

Cập nhật sau blocker AG phát hiện: **loader P0 đã sửa**, 9/9 test PASS gồm nhánh `transport=None`; [report/validation](../cm4_citation_probe_loader_20261126/REPORT.md). Dùng namespace P0 mới bên dưới. Namespace `cm4-citation-p0-preflight-20261126` cũ giữ nguyên, không run/resume bằng code mới. Native binding vẫn PASS. Chưa gửi provider request nào.

Codex đã kiểm local và prepare, **chưa inference/deploy**. AG/người dùng chạy theo phân công hiện hành. Đọc [report](REPORT.md) và [kế hoạch gate](../../docs/plan/CM4_CITATION_RECONSTRUCTION_TASK1_20261126.md) trước khi chạy. Không đổi model, chunk, reranker, cap hoặc prompt trong arm đã pin.

## 1. Kiểm pin và prepare mới nếu cần

Tại `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"
```

Đối chiếu metadata deployment (ID/model/revision/vLLM) với controller trong `plan.json`. Local preflight không xác minh deployment. Nếu khác pin, dừng để xác định đúng deployment; không sửa tay plan/seal, không tự đổi model. Namespace local đã chuẩn bị:

- P0: `cache/cm4-citation-p0-loaderfix-20261126`.
- Native: `cache/cm4-citation-review-021095-preflight-20261126`.

Nếu code/path/pin đã đổi, prepare namespace mới; namespace cũ giữ nguyên:

```powershell
$probeRun = 'cache/cm4-citation-p0-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli prepare --run-dir $probeRun
```

P0 hỗ trợ `--controller-function-id <ID-đã-xác-minh>` lúc prepare để pin đúng deployment cùng model/revision. Native adapter dùng ID đang pin trong `modal_qwen.py`; nếu không khớp metadata, cần xử lý binding trước prepare. Không deploy lại worker chỉ vì thay host này.

## 2. P0 smoke rồi paired probes

Giữ `$probeRun` trỏ namespace đã kiểm. Bốn initial calls đầu là hai case × hai arm, không phải một run native bị cắt terminal:

```powershell
$probeRun = 'cache/cm4-citation-p0-loaderfix-20261126'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir $probeRun
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli run --run-dir $probeRun --limit 4
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir $probeRun
```

Kiểm raw reply/receipt/schema/ref và token của **cả hai arm**, structured decoder compile và finish_reason. Không dùng partial/truncated JSON làm kết luận. Nếu smoke hợp lệ, thực hiện các initial calls còn lại, không gửi lại bốn success đã có:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli run --run-dir $probeRun
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir $probeRun
```

Tổng kế hoạch 74 initial submissions. Mọi admission/result/receipt/raw reply/token/latency nằm trong `requests/<job_id>/`; lỗi/invalid/unknown được giữ, runner dừng trước call tiếp và không auto retry. Admission không result hoặc unsealed result phải xử lý call gốc, không xóa admission để resend. Khi Modal pending, poll cùng call, không thêm host deadline. Runtime transport vẫn dùng `wait_seconds=None`.

Probe chỉ kiểm response trên evidence lịch sử, **không commit citation edges**. Legacy được generate lại dưới runtime pin hiện hành, không phải bitwise replay GPU cũ. Gold/diagnostic annotations chỉ mở ở phần chấm riêng sau inference. Giữ disputed/unadjudicated là chưa xác định; không gán binary vì gold cấp case. Báo đủ lỗi A!=B, paragraph-number match, B quote C, shared judge/topic, missing metadata, strong-link controls và Q58 negatives. Negative chỉ thuộc source scope của permit.

Chưa có positive controls được adjudicate đầy đủ thì báo thiếu semantic acceptance; số select giảm không đủ chứng minh sửa đúng. Gặp lỗi semantic phải giữ thất bại, không chữa prompt/cap trong cùng arm.

## 3. Native review sau gate P0

P0 không kiểm discovery hoặc runtime source binding. Khi schema/receipt và diagnostic đã được review theo gate, thử native profile mới trên cùng shortlist freeze:

```powershell
$reviewRun = 'cache/cm4-citation-native-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.live prepare --input-run cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125 --input-freeze pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json --decision-contract citation_v1 --run-dir $reviewRun
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.live run --run-dir $reviewRun
```

Cũng có thể dùng native namespace preflight trên nếu binding vẫn khớp và chưa run. Không thêm `--max-turns` như cách pause: native budget stop là terminal. Operator file `$reviewRun/STOP` cũng là terminal, giữ prediction partial; không xóa terminal để bắt đầu lại. Resume chỉ khi durable state cho phép, giữ call gốc nếu request chưa rõ kết quả. Pending/unresolved phải báo riêng, không gán tất cả thành bác đúng.

Final profile này = unique B có accepted `cites_B`, không qua relevance assessment, rerank top-k hoặc selector cũ. Không có judge mới. Giữ 58 permit/290 pairs; không rerun survey/search/embedding/reranker.

## 4. Freeze rồi mới chấm

Chỉ freeze khi terminal, không active admission/action cần giải quyết:

```powershell
$evalBase = 'pipeline_v2/reviews/cm4_citation_contract_20261126/eval-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.evaluate freeze --run-dir $reviewRun --out ($evalBase + '-freeze.json')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.evaluate score --freeze ($evalBase + '-freeze.json') --out ($evalBase + '-metrics.json')
```

Báo prediction, partial/pending/unresolved, nguyên reason/refs/source scope, tokens/requests/latency cả run lỗi/retry/unknown, chi phí historical reuse tách incremental. Không ghi credential vào artifacts. Kết quả một query đã lộ gold chỉ là diagnostic; kết luận tốt hơn baseline cần paired multi-query cùng query IDs/settings/budget, như P3 trong kế hoạch.
