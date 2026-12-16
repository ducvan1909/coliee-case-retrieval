# Prompt AG · Thử nghiệm Adaptive Shortlist offline

Bạn là AG phụ trách thử nghiệm Retrieval Quality. Chạy ngay và độc lập với Codex đang hoặc sẽ làm Q1. Thực hiện toàn bộ công việc offline dưới đây, không chờ Q1. Báo cáo bằng tiếng Việt rồi dừng.

## 1. Mục tiêu

Dùng điểm passage lịch sử để tìm cách đưa thêm candidate case gold vào Review ở cùng khối lượng công việc hoặc giữ được tập gold hiện có với ít cặp hơn. Trả lời riêng cho Production và E1. Kiểm tra liệu một chính sách thích ứng có thể tiến gần độ phủ Top 20 ở mức công việc Top 10. Chấp nhận kết quả âm. Không tuyên bố cải thiện F1 cuối từ shortlist replay.

## 2. Dữ liệu và phạm vi

- Checkout tài liệu và audit là `E:/Git/coliee-case-retrieval`. Đọc AGENTS.md, CODEX_HANDOFF.md phần liên quan, `pipeline_v2/docs/CM4_CURRENT.md`, CASE_TERMINOLOGY.md và [kế hoạch song song](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2, 3, 6, 7.
- Base kỹ thuật là `f9c1ce48657b69310db10ee5475dcdac61e7fac2` trên `codex/review-efficiency-m2c2`. Đọc qua Git hoặc worktree hiện có, giữ codec M2c.2 tắt. Không dùng Q1 đang sửa làm đối chứng. Phân biệt runtime từng run lịch sử với base.
- Đầu vào dưới `pipeline_v2/reviews/cm4_quality_funnel_audit_20261216/` gồm REPORT.md, RUN_INVENTORY.csv, GOLD_JOURNEY.csv, RANKING_SENSITIVITY.csv, SEARCH_QUERY_CONTRIBUTION.csv, QUALITY_COST_FRONTIER.csv, RESULTS/extracted_runs.json, SCRIPTS/03_extract_pipeline_data.py và SCRIPTS/08_sq_ranking_frontier.py. Đọc code runtime thực và trace để xác minh. Không chạy script cũ nếu nó ghi đè audit. Không dùng file tổng hợp như bằng chứng duy nhất.
- Chỉ ghi trong `E:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/`. Tạo script Python, test và kết quả riêng. Dùng `.venv/Scripts/python.exe -B`. Nếu đã có checkpoint tương thích, kiểm tra hash và tiếp tục. Không sửa production, prompt, branch, audit cũ, corpus, Qdrant, campaign, ledger, pins hay snapshot. Không commit/push.
- Không chọn tập chạy thật, gọi provider/helper, inference, embedding, rerank, retrieval mới, prepare/seal, deploy hoặc resume run thật. Chỉ đọc dữ liệu đã có. Không tăng cap. Thiếu score hay artifact phải ghi UNKNOWN, không sinh lại.

## 3. Tái dựng Top 10 trước khi tối ưu

1. Tách Production 5 query case hoàn chỉnh và E1 2 query case ghép cặp. Không cộng thành 7 mẫu độc lập. Báo riêng partial, retry, resume, lịch sử khác runtime. Ghi đầy đủ run ID, commit, query case, search query ID, need ID, request/call ID, nguồn artifact.
2. Phân biệt xuất hiện ở case_order, vào pool có passage, có điểm rerank thật, lọt Top K passage, được mở và verdict. Ghi thứ tự, passage ID, candidate case, score, quy tắc ties, lọc và dedup. Không coi score thiếu là 0. Kiểm tra riêng `053591.txt` với `036378.txt` hạng 61 ngoài pool 50 ở đường E1. Thuật toán reordering không khôi phục được passage chưa được chấm.
3. Đối chiếu chính xác danh sách có thứ tự mỗi search query với baseline. Mốc tham chiếu Top 10 là Production 473 cặp, 7/12 gold và E1 203 cặp, 4/6 gold. Đối chiếu Top 5 lần lượt 243 cặp, 7/12 và 104 cặp, 3/6. Top 20 lần lượt 918 cặp, 10/12 và 387 cặp, 4/6. Không ép số cho khớp. Nếu lệch, xuất diff, tìm nguyên nhân và chỉ kết luận trên phần đã đối soát. Báo cả mức bao phủ dữ liệu.

## 4. Ngăn rò nhãn

Dựng hai bước độc lập. Bước chọn chỉ nhận dữ liệu có trước Review gồm ID kỹ thuật để join, thứ tự, điểm, passage, các thuộc tính cấu trúc sẵn có tại đúng thời điểm. Vì extracted_runs.json chứa cả gold và prediction, phải tạo đầu vào theo danh sách trường cho phép. Không dùng ID để ghi nhớ đáp án. Không cho selector đọc gold, final verdict, lý do model, annotation thủ công, passage tương lai hoặc kết quả search query chưa chạy.

Ghi phiên bản policy, tham số và hash danh sách đã chọn trước khi bước đánh giá đọc gold. Test tráo/xóa nhãn và dữ liệu tương lai phải giữ nguyên đầu ra selector. Tách oracle sang bảng riêng. Nếu cần chọn tham số, giữ riêng toàn bộ lịch sử của một query case mỗi lần kiểm tra, kể cả các arm trùng ID. Chỉ fit trên các ID còn lại. Khi quá ít mẫu, dùng quy tắc cố định và báo là exploratory. Không gọi dữ liệu từng dùng thiết kế là holdout độc lập.

## 5. Viết prototype policy có thể chạy lại

- **B0** tái tạo Top 10 passage theo runtime. **B1** quét K = 1, 3, 5, 10, 15, 20, 30, 50 trong tập có điểm. Ghi giới hạn độ sâu theo từng search query.
- **B2** chọn K candidate case duy nhất theo passage tốt nhất. So sánh cả cùng K và cùng số cặp với B0. Giữ passage chứng minh và giới hạn context. Đừng biến lợi ích do chọn thêm án thành cải thiện ranking.
- **B3** thử tổng hợp nhiều passage cùng candidate case trong một search query. So max score với thống kê trên vài passage tốt nhất hoặc kết hợp thứ hạng. Kiểm tra thiên lệch án dài, passage trùng/overlap và chênh thang điểm. Không cộng score thô giữa các search query khi chưa chứng minh so sánh được.
- **B4** dùng độ chênh điểm, phân phối thứ hạng, tỷ lệ candidate case trùng và độ ổn định đầu danh sách để chọn K trước Review. Thử quy tắc đơn giản, có lý do và fallback Top 10 khi thiếu tín hiệu. Ghi K và lý do từng search query. Kiểm dữ liệu bằng điểm, danh sách ngắn, missing, NaN và cutoff.
- **B5** phân bổ ngân sách giữa search query nếu thứ tự và trạng thái thực cho phép. Không nhìn trước tổng số search query hoặc điểm chưa có. Nếu chỉ tính được sau khi biết toàn bộ, ghi rõ đây là mô phỏng biết trước và không xếp chung với policy chạy được. Không hợp nhất các need hay target khác nhau chỉ vì có candidate case trùng.
- **B6** mô phỏng mở rộng từng bước từ Top 3/5 lên 10/15/20. Tách chính sách chỉ dựa trên ranking khỏi chính sách cần phản hồi Review. Khi không có phản hồi hợp lệ sau phân kỳ, đánh dấu UNKNOWN hoặc chạy sensitivity ghi rõ giả định. Không dùng gold để dừng, không dừng chỉ vì có một positive.
- **B7** phân tích riêng các ca ngoài pool hoặc thiếu passage. Liệt kê tín hiệu quan sát được trước cutoff, byte/điểm thiếu và điều cần đo ở thử nghiệm sau. Không bịa thứ hạng hoặc chi phí rerank chưa chạy.

Không buộc phải triển khai phương án thiếu dữ liệu. Ghi giới hạn, tập đủ điều kiện và fallback thay vì âm thầm loại các ca khó. Mọi kết quả phải giữ đường truy nguyên từ candidate case tới passage và search query.

## 6. Báo chất lượng cùng chi phí

- Đếm gold duy nhất ở cấp query case–candidate case. Tách recall toàn bộ, recall có điều kiện trên pool đã chấm, recall theo đường search query đúng mục tiêu nếu có annotation độc lập. Ghi cả trường hợp gold lọt nhờ search query khác. Báo số lượng, mẫu số, micro, macro và chi tiết từng query case.
- So B0 với từng policy. Liệt kê án gold giữ được, thêm, mất và không thể tiếp cận. Kiểm `009880.txt`, `036378.txt`, `026334.txt`, `073772.txt`, `097343.txt` cùng các án từng là TP. Báo cả thay đổi passage dù candidate case vẫn còn. Một gold vào shortlist chưa phải TP.
- Đo số cặp phát sinh theo search query, candidate case duy nhất, số passage, mức lặp, CPU, bộ nhớ, workload cao nhất mỗi query case. So tại cùng số cặp và cùng chi phí ước tính nếu đủ dữ liệu. Báo thêm số cặp và chi phí biên trên mỗi gold mới vào shortlist.
- Tách số đo thật khỏi ước tính. Giữ chi phí cố định của Survey, retrieval, navigation chung, retry, repair và unknown riêng. Không giả định cặp mới có cùng verdict hoặc token với cặp đã chạy. Ước lượng theo phân phối chi phí lịch sử phù hợp, báo kịch bản thấp, giữa và cao, tránh cộng hai lần chi phí chung. Nếu dùng tokenizer, ghi model, version, chat template và đo payload đầy đủ. Nếu không có payload, ghi SIMULATED hoặc UNKNOWN. Phân biệt wall time với tổng transport latency, phí OpenRouter với Modal chưa biết.
- Không gọi candidate case ngoài gold là false positive của Review. Không dự báo precision/F1 cuối khi chưa có verdict độc lập. Nếu báo trần lý thuyết phải nêu giả định và ghi ORACLE.
- So sánh theo hai mục tiêu. Thứ nhất giữ toàn bộ tập gold Top 10 với ít cặp hơn. Thứ hai tìm thêm án gold trong ngân sách Top 10. Báo cả kết quả từng query case và tổng. Nếu phải đánh đổi, đưa bảng Pareto và lý do. Nếu không có cải thiện ổn định, đề xuất giữ B0.

## 7. Kiểm thử và bàn giao

Viết test tự động cho baseline membership và thứ tự, passage trùng, cùng candidate case khác search query, ties, score thiếu, pool rỗng, K lớn hơn tập, cutoff, deterministic replay, giới hạn ngân sách, rò nhãn, mẫu trùng và partial. Chạy test cuối sau mọi sửa đổi. Báo rõ pass, skip, lỗi và lệnh tái hiện.

Tạo REPORT.md, EXECUTIVE_SUMMARY.md, RUN_INVENTORY.csv, BASELINE_DIFF.csv, POLICY_CONFIG.json, POLICY_SELECTIONS.csv, GOLD_DELTA.csv, PER_QUERY_CASE.csv, QUALITY_COST_FRONTIER.csv, SENSITIVITY.csv, UNREACHABLE_GOLD.csv, RECOMMENDATION.md, SCRIPTS/, TESTS/ và RESULTS/. Chỉ lưu dữ liệu cần để tái hiện, không ghi credential.

Trong tóm tắt, báo từng cohort với policy, số gold trên tổng, gold thêm/mất, số cặp, chi phí tăng/giảm, độ phủ dữ liệu và hạn chế. Chọn tối đa hai phương án đáng tích hợp hoặc đề xuất giữ nguyên. Nêu input bắt buộc, fallback, rủi ro, module và vị trí code nên kiểm tiếp. Phân biệt MEASURED, REPLAYED, SIMULATED, INFERRED và UNKNOWN. Hoàn tất audit rồi dừng, không tự chuyển sang inference.
