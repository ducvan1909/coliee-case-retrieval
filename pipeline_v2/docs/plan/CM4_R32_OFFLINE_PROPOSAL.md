# R3.2a và Q3.1.1 · Kế hoạch và ba prompt đã duyệt

Trạng thái ngày 19/12/2026 · Đã duyệt triển khai offline. Không chạy provider, retrieval, reranker, tạo campaign, đổi pins hoặc sửa runtime. Đọc [mục 6.6–7](CM4_QUALITY_EXPERIMENTS_CODEX.md) và REPORT_CHECKPOINT_VERIFICATION.md trong pipeline_v2/reviews/cm4_r31_ag_checkpoint_verification_20261219/ tại main.

Hai nhánh Codex làm song song. Mỗi nhánh đọc AGENTS.md và CM4_CURRENT.md, kiểm thử độc lập bản cuối, review diff, commit và push đúng nhánh. Bàn giao REPORT.md, AG_HANDOFF.md, CLI PowerShell với placeholder, schema, test và giới hạn. AG kiểm từng nhánh ngay khi có bàn giao. Không đợi nhánh còn lại để báo blocker.

## Bằng chứng và lựa chọn

R3.1.1 đạt 102/102 shortlist và xử lý BOM nguyên byte. R3.1.2 gặp hai vấn đề riêng. Manifest gốc trỏ ra ngoài outer source nên CLI trả INVALID. Bản chẩn đoán captures rỗng trả INCOMPLETE, 0/102. Kiểm kê SQLite xác nhận cả 51 nhóm thiếu raw execute_branch và cm4-dual-prepared-v1. Vẫn có 51 observation BASELINE gốc, 3.847 passage kèm open_ref và origins, cùng vector B2 đã khóa. Không nới validator cũ.

Đã chọn adapter cm4-b2-pool-scored-v1 cho phép thử Review với đầu vào cố định. Nếu thiếu nguồn hoặc không tái hiện được hành vi BASELINE, dừng phần bị ảnh hưởng và báo bằng chứng. Không tự chạy lại Retrieval để bổ sung dữ liệu.

## Prompt Codex Retrieval · R3.2a offline

Làm từ codex/retrieval-quality tại 69b83f7. Đọc R3.1.1, R3.1.2, DualSearch.finish, consumer ToolResult và cách khởi tạo passage_session. Main giao implementer module mới pipeline_v2/experiments/cm4_r32_pool/ và tester độc lập phụ trách tests/ bên trong. Bàn giao tại pipeline_v2/reviews/cm4_quality_r3_2a/. Chỉ fixture/mock.

1. Tách manifest gốc bất biến và inventory capture bên ngoài. Xác minh từng root và hash độc lập, không mở rộng quyền đọc ngoài inventory. Giữ hash bytes gốc và kiểm lock, replacement, alias, signature, thứ tự theo R3.1.1.
2. Ghép theo run, query case, need, search query, ref, source hash, span, mapping và vị trí document đã xác minh. Không ghép chỉ bằng text hoặc điểm. Phân biệt origins tĩnh với handle chỉ hợp lệ trong phiên. Không sao chép quyền hoặc receipt. Không bịa branch hits, prepared hay backend ID. Ghi SYNTHESIZED_FROM_LOCKED_B2_POOL ở metadata host.
3. Tái dựng BASELINE trước, đối chiếu với observation đã lưu. So từng trường ảnh hưởng tới model, thứ tự, preview, mapping, metadata và hành vi của consumer. Tách khác biệt điểm lịch sử và B2, không bỏ qua nếu thay đổi input. Định nghĩa trước danh sách trường động được phép khác và báo cả diff thô. Chặn nhóm sai binding. Chỉ dựng CONTEXT cho nhóm đạt, đối chiếu B2 độc lập. Giữ nhãn reconstructed riêng với strict replay.
4. Kiểm trên fixture trạng thái ngay trước search đầu với source gate approved. Bảo toàn Survey, quyền và evidence hợp lệ sẵn có, không reset toàn bộ. Hai bản sao độc lập, khởi tạo session qua host. Test ref sai phiên, hash sai, đảo thứ tự, văn bản trùng, thiếu nguồn, lịch sử phân kỳ, rò state và truy cập ngoài inventory. Chỉ xuất ma trận readiness, không cấp quyền chạy.

