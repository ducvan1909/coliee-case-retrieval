# Gói fresh query case 053591 với context mới — 05/12/2026

Đã chuẩn bị một namespace mới cho AG chạy từ **survey → dual retrieval/review → kết quả cuối**. Không resume run cũ, không import survey/decisions/checkpoint hoặc paid cache cũ. Codex chỉ chuẩn bị và kiểm local; chưa deploy hoặc gọi inference. Lệnh và toàn bộ yêu cầu monitoring nằm trong [AG_RUN.md](AG_RUN.md).

## Scope được khóa

| Mục | Giá trị |
|---|---|
| Run | `cpu-qwen38-053591-paired-20261205-01` |
| Query case | `053591.txt` |
| Tài khoản / environment | `ducvan122006/main` |
| Spec mới | `cm4-configured-fresh-v3` |
| Context policy | `paired_source_v1` + `writer_source_v1` |
| Model | Qwen3.8-27B-FP8, exact revision/runtime/tokenizer từ frozen configuration/G1 |
| Retrieval | Dual source + accepted retrieval_query, attribution; rerank source nguyên văn |
| Shortlist | Pool 50; giữ top 10 passages hiện hành |
| Survey | Priority hiện hành, multi-span, sentence boundaries, model-controlled closure |
| Caps | 1.109 controller; 46 embedding / 522.720 input token; 24 reranker / 149.684.224 reserved token |
| Prompt caps | 8.500 input / 1.024 output token |
| Deploy | Chỉ CPU app; reuse controller/embedding/reranker đã pin và bind actual IDs trước submit |
| Loop guard | Runtime vẫn `warn`, cycle threshold 3 / no-progress threshold 6 |
| Giám sát AG | Cảnh báo sớm 2/5; tại threshold 3/6 kiểm thêm hai lượt để xác nhận lặp vô ích rồi dừng exact run |

Các thay đổi triển khai là phần 1, 2, 3, 4, 6; **không làm phần 5** về runtime tự gác/chuyển/kết luận candidate case. `paired_source_v1` là policy giữ context hai phía, không có nghĩa đây là thí nghiệm E1/E2 matched-pair.

## Dữ liệu được tái dùng

Base archive 12.428.840.960 byte đã có verified upload receipt trên cùng account, SHA-256 `902294f4371a0f3c82b12e010992056fe1702ba1743c1af0fa3780dba93fe1a6`. Gói dùng archive-reference tới source bundle `de64eae3bb02e06dac9b6b58`, upload manifest/base-manifest/overlay/reference và launch mới; không upload lại archive lớn. Exact manifest và số byte mới ở [PREPARATION.json](PREPARATION.json), [DRY_RUN.json](DRY_RUN.json).

Manifest mới: `7f705375360e7e5683b6ff7cba1748832bb260c4f0df9826281cef2349dcc8ae`. Upload **36.130.487 byte**, chưa gồm launch nhỏ được tạo khi AG bind actual targets.

AG đọc lại remote origin manifest/base manifest và archive size. Worker extract/verify full inventory và overlay hashes trước provider; kiểm size ở wrapper không được gọi là hash lại toàn tar remote. Qdrant snapshot được tái dùng khi verified; nếu thiếu thì vẫn phải restore/verify từ archive. Không tái dựng embeddings hoặc corpus chỉ vì chạy query case lại từ survey.

## Owner và chống gửi trùng

Codex chưa kiểm live owner trong lượt này. Trong lúc chuẩn bị, hồ sơ bàn giao được cập nhật: retirement đã có receipt `FULLCASE_INTERRUPTED_OWNER_RELEASED`, và diagnostic đã chạy; xem [nghiệm thu riêng](../cm4_need_diagnostic_acceptance_20261205/REPORT.md). Receipt lịch sử không chứng minh owner hiện tại vẫn rảnh. Wrapper mới đọc lại owner, không chạy retirement/diagnostic, không clear owner/grants và không mang retained owner từ run cũ. Nếu owner đang bị workload khác giữ, lệnh execute dừng trước deployment hoặc execution journal/admission.

Fresh run có gates namespace/fence/state trước deploy/upload/submit; claim một lần, lưu saved CPU call ID, không resend khi admission outcome unknown. Có saved call thì `--submit-only` chỉ báo call đã lưu; collection/monitoring dùng frozen binding và saved call khi source/config local đã thay đổi, không tự deploy/resubmit. Gói không được chạy song song với operator khác. Kiểm owner và namespace là recheck, không được mô tả như transaction atomic xuyên suốt các bước Modal.

