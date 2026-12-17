# R2.7c — Controlled Rerank Harness

**Fixture/mock only.** Tiếp tục nhánh `codex/retrieval-quality` tại `a5fa8712b6b90238e2760a59824e0c60b5eea3b7`; tài liệu từ main `a4ef456`. Không merge main hoặc lấy code Review Quality. Main điều phối implementer và tester_advanced độc lập theo AGENTS.md.

## Kết quả triển khai

Package cô lập `pipeline_v2/experiments/cm4_controlled_rerank/` cung cấp import-inputs, validate, dry-run, status, execute, collect, evaluate và resume. [CLI_CONTRACT](CLI_CONTRACT.md) mô tả schema/lệnh; [REUSE_MAP](REUSE_MAP.md) ghi audit tái sử dụng trước code.

Import history/input/sidecar R2.7b đối chiếu original preparation và admission, tái lập builder query từ original need/source, kiểm ordered documents, index/ref/case_rank và source hash/span. Không dựng mapping từ observation sau rerank hoặc nội dung trùng. Historical mapping UNKNOWN được giữ, mapping mới có proof riêng. Import fail toàn bộ nếu arm được chọn thiếu proof/tokenizer; không âm thầm xóa slot.

BASELINE và PROPOSITION dùng cùng pool, passage và thứ tự documents. CONTEXT tắt mặc định; ATTRIBUTION không chạy riêng. Model0.6B/revision/instruction/template/padding/batch8/cap8192 giữ nguyên. Exact finite int/float scores; bool/NaN/inf/thiếu vector bị từ chối. Không dùng gold, verdict hoặc score để dựng input hay gửi scorer.

[State machine](STATE_MACHINE.md): durable intent trước side effect, SQLite FULL/WAL, khóa giữa hai OS processes cùng root, immutable identity/input/config/code package và 10 direct source modules/branch/HEAD, cross-check journal và attempt artifacts. UNKNOWN chặn mọi gửi tiếp; collect đọc saved receipt/call ID, không gọi lại scorer. Safe retry cần proof chưa gửi và opt-in; cache trong phép đo mặc định tắt, yêu cầu equivalence + SUCCESS receipt. Không reuse điểm lịch sử.

[Accounting](COST_ACCOUNTING.md): explicit caps và dự phòng requests/pairs/batches/padded tokens/attempts/retries/in-flight; lỗi và collect journal giữ riêng. Finite USD/GPU/startup/queue/idle/deadline hard limits chưa hỗ trợ bị chặn trước client init; null+ack không là budget authorization. Measured field thiếu giữ UNKNOWN.

Evaluator khóa results snapshot trước đọc gold, ghi gold binding riêng, dùng baseline policy hiện hành: sort `(-score, case_rank, hit_ref)`, Top10 passages rồi dedup candidate case. Báo paired rank delta, gold paths từng query case, recall micro/macro/pool-conditional, MRR toàn search query và nhóm có pool gold, Review pairs/refs/hits, IDENTICAL controls/drift và accounting. Cohort tách riêng; explicit censored flag; thiếu arm UNPAIRED không có winner. Historical baseline drift UNKNOWN khi chưa có reference tương đương đã xác minh.

## Kiểm thử

Main **26/26 PASS** (10,302s), tester_advanced độc lập **26/26 PASS** (9,995s). Kiểm bổ sung độc lập có chặn socket; 10 resume UNKNOWN không gửi lại, collect cùng attempt, xóa DB row/orphan intent bị chặn và hai collect lỗi giữ usage/reservation UNKNOWN. Kết quả cuối và danh mục fault injection ghi tại [VALIDATION.json](VALIDATION.json), [FAULT_TESTS.csv](FAULT_TESTS.csv). Tests dùng fixture/mock; chặn transport thật. [MOCK_RECEIPTS](MOCK_RECEIPTS/README.md) chỉ chứa receipt tổng hợp nhỏ, không input corpus/campaign.

Main kiểm end-to-end bằng `validate_mock.py` và `make_import_fixture.py`. Oracle AG được đọc từ script local phần A, chỉ trích bốn hàm thuần bằng AST; không execute imports/prepare/main của script AG, không tạo dependency runtime vào file untracked. So sánh cùng fixture về thứ tự Top10 refs, gold path ranks/gain/loss, recall, MRR và Review pairs.

Fixture cố ý cho tổng gold tăng nhưng mất gold ở một query case: unique gold1→2 trên3, micro recall1/3→2/3, macro0.25→0.75; query case đầu mất candidate10 và thêm candidate11. Gate vẫn false. Đây chỉ là kiểm evaluator, không phải kết quả COLIEE hoặc bằng chứng chất lượng PROPOSITION.

Regression đã chạy: R2.7b32/32PASS; shortlist/evidence/DualSearch31/31PASS; deployment import2/2PASS; retrieval query contract15PASS/1ERROR thiếu chat tokenizer `cache/tokenizers/qwen36_27b_fp8/tokenizer.json`. Old comparison FrozenReplayTests setUpClass ERROR thiếu `cm4_reranker_compare_20261206/input.json`; hai deployment tests cùng module PASS. Không tải asset, sửa test cũ hoặc dùng lỗi asset để claim PASS.

## Bảo toàn baseline và giới hạn

Toàn bộ thay đổi nằm trong package mới, gói bàn giao mới và CM4_CURRENT. Production/DualSearch/worker/builder/fusion/CLI vận hành/model/chunk/reranker/Top10/campaign/pins giữ nguyên. Không phát sinh retrieval/rerank/inference/deploy hoặc prepare/resume run thật. Không đo lại86 search query bằng reranker; số473/203/124 cặp là kết quả baseline lịch sử đã nghiệm thu, không được trình bày thành rerank mới.

Pinned reranker tokenizer0.6B chưa có local: import real/execute real phải dừng, token thật UNKNOWN. Tách giới hạn này khỏi lỗi chat tokenizer và missing historical input ở regression. Mock tokens256/pair và scorer outputs không attestate khả năng fit thật, chi phí hoặc latency GPU.

Adapter thật qua client hiện hành đã có đường code và kiểm contract bằng mock; chưa kiểm live. Backend receipt không attestate đầy đủ dtype/padding/build của worker; host pins không thay thế attestation. Không hứa exactly-once: lock chỉ cùng root, crash trước lưu call ID có thể chưa collect được; rollback đồng bộ hoặc tạo root khác cần đối soát ngoài harness. Raw response không dùng được vẫn giữ artifact/accounting UNKNOWN, không tự resend.

Bàn giao [AG_HANDOFF](AG_HANDOFF.md). **Dừng sau R2.7c; chưa chạy reranker thật và chưa triển khai R3.**
