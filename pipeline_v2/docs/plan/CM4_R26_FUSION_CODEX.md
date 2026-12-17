# Prompt Codex Retrieval Quality · R2.6 hợp nhất candidate case trước reranking

Tiếp tục C:/Users/ducva/.codex/worktrees/retrieval-quality/coliee-case-retrieval, nhánh codex/retrieval-quality, base `18327772dac28fac2de27b23b2d8fc40961dd132`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–3, 6–8 trên main E:/Git/coliee-case-retrieval. Kiểm root, status, HEAD, imports, AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md. Không merge. Không chờ hai nhiệm vụ khác.

## Phạm vi

Chỉ thêm prototype offline dưới pipeline_v2/reviews/cm4_quality_r2_6/ và cập nhật CM4_CURRENT.md trên nhánh. Implementer phụ trách adapter và fusion, tester hoặc tester_advanced kiểm độc lập thứ tự, mapping, invariants, test và code cuối. Main giữ evaluator sau khóa selection, báo cáo và review diff. Đọc R2.5 RETRIEVAL_ARCHITECTURE.md, DATA_MANIFEST.json, audit_data.py, NEXT_EXPERIMENTS.md, code m6_hybrid, full_search/hybrid, dual_search, R1 và R2.4. Dữ liệu có gold hoặc verdict chỉ cho evaluator.

## 1. Xác nhận đối chứng

- Tái hiện raw channel → hợp nhất từng nhánh → dual union → pool 50 candidate case → passage leads. Kiểm công thức RRF thực tế, tie-break, rank bắt đầu, cap từng tầng, nguồn trùng và fallback. Không tính hai lần cùng receipt lexical trong hybrid. Phân biệt số candidate case với số passage. Không trộn các search query hoặc run.
- Đối chiếu cả thứ tự ID, origins, hash/span/ref và số phần tử tại từng tầng cho 86 search query. Kiểm B0 downstream trên phần có đủ chứng cứ. Production 473 cặp/510 hit, E1 203/210, partial 124/140. Chỉ khớp Top 10 chưa chứng minh khớp pool. Thiếu raw list hoặc đã cắt thì giới hạn kết luận đúng tầng dựng được. Giữ 13 helper mappings chưa rõ ở UNKNOWN nếu không có bằng chứng mới.
- Nếu baseline lệch, chỉ so trên phần tái hiện được, ghi đầy đủ mẫu thiếu và không duyệt phương án dựa trên tập con.

## 2. So sánh có kiểm soát

RRF đã có trong baseline. Cố định tối đa ba biến thể trước khi nối nhãn. Vòng chính giữ nguyên đầu ra từng nhánh, chỉ đổi cách hợp nhất hai danh sách vào pool 50. Không cộng score thô khác thang đo.

1. Thay độ suy giảm theo rank của RRF bằng một giá trị cố định khác baseline, giữ tie-break. Ghi lý do trước khi chấm.
2. Phân bổ số vị trí bảo đảm cho mỗi nhánh từ đầu danh sách. Khử trùng theo candidate case, trả chỗ trùng hoặc thiếu về thứ tự baseline và lấp đầy tới min(50, số án hợp lệ).
3. Bảo vệ nhóm xếp cao ở từng nhánh rồi dùng đồng thuận đa nguồn để ưu tiên phần còn lại. Chỉ tính nguồn độc lập. Xác định rõ khác biệt với quota và RRF. Nếu hai cách tương đương trên dữ liệu thì báo kết quả trùng.

Chốt trước công thức, quota, quy tắc hòa, fallback khi một nhánh rỗng, test và checksum đầu vào. Không dò tham số theo gold hoặc thêm ngoại lệ ID. Tách selector khỏi evaluator. Khóa code, config, thứ tự selection và checksum trước khi ghép gold, verdict, costs. Không tối ưu lại sau khi xem kết quả.

## 3. Đánh giá

- Tách 5 Production, 2 E1 ghép cặp, partial 006926. Báo theo query case và search query. Baseline pool gold 12/12, 5/6, 7/7. Tính gold duy nhất, số đường đến mỗi gold, số án mới, bị đẩy ra, thay đổi rank, số leads, độ đa dạng nguồn và mất evidence. Phân tích riêng E1 036378.txt sau khóa selection. Xác minh source hybrid 37 → dual union 61 → ngoài pool 50. Không lập quy tắc từ ví dụ này.
- Với candidate case mới, giữ nguyên chứng cứ sẵn có. Không bịa passage fallback, không mượn điểm của search query khác, không tính score vắng là 0. Không suy Top 10, verdict, F1 hay chi phí mới khi còn passage chưa rerank. Báo số documents và token bổ sung nếu tái dựng được, CPU/wall và rủi ro mất đường đến TP cũ. Tách bốn retry thiếu usage.
- Test danh sách rỗng, một nhánh, trùng ID, cùng text khác nguồn, ties, score bất hợp lệ, cap 49/50/51, sai binding, dữ liệu thiếu, determinism, không mutation và rò nhãn. Chạy venv repo, test mới và regression phù hợp của R2.5, dual_search, shortlist_policy.
- Chỉ đề xuất thử rerank tiếp nếu ít nhất một nhóm hoàn chỉnh tăng gold duy nhất ở pool, không mất gold B0 theo từng query case hoàn chỉnh, không vượt cap và giải trình mọi đường gold bị đẩy ra. Partial không dùng để qua gate. Đây chỉ là điều kiện đề xuất. Nếu không đạt, giữ B0 và báo nút thắt.

Giao REPORT.md, BASELINE_DIFF.csv, FUSION_CONFIG.json, SELECTION_LOCK.json, POOL_DELTA.csv, GOLD_PATHS.csv, DISPLACED_CASES.csv, PASSAGE_COST.csv, VALIDATION.json, scripts và tests. Không commit dữ liệu lớn. Main review diff, commit/push nhánh riêng. Không sửa production, pool cap, K, CLI, model, chunk, reranker, pins hoặc campaign. Không truy hồi mới, rerank mới, inference hay deploy. **Dừng sau R2.6.**
