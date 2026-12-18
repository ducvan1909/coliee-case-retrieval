# R3.1 — Output contract v1

Cả hai chế độ xuất bốn file UTF-8. CSV giữ nhiều hit của cùng candidate case; list/object trong ô được JSON-encode. Boolean CSV là True/False, dữ liệu chưa biết là UNKNOWN. JSON dùng boolean chuẩn. Không có verdict hay gold labels; gold_used:false là cờ báo không dùng gold.

## HITS.csv

Khóa join: run_id, query_case_id, search_query_id, need_id, variant, candidate_case_id; mỗi passage còn có hit_ref. Không ghép theo vị trí hai nhánh.

- rank: thứ tự passage toàn Top10 của một search query, không là thứ tự request Review.
- score: score reranker hữu hạn. Không thay score thiếu bằng0.
- source_hash, span_bytes, document_index: hash nguồn, khoảng UTF-8 bytes và vị trí documents gốc. hit_ref ràng buộc candidate case/hash/span; giữ đúng source và offsets.
- attribution, origins, open_ref: từ sidecar đã bind nếu có, nếu thiếu UNKNOWN. origins là provenance retrieval; khác với origin.
- origin, attempt_id: nguồn canonical reranker receipt và physical attempt. Đây không phải attempt/receipt Review. Đường manifest→selection→raw receipt giữ request_id/call_id và logical source của alias; dùng scope + variant/bundle để lấy target logical ID. Không suy Review target/request/attempt từ các ID này khi thiếu event/state mapping.

REFS_AUDIT_ONLY chỉ có ordered refs từ evaluator; need/candidate case, score, span, origin/attempt và metadata đều UNKNOWN. Không đảo hash để suy candidate case hoặc dùng gold_paths làm mapping.

## PAIR_DELTA.csv

Một dòng cho mỗi union candidate case trong cùng run/query case/search query/need. Giữ baseline_refs/context_refs theo thứ tự hit của từng nhánh:

| change | Nghĩa |
|---|---|
| ADDED / LOST | Candidate case mới vào / rời shortlist của search query |
| REFS_CHANGED | Candidate case vẫn có, tập hit refs khác |
| ORDER_AND_SCORE_CHANGED | Cùng tập refs, thứ tự/global rank và map ref→score đều đổi |
| ORDER_ONLY | Cùng tập refs/map score, global rank hoặc thứ tự đổi |
| SCORE_ONLY | Cùng ranked refs, score đổi |
| IDENTICAL | Ranked refs và score bằng nhau; không là tương đương Review |
| EVIDENCE_METADATA_ONLY | Ranked refs/score bằng nhau, metadata được cung cấp hai phía khác |

refs_changed so tập refs; order_changed so list (global rank, ref); score_changed so map ref→score. Do đó flags order/score cũng có thể true khi thêm/mất refs. Không đọc flags đó thành cùng một ref chắc chắn đổi score khi membership khác. evidence_metadata_status là UNKNOWN nếu thiếu sidecar hoặc hai tập refs khác; khi đủ hai phía, so attribution/origins/open_ref được cung cấp (không so physical attempt hay logical lookup ID). metadata_changed là UNKNOWN/True/False. Thiếu metadata không chứng minh evidence đầy đủ giống nhau.

Refs-only không có candidate case/need đáng tin nên bảng delta chỉ có header, không tạo cặp giả UNKNOWN→UNKNOWN.

## SUMMARY.json

Full reconstruction có mode SCORE_RECONSTRUCTION, profile, classification REPLAYED, integrity (logical_arms/selected_receipts/aliases), groups, totals, by_query_case, baseline_refs_removed, ordered_refs_status và mismatches có ID/ref hai chiều. ordered_refs_status là MATCH, MISMATCH hoặc UNKNOWN_NO_EVALUATION.

Bốn mức đếm giữ run riêng:

1. hits: từng passage, không dedup candidate case.
2. candidate_cases_per_search_query: distinct (run,query case,search query,need,candidate case), cộng qua search query.
3. unique_need_candidate_pairs: distinct (run,query case,need,candidate case), gộp các search query cùng need.
4. unique_query_case_candidate_pairs: distinct (run,query case,candidate case). AG có thể union qua các run khi chấm gold riêng, không mất khóa run ở bảng nguồn.

by_query_case có cùng bốn mức theo run/query case. Không dùng các số này như request/cost. Mốc473/457 là mức2, không phải mức3/4.

provenance giữ manifest SHA, source inventory fingerprint, bundle/result lock SHA, canonical results binding, parent digest, evaluation/metadata SHA hoặc UNKNOWN, policy SHA, scorer binding và review_limit10. Không đưa labels từ evaluator vào summary. Input manifest cũng được kiểm lại sau xử lý; hash kiểm cấu trúc/provenance, không chứng minh ngữ nghĩa viện dẫn.

Refs-only có mode REFS_AUDIT_ONLY, classification UNKNOWN, evidence_level REFS_AUDIT_ONLY, score_reproduced:false; chỉ đếm refs/hits/groups, candidate_pair_counts UNKNOWN. Nó có evaluation SHA, score_binding UNKNOWN, không có full score/result equivalence.

## REPLAY_READINESS.json

Tách shortlist, reranker_receipt, observation, read_permissions, fitted_bytes, review_receipt, pre_review_state và reuse. Full mode đánh shortlist REPLAYED và reranker receipt VERIFIED theo các binding/validator; downstream thiếu evidence giữ UNKNOWN và lý do. review_replay_ready luôn false ở reconstruction v1. Với refs-only không có score replay, mọi consumer phải coi lớp thiếu/UNKNOWN là không đủ điều kiện.

Không tái dùng verdict. Xem STATE_AUDIT.md để phân biệt hit identity, source bytes có thể trích lại, bytes thực nhận sau fitting và state trước Review.
