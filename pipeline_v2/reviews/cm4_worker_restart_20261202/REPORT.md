# Worker restart sau gián đoạn

Ngày: 02/12/2026. Trạng thái: **đã triển khai và nghiệm thu local**, chưa deploy/inference; chưa kiểm preemption thật trên cloud.

## Kết quả

Worker thay thế của **cùng Modal input/call** có đường xác minh quyền tiếp tục, restore checkpoint của chính run, phục hồi controller request đang dở bằng kết quả/call ID đã lưu, rồi tiếp tục worker. Không seed lại request13, không khởi tạo cache/helper allowance rỗng, không reset ngân sách hoặc nạp lại toàn án cho model chỉ để khôi phục.

Bản sửa áp dụng cho fresh-case, hai arm survey A/B và survey-B-resume **được khởi tạo bằng bundle/code mới**. Submit mới dùng lại run ID vẫn bị chặn. Old sealed bundle982e/gen412 không tự được chuyển sang giao thức này.

## Mục tiêu được giao

Người dùng yêu cầu sửa để restart worker bị ngắt có thể tiếp tục công việc. Phạm vi là runtime restart cho run được khởi tạo bằng code mới, giữ checkpoint/ledger/cache/budget và ngăn chạy trùng. Không tạo adapter riêng để cứu một checkpoint gen412, không sửa sealed bundle982e… hoặc tự mở inference.

## Hành vi cần đạt

| Tình huống | Hành vi |
|---|---|
| Modal thay CPU worker, cùng input/call hợp lệ | Xác minh worker cũ đã kết thúc, nhận quyền tiếp tục và restore đúng checkpoint của run |
| Submit mới dùng lại run ID | Từ chối; run ID giống không phải quyền chạy tiếp |
| Đã có response provider được lưu | Dùng lại response, giữ validation model/schema/finish reason; không gọi model lại |
| Đã có provider call ID, response chưa nhận | Poll cùng call, không spawn bản sao |
| Đã có ledger receipt/action pending | Chạy phần pending từ state đã lưu, không seed lại toàn án hoặc request13 |
| Helper waves/cache đã lưu | Restore paid results và allowance/journals hiện tại; không khởi tạo quota/cache rỗng |
| Result terminal đã durable | Trả saved result; không model, không xả nhầm owner của run khác |
| Ngắt khi đang publish metadata cuối | Chỉ phục hồi prefix sealed hợp lệ; bảo toàn orphan cuối để điều tra, không bỏ qua sealed corruption |
| Attempt có nhưng không có call ID/result | Giữ unknown và reservation, không tự resend |

## Giới hạn kỹ thuật cần giữ rõ

Modal public `.spawn()` hiện không có idempotency key do caller cấp. Có khoảng giữa provider nhận request và host lưu call ID; crash đúng khoảng này không cho phép chứng minh RPC chưa xảy ra bằng việc thiếu ID. Code mới không được hứa restart tự động mọi trường hợp hoặc dùng payload hash như server dedup.

Metadata đã xác nhận run B cũ bị preemption; [hậu kiểm sự cố](../cm4_sbr2_incident_20261201/REPORT.md). Run cũ dùng bundle/claim chưa có giao thức restart mới và effect82 đang unknown: không tự sửa binding/claim của run cũ thành run được code mới tạo.

## Vận hành sau khi áp dụng code mới

Bundle chứa worker và CPU deployment phải cùng phiên bản đã kiểm. Chỉ redeploy CPU trong khi tiếp tục dùng bundle cũ không thêm được khả năng restart vào worker đã seal.

Với input khởi tạo bằng phiên bản mới, Modal có thể reschedule **chính input đó**; worker thay thế đi qua nhánh restart, còn local collector tiếp tục quan sát cùng saved call ID. Không cần submit một fresh run khác để tiếp tục phần đã lưu. Submit mới có input/call ID khác vẫn bị chặn khi đụng cùng run/grant.

Task này chỉ sửa code và kiểm local. Chưa deploy CPU, seal campaign/bundle mới hoặc gọi inference. Các launch configs hiện hành đóng phạm vi campaign/run IDs; muốn áp dụng cho một run mới phải chuẩn bị namespace/contract hợp lệ, không reset grants cũ để chạy lại.

## Nghiệm thu

Implementer triển khai production/runtime và 16 tests mới. Reviewer `tester_advanced` kiểm độc lập read-only, chạy tests/in-memory repro, kết luận không thấy P1 còn lại trong phạm vi future same-input restart. Main thêm hai edge tests, chạy bộ hồi quy cuối và hai integration scripts có thể tái hiện.

