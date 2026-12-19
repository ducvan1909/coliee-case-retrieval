# R3.1.2 · Observation reconstruction offline

Nghiệm thu phần nền trên fixture/mock. Chưa xác nhận dựng được đầu vào Review B2 thật, chưa đạt gate chạy R3.2. R3.1.1 đã commit/push riêng tại `fdf67e3f9bd9656709624e1a48bc9ee2cc1a7584`; mốc này tiếp tục từ commit đó. Hướng dẫn follow-up và mục6.6 đọc từ main `7dc9bd9`, không merge main hoặc nhánh Review Quality. Kiểm ngày 19/12/2026 09:42 giờ Việt Nam.

## Thay đổi

Module mới `pipeline_v2/experiments/cm4_r31_observation/`, CLI `inspect`. Kiểm inventory raw bytes, R31 bundle/receipt/winner/alias/result lock; original source-bound-v5 decision/action/history prefix, scope/session, raw source hash/span, M3 reference export và ordered branch producer capture. Dùng `source_gate.query_text`, `search_need_id`, `DualSearch._prepare_branches` và `finish`; so toàn prepared chứ không chỉ tổng hit. BASELINE kiểm trước CONTEXT từng scope; query gửi reranker CONTEXT có thể khác, retrieval action/query/documents/passage mapping/history prefix phải giữ nguyên.

Thiếu producer xuất MISSING.csv theo ref/candidate/source/span/lớp; BASELINE thiếu thì chặn CONTEXT. Dữ liệu mâu thuẫn INVALID và không xuất observation. Không suy open_ref từ text/hit_ref/rank, không tạo quyền đọc, passage_session, admission hoặc Review receipt. Classification chỉ `REPLAYED_CAPTURED_INPUTS_ONLY`, `review_ready=false` luôn giữ.

## Kiểm đã thực thi

- Tester độc lập cuối **13/13 PASS**, 3.311s; implementer chạy riêng cùng bộ **13/13 PASS**, 3.335s. Logs và hashes tại [VALIDATION](VALIDATION.json).
- Hồi quy DualSearch/shortlist policy/evidence/merged evaluator **34/34 PASS**, 0.509s. R3.1.1 trước đó đã đạt bộ độc lập24/24 và regression34/34; reader/parser/runtime giữ nguyên từ commit R3.1.1 nên không chạy lặp bộ đó.
- Main rehearsal subprocess CLI: một scope/ba arms, hai receipt rerank mock và một alias, tạo đủ hai observation BASELINE/CONTEXT; giữ ordered refs, hai branch origins trên từng passage, nguồn bất biến. Tester chạy lại rehearsal độc lập. Prefix CONTEXT phân kỳ, alias sai lineage bị từ chối; thiếu BASELINE thì CONTEXT không được replay.
- Test âm kiểm source hash/offset, scope/prefix/session, thứ tự documents, mất branch/origins, M3 selector thiếu/không hỗ trợ, supplied session stale/ref ngoài phiên và nested source root trước loader. Fixture missing51scopes báo đủ102variants/1.020rows, không cấp grant hoặc báo ReviewREADY. Xem tên ca cụ thể trong log cuối; kết quả synthetic không phải đo lịch sử.

```powershell
& "<repo-venv>/Scripts/python.exe" -X utf8 -B -m unittest pipeline_v2.experiments.cm4_r31_observation.tests.test_missing_capture pipeline_v2.experiments.cm4_r31_observation.tests.test_history_lineage pipeline_v2.experiments.cm4_r31_observation.tests.test_replay_packet -v
& "<repo-venv>/Scripts/python.exe" -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_1_2.rehearsal
```

## Equivalence và giới hạn

Chỉ chứng minh replay cơ học khớp finish trên capture synthetic và baseline algorithms không đổi; không mở DB, đo thật, corpus, B2 thật hoặc chạy retrieval/rerank/inference mới. Không coi các con số 510/473/457 lịch sử là phép đo mới của R3.1.2. Chi phí/request/provider thực mới bằng0 do không gọi, không phải kết luận tiết kiệm production; thời gian test là CPU/wall local và không có usage inference mới.

Capture cần được AG xuất đúng nguồn, giữ lineage và inventory; hash tự khai báo không chứng minh nguồn có thẩm quyền. Hiện hỗ trợ decision đơn cm4-source-bound-v5 với query-source policy v3, original successful assessment history và M3 selector đơn/exact span có validator. Group/frozen-query regeneration/kiểu ref composite hoặc policy khác chưa có validator sẽ thiếu ở đúng lớp, không fallback hoặc hợp thức hóa. Kiểm cấu trúc không tái kiểm embedding tokenizer cap, current survey closure, quyền open_source/navigation hiện tại, current received evidence, passage_session runtime, post-fit bytes hoặc Review receipt. Không xác nhận state/prefix chung của toàn chuỗi51search query; việc đó cần capture/validator state riêng.

Không reuse verdict hoặc usage Review lịch sử, không sửa DualSearch/Engine/source_gate, B2 harness, model/chunk/reranker, production/campaign/pins. Chưa tích hợp Q3, chưa mở R3.2.

Bàn giao [CLI và thu thập input](AG_HANDOFF.md), [producer audit / layer matrix](PRODUCER_AUDIT.md), [output contract / bốn mức đếm](OUTPUT_CONTRACT.md), [schema manifest](INSPECT.schema.json), [schema capture](CAPTURE.schema.json), [đề xuất trạng thái chung](COMMON_INITIAL_STATE.md). Dừng sau R3.1.2.
