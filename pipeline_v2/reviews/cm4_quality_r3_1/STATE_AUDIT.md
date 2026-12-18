# R3.1 — Shortlist tới Review: khả năng khôi phục và phụ thuộc state

Source audit tại base `1078845b935eebf5109a22b2faf90c4aa3a5703e`, quyết định main `0ff9bace404fae5b78e9872c1197044a628c144b`. Chỉ đọc source và schema đã lọc; không replay runtime, mở DB thật hay dùng verdict. Hash source được ghi trong VALIDATION.json.

| Lớp | Có thể chứng minh từ input R3.1 | Phần còn thiếu |
|---|---|---|
| Selected reranker results | 153 logical arms, 124 receipt nguồn, 29 alias cùng input/scorer/lineage; canonical result lock và evaluation seal | Checksum không tự chứng minh chất lượng pháp lý hoặc backend telemetry |
| Shortlist | REPLAYED: Top10 passage theo (-score, case_rank, hit_ref), dedup candidate case sau passage cap; so refs theo từng nhóm | Nếu chỉ có evaluation refs: không replay score, candidate case/need/span UNKNOWN |
| Văn bản passage được chọn | Bundle sources + documents + UTF-8 span + source_hash được contract kiểm; có thể join HITS để lấy đúng fragment nguồn | Không phải bằng chứng fragment hoặc context đó đã được Review nhận |
| Observation đầy đủ | UNKNOWN | Full DualSearch preparation: full need, branch records, case union/RRF, missing leads, open_ref, origins, previews, limits và normalization state |
| Quyền đọc | UNKNOWN | Candidates/needs trong state, catalog/source hashes, source gate, opened lead keys, active query/session và các quyền hiện hành |
| Bytes sau fitting | UNKNOWN | Literal payload/schema, tokenizer/counter, instruction/prompt/registry/input policy và budget, alias map, current refs và proof visibility |
| Review receipt | UNKNOWN | Request/attempt/call identity, admission bytes/spec, received_response và ledger kết quả Review; reranker receipt không thay Review receipt |
| State trước Review | UNKNOWN | Prefix events, active assessments/pending/invalidations, memory/catalog/current, conclusions, scheduler/cache và thứ tự trước điểm phân kỳ |

## Đường thực thi đã lần

1. `context_manager_v2/dual_search.py:161`, DualSearch.finish xác thực preparation binding/caps, chỉ nhận score hữu hạn và dùng select_baseline_shortlist. ToolResult còn chứa branches, case_union/case_rrf, pool, scored_passages, full source need và query case. Harness bundle chỉ có mapping sáu trường/passages, documents và sources; không đủ để dựng nguyên observation.
2. `agent_harness/harness.py:435` và `evidence.py:73`, action_started/result đi qua normalize_result. Tool success không đồng nghĩa model đã nhận raw. Search previews không cung cấp evidence excerpts. Source hashes, catalog/current và các refs hợp lệ còn phụ thuộc state.
3. `context_manager_v2/query_review.py:40`, queries được dựng theo action ID; survey_exposed/raw_exposed chỉ cập nhật từ admission gắn request có received_response. Nhiều search query cùng need vẫn là nhiều hành trình theo action. Không gộp hai run hay ghép theo vị trí.
4. `read_options.py:40`, retrieved_passages cần opened lead keys, candidate needs/read_status và open_ref. Engine gate còn chặn đọc khi chưa survey đủ kết quả. Một hit mới không tự mang quyền đọc từ BASELINE sang CONTEXT.
5. `passage_review.py:502`, compile_view dùng `cases = sorted(query['candidate_ids'])`, tức thẻ survey theo ID, không theo reranker rank. Preview lấy hit có span đầu nhỏ nhất. Active session, exposed/completed pairs và menu hợp lệ tác động request thực. Scores được giữ ngoài model view ở compiler này; score-only delta chưa chứng minh model input thay đổi hoặc giống nhau.
6. `engine.py:2633,2694`, fitting gắn literal payload/schema với input policy, registry bytes, tokenizer/prompt/counter và budgets. Visibility cần bytes thực sau fitting; optimistic grant có thể bị rút lại khi refit. Không suy bytes nhận được chỉ từ hit_ref/offset hoặc canonical evidence row.

## Tác động và tái sử dụng

- Candidate case thêm/mất thay query candidate set, menu survey/read và pending workflow. Giữ candidate case nhưng thay refs có thể đổi preview/lead/target windows và evidence tiếp theo. Đảo global rank không tự chứng minh thứ tự Review đảo.
- Giữ nguyên ranked refs/score chỉ là tương đương shortlist. Metadata attribution/origins/open_ref được báo riêng; UNKNOWN không là bằng chứng metadata giống nhau. Attribution sidecar chỉ được kiểm binding cấu trúc, không xác nhận ngữ nghĩa hoặc gold.
- Có thể tái dùng selected reranker receipt và chạy lại hàm thuần khi các binding được kiểm. Không tái dùng verdict Review. Reuse Review input/receipt cần exact post-fit request bytes, response contract/model và common state trước divergence; thiếu một lớp giữ UNKNOWN.
- Review ảnh hưởng memory, active assessments, coverage/current refs, pending actions và source-need progress. Vì vậy nó có thể thay search query hoặc request sau. Offline B2 có cố định các search query lịch sử, không phải phản thực chạy toàn pipeline.
- Các mức đếm hit, candidate case theo search query, unique need–candidate case và query case–candidate case là bốn mẫu số khác nhau; không dùng bất kỳ mức nào làm số request hoặc dự toán chi phí thực.

## Contract AG cần thu thập khi được giao tiếp

Giữ khóa run_id/query_case_id/search_query_id/need_id/candidate_case_id và variant, rồi map nhiều hit_ref tới source hash/span, action ID, target, request, attempt/call và admission/result. Cần common state snapshot trước action phân kỳ, event prefix đã seal, full preparation/observation, read grants/catalog, payload sau fitting và receipt thực nhận. Không lấy verdict hoặc usage lịch sử làm CONTEXT. Mọi lớp chưa có bằng chứng vẫn UNKNOWN. R3.2 và Q3 chưa được thực hiện.