| Kiểm tra | Kết quả và giới hạn |
|---|---|
| [Validation cuối](validation.json), [log](validation.log) | **97 tests, 0 failure/error, 1 historical class skip**, 139,898 giây, 0 socket connect attempts; 17 file solver khớp hash validation trước sửa runtime |
| [Real Engine/tokenizer](independent_engine_check.json), [script](independent_engine_check.py) | 6 cases PASS: returned raw, known-call pending, missing ID, invalid policy, length, runtime mismatch. Giữ usage; invalid/incomplete output không tạo action; duplicate recovery no-op. Synthetic source A, không phải đánh giá pháp lý/gen412 |
| [Real worker restore](independent_worker_check.json), [script](independent_worker_check.py) | PASS: nguồn053591 thật, real Engine/tokenizer/cache wiring; fixture controller/helper receipts. Sau cắt checkpoint, xóa disposable scratch và restore đúng absolute path: giữ1request/1action, helperphysical1, knowninput3/reserved3, originalhelperbaseline0. Known floor fixture3677in/20out giữ nguyên; không submit helper lần hai. Không phải live inference hoặc bằng chứng chất lượng pháp lý |
| Review độc lập | 16 new tests PASS/33,103s/network0; realEngine6cases PASS; hai ephemeral parent lifecycle cases terminate→wait và timeout→kill→wait PASS. Không dùng subprocess fake như bằng chứng cloud đã PASS |
| Metadata publication | Bảo toàn một trailing JSON chưa seal trước khi dùng prefix sealed; từ chối sealed corruption/gap/seal-only/foreign binding; chống symlink/escape; ngắt lần hai sau forensic commit vẫn giữ proof gốc và restore được |

Lệnh Main đã chạy bằng `.venv/Scripts/python.exe`:

```powershell
.\.venv\Scripts\python.exe pipeline_v2/reviews/cm4_worker_restart_20261202/validate.py
.\.venv\Scripts\python.exe pipeline_v2/reviews/cm4_worker_restart_20261202/independent_engine_check.py
.\.venv\Scripts\python.exe pipeline_v2/reviews/cm4_worker_restart_20261202/independent_worker_check.py
```

### Fixture lịch sử và các lần kiểm trước

[Validation đầu](validation-initial.json), [log đầu](validation-initial.log): 96tests/0failure/1error, 148,119 giây, 0 network; lỗi duy nhất là old-cache fixture gắn `cache/gw3` với phiên bản solver cũ. [Hash proof](legacy-fixture-drift.json) cho thấy source_gate/survey_policy khác legacy pins nhưng khớp validation của bản survey đã duyệt trước task này. Main chỉ thêm skip ở test setup khi đúng `Legacy compute code differs`; production `verify_legacy_bindings` vẫn từ chối, không sửa manifest/cache lịch sử. Các lỗi binding khác vẫn FAIL. Skip này **không chứng minh old-cache compatibility**.

Implementer cũng báo lần kiểm ban đầu14tests có2errors do đang sửa source trong lúc fixture đo code hash; sau freeze, 33tests hồi quy PASS105,208s. Không có model/provider call trong các kiểm local này. Các số request/token trong fixtures là dữ liệu kiểm thử, không phải chi phí model phát sinh thật.

## File triển khai

| File/module | Thay đổi |
|---|---|
| `experiments/cm4_modal_runtime/worker_restart.py` mới | Atomic grant identity, chuỗi takeover bất biến dựa trên TaskGetInfo terminal proof; baseline gốc; recover exact admitted prompt/schema/caps và same-call/raw response |
| `deployments/modal_cm4_runtime/restart_service.py` mới | Dùng chung fresh/A-B/B-resume: restore đúng root, xác minh spec/ready gate, trả saved terminal và checkpoint result trước owner release |
| `fresh_case_service.py`, `survey_b_resume_service.py`, `survey_ab.py` | Claim có invocation identity, chặn new submit/legacy adoption; terminal marker có binding và release lặp an toàn, không pop owner mới |
| `runtime.py`, `worker.py` | Restart flag; restore baseline/cache thay seed lại; recover trước prepare; giữ logs riêng; terminal result durable; terminate/wait subprocess khi parent bị ngắt |
| `cache_bridge.py` | `install(resuming=True)` chỉ nối adapter/cache, không tạo evidence hoặc reset allowance |
| `delta_checkpoints.py` | Quarantine trailing unsealed metadata có provenance, giữ strict default và sealed prefix |
| `app.py` | Delta interruption diagnostics riêng ngoài correctness checkpoint, tránh ValueError do thiếu changes và tránh snapshot một cut thiếu manifests |
| `tests/test_worker_restart.py`, `test_worker_restart_edges.py` | 18 restart/edge tests; bootstrap, terminal, namespace, same-call và unknown guards |

Không đổi model/reranker, prompt, chunk, survey ranking/boundaries, phases A→B, source hash/offset/refs hoặc token caps. Không thay `nonpreemptible`, RAM/CPU, timeout hay retry policy. Không inference/deploy/submit hoặc sửa owner/grants trên cloud trong task triển khai này.

## Những gì vẫn chưa tự động tiếp tục được

- Attempt có nhưng thiếu call ID/result, hoặc nhiều attempts cùng payload không phân biệt được: giữ unknown/reservation, không auto resend. Public Modal spawn không có caller idempotency key để cam kết exactly-once qua mọi điểm crash.
- Active action đã bắt đầu mà chưa có kết quả đã xác minh: không tự chạy lại một side effect chưa rõ. Checkpoint sealed hỏng hoặc thiếu seal theo kiểu không chứng minh được cũng không bị bỏ qua.
- Chưa có bài thử preemption thật trên cloud cho code mới. Cần bundle/CPU deployment đồng bộ và namespace/contract hợp lệ trước một live run; old bundle và saved call B cũ không tự tương thích.
