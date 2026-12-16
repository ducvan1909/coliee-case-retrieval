# Audit luồng retrieval → Review trước prototype R2.4

**MEASURED từ raw SQLite + MANUALLY_VERIFIED code:** không có toàn bộ điểm retrieval khi bắt đầu Review. Cả 8 hồ sơ chỉ có **1 search query bắt đầu trước Review đầu**, `all_scored_before_first_review=False`. Cả **78/78 cặp search query kế tiếp** đều có request Review của query trước xen giữa. Đây là số boundary kỹ thuật của scope 86 search query, không cộng cohort chồng lấn để tính quality.

| Cohort / query case | SQ trong audit | Tổng hit B0 | SQ đã bắt đầu trước Review đầu | Review xen giữa / cặp SQ kế tiếp |
|---|---:|---:|---:|---:|
| Production_complete / 024310.txt | 4 | 40 | 1 | 3/3 |
| Production_complete / 053591.txt | 13 | 130 | 1 | 12/12 |
| Production_complete / 016438.txt | 6 | 60 | 1 | 5/5 |
| Production_complete / 038947.txt | 15 | 150 | 1 | 14/14 |
| Production_complete / 028250.txt | 13 | 130 | 1 | 12/12 |
| 006926_partial_audit / 006926.txt | 14 | 140 | 1 | 13/13 |
| E1_complete / 024310.txt | 6 | 60 | 1 | 5/5 |
| E1_complete / 053591.txt | 15 | 150 | 1 | 14/14 |

`FLOW_TRACE.csv` giữ run/query case/search-query ID, search request ID, action-start seq, seq có scored hits, first Review request ID/seq, next search-start và số request Review trước lượt tiếp theo. `FLOW_CASES.csv` và `FLOW_SUMMARY.json` tổng hợp cùng phạm vi Production5, E1paired2 và partial006926 (14 search query đã audit); không thêm lượt sau snapshot partial. SQLite mở `mode=ro`, không sửa DB. CPU30.438s/wall60.556s;0 requests/tokens/cost mới.

## Các điểm nối thực tế trên base 4e028aa

1. `engine.py:4045–4089`, nhánh `search_cases_by_issue`, tạo retrieval query và `_m6_need` từ permit/source gate đã phê duyệt trong context hiện tại; `source_gate.search_need_id` định danh need, không là candidate case ID. Survey-first có thể đã biết một số need/permits, **không có contract đảm bảo toàn số search query sẽ thực thi, thứ tự tương lai hoặc mọi điểm tương lai**. Không suy từ danh sách need sang số lượt retrieval cố định.
2. `engine.py:272–302` chỉ gọi DualSearch cho action search hiện tại; `dual_search.py:35–40` prepare current → rerank current → finish. Raw `action_result` là boundary có scored passages và shortlist. Không có API cấp trước điểm của search query chưa chạy.
3. `query_review.py:40–82` tạo query theo search action ID khi nhận result có hits, lưu candidate IDs/hits/source need rồi theo admission/receipt để ghi exposure. `active()` tại dòng160 chọn query chưa `workflow_complete`; completion còn phụ thuộc candidate conclusions và remaining source need.
4. `engine.py:2534–2548` chặn source-gate mutation khi query còn active và bắt buộc **conclude active search query before another retrieval**. Vì vậy không thể chỉ bật một allocator là có tất cả điểm trước Review. `engine.py:3571–3671` và passage_review compile/fit Review theo active query và evidence hiện có.
5. `runtime_snapshot.py:250–310` index action, request_admitted/result/receipt, delivered spans và per-query exposure; query_review tái dựng state từ event hoặc snapshot. R2.4 checkpoint chỉ là state mô phỏng ngân sách ở prototype, không là RuntimeSnapshot/campaign migration. Không reset receipt, cấp delivery hay đổi quyền đọc trong resume thật.

## Ý nghĩa khả thi

- **Tuần tự:** có thể định nghĩa quyết định nhân quả trên tape đã cố định: current B0 thật + dư tích lũy từ các search query trước trong cùng run×query case. Không nhìn số lượt, pool, seed, số dư hay selection tương lai. Phải kiểm prefix invariance và checkpoint/resume cách ly. Prototype không gắn vào runtime nên chưa là nghiệm thu vận hành.
- **Biết trước toàn bộ điểm:** chỉ là **FORESIGHT_SIMULATED**. Phải chờ/prefetch đủ retrieval và biết lúc nào collection hoàn tất, trì hoãn Review đầu đến sau retrieval cuối; runtime hiện hành chặn điều này. Cần thay luồng query-generation/queue/permits/persistence và pins ở nhiệm vụ khác, không thuộc R2.4. Không suy benefit foresight sang sequential.
- **Phụ thuộc lịch sử:** thay shortlist có thể đổi menu, Review, source screening, unresolved/remaining need, request history và chính search query tiếp theo. Replay giữ cố định 86 queries/scores, không chứng minh tape tương lai sẽ giống khi chạy policy mới. Score không tự hiệu chuẩn giữa các queries; formula chỉ dùng chuẩn hóa/tín hiệu tương đối trong từng query.
- **Ngân sách:** tổng B0 thực có theo run×query case ở bảng trên, tính cả hit lặp giữa queries. Không vay giữa query case/cohort. Prefix sequential không vượt B0 prefix; foresight chỉ có giới hạn toàn case. Hit budget bằng nhau không bảo đảm cùng số cặp, requests, tokens, latency hoặc USD.
- **Tất cả lượt đầy:** `016438.txt` có 6/6 seed đủ10 và tổng60 không còn dư. Preserving allocation không thể thêm passage, cả sequential/foresight. Phép đo đổi nguyên nhóm evidence phải để riêng, ghi ref mất; không hồi tố thu hồi evidence đã cấp hoặc dùng tradeoff qua gate bảo toàn seed.

Không inference, retrieval mới, prefetch, prepare, resume thật hoặc deploy trong audit này. Production và cap runtime10 không đổi; mọi SQ hơn10 ở prototype chỉ là mô phỏng kiến trúc khác.

**Độ trễ foresight:** cần chờ thêm N−1 kết quả retrieval sau khi hiện hành đã bắt đầu Review đầu tiên (từ3 đến14 lượt tùy query case trong audit). Wall latency counterfactual **UNKNOWN**, chưa prefetch/inference. SQLite chỉ có seq và record, request đầu kiểm không có timestamp; số event không phải giây. Khoảng lịch sử giữa các điểm còn bao gồm Review, không được dùng như latency của luồng prefetch chưa tồn tại.
