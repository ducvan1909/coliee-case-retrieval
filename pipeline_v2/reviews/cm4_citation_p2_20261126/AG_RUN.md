# AG — P2 native nhỏ, 7 cặp; chưa full290

> **Đã hoàn tất bởi AG; audit 27/11/2026:** namespace bên dưới có completed result, 22/22 requests success, 7/7 candidate finals. [Kết quả/nghiệm thu](../cm4_citation_p2_results_20261127/REPORT.md). Lệnh dưới đây giữ làm lịch sử, không phải yêu cầu inference mới hoặc mở full290. Chưa có run tiếp theo được prepare sau audit.

[Report](REPORT.md), [kế hoạch](../../docs/plan/CM4_CITATION_P2_NATIVE_SMALL_20261126.md). Đây là kiểm protocol/source-binding/đọc/final trong native trên development cases đã biết; không phải holdout/F1 hoặc approval chạy290. Không thêm judge, không chạy lại retrieval/embedding/reranker. Host schema mới có nested `anyOf`; local JSONSchema/token PASS **chưa chứng minh decoder Modal compile được**.

Namespace: `cache/cm4-citation-p2-native-small-20261126`. Tập7pairs đã khóa gồm Q21→070847, Q38→020605, Q39→008851, Q49→087624, Q52→038636, Q56→024069, Q58→041791. Mỗi query chỉ một B trong thí nghiệm. Original58-permit closure giữ nguyên; ngoài scope51permits/283pairs không tự negative/consumed.

## Trước run

Kiểm profile/deployment metadata với controller trong plan; không đổi model/cap/schema hoặc deploy. Loader pin class method ID và model/revision/vLLM. Nếu mismatch thì dừng xử lý binding, không sửa seal.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"

$p2Run = 'cache/cm4-citation-p2-native-small-20261126'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live inspect --run-dir $p2Run
```

Expect provider_requests0, no in-flight/pending/active action, schema_policy=`citation_native_refs_v2`, promptversion=`citation_v2`. Historical cost P0/P1 được tách, không cho old model outputs/gold vào payload.

## Chạy native nhỏ

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live run --run-dir $p2Run
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live inspect --run-dir $p2Run
```

Không dùng `--max-turns` như pause, không chạy command của full replay290. P2 pin **200 total controller requests** cho cả7queries; budget stop là terminal, không tăng cap trên run cũ. Request limit không phải GPU timeout: tiếp tục poll cùng Modal call khi pending, không resend. `STOP` file ở namespace là operator terminal, giữ partial; không xóa terminal để chạy lại.

Theo dõi trace/receipt ngay từ đầu, nhất là lần đầu direct-negative và frozen-final schema mới được worker compile. Nếu decoder/schema không hỗ trợ, giữ failure/usage/call ID và dừng; không sửa schema trong run đã pin. Không kết luận schema inference PASS chỉ từ request candidate-list đầu tiên.

Nếu process ngắt ở safe nonterminal boundary, runner chưa viết completed result và native ledger có thể resume cùng lệnh. Admission chưa receipt/unknown phải xử lý call gốc, không gửi thêm. Completed experiment/result được gắn snapshot+ledger hash, chạy lại không tạo calls mới. Không sửa code/source/pairset/plan trong lúc run.

## Kết quả phải báo

- `scope.experiment_scope_complete`: đủ7queries đã conclude ở safe boundary. `experiment_review_complete`: đồng thời đủ7candidate decisions. Hai cờ này không chứng nhận semantic.
- `native_case_complete=false` luôn; khi scope hoàn tất bình thường, `native_final=null` là **expected**, vì full58permits/290pairs vẫn chưa review xong. Không ép case finish hoặc fake consumed51permits ngoài scope.
- Prediction diagnostic từ accepted `cites_B` edges; không từ supported assessments/top-k hoặc raw previous probes. Pending/unresolved/partial giữ riêng.
- Với từng case, lưu reads/requested/received/source refs, targetstatus bound/unbound, selectedA spans so originalanchor, hypothesisrevision/packet/request/action IDs; source scope thay đổi phải được review theo nội dung, không chỉ so byte extent.
- Kiểm Q21 targetDubé có bị đổi sangneighborHargrave không; Q39/Apara7 vsBend6; Q56B[17]; Q52orderidentity; Q38/Q49 cầu nối mạnh; Q58negativecontrol. Không đưa expected labels vào model, không tự đổi labels từ gold.
- Assertive `cites_B/cites_other` bắt buộc B identity refs ở cả decoder schema và host; unresolved rỗng hợp lệ. Native vẫn bác ref trùng; **P1 dedup policy chưa được promote vào native**. Giữ repair/invalid/unknown/cost đầy đủ.
- Báo logical/physical calls, input/output/latency cả lỗi và retry, completion/cap/error, model-stated blockers riêng với host-observed available reads. Không suy tiết kiệm từ dừng sớm.

Chưa chấm microF1/holdout; P2smallscope không import vào old P1 result hoặc evaluator fullcase. Không tự mở full290 sau7concluded; cần audit sourcebinding và semantic controls trước. Positive controls chưa adjudicate binary thì vẫn ghi thiếu acceptance.

## Prepare lại nếu binding đổi

```powershell
$p2Run = 'cache/cm4-citation-p2-native-small-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live prepare --run-dir $p2Run
```

Chỉ prepare fresh namespace, giữ frozen retrieval/fullsource và7pair policy. Không resume namespace cũ bằng code mới. Mọi thay đổi decoder/schema/prompt sau lỗi phải là phiên bản/namespace mới và báo treatment khác.
