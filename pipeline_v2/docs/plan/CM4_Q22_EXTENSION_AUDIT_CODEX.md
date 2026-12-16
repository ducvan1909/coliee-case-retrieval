# Codex Review Quality · Audit mở rộng Case Profile sau Q2.2

Tiếp tục `codex/review-quality` tại `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval` từ `f03d4a16fb017bb85fc56b03fc609018bafb9503`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–5, 8 trên main tại `E:/Git/coliee-case-retrieval`. Kiểm root, HEAD, status, import path, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md. Không merge main. Không chờ AG.

## Câu hỏi cần trả lời

Nguồn nào ngoài header giúp xác định đúng ngày, năm, tòa, thẩm phán hoặc parties của chính bản án? Khi nào thông tin dễ thuộc về cấp dưới, quyết định bị kiện hoặc án viện dẫn? Có thể thu thêm bằng chứng với bao nhiêu byte và chi phí CPU? Việc thường thấy tên các bên có giúp phân biệt candidate case gần giống nhau trên fixture hay không?

## Phạm vi bắt buộc

- Chỉ đọc source store, whole_case_source_index.py, case_identity_profile.py, test hiện có và báo cáo Q2.1/Q2.2. Chỉ dùng fixture tự tạo và nguồn phát triển đã công khai trong benchmark Q2.2. Không mở tập tham chiếu, predictions, kết quả từng án hoặc script AG. Không đọc gold hay verdict. Không dùng ID để tạo ngoại lệ.
- Chỉ ghi dưới `pipeline_v2/reviews/cm4_quality_q2_2_extension_audit/` và cập nhật CM4_CURRENT.md trên nhánh. Implementer phụ trách script khảo sát vùng nguồn. Tester độc lập viết fixture, kỳ vọng và test riêng, kiểm lại script cuối. Main tổng hợp kết quả, review diff. Không sửa module, test runtime, API, prompt, cache, model, parser hoặc validator. Không tạo extractor thay thế.
- Dùng venv repo và Python -B. Chỉ đo offline. Không inference, retrieval mới, deploy, prepare, pin, seal, migrate hay resume.

## Cách kiểm tra

1. Lập bảng đường đi từ bytes đến index, vùng header được kiểm thật và các lý do trả unknown. Dùng Q2.2 nguyên trạng làm đối chứng. Ghi riêng vùng không được index nhận diện, vùng có index nhưng extractor chưa xét và vùng đã xét nhưng sai chủ thể.
2. Trước khi đo, cố định fixture EN, FR và song ngữ cùng expected spans và chủ thể. Mỗi vùng có ca dương và bẫy. So header đơn lẻ, thêm đoạn đầu, thêm phần kết/chữ ký, thêm footnote và kết hợp. Dùng API tra cứu hiện có, ghi cách xử lý thiếu marker hoặc vùng chồng lấn. Đếm byte duy nhất, không nhân đôi vùng. Phân biệt tìm thấy span với trích đúng giá trị.
3. Thử caption nhiều bên, tên che một phần, tổ chức trùng tên, đơn kháng cáo, nhiều ngày, judgment author khác hội đồng, lời trích của thẩm phán khác, footnote chỉ viện dẫn án khác và quyết định hành chính. Kiểm bất đồng giữa header và chữ ký. Không suy ngày quyết định từ ngày ký. Đề xuất điều kiện abstain và cách bảo toàn hai nguồn mâu thuẫn.
4. Với parties, tạo cặp candidate case dễ nhầm, gồm bên phổ biến lặp lại và tên bị che. So dữ kiện đã có với khi bổ sung parties. Ghi số cặp phân biệt thêm và cặp có nguy cơ đối chiếu sai. Không lấy kết quả giả lập làm precision thực.
5. Báo theo từng vùng số span đúng chủ thể có thể tiếp cận thêm, bẫy mới, byte tăng, CPU/wall, giới hạn test và rủi ro. Không mặc định phải đưa mọi vùng vào extractor. Kiểm digest module Q2.2 không đổi và chạy test audit độc lập.

## Bàn giao

Giao REPORT.md, REGION_MATRIX.csv, FIXTURE_RESULTS.csv, script, fixture, test và lệnh tái hiện. Xếp ưu tiên theo lợi ích và rủi ro từng trường, chỉ rõ phạm vi file dự kiến nếu có đợt sửa sau. Không gửi source_hash hay metadata nội bộ tới model. Commit và push tài liệu cùng audit nhỏ trên nhánh này. **Dừng trước sửa Q2.2 và Q2.3.**
