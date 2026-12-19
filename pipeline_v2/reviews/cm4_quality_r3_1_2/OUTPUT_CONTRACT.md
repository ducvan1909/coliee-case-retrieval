# Contract đầu ra và mẫu số

`SUMMARY.json`: status, observations_built/expected_observations, missing_rows, classification, permission_grants, review_ready, manifest_sha256, input_inventory_binding. Đây là số observation, không phải request/provider usage.

`OBSERVATIONS.json`: array chứa full scope4, variant, observation và classification. Observation là JSON của DualSearch.finish, có ordered hits, m6_source_need, query_case và dual_retrieval gồm scored_passages/branches/case_union/case_rrf. Không có action_result/admission/receipt giả, không cập nhật ledger. Trường score giữ đúng kết quả reranker được R31 kiểm, không dùng gold/verdict.

`MISSING.csv`: full scope4, variant, hit_ref, candidate_case_id, source_hash, span_bytes, layer, reason. Ref thuộc Top10 tương ứng score vector đã khóa; một producer cần cho toàn preparation thiếu có thể xuất cùng reason cho nhiều refs. Đây là bảng ảnh hưởng theo ref, không khẳng định chỉ ref đó có lỗi. Scope không có hit vẫn cần một dòng thiếu cấp scope, để không nhầm zero rows với hoàn tất. Không gán hit_ref giả cho scope trống.

`LAYER_MATRIX.json`: tách captured observation với embedding budget, quyền đọc, fitted bytes, Review receipt, pre-Review state, passage_session và reuse verdict. Thành công ở lớp trước không nâng lớp sau thành PASS. `permission_grants=[]`, `review_ready=false`, `reuse_verdict=false` luôn giữ trong contract hiện hành.

## Bốn mức đối chiếu theo kế hoạch 6.5

| Mức | Khóa đầy đủ, giữ variant riêng | Cách đếm / giới hạn |
|---|---|---|
| Hit | run_id, query_case_id, search_query_id, need_id, variant, hit_ref | Giữ thứ tự hits trong observation; source hash/span và origins/open_ref phải có producer. Hai refs có cùng text vẫn khác nhau. |
| Candidate case theo search query | scope4, variant, candidate_case_id | Distinct case_id trong ordered hits; 473/457 lịch sử thuộc mức này, không phải số request. |
| Need–candidate case | run_id, query_case_id, need_id, variant, candidate_case_id | Dedup nhiều search query cùng need chỉ khi cùng đầy đủ khóa; không trộn hai run. Không gộp evidence hoặc reuse verdict vì case ID trùng. |
| Query case–candidate case | query_case_id, variant, candidate_case_id, kèm các run/scope gốc | Dùng để chấm gold chính thức khi được phép evaluate; CLI observation không đọc gold hoặc chấm F1. Không bỏ lineage khi tạo union theo query case. |

CLI R31 vẫn cung cấp HITS/PAIR_DELTA và counts theo contract riêng. R3.1.2 kiểm khả năng tạo observation, không thay phép đếm hoặc selector R31. Capture thiếu thì không dùng số hit phần đã dựng làm mẫu số hoàn chỉnh. Không chuyển usage/chi phí/verdict lịch sử sang CONTEXT và không gọi observation là một request đã gửi.
