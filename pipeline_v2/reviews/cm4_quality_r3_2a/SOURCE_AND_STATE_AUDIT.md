# Source / consumer / state audit

Audit source tại base69b83f7, đọc REPORT_CHECKPOINT_VERIFICATION.md của AG và kế hoạch main3f54b9f. Số liệu51/3.847/510 là phát hiện của AG, không phải phép đo mới của Codex. Codex không đọc SQLite/score/gold B2 thật để chọn thuật toán.

| Lớp | Code hiện hành / nguồn | Kết luận R3.2a |
|---|---|---|
| Manifest / kết quả B2 | cm4_r31_shortlist.core.load; receipt_valid, signature, replacement/winner/result seal | Reuse nguyên validator R3.1.1, hai authority inventory độc lập; raw manifest/evaluation SHA trước decode; không nới R3.1.2. |
| Passage mapping | R31 arm.document_index/case_rank/ref/hash/span + documents; original dual_retrieval.scored_passages | Join theo fullscope/ref/source/span và index, kiểm raw source, không join bằng text/score. Origins/open_ref giữ như metadata tĩnh. |
| Search provenance | dual_search._prepare_branches ghi branch action_id/request_id/query SHA/span; Engine._apply_action tạo cm4-hybrid-branch ID | Chỉ xác minh record sẵn có theo search action/text, không tạo raw hits/prepared/backend ID. |
| Policy / preview | DualSearch.finish và shortlist_policy.select_baseline_shortlist | Dùng đúng Top10 passage rồi candidate dedup, ties(-score,case_rank,hit_ref), original pool50, preview text[:320] + UTF8 span/hash. Score không hữu hạn bị từ chối. |
| ToolResult consumer | evidence.normalize_result; RunState.add_result | Search preview không cấp evidence excerpt. Observation/candidates được lưu, không cấp quyền chỉ từ hit_ref. Newadapter không đăng ký source_requests thành quyền thật. |
| Model projection | passage_review.compile_view; Engine._payload_base,_survey_preview,_feedback | Scores ở ngoài bounded passage Review view; cards/refs/order/preview vẫn có tác động. RAW_DIFF đầy đủ, whitelist chỉ hai leaf score. Compile probe không thay cho actual profile/admission/post-fit bytes. |
| Prefix / Survey | RunState(events); source_gate.query_text/search_need_id; accepted original assessment; Engine._transition_result; survey_policy.consume | Chỉ prefix trước firstsearch với approveddecision mới thử statefork; giữ evidence/Survey, tiêu thụ permit hợp lệ riêng từng nhánh theohost. Không reset dữ liệu toàn bộ. |
| Session | passage_review.execute open_candidate_passages; evidence_packet.draft | Host tạo session sau menu/action hợp lệ trong RAM; không copy passage_session cũ. Ref ngoài menu/query bị chặn. Existing Survey receipt/evidence từ commonprefix được preserve nhưng không share mutableobjects. |
| Modern visibility | action_contract.validate_visibility | Proof hiện đại đòi matching admission/receipt/schema/payload/source bindings. Không giả Review receipt; probe legacy compatibility chỉ SIMULATED, actualpermissions UNKNOWN. |
| State sau phân kỳ | candidate_conclusions/query_conclusions/catalog/delivered/Survey receipt/current refs/workflow | Không lấy hậu-Review BASELINE làm CONTEXT. Năm nhóm đầu là khả năng thử kỹ thuật sau authorization; 46 nhóm sau static-only cho tới khi có state riêng hợp lệ. |

## Ma trận nghiệm thu

Static observation có thể RECONSTRUCTED hoặc BLOCKED theo scope. Điều này không cấp quyền đọc. Khả năng tạo hai bản sao state và session chỉ SIMULATED trên fixture prefix; quyền đọc current profile, embedding budget/closure admission đầy đủ, post-fit bytes, request/Review receipt và state chuỗi51 thật vẫn UNKNOWN. Không suy chất lượng COLIEE/F1 từ schema/hash/offset PASS.

## Giới hạn authority

AG phải xuất đúng original observation/prefix/M3 metadata từ artifact đã audit và khóa checksum độc lập. Adapter kiểm quan hệ dữ liệu và invariants nhưng không thể tự chứng minh một export do người vận hành cung cấp có thật. Static open_ref passage_ids/handles không trở thành current session grants. Consumer probe là profile fixture đã khai báo; không tái hiện tokenizer/payload fit/visibility current. Read-only file hashing lặp có chi phí O(totalbytes); không có số đo tối ưu vận hành hoặc tiết kiệm inference.
