# P3 runtime — 27/11/2026

> **AG phát hiện blocker sau checkpoint này:** finite controller Budget chưa được cưỡng chế trên native admission loop. Kết quả49tests/20first-payloadpreflight bên dưới không chứng minh hard caps. Nhận định bảo vệ budget trước đó được rút lại; xem [bản sửa và kiểm run thật với transport giả](../cm4_citation_p3_budgetfix_20261127/REPORT.md). Giữ namespace/snapshots cũ làm lịch sử, không paid run từ binding cũ.

Đã nối hai arm vào toàn pipeline native trong snapshot riêng. Đây là **pilot chẩn đoán với giới hạn P2 đã biết**; P2 vẫn `NOT_PASSED_CLOSED`, không mở lại vòng sửa prompt/context/judge. Codex chỉ triển khai, kiểm local và prepare, không inference/deploy.

## Thay đổi

- `execution.py` stage từ draft-v2 đã seal; giữ cohort, corpus, baseline Python bytes. Arm baseline chạy `legacy_identity_v1/citation_v1`; treatment chạy `citation_v1/citation_v2`. Hai bên dùng cùng retrieval/reranker/model và chính sách budget. Treatment là native optional reads, không replay packet sáu cặp của lần thử cuối.
- `native_adapter.py`/`worker.py` chạy subprocess `-I -B`, import từ đúng snapshot, kiểm hash và cấm bytecode/module không pin. JSON config và tokenizer local được khóa chung tại lúc stage; các dependency này không được giả là đã khóa trong snapshot Python lịch sử.
- Baseline có 145 Python files, treatment 150. Trong phần giao nhau chỉ `passage_review.py` khác bytes; treatment thêm 5 file của package lần thử cuối nhưng worker dùng `Engine` native, không `AutomaticEvidenceReplayEngine`, không bật fixed packet/automatic hooks. Giữ bảng diff/hashes trong validation; không tuyên bố đây là causal ablation chỉ đổi một dòng prompt.
- Budget controller/embedding/reranker hữu hạn. Host reserve toàn bộ mức tối đa của một job trước admission, dùng chung cho cả hai arm và mọi query. Reservation giữ nguyên cả khi complete/lỗi/unknown; không tự hoàn phần chưa dùng. Giới hạn này bảo thủ và có thể dừng trước khi tiêu hết ngân sách thực.
- Admission, attempt, raw native result, normalized result và logs riêng, có seal. Host crash không bỏ khóa đang do child giữ. Completed job được bỏ qua; unknown/active action/in-flight không resend. Chỉ explicit recovery sau inspect mới tiếp tục checkpoint an toàn trên cùng native ledger và cùng admission.
- Chi phí thiếu giữ `null`; phần đã biết từ controller/embedding/reranker vẫn cộng và giữ riêng với số job chưa rõ tổng. `latency_ms` cộng controller provider latency, embedding client RPC và reranker client elapsed; đây không phải wall time toàn run hay số đo GPU thuần. Components giữ thông số riêng để truy ngược.
- Evaluator chỉ mở gold offline. Toàn cohort vẫn ở mẫu số, job thiếu không trở thành model negative. Native budget/partial/failure không được mark complete. Chỉ kết thúc native với `stop_reason=complete` mới đủ điều kiện final metrics; coverage/survey uncertainty được giữ. Pilot không cho superiority claim hay coi diagnostic approval là P2 PASS.

## Namespace

Namespace chốt: `cache/cm4-citation-p3-runtime-preflight-20261127`. Draft-v1/v2 cũ và snapshot baseline giữ nguyên. Namespace dev `cache/cm4-citation-p3-runtime-dev-preflight-20261127` giữ để truy vết vòng tích hợp, không dùng chạy model vì infrastructure binding đã cũ.

10 query/20 jobs vẫn là đề xuất từ draft-v2, universe 7.708 cases, không clean holdout. Preflight config chỉ có 1 controller request/job để kiểm dựng payload, **không phải ngân sách chạy toàn pipeline**. Mọi confirmation vẫn false, `allow_provider_execution=false`, `execution_ready=false`. Chạy thật cần config budget đã chốt và namespace mới; không sửa flag hay manifest đã seal.

## Kiểm tra và giới hạn

[Validation thực](preflight_validation.json) ghi token của 20 first payloads, schema, nguồn/hash/UTF-8 offsets, đúng snapshot từng module, budget trong native ledger, 0 provider và hashes lịch sử. [Log tests](local_tests.log) ghi các kiểm thử local bản cuối. Đây không kiểm toàn bộ later payload/schema branches hoặc execution provider thực.

**49/49 local tests PASS** trên bản chốt: 31 tests cũ và 18 tests bổ sung cho native staging/lifecycle/isolation, budgets, orphan worker, unknown telemetry, recovery và diagnostic evaluator.

**20/20 first native payloads PASS**, input **3.523–4.289 token** dưới cap8.500. Kiểm20source rows/hash/UTF-8 spans, schema và snapshot imports, budget trong native ledger; controller/embedding/reranker đều0requests. 700historicalfiles và hai P3drafts giữ integrity. Run gate thực bị chặn trước admission như dự kiến. Đây chưa kiểm later decision payloads/output bằng model thật.

Reviewer độc lập đã chạy 43 tests ở checkpoint trước, phát hiện lỗi active-action recovery và mất phần known cost khi downgrade unknown; Main sửa và thêm hồi quy. Implementer kiểm khóa worker và hai native preflight đầu. Reviewer hết quota trước nghiệm thu bản cuối; Main kiểm bản cuối, không tuyên bố final independent review PASS.

Chưa có model result P3, retrieval quality, F1, decoder compatibility trên các đường mới hay tốc độ toàn run. Phần code/local preparation có thể chốt; P3 thực nghiệm cần AG chạy và audit kết quả. [Lệnh và gate](AG_RUN.md).