## Prompt Codex Review · Q3.1.1 offline

Làm từ codex/review-quality tại 8c23ea3. Đọc schema và CLI Q3.1. Main giao implementer adapter mới pipeline_v2/experiments/cm4_q311_history/ và tester phụ trách tests/ bên trong. Bàn giao tại pipeline_v2/reviews/cm4_quality_q3_1_1/. Dùng fixture, giữ nguyên logic advisory và runtime.

1. Dựng input theo thời điểm trước từng quyết định từ export có provenance. Chỉ dùng evidence đã hiển thị và grant còn hiệu lực, kiểm chủ thể, target_span, quote lồng và trường hợp tòa chấp nhận lập luận trích dẫn. Không tự suy grant từ hit_ref. Thiếu dữ liệu ghi UNKNOWN. Không lấy gold, verdict, trace tương lai hay bảng Q31_GOLD_FP_FN_COVERAGE làm đầu vào. Tách bước tạo signal khỏi bước áp dụng advisory. Báo riêng signal cần con người khai báo để tránh đánh giá vòng tròn.
2. Xuất coverage theo episode, gợi ý đọc hợp lệ, thiếu quyền, thiếu mục tiêu và cảnh báo có thể ảnh hưởng TP. Không dùng số lỗi có thể mô tả bằng signal để kết luận đã phát hiện hoặc sửa được lỗi.
3. Tách kiểm 3 read_case_passages và 9 read_query_citation_context. So trace đối chứng có và không có bước trên fixture cách ly gồm feedback, thứ tự request, quyền, receipt, state và payload kế tiếp. Dừng ở sai lệch đầu, thiếu trace giữ UNKNOWN. Không cắt 60 lượt cần thay contract. Không tuyên bố tiết kiệm live. Hoãn riêng 303 lượt cần thiết kế lại.

## Prompt AG · Sau khi có từng CLI

Giữ nguyên gói cũ, xuất sang thư mục mới, ghi SHA, lệnh, checksum và blocker theo nhánh. Kiểm Retrieval trên 51 nhóm, 510 hit từng phía. Kiểm riêng khả năng khởi tạo ở 5 nhóm đầu. Đối với 46 nhóm sau, chỉ kiểm đầu vào tĩnh. Không chuyển state BASELINE sang CONTEXT. Kiểm Review trên 473 episode, khóa output trước khi ghép nhãn. Báo 4 TP, 7 FP và 3 FN đã vào Review. Năm FN ngoài shortlist tách riêng. Không tạo campaign hoặc chạy model. Kiểm 12 thao tác theo request ID, giữ UNKNOWN khi thiếu trace đối chứng. Báo riêng từng nhánh và dừng trước khi chuẩn bị pilot.

## Điều kiện trước khi xin chạy thật

Năm search query đầu có 49 cặp BASELINE và 45 cặp CONTEXT. Gold xuất hiện ở BASELINE là 064454.txt và 092108.txt. CONTEXT thêm 063754.txt ở nhóm đầu, song BASELINE cũng tìm được án này ở nhóm sau. 036378.txt chỉ được thêm ngoài năm nhóm đầu. Vì thế pilot chỉ kiểm kỹ thuật.

Đã chọn pilot kỹ thuật 5 nhóm đầu, mỗi query case một nhóm, rồi mở rộng tới tổng 51 nhóm nếu đủ điều kiện và được cấp quyền. Giữ hai nhánh độc lập, cùng Survey, lịch search query và Review gốc, Case Profile OFF, advisory OFF. Mỗi nhánh tự sinh state, quyền đọc và receipt. Nếu lịch cố định không hợp lệ sau phân kỳ, ghi sai khác và dừng thay vì ép state. Chỉ tiếp tục pilot nếu có cơ chế tương thích đã kiểm, không chạy lại lượt đã gửi. Chỉ chấm F1 toàn mẫu khi đủ năm query case hoàn chỉnh. Chưa duyệt chạy thật.
