# Codex Retrieval Quality · R2.3 mở rộng có giới hạn

Tiếp tục `codex/retrieval-quality` tại `C:/Users/ducva/.codex/worktrees/retrieval-quality/coliee-case-retrieval` từ `33bf8dfc5a2ea0821e8811eacec63d91eae8484f`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–3, 6–8 từ main `E:/Git/coliee-case-retrieval`. Kiểm root, status, HEAD, import path, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md. Không merge main. Không chờ Q2 hoặc AG.

## Phạm vi

Đọc shortlist_policy.py, DualSearch.finish, báo cáo R1, R21_REPORT.md, R22_REPORT.md và replay trong cm4_quality_r2. Đối chiếu audit ở main trong `pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/` và `cm4_passage_evidence_audit_20261216/`. Không ghi đè dữ liệu cũ.

Chỉ làm prototype tách biệt dưới `pipeline_v2/reviews/cm4_quality_r2_3/`. Implementer viết policy và replay adapter trong thư mục này. Tester độc lập viết tests tại thư mục con tests, kiểm lại bản cuối. Main giữ phần chấm sau selection, báo cáo và CM4_CURRENT.md trên nhánh. Không đổi production, B0, DualSearch, CLI, prompt, config, pins, pool 50, model, reranker hoặc giới hạn 10 hit. Không retrieval mới, inference, prepare, deploy hoặc resume.

## Thiết kế thử nghiệm cố định trước khi chấm

1. Tái hiện 86 search query. Kiểm B0 và B4a + P1 bằng API R2.2 nguyên trạng. Tách pool candidate case và passage đã chấm. Baseline đã bind chỉ chứa Top 10 nên không thể tự cấp ref ngoài Top 10. Dùng dữ liệu đã chấm trước cắt, đúng run, query case và search query, kiểm lại thứ tự theo R1 và khớp Top 10. Thiếu điểm, ref, span hoặc binding thì ghi không đánh giá được ở phần tương ứng. Không chế điểm hoặc tự tạo hit. Giữ lỗi validation gốc.
2. Đối chứng B0, B4a + P1 và B4d + P1 lịch sử. B4d chỉ dùng để phân tích cơ hội và số lần vượt cap. Đọc đúng quy tắc từ script AG. Không gọi biến thể cắt bớt B4d là B4d gốc.
3. Thử hai biến thể offline. Cả hai bắt đầu từ B4a + P1, giữ nguyên mọi hit, thứ tự và ref của nó. Chỗ trống bằng 10 trừ số hit đã giữ. Duyệt passage từ hạng 11 theo thứ tự R1. Chỉ nhận candidate case chưa từng có trong B0 của search query đó. Mỗi candidate case mới lấy đúng hit hợp lệ đứng cao nhất. Không đổi ref hoặc ghi đè rank gốc. Tách hit mới khỏi P1 vì nguồn ngoài Top 10 cần kiểm quyền đọc riêng.
4. Biến thể thứ nhất thêm tối đa một candidate case mới nếu còn chỗ. Biến thể thứ hai điền tới khi đủ chỗ hoặc hết ứng viên hợp lệ. Đây là hai phép thử giới hạn chi phí. Không tối ưu ngưỡng theo gold. Báo rõ những search query không còn chỗ, kể cả khi B4d tìm thêm gold. Phân tích riêng trường hợp bị loại ngay trong Top 10 và ngoài pool. Không âm thầm loại thêm passage để lấy chỗ.
5. Policy chỉ nhận tín hiệu trước Review. Ghi cấu hình, script checksum và selection checksum trước khi nối gold, verdict hay usage. Không dùng ID cụ thể, tên cohort hay kết quả lịch sử để quyết định chọn. Nếu không có dữ liệu hợp lệ, ghi UNKNOWN và giữ mẫu số gốc.

## Kiểm thử và tiêu chí quyết định

- Kiểm độc lập giới hạn 10, ties, điểm sai, pool rỗng, ít hơn 10, dư chỗ nhưng hết candidate case mới, trùng text khác ref, hit sai nguồn, khác search query, rank, không mutation, determinism và dữ liệu thiếu. Giữ nguyên đường fallback B0 của R2.2. Chạy test prototype và regression shortlist_policy, shortlist_evidence, dual_search trên code cuối bằng venv repo.
- Báo Production 5, E1 2 ghép cặp và partial 006926 riêng. Tái hiện B0 473/203/124 cặp, B4a + P1 375/160/87 cặp và 410/166/99 hit. Nếu lệch chưa giải thích được, dừng kết luận so sánh. Báo số candidate case duy nhất theo query case, số cặp, hit, gold thêm/mất theo ID và đường search query, TP lịch sử còn đường tiếp cận, phân bố chỗ trống, CPU, wall time. Không cộng hai nhóm chồng lấn.
- Chỉ đề xuất thử tiếp khi bảo toàn hit B4a + P1, không vi phạm cap, không mất gold B0 ở từng query case hoàn chỉnh và tăng ít nhất một gold duy nhất so với B0 trên mẫu hoàn chỉnh. Báo riêng chi phí cơ hội trên E1. Nếu không đạt, kết luận rõ nguyên nhân và giữ B0. Không tự mở rộng scope. Kết quả trên mẫu đã biết chỉ có tính thăm dò.
- Dùng phân bổ request ID R2.2 khi có. Tách chi phí cặp giữ, loại, thêm mới, navigation chung, retry và unknown. Bốn retry thiếu usage vẫn UNKNOWN. Tách hit đã chọn, nguồn thực resolve được, byte sau fit và verdict. Không cấp receipt hay giả định hit mới được phép gửi model. Không suy F1, tiết kiệm live hay chi phí cặp mới từ số cặp.

Giao REPORT.md, POLICY_COMPARISON.csv, GOLD_PATHS.csv, EVIDENCE_DIFF.csv, COST_LIMITS.md, script, test và lệnh tái hiện. Giữ dữ liệu lớn ngoài Git. Main review diff, commit và push riêng trên nhánh này. **Dừng sau R2.3, chưa làm R3.**
