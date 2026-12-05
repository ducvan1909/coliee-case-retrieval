# CM4: đo và sửa progress_guard — 26/11/2026

## Kết quả đã xác minh

Run gốc ghi **832 lượt guard**, cộng **10.718.896,065 ms = 2 giờ 58 phút 38,896 giây**; progress trace riêng chiếm **454.634.642 byte**. Đây là tổng thời gian host trong trace, không phải GPU latency. Trước sửa, phần lớn guard nằm trong unmeasured; không thể tách hồi tố thời gian copy/serialize chỉ từ trace cũ.

Đã sửa host, chưa gọi inference/deploy. Replay read-only **3.451 event** có guard cache khớp full reducer tại mọi event; **832/832 boundary** khớp cả stop, reason, no_progress, cycles, screened_query_bytes và warning với trace thật. Final RunState (gồm prediction, usage) và toàn bộ search_queries khớp result gốc, giữ 14 B prediction.

## Điểm nghẽn và thay đổi

`StateView.__getattr__` trả deepcopy mỗi collection. `substantive()` cũ truy cập `state.catalog` ở cả điều kiện membership và lấy record trong loop delivered/assessment: mỗi ref làm copy cả catalog. Đây là chi phí được đo lại trên cùng snapshot state thật, không suy đoán từ tên hàm.

- `live.py`: bind mỗi collection một lần ở fallback; đường runtime dùng projection đã tích lũy. Tách timing state/context, progress, query/conclusion, trace; giữ logic guard union bytes, dedup assessment và cycle fingerprint.
- `runtime_snapshot.py`: tích lũy fetched/delivered intervals từ durable result/received receipt; cache summary assessment, invalidation khi ref/assessment thay đổi, reset cùng runtime rebuild. Không tính preview/admission chưa nhận là delivery, không lộ mutable source/catalog.
- `query_review.py`: bind assessments/active/pending một lần cho progress; trace chỉ copy query thay đổi, so cả reason/refs/conclusion theo giá trị, có epoch reset khi rebuild. Query API đầy đủ vẫn giữ nguyên.
- `uncapped_probe/runner.py`: giữ nội dung trace và thứ tự write/flush/console, thêm timing riêng `trace_serialize`, `trace_write`, `trace_console`. Đây là file ngoài ba file chính, cần để tách chi phí IO đúng yêu cầu.

Trace thường xuyên là `query_review_kind=delta` với query thay đổi và bộ đếm. Snapshot đầy đủ tại startup/resume, mỗi 64 lượt guard và cuối run. Dùng `removed_query_ids` khi query bị loại. Mỗi dòng giữ ledger_seq, previous_ledger_seq, prefix SHA-256, request_id, action_id và current source_refs; query chứa conclusion/evidence refs gốc. Ledger, admission và manifests vẫn giữ toàn bộ evidence gốc. Nếu trace write thất bại, cache/cursor chưa được publish nên không nuốt mất delta.

## Benchmark cùng state đầu, giữa, cuối run

| Snapshot | Catalog | Copy catalog cũ/mới | Guard cũ (median) | Guard mới (median) | Rebuild assessment + copy |
|---|---:|---:|---:|---:|---:|
| early / seq345 | 81 | 287 / 0 | 252.87 ms | 29.62 ms | 1.03 ms |
| middle / seq1725 | 385 | 1423 / 0 | 10218.85 ms | 46.36 ms | 6.53 ms |
| late / seq3447 | 654 | 2589 / 0 | 27425.48 ms | 59.31 ms | 11.43 ms |

Đầu = boundary đầu tại 10% event (seq345); giữa seq1725; cuối seq3447. Mẫu đầu seq17 (3 catalog records) cũng được giữ riêng ở `startup_benchmarks.json`: tổng chỉ khoảng vài chục ms, dominated bởi deepcopy context và dao động máy, không có bằng chứng tăng tốc đáng kể ở startup rất nhỏ. Không chọn mẫu đó để hứa hệ số tăng tốc chung.

Baseline có 5 lần ở đầu, 2 lần ở giữa/cuối; bản mới 5 lần mỗi snapshot. Giữ từng sample thay vì chỉ báo median. So cùng frozen RunState/context/query index; thời gian replay/load pickle không tính trong từng sample. Trace benchmark tính serialize cả JSON file và JSON console nhưng không tính thời gian terminal hiển thị; hai bên áp cùng quy tắc. Bản mới đo delta với một query bị invalidation, không chỉ delta rỗng.

Guard mới trong bảng dùng cache assessment đã dựng; cột cuối đo riêng chi phí rebuild khi có thay đổi. Checkpoint full projection + serialize được đo riêng ở summary. Chi phí duy trì fetched/delivered cache đã chuyển sang apply event, được đo riêng **27.100 ms trên toàn 3.451 event trong phép replay này**. Differential kiểm cache ở mọi event làm cache materialize sớm hơn loop thật; không cộng các số này thành thời gian end-to-end dự đoán.

### Tách pha (median, ms)

