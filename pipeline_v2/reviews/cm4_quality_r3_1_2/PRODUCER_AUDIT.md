# R3.1.2 · Producer và giới hạn tái dựng

Audit source trên nhánh Retrieval sau R3.1.1 `fdf67e3`, đối chiếu kế hoạch main `7dc9bd9`. Chỉ đọc code; không mở DB/artifact B2 thật. Phân loại dưới đây là kết luận từ source, không phải nghiệm thu capture lịch sử.

| Lớp | Producer / validator hiện hành | Cần giữ và lớp dừng |
|---|---|---|
| Raw nguồn | full_search/source_tools.py: `_hit`, `search_case`, `_span`, `_open_plan`, `open_source` | Raw UTF8, SHA256, case ID, byte boundaries, passage/navigation index đúng snapshot. Chuỗi giống nhau không thay thế ID. Hash/span hợp lệ không cấp quyền đọc. |
| Raw channel → hybrid | full_search/hybrid.py `fuse_channels`; m6_hybrid.py `observation`; m4.py `_lead` | RRF và channel order/rank; lead gốc gồm open_ref/hash/span. `_lead` chỉ chuyển passage_id thật từ producer sang passage_ids; không suy từ hit_ref. Không gọi search/backend trong công cụ offline. |
| Need / query case | Engine reply `search_cases_by_issue`; source_gate.py `query_text`, `search_need_id`, `evaluate_bound`; retrieval_policy.py `verify_accepted_queries`, `need_branches` | cm4-source-bound-v5 + policy `retrieval_query_plus_attributed_source_v3`, proposition/anchor/support/query source hashes, original accepted model action và provenance. R31 bundle không chứa đủ các trường này. |
| Admission search | Engine `_verify_search_permit` | Approved need hiện tại, survey closure chưa tiêu thụ, source identity, embedding profile/cap và branch query. `source_gate.authorized` chỉ kiểm membership need, không thay được toàn validator. Offline không giả context để qua guard. |
| Dual preparation | dual_search.py `_prepare_branches` | Branch plan và từng response nguyên gốc, raw reader đúng hash, action/need, pool50/Top10, case rank/RRF/order, originals open_ref và origins. Reuse hàm thuần để kiểm toàn prepared binding; không chạy prepare vì prepare còn kiểm tokenizer/authorization. |
| Observation | DualSearch.finish | Prepared `cm4-dual-prepared-v1` nguyên bản + score vector hữu hạn đúng receipt/mapping. Finish áp Top10 passage trước candidate dedup và giữ metadata. Kết quả replay không phải action_result đã commit. |
| Ledger / prefix | agent_harness/ledger.py RunState.apply; evidence.normalize_result; runtime_snapshot.py `_index`, `prefix_sha256`, `snapshot` | Original ordered events, action/request/admission/result bindings, current catalog/source hashes/received evidence; prefix chung trước phân kỳ. Không tạo ledger/context trống rồi coi là state lịch sử. Không apply observation replay vào state thật. |
| Passage session | passage_review.py `execute` / `open_candidate_passages`, `_continuity_binding`, `_continuity_value`; evidence_packet.py `binding`, `draft`, `replace` | Session xuất hiện sau action open thành công, gắn query/need/query source/candidate source/current visibility và vị trí. Bundle/rerank receipt không sinh được session. Không gọi draft hoặc setdefault để tạo session offline. Session cũ khác prefix/scope không được dùng. |
| Payload Review | passage_review.compile_view; Engine `_fit_review_payload`, `_fit_review_evidence_payload` | State + schema + policy + literal excerpt bytes + refs/aliases + tokenizer/model/prompt + budgets và post-fit visibility. Canonical observation không chứng minh byte model sẽ thấy. |
| Receipt / verdict | provider result + durable request lifecycle; query_review `queries`, `raw_exposed` | Review receipt chỉ sau action thật; admitted/received response phải khớp prefix/request. Không tạo receipt hoặc chuyển verdict/usage lịch sử sang CONTEXT. |

## Điều có thể kiểm trước inference

Replay `_prepare_branches` và `finish` bằng capture đầy đủ chỉ chứng minh liên kết dữ liệu và thuật toán cơ học. `source_gate.query_text` là hàm thuần có thể reuse; `need_branches` và `verify_accepted_queries` còn gọi tokenizer embedding nên không giả lập trả True. Việc đã có raw nguồn và open_ref không chứng minh current survey closure/read grants. Tool không gọi GPU/provider/tokenizer, không cấp grant, không tạo passage_session hoặc receipt, và luôn giữ Review READY=false.

Open_ref là cấu trúc từ producer: case_id/source_hash cộng passage_ids, handles hoặc hit_spans. Những ID này phải tồn tại trong index M3 capture tương ứng. `_open_plan` còn phụ thuộc navigation/parent; dạng chưa có validator phải giữ UNKNOWN/MISSING_VALIDATOR, không thay bằng span đoán từ text. Chỉ raw/hash/offset không đủ xác nhận toàn bộ quyền open_source theo trạng thái hiện tại.

## Lớp còn thiếu từ riêng bundle R31

Bundle chỉ giữ document_index, case_id, case_rank, hit_ref, source_hash, span_bytes và documents/rerank query. Không thể đảo ngược thành origins, original open_ref, branch responses/plan, accepted source-bound need, survey closure, event prefix, session, post-fit payload hoặc receipt Review. Sidecar metadata tự khai báo cũng chưa thay được producer capture có binding đầy đủ. Thiếu producer phải xuất bảng thiếu theo scope/variant/ref và dừng đúng lớp, không làm kết quả lịch sử trông đầy đủ hơn.
