# Prompt Codex · Q2.2 · Hồ sơ định danh nội bộ

Tiếp tục `codex/review-quality` ở `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval` từ Q2.1 `41eb361c0a850ed88ab0a7abe8bb6abd3d3f4145`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–5 và 8 từ main tại `E:/Git/coliee-case-retrieval`. Kiểm tra root, trạng thái, HEAD, import, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md của nhánh. Không tạo lại nhánh, merge main hay đụng file của R2 và AG.

**Chỉ triển khai Q2.2.** Làm bộ trích xuất CPU và validator dùng chung cho query case và candidate case. Kết quả chỉ ở host. Chưa tạo payload model, thay prompt, thêm tool, tạo cache production hay thực hiện Q2.3. Không chờ AG và không xem tập tham chiếu AG trong lúc phát triển.

## Phạm vi

Đọc báo cáo `pipeline_v2/reviews/cm4_quality_q2_1/REPORT.md`, source store, `whole_case_source_index.py` và các consumer liên quan. Trong `pipeline_v2/experiments/context_manager_v2/`, implementer chỉ thêm `case_identity_profile.py` và nếu cần `case_identity_extractor.py`. Dùng adapter cho API index hiện có, giữ đúng ID và vai trò nguồn, không gán candidate case thành query case trong dữ liệu. Nếu cần sửa API Q2.1, báo ca tái hiện và đề xuất trước khi mở rộng. Tester độc lập chỉ thêm `tests/test_case_identity_profile.py`. Main kiểm diff, ghi REPORT.md, bảng kết quả nhỏ và script tái hiện dưới `pipeline_v2/reviews/cm4_quality_q2_2/` cùng CM4_CURRENT.md trên nhánh này. Tối đa hai subagent.

## Contract host

1. Nhận byte nguồn và index đã kiểm hoặc dựng một lần bằng adapter. Kiểm ID, phiên bản và hash trước khi dùng. Không serialize toàn index vào profile. Mỗi giá trị gắn với nguyên văn, khoảng byte UTF-8 nửa mở, nguồn, phương pháp trích, trạng thái và ref có thể resolve. Cho phép trỏ tới nguồn ở cấp profile thay vì lặp hash từng trường. Giữ version extractor/profile để tái hiện.
2. P0 gồm case_name, decision_date, decision_year, court, judges, neutral_citation, reporter_citations. P1 gồm docket_number, parties, case_aliases, judgment_author, language, decision_type. Thử trích P0 trước. Trường P1 chưa hỗ trợ phải đánh dấu unchecked, không tự điền. Không tạo holdings, relevance hoặc verdict.
3. Tách trạng thái giá trị explicit, inferred, suppressed, conflicting, unknown khỏi mức kiểm tra unchecked, partially_checked, checked. Với nhiều giá trị giữ liên kết từng giá trị với từng nguồn. Giữ các giả thuyết xung đột. Ghi nhận năm dẫn xuất từ ngày đúng provenance, không biến ngày xét xử thành ngày quyết định. Suppressed phải có căn cứ cho đúng trường, không tự phục hồi tên hay gán cùng một marker cho mọi trường.
4. Phân biệt thông tin của chính bản án, quyết định đang bị xem xét, án được trích lại và phát biểu của các bên. Một regex match chỉ tạo ứng viên. Yêu cầu căn cứ về vị trí và chủ thể trước khi ghi explicit. Khi không đủ căn cứ, giữ unknown hoặc inferred có lý do. Không dùng gold, lịch sử verdict hay ID án để mã hóa ngoại lệ.
5. **source_hash bắt buộc ở host, cấm đưa vào phần Case Profile gửi model.** Không nối profile vào request, instructions, schema, tool descriptions, feedback hoặc prompt sửa lỗi. Không tạo DTO công khai dùng chung với object nội bộ. Trong REPORT ghi ma trận trường nội bộ và trường có thể đưa vào Q2.3 theo mục 3 của kế hoạch, kèm lý do. Kiểm thử không phát sinh thay đổi payload hiện hành. Kiểm tra rò metadata qua bản render thật thuộc Q2.3.

## Nghiệm thu

- Fixture độc lập gồm tiếng Anh, Pháp và song ngữ, nhiều ngày, nhiều thẩm phán, tên bị che, ngày hành chính, citation lồng, đoạn đầu thiếu marker, footnote và chữ ký. Test nhầm vai trò, hash/version sai, span sai nguồn, Unicode, bằng chứng mâu thuẫn, tái sử dụng index, dữ liệu trống và tính xác định. Không tự coi vùng Q2.1 bỏ sót là thông tin không tồn tại.
- Chạy test mới cùng test_whole_case_source_index, test_quality_review_routing, test_review_evidence_lifecycle và regression liên quan trên code cuối bằng venv repo. Báo riêng số lỗi cũ, skip và thiếu asset. Đo CPU, wall, bộ nhớ, kích thước index/profile, tách dựng mới và dùng lại index. Ghi rõ đâu là fixture, đâu là lịch sử.
- Chỉ đánh giá trên fixture phát triển và nguồn lịch sử đã biết. Không đọc output mới của AG trước khi chốt commit. Bàn giao API, lệnh chạy offline theo đường dẫn nguồn có placeholder, cách xác minh evidence và phiên bản để AG có thể chấm sau. Không tuyên bố precision trên tập độc lập ở mốc này.
- Không inference, retrieval mới, chuẩn bị run, pin, seal, deploy hay migrate/resume. Main commit/push riêng nhánh `codex/review-quality`, báo commit và giới hạn. **Dừng sau Q2.2.**