| Pha | Đầu cũ → mới | Giữa cũ → mới | Cuối cũ → mới |
|---|---:|---:|---:|
| Lấy/copy state và context | 27.496 → 27.284 | 54.144 → 38.278 | 156.578 → 50.696 |
| Getter/copy collections | 214.661 → 0.014 | 9764.501 → 0.077 | 26132.736 → 0.020 |
| Tính progress, trừ getter copy | 5.113 → 1.041 | 355.274 → 3.308 | 1060.029 → 4.531 |
| Dựng query/kết luận | 2.252 → 0.499 | 17.503 → 0.928 | 35.565 → 1.224 |
| Serialize trace | 2.406 → 0.268 | 22.793 → 0.374 | 33.593 → 0.416 |
| Ghi file/flush | 0.373 → 0.404 | 1.124 → 0.398 | 3.587 → 0.418 |

Pha getter/copy là phần nằm bên trong progress, không được cộng hai lần. Context còn được deepcopy để giữ isolation; bản sửa này không loại bỏ mọi chi phí context/ledger/compile. Instrumentation trên đường live thật có `guard_state_copy`, `guard_progress_compute` (gồm lấy/rebuild projection), `guard_query_projection` (gồm usage), `guard_trace_emit` với serialize/write/console lồng bên trong. `timing_phase_smoke.json` xác minh các timer xuất hiện bằng Trace ghi file thật trong fixture local.

## Replay, resume và các khác biệt có chủ ý

1. [full_event_differential.json](full_event_differential.json): guard cache khớp baseline substantive ở 3.451 event, baseline/new guard khớp tại 832 native + 2 bootstrap boundaries, snapshot/delta dựng lại đúng query/conclusion.
2. [historical_guard_parity.json](historical_guard_parity.json): đối chiếu riêng 832 outcome với progress_guard rows trong trace thật, không chỉ so hai implementation cùng giả định. Không có mismatch.
3. [resume_replay_validation.json](resume_replay_validation.json): gọi chính `_prime_guard` trên original stream, khớp uninterrupted tại 832 native + 2 bootstrap boundaries; không thiếu hoặc đếm lặp observation.
4. Unit tests kiểm external append/suffix, invalidation/rebuild, alias isolation, cache pending/assessment, nhận/chưa nhận receipt, trace reason/ref edits và retry sau lỗi trace write.

Resume cũ có hai sai lệch được sửa có chủ ý: bỏ qua `cm_auto_query_view/cm_auto_candidate_view`; và coi các host-only import ở lần prepare kế tiếp là guard observation mới. Mới giữ nguyên hai bootstrap import trước request đầu; sau đó chỉ quan sát ở native action/repair boundary giống online. Terminal action không sinh thêm guard. Điều này giữ outcome online lịch sử, đồng thời sửa replay resume cũ; không tuyên bố legacy resume cũ luôn byte-parity.

## Kiểm thử

- Bộ unit/regression cuối: **50/50 PASS**; gồm live, runtime_snapshot, query_review_acceptance và 7 ca mới progress_guard_performance. Log `[unit_final.log](unit_final.log)`.
- Review độc lập tester_advanced: 21-event synthetic cache, 9 bước trace reconstruction, bound getter trên 50 candidate, bootstrap seq1–5 và auto-view repair đều PASS.
- Integration cm4_review_replay trên code cuối dùng scripted local controller: **4/4 PASS**, 400,130 giây. Gồm prepare/import, native select/not_select → next permit, idempotent/crash resume và unknown-no-resend/evaluator guard. Log [smoke_final.log](smoke_final.log). Tổng nghiệm thu **54/54 PASS**, không có provider requests.

Đợt integration chạy lúc code còn thay đổi đã có 3 lỗi binding drift (31 tests tổng, 28 PASS/3 error), không coi là PASS. Phải dùng kết quả chạy lại trên code cuối; không bỏ qua hay đổi binding để làm test qua.

## Tái hiện

Từ repo root, dùng `.venv/Scripts/python.exe`:

```powershell
.venv/Scripts/python.exe -u pipeline_v2/reviews/cm4_progress_guard_20261126/benchmark_guard.py prepare
.venv/Scripts/python.exe -u pipeline_v2/reviews/cm4_progress_guard_20261126/benchmark_guard.py baseline --repeats 2
.venv/Scripts/python.exe -u pipeline_v2/reviews/cm4_progress_guard_20261126/benchmark_guard.py optimized --repeats 5
.venv/Scripts/python.exe -u pipeline_v2/reviews/cm4_progress_guard_20261126/benchmark_guard.py differential
.venv/Scripts/python.exe -u pipeline_v2/reviews/cm4_progress_guard_20261126/replay_resume.py
```

`baseline_source/` giữ bytes ba file trước sửa để tái lập oracle, không lấy HEAD vì checkout đã có dirty changes trước tác vụ. `CURRENT_CHANGE.patch` là diff riêng ba file đợt này so snapshot đó. Pickle chỉ là artifact local do script này tạo; nguồn chuẩn vẫn ledger gốc read-only. Benchmark không chạy Engine action dispatch/compile/model.

## Giới hạn và cách chạy tiếp

Đã chứng minh giảm thời gian guard offline trên ba snapshot, không suy ra run mới sẽ rút đúng gần ba giờ hoặc chất lượng model sẽ tốt hơn. Chưa có inference mới, không đổi model/chunk/reranker/prompt/decision policy. Run và bộ chẩn đoán cũ giữ nguyên.

Source/code binding thay đổi do sửa host: lần chạy model tiếp theo cần **prepare namespace mới** bằng code hiện tại. Không sửa hash/binding hoặc resume namespace đã seal của run cũ để lách guard. Worker API không đổi; không cần deploy worker chỉ vì các sửa này. Codex chưa deploy/inference/commit/push.
