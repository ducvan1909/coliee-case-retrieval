# Prompt Codex Retrieval Quality · R2.4 phân bổ passage theo query case

Tiếp tục `codex/retrieval-quality` tại `C:/Users/ducva/.codex/worktrees/retrieval-quality/coliee-case-retrieval`, HEAD `4e028aac044b165265a60fce83df80d440f285df`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–3, 6–8 trên main `E:/Git/coliee-case-retrieval`. Kiểm root, status, import, AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md. Không merge main. Không cần chờ AG.

## Ranh giới

Chỉ thêm prototype dưới pipeline_v2/reviews/cm4_quality_r2_4 và cập nhật CM4_CURRENT.md trên nhánh. Implementer phụ trách policy và replay adapter, tester độc lập viết tests trong thư mục con tests và kiểm code cuối. Main quản lý kiểm toán luồng chạy, chấm selection và báo cáo. Đọc R1, R2, cm4_quality_r2_3, shortlist_policy.py, DualSearch.finish và consumer. Tái dùng adapter R2.3 nếu phù hợp. Không sửa artifact cũ, production, CLI, pins, pool, model, reranker hoặc cap runtime. Không gọi retrieval mới, inference, deploy hoặc thao tác campaign.

## Bước 1 · Khả năng thực thi

1. Tái hiện B0, B4a + P1 và hai biến thể R2.3 trên 86 search query. Đối chiếu B4d + P1 lịch sử riêng, kể cả vượt cap. Kiểm đủ điểm trước cắt, run, thứ tự, binding và hit refs. Thiếu thì báo UNKNOWN và không tự bù điểm. Không đọc gold, verdict, chi phí hoặc file kết quả có nhãn trong policy.
2. Lần theo lúc tạo search query, có điểm, cấp passage, mở Review và resume. Xác định có biết trước số lượt, thứ tự và điểm hay không. Báo rào cản thật nếu thay đổi lịch sử đã làm search query sau phụ thuộc quyết định trước. Tách replay cố định khỏi khẳng định thực thi được. Không chứng minh được thứ tự thì chỉ mô phỏng và ghi giới hạn.
3. Ngân sách mỗi run × query case bằng tổng số hit B0 thực có, không vay giữa query case hoặc cohort. Tính cả hit lặp giữa search query. Giữ riêng số cặp cần Review. Không giả định tổng hit bằng nhau dẫn đến chi phí bằng nhau.

## Bước 2 · Prototype độc lập với nhãn

Dùng B4a + P1 làm tập khởi đầu. Bảo toàn toàn bộ hit, ref, span và thứ tự tương đối của từng candidate case được giữ. Mỗi bổ sung từ pool đã chấm phải có source rank, ref và binding tới chính search query đó. Nếu phục hồi candidate case bị B4a loại trong Top 10, trả đủ nhóm hit B0 theo P1, tính đủ chi phí nhóm. Với candidate case ngoài B0 dùng hit hợp lệ đầu tiên, đánh dấu quyền đọc chưa kiểm. Không gọi hit mới là P1.

| Biến thể | Cách phân bổ |
|---|---|
| R2.4a | Chia ngân sách dư cho search query có tín hiệu còn nhiều ứng viên sát ngưỡng. Xếp trong từng search query theo rank R1 |
| R2.4b | Giữ cách phân bổ a, ưu tiên candidate case chưa được cấp cho query case. Không xóa evidence trùng ID từ search query khác |
| R2.4c | Kết hợp độ mới với mức tập trung điểm trong từng search query. Không mặc định điểm giữa các search query đã hiệu chuẩn |

Trước khi chấm, cố định công thức, thứ tự hòa điểm, ngưỡng, cách xử lý score suy biến, giới hạn mỗi lượt thử, điều kiện dừng và checksum code. Không tinh chỉnh theo ID hoặc gold đã biết. So sánh từng biến thể theo hai chế độ.

- **Tuần tự** chỉ tiêu phần B0 của lượt hiện tại cộng số dư đã tích lũy từ trước. Không nhìn điểm, selection, số dư hay số lượt tương lai chưa có. Đảm bảo tổng chi không vượt tổng B0 ở mọi tiền tố. Không thu hồi hit đã cấp. Kiểm cùng prefix, thay đổi suffix thì quyết định trước đó giữ nguyên.
- **Biết trước toàn bộ điểm** phân bổ trong tổng B0 của một query case. Chỉ là mô phỏng nếu cần chờ đủ các lượt. Báo độ trễ và thay đổi luồng cần thiết. Không dùng kết quả này để duyệt chế độ tuần tự.

Khi không còn chỗ, ghi rõ giới hạn của cả hai chế độ. Làm thêm một phép đo đánh đổi riêng trên dữ liệu trước Review, thay nguyên nhóm candidate case ưu tiên thấp bằng nhóm mới vừa ngân sách. Ghi từng ref bị mất, đường đến gold và TP lịch sử sau khi khóa selection. Không thu hồi evidence đã giao trong mô phỏng tuần tự. Không trộn phép đo này vào kết quả bảo toàn P1 hay dùng để qua gate.

## Nghiệm thu và bàn giao

- Test thiếu/sai điểm, ties, ID lặp khác ref, nhóm không vừa chỗ, ngân sách bằng 0, tất cả lượt đầy, không vay chéo, hoán đổi suffix, determinism, checkpoint/resume mô phỏng, không mutation và không rò nhãn. Chạy venv repo, test mới cùng test_shortlist_policy, test_shortlist_evidence, test_dual_search và regression liên quan.
- Cố định config, input, code và selection checksum trước khi evaluator nối gold, verdict và usage. Báo riêng Production 5, E1 2 ghép cặp, partial 006926. Đối chiếu B0 473/203/124 cặp, 510/210/140 hit. Ghi theo từng query case tổng hit, số lượt trên 10, cặp, candidate case duy nhất, gold thêm/mất, ref và đường gold mất dù union giữ nguyên. Giải thích 036378.txt, 097343.txt, 031058.txt và trường hợp E1 ngoài pool. Không cộng cohort chồng lấn.
- Chỉ đề xuất thử tiếp chế độ tuần tự khi bảo toàn tập khởi đầu, không vượt ngân sách, không mất gold B0 ở bất kỳ query case hoàn chỉnh và thêm ít nhất một gold duy nhất trên nhóm hoàn chỉnh. Nếu chỉ mô phỏng toàn điểm đạt, báo phụ thuộc kiến trúc. Báo cả rủi ro mất evidence so với B0. Không tự mở R3.
- Tách chi phí cặp giữ, loại, mới và navigation, không tính trùng. Bốn retry thiếu usage, chi phí cặp mới, quyền đọc, byte sau fit hoặc verdict chưa kiểm đều UNKNOWN. Ghi CPU/wall và lệnh tái hiện. Giao REPORT.md, FLOW_AUDIT.md, POLICY_COMPARISON.csv, BUDGET_TRACE.csv, GOLD_PATHS.csv, EVIDENCE_DIFF.csv, script và tests. Main review diff, commit/push nhánh riêng, không đưa dữ liệu lớn vào Git. **Dừng sau R2.4 kể cả khi không đạt.**
