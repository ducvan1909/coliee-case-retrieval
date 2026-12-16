# AG · Chấm độc lập Case Profile Q2.2

Thực hiện toàn bộ đánh giá offline này ngay khi nhận nhiệm vụ. Đọc AGENTS.md, CM4_CURRENT.md và [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 3, 5 và 8 tại main `E:/Git/coliee-case-retrieval`. Không cần chờ audit Codex.

## Đầu vào và cách ly

- Dùng đúng `f03d4a16fb017bb85fc56b03fc609018bafb9503` tại `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval`. Đọc REPORT.md và offline_profile.py trong `pipeline_v2/reviews/cm4_quality_q2_2/` tại commit này. Nhánh có thể tiến thêm do audit. Dùng bản xuất cách ly của commit nếu HEAD khác, kiểm đường dẫn import và digest module. Dùng venv main, Python -B. Không checkout/reset worktree đang dùng.
- Ở main, chỉ đọc `pipeline_v2/reviews/cm4_profile_reference_offline_20261216/`. Kiểm toàn bộ CHECKSUMS.sha256, inventory, split, source_version, hash byte nguồn, ANNOTATION_GUIDELINES.md và RESULTS/scoring_protocol.json trước khi chấm. Lệch checksum thì dừng chấm và báo lỗi. Không sửa nhãn. Ghi chú 516 ID từng gặp có 514 trong corpus, 000001.txt và 000003.txt ở ngoài. Kiểm lại 7.708 = 514 + 7.194. Đối chiếu trùng mẫu phát triển và kiểm lại near-duplicate giữa 90 án độc lập với nhau và với nguồn cũ bằng 5-gram Jaccard ≥ 0,70, bỏ bộ lọc chênh lệch độ dài khi xác minh. Báo rò rỉ nếu có, không tự đổi split.
- Chỉ ghi vào thư mục mới `pipeline_v2/reviews/cm4_profile_eval_f03d4a1/` ở main. Không sửa production, Git, dữ liệu tham chiếu, campaign hoặc pins. Không gọi provider, inference, retrieval hoặc deploy.

## Trình tự tái hiện

1. Cố định quy tắc chuẩn hóa và cách xử lý thiếu dữ kiện trước khi xem dự đoán. Tách script dự đoán chỉ nhận inventory kỹ thuật, nguồn và API khỏi script chấm dùng đáp án. Dự đoán không nhận split, labels, traps, verdict hoặc gold. Ghi checksum script, cấu hình và predictions trước khi so nhãn.
2. Với từng nguồn, gọi build_profile, validate_profile với đầy đủ expected bindings và resolve_ref từng giá trị. Kiểm cả query case và candidate case, so dữ kiện sau khi bỏ khác biệt binding hợp lệ. Chọn trước một vai trò để chấm chính, không nhân đôi mẫu. Kiểm hash, span UTF-8, literal và đúng chủ thể riêng. Giữ lỗi và timeout trong tổng mẫu. Không cho PASS nhờ bỏ dòng lỗi.
3. Áp dụng đúng protocol đã cố định. Báo riêng IND_REPRESENTATIVE 50, IND_CHALLENGE 40 và REGRESSION_AUDIT 30, nhóm hồi quy có cả kết quả gốc và khử trùng hai cặp. Tách EN, FR, song ngữ theo nhãn thật, ghi mẫu số nhỏ. Không gộp headline 120. Tách explicit và inferred. P1 unchecked chỉ báo trạng thái, không tính thành âm hoặc điểm đúng.
4. Với P0, báo số mẫu, độ phủ, precision, recall, F1, exact match, TP/FP/FN và tỷ lệ từ chối. Tách điểm trên trường có đáp án khỏi chỉ số bổ sung tính cả claim sai trên trường cần bỏ trống. Scalar sai giá trị tính cả FP và FN ở phép đo theo giá trị. Danh sách báo exact set và giao từng phần. Năm dẫn xuất không là bằng chứng độc lập. Mẫu số 0 ghi N/A. Không tính partially_checked của extractor là lý do loại dự đoán khỏi benchmark.
5. Chấm abstention trên unknown và suppressed riêng, hallucination khi bị che, sai chủ thể trên 45 bẫy và theo loại, cả trùng chữ nhưng khác nguồn. Ghi tỷ lệ trên toàn bộ bẫy và phần đã hỗ trợ. Phân biệt đúng do từ chối với nhận đúng chủ thể. Kiểm lại judges so với judgment_author khi có nhiều thẩm phán, chữ ký hoặc trích dẫn. Ghi tranh chấp nhãn vào file riêng, giữ nguyên điểm gốc.
6. Đo CPU, wall p50/p95/max, peak memory và lỗi cho dựng index mới so với tái dùng. Tách thời gian index, extractor, validator và scorer. Ghi điều kiện máy, warmup, lần lặp. Không quy đổi thành chi phí live.

## Bàn giao

Viết test scorer với scalar sai, danh sách khớp một phần, marker che, sai chủ thể, sai span, lỗi extractor và mẫu số 0. Giao REPORT.md, FIELD_METRICS.csv, HARD_NEGATIVE_RESULTS.csv, ERRORS.csv, PERFORMANCE.csv, CHECKSUMS.sha256, script và lệnh tái hiện. Báo từng trường nên giữ nội bộ, cần sửa hay đủ căn cứ thử tiếp, nêu mẫu số và lỗi nặng. Không đưa đáp án từng án cho nhánh đang audit. Không chỉnh extractor, không tự chấm lại phiên bản khác. **Dừng sau báo cáo Q2.2.**
