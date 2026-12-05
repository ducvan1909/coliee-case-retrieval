# AG — P2 phase/context follow-up, 7 cặp

> **AG đã hoàn tất, audit27/11/2026:**22/22success/stop và7finals. [Kết quả/nghiệm thu](../cm4_citation_p2_followup_results_20261127/REPORT.md). Lệnh bên dưới giữ làm lịch sử; không yêu cầu chạy lại hoặc mở P3/full290. Chưa có namespace inference tiếp theo.

Đọc [report](REPORT.md), [preflight](preflight_validation.json) và [kế hoạch](../../docs/plan/CM4_CITATION_PHASE_CONTEXT_20261127.md). Chỉ inference namespace mới `cache/cm4-citation-p2-phase-context-20261127`, không deploy, đổi pin/caps hoặc mở full 290. Old P2 completed 22 calls là baseline đã seal; **không resume bằng code mới**. Codex chỉ prepare/kiểm local; người dùng/AG thực hiện các bước dưới.

## 1. Preflight và pin

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"
$p2Run = 'cache/cm4-citation-p2-phase-context-20261127'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live inspect --run-dir $p2Run
```

Đối chiếu deployment/profile với plan: `aitestvip1`, app `coliee-qwen36-27b-fp8-l40s`, function `fu-sCh7xIUzGXV26SRHi0gRBi`, model `Qwen/Qwen3.6-27B-FP8`, revision `a56219b8202864dc6d3e565be5ff1eea01f54cb4`, vLLM `0.19.1`. Inspect đầu phải 0 requests, không in-flight/pending/active, 7 pairs, out-of-scope283; policy `citation_native_refs_v2`, prompt `citation_v2`. Registry/code binding đã đổi, không sửa seals cho khớp.

## 2. Chạy đúng tập nhỏ

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live run --run-dir $p2Run
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p2.live inspect --run-dir $p2Run
```

200 total requests là budget đã pin, không dùng để pause/không tăng trên run cũ. Poll cùng Modal call khi pending, không host deadline cố định hoặc resend unknown. Nếu lỗi/invalid/unfit thì giữ receipt/state/usage, kiểm blocker; không tự đổi prompt/schema hoặc retry uncertain call. Safe nonterminal checkpoint có thể resume cùng namespace nếu binding còn khớp; STOP/budget là terminal, không xóa terminal để tiếp tục. Completed result quay lại cache, không gửi calls mới.

## 3. Báo kết quả đúng evidence level

- Receipt/schema/token parity/finish_reason/pin, số requests/actions/tool calls/repair/error/unknown/retry và tổng tokens/latency, gồm cả call lỗi. Schema read mới có nested anyOf, local PASS chưa chứng minh remote decoder; ghi rõ các đường model thực dùng.
- 7 query/candidate finals và safe boundary; `native_case_complete=false`, `native_final=null` là đúng phạm vi. Giữ 51 permit/283 cặp ngoài scope chưa xử lý, không fake negative/complete.
- Closing reasons phải tóm tắt persisted `accepted_conclusion`, kể cả positive và unresolved; thiếu excerpts ở phase này không xóa quyết định đã khóa. Kiểm host reducer/prediction riêng với reason model.
- Với từng cặp ghi actual input/refs/bytes/hash, model đã dùng B literal index, gọi exact paragraph/focus/A context/continuation hay không; giữ request/action/packet/hypothesis/revision IDs. Index/preview không là raw delivery.
- Q39: phân biệt partial B text và structural marker index; Q49: kiểm attribution quanh reporter, không coi anchor+support là drift hoặc B trích C tự bác B; Q52: cần evidence nhận diện phía A để so order; Q56: nếu đọc đoạn số, xác nhận đúng B[17], không keyword search thay thế; Q21 target cục bộ, Q38 bridge mạnh và Q58 uncertainty/control giữ để kiểm không sửa quá chặt.
- Không bắt buộc mọi ca đọc thêm hoặc ép nhãn theo checklist này. Final semantic do model; unresolved giữ thiếu căn cứ. Bộ này đã biết outcome, không holdout; không kết luận quality/F1 từ số selects hoặc changed labels. Giữ gold/expected labels ngoài model payload.

Không tự mở full290 sau 7 queries; gửi artifact để source-grounded review. Nếu binding đổi trước run, dừng và Codex prepare namespace mới; không chạy command prepare nhằm cập nhật seal cho namespace cũ.
