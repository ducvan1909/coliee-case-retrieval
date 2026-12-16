# Prompt Codex · Review Quality · Q2.1

Triển khai **chỉ Q2.1** theo [kế hoạch kỹ thuật](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–5 và 8. Đọc bản trên main tại `E:/Git/coliee-case-retrieval/pipeline_v2/docs/plan/`, kể cả khi nhánh thử chưa có tài liệu. Đọc AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md của checkout triển khai. Kiểm tra root, HEAD, worktree, trạng thái và import path.

Tiếp tục `codex/review-quality` tại `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval`, checkpoint Q1 `56c0d8e906f92a05f77e60fc8b1dab6cd16864ae`. Không tạo lại nhánh hoặc merge main. Bảo toàn công việc mới nếu đã có. Nhánh Retrieval Quality và AG chạy độc lập, không chờ họ.

## Đầu vào và phạm vi

Đọc báo cáo Q1 và CAPABILITIES.csv tại `pipeline_v2/reviews/cm4_quality_q1/`. Đối chiếu `citation_navigation.paragraphs`, `nearby_context`, `source_boundaries.py`, `compact_survey/source_repr.py`, map và store hiện có. Tìm theo symbol trước khi viết parser. Tham khảo audit `cm4_citation_intelligence_audit_20261216` ở main, đặc biệt TOOL_CAPABILITIES, CROSS_BATCH_DEPENDENCIES và prototype whole_case_source_index. Không import code audit vào production, không dùng annotation để quyết định vùng đánh dấu.

Main lập bảng khả năng hiện có, giao implementer tạo `pipeline_v2/experiments/context_manager_v2/whole_case_source_index.py`. Tester độc lập chỉ thêm `tests/test_whole_case_source_index.py` trong package đó. Main phụ trách `pipeline_v2/reviews/cm4_quality_q2_1/` gồm REPORT.md, benchmark nhỏ và lệnh tái hiện, cùng CM4_CURRENT.md trên nhánh này. Tối đa hai subagent. Nếu dùng lại được thành phần sẵn có thì viết adapter mỏng. Ngoài phạm vi chỉ đọc, báo blocker kèm ca tái hiện nếu cần sửa consumer.

## Sản phẩm

1. Tạo chỉ mục CPU độc lập từ toàn bộ byte nguồn query case. API nhận ID, phiên bản, hash mong đợi và bytes. Dùng đúng quy ước hash của store. Trả về bản ghi bất biến hoặc bản sao tách biệt cùng API tra cứu theo khoảng, số đoạn và vùng lân cận. Không phụ thuộc Survey domain hay candidate case. Tính một lần cho mỗi nguồn trong benchmark, không tạo cache production.
2. Lớp phân vùng phải khôi phục đúng toàn bộ bytes, kể cả khoảng trắng, preamble, phần giữa và đuôi không phân loại được. Tách lớp tín hiệu có thể chồng lấn cho paragraph, sentence, quotation, citation marker, suppression, attribution, header, footnote, judgment, chữ ký. Không ép gán nhãn khi mơ hồ. Giữ các đoạn trùng số theo thứ tự xuất hiện. ID ổn định theo nguồn, phiên bản và vị trí, offsets UTF-8 nửa mở, từ chối hash sai và cắt giữa ký tự.
3. Mỗi tín hiệu có span, nguồn, phương pháp và mức chắc chắn. Không tự gán danh tính, quan hệ viện dẫn hay verdict. Vùng trong chỉ mục chưa phải evidence đã hiển thị. Không thay writer snapshot, tool, prompt, schema, receipt, pending, guard hay action. Không thêm dependency runtime ngoài nhu cầu thực tế.
4. Dùng fixture có CRLF, Unicode, văn bản tiếng Pháp, thiếu marker, trùng số đoạn, footnote xa, trích dẫn lồng, ngoặc không đóng, header/footer bị che, nguồn rỗng và sai hash. Test tính xác định, không alias mutable, ranh giới, lookup ngoài batch và phục hồi nguyên văn. Đối chiếu lịch sử `024310.txt` với Footnote 1, `053591.txt` với header và các đoạn [18], [21] nếu có nguồn đúng hash. Không hardcode các vị trí này.
5. Báo riêng độ phủ byte và khả năng tìm đúng vùng. Đối chiếu annotation sau khi cố định output, báo số trúng/thiếu/thừa trên tập có mẫu số rõ, CPU, wall, bộ nhớ và kích thước index. Không suy chất lượng semantic từ phủ 100% byte. Không bịa dữ liệu còn thiếu.
6. Chạy test mới, test_source_boundaries, test_shared_query_source_context, test_quality_review_routing, test_review_evidence_lifecycle và test liên quan trên code cuối bằng venv repo. Tester kiểm độc lập. Ghi test lỗi/skip, không gán mọi lỗi cho fixture cũ. Nếu benchmark ghi file, chỉ ghi thư mục báo cáo trên nhánh này.

Không làm Q2.2/Q2.3, chưa inject index, chưa sửa lỗi release alias legacy của Q4. Không inference, retrieval mới, prepare campaign, pins, seal, migrate/resume hay deploy. Main kiểm diff, stage riêng file thuộc mốc, commit và push `codex/review-quality`. Báo commit, lệnh kiểm, kết quả, giới hạn và **dừng sau Q2.1**.