## Theo dõi và dừng

- `--submit-only` trả sau khi submit, không block chờ toàn bộ inference.
- `--trace-only` đọc sealed checkpoint/event trace để kiểm canonical need–candidate, evidence/ref/spans, warning, status/usage. Không fetch call graph/logs, không tự dừng.
- `--monitor-once` backfill full available logs gắn exact CPU, graph descendants và source-bound checkpoint submissions; giữ provenance/hash và raw event tails/manifests. Nó có thể chậm khi nhiều calls nên AG phải tiếp tục đọc trace nhanh trong lúc tải logs.
- App/container-only startup/system logs cần app log capture riêng theo time range; command cụ thể trong AG_RUN. Không lấy một dòng cuối hoặc mặc định 100 entries làm full-log coverage.
- `--stop --reason ...` xác minh saved admission/fence rồi cancel đúng CPU, dù graph lỗi/vắng; chỉ cancel child có bằng chứng là descendants của saved root. Không hủy ancestor/sibling/app/container-wide workloads và không nhả owner.
- Best-effort call graph không chứng minh đã thấy mọi child. Stop luôn giữ `unknown_children_possible`, yêu cầu đối soát cùng child calls/raw/usage; cancellation không chứng minh billing bằng 0 hoặc run complete.

Monitor không quyết định citation hay điều khiển chuyển candidate case. AG phải kiểm bằng chứng lặp theo [CM4_AG_MONITORING.md](../../docs/CM4_AG_MONITORING.md), dừng đúng run và giữ toàn bộ chi phí lỗi/cancel/retry/unknown.

## Kiểm local và review

[VALIDATION.json](VALIDATION.json) khóa source/artifact pins, kết quả test và dry-run; [READY.json](READY.json) là local handoff acceptance, không khẳng định remote owner idle hoặc inference đã chạy.

Actual `runtime.run_native` → isolated real worker prepare dùng manifest của chính gói này, cấm network/provider lookup. Proof ở [ACTUAL_NATIVE_PREFLIGHT.json](ACTUAL_NATIVE_PREFLIGHT.json), kiểm Engine/InputPolicy v3, writer + paired policies, finite budgets, fresh state và input fit; không dùng fixture giả worker thay cho đường coordinator thật.

Kết quả actual prepare: **5.462 input token, 0 provider call**, qua coordinator → isolated worker thật trong khoảng **46,60 giây**. Đây là thời gian kiểm local, không phải dự báo latency hay chi phí Modal.

Scoped regression và fault injection ở [FINAL_TESTS.log](FINAL_TESTS.log). Kiểm owner/fence trước mutation, archive proof mismatch, unknown admission, saved-call route, graph ancestry, exact root stop khi graph lỗi, trace-only không đợi log lookup và các configured coordinator/operator gates hiện hành. [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json) là Main ghi lại báo cáo tester_advanced và source hashes được reviewer chấp nhận; independent probes dùng DeltaCheckpoints thật, kiểm SQL tails, source binding, orphan seal và đóng SQLite handles trên Windows.

Các lỗi phát hiện trước freeze đã sửa: graph thiếu từng chặn cancel CPU; seal không có JSON bị bỏ qua; SQLite context manager không đóng handle; context revision bị gắn nhầm nhãn source revision. Các probe này kiểm cơ chế giám sát, không chứng minh model hết lặp.

Không sửa production runtime trong lượt chuẩn bị gói này; source mới là code hiện hành đã triển khai local trước đó. Historical sealed packages/reports/grants giữ nguyên. Chưa có live monitoring latency/coverage benchmark, chất lượng COLIEE/F1 hoặc kết quả prediction mới. Chi phí fresh run mới cộng riêng với chi phí run cũ, không reset hay viết lại grants/cost cũ.

## Cách bàn giao

Gửi AG đọc và thực hiện đúng [AG_RUN.md](AG_RUN.md). Dry-run trước, submit một lần khi remote gates đạt, theo dõi full logs + trace liên tục, dừng vòng lặp được xác nhận, collect cùng saved call và trả toàn bộ receipts/cost/evidence. Không dùng lại lệnh recovery hoặc run đã cancel để áp code mới.
