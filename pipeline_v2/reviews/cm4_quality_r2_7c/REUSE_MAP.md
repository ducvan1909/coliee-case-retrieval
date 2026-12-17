# R2.7c — reuse audit trước implementation

Base `a5fa8712b6b90238e2760a59824e0c60b5eea3b7`; tài liệu main `a4ef456`. Main, implementer và tester_advanced đã đọc source trước khi cho phép viết package mới. Không chạy CLI/helper cũ để khảo sát, không gọi GPU/Modal/provider hoặc kế thừa pins/run cũ.

| Thành phần kiểm | Tái dùng | Không dùng / lý do |
|---|---|---|
| `experiments/cm4_reranker_compare/core.py` | Tham chiếu canonical request/ref hashing và exact-score validation pattern | Hard-code run22requests/1643pairs, model4B, batch1; score range[0,1] chặt hơn runtime finite-only. Không import config/state hoặc baseline scores làm runtime input |
| `cm4_reranker_compare_8b/{core,evaluation}.py` | Tham chiếu sort và paired comparison | Model8B/batch1, worker pins/campaign cố định; cast/score range và source assumptions không làm contract0.6B mới |
| `cm4_reranker_targeted/{core,replay,continuation}.py` | Pattern durable admission-before-spawn, saved call ID, receipt trước validation, recovery records append-only | Hard-code016438/3inheritedcalls/newcells,4B/8B ARMS; direct Modal import/long wait/campaign manifests không phù hợp generic harness. Không chạy prepare/run/collect cũ |
| `context_manager_v2/reranker_protocol.py` | Import constants0.6B/revision/instruction/batch8/cap8192 trực tiếp | Không sửa protocol/model/worker/deployment/function ID để chạy test |
| `context_manager_v2/reranker_modal.ModalReranker` | Adapter thật lazy cho bước được AG giao sau; reuse receipt validation và fingerprint protocol | Client trả scores, full receipt trên disk; không có aggregate budgets/OSlock/collect API. Không gọi lại `__call__` để giải quyết UNKNOWN. Mỗi attempt có directory riêng; không dùng cache lịch sử mặc định |
| `context_manager_v2/shortlist_policy.select_baseline_shortlist` | Pure ranking `(-score,case_rank,hit_ref)` → Top10 passages → first-occurrence candidate dedup | Không thay K, fusion hoặc passage selection |
| R2.7b `documents_digest`, strict JSON parser, tokenizer checker | Digest contract6.1 và CPU exact worker template, local exact revision only | READY content không là token fit; fake tokenizer chỉ fixture/mock. Sidecar cũ thiếu case_rank/index proof nên phải bind độc lập từ original preparation/source trước send |
| AG part A `r27b_evaluator.py`, EVALUATION_PROTOCOL, STOP_RULES | Đối chiếu fixture chung, metric definitions và stops | Script untracked/hard-coded artifact paths/R2.7a dependencies không là production import. Có float coercion khác exact-type runtime; dùng oracle fixture trên valid scores. STOP_RULES budgets/function IDs chỉ là đề xuất, không authorization/default |

## Quyết định kiến trúc

Package mới cô lập `pipeline_v2/experiments/cm4_controlled_rerank/`: input/mapping validation; immutable measurement/config; append-only attempt/accounting state với cross-process OS lock; mock transport và lazy current-client adapter; CLI; evaluator chỉ mở gold sau result lock. Không đổi tool/builder/runtime cũ.

Admission thực phải reserve rõ requests/pairs/batches/tokens/attempts/retries/inflight trước tác động ngoài. Unknown không bằng0; giữ reservations và chặn mọi send sau đó. Crash sau durable intent có thể đã gửi dù chưa có call ID: UNKNOWN, collect/đối soát, không tự resend. Không hứa exactly-once nếu backend không hỗ trợ.

Backend hiện hành không cưỡng chế hard USD/GPU/queue/idle/remote deadline. Giới hạn hữu hạn cho capability không hỗ trợ phải chặn trước client init. Nếu operator tương lai được giao phạm vi không có một hard bound đó, config phải ghi null tường minh và acknowledgment tương ứng; đây là khai báo giới hạn, không tự cấp ngân sách/authorization. Không mặc định số từ AG STOP_RULES. Trong R2.7c chỉ chạy mock với ngân sách fixture rõ, không tạo run thật.
