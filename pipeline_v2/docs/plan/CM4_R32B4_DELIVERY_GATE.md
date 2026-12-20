# R3.2b.4 · Kiểm bằng chứng thực sự có trong payload

Đã duyệt ngày 21/12/2026. Hai bên bắt đầu song song. Giữ nguyên ba snapshot, PLAN.json, pins, ledger và báo cáo lịch sử. Không bỏ kiểm, không triển khai 3b, không prepare, inference hoặc đổi production. Đọc [kết quả mục 6.11](CM4_QUALITY_EXPERIMENTS_CODEX.md), REPORT.md và PATCH_GUARD_REVIEW.md của 21be012 trên codex/r32b-runtime-compat.

## Codex · Thử guard ở ranh giới gửi

Dùng worktree codex/r32b-runtime-compat có sẵn, base 21be012cf541cb323a247ce68c4c13a5881802a6. Đọc hướng dẫn này từ main. Main giao implementer phần prototype trong pipeline_v2/experiments/cm4_r32_runtime_compat/ và tester độc lập phần tests/ của module, kiểm lại bản cuối. Không thay oracle gốc. Bàn giao REPORT.md, AG_HANDOFF.md và lệnh tái hiện trong pipeline_v2/reviews/cm4_quality_r3_2b_4/. Kiểm diff, commit và push nhánh. Dừng sau R3.2b.4.

1. Dùng fixture/mock trên nhánh tương thích. Truy vết từ canonical excerpts qua fit, payload cuối, request admission, transport, receipt, commit, cấp quyền cite và restore. Đo cả fitter gốc và fault injection riêng. Kiểm trước thời điểm sớm nhất có thể ghi nhận delivery thành công hoặc gửi ra mạng.
2. Kiểm khả năng đặt guard ngoài runtime cũ, không sửa mã đã pin. Chỉ cho phép gửi nếu chứng minh được mọi ref mà host sẽ ghi đã giao có đúng đoạn và scope trên payload cuối. Kiểm ánh xạ alias, nguồn, hash, offsets, nội dung và revision. Không tìm chuỗi đơn thuần. Gắn quyết định với đúng bytes gửi, request ID và receipt. Với mismatch hoặc không đủ evidence phải chặn trước gửi, không tạo delivery và không tự retry. Không sửa receipt sau commit.
3. Kiểm positive control có đủ bốn đoạn, bỏ toàn bộ, bỏ một phần, trùng text khác nguồn, alias sai, span cắt, đổi payload sau kiểm, stale receipt, lỗi provider, crash/resume và đường retry. Đo số lần gọi transport mock, thay đổi delivered, quyền cite, tiến triển và trạng thái sau restore. Chạy độc lập cả ba phiên bản. Kiểm tiếp các guard chưa nghiệm thu theo báo cáo mốc 3a.
4. Nếu không có điểm chặn bao phủ mọi đường hoặc fit hợp lệ thường xuyên loại excerpt, báo không khả thi. Trình phương án tạo runtime con có phiên bản mới, giữ provenance cha và đối chứng BASELINE/CONTEXT chung. Không tự migration hoặc thay pins. Bàn giao test, CLI, điều kiện không hỗ trợ và đánh giá khả năng pilot. Dừng trước 3b.

## AG · Đo ảnh hưởng lịch sử song song

Dùng đúng năm query case và hai run trong [phạm vi pilot](CM4_R32B_PILOT_AG.md), kiểm toàn bộ lịch sử của từng query case, không giới hạn ở search query đầu. Đối chiếu prefix đã kế thừa để tránh đếm trùng continuation. Lưu bảng theo request và ref, tổng hợp, lệnh tái hiện và checksum vào thư mục local mới. Khóa kết quả độc lập trước khi so với prototype. Không dùng provider hoặc sửa nguồn.

Dùng bản sao chỉ đọc của 5 ledger, admission, request cuối thực gửi và receipt. Không gửi lại. Kiểm cả prefix Survey và Review, tách lần gửi lỗi, retry và UNKNOWN. Với từng request, so ref host ghi đã giao với đoạn thực sự xuất hiện sau fit, xét cả ref đã có từ trước, alias và định dạng gộp. Thiếu bản cuối hoặc thiếu binding ghi UNKNOWN. Không dùng canonical manifest để tự xác nhận delivery. Phân biệt có mặt trong request với model thực sự sử dụng.

Xuất theo runtime và query case số request kiểm được, số ref ghi thừa, ref thực sự mới, sai khác đầu tiên, ảnh hưởng đến quyền cite và evidence của TP/FP/FN. Kiểm riêng 61 gợi ý query case được ghi từng giao và các prefix pilot. Giữ nguyên bản audit mù, ghi đính chính offsets riêng. Chưa kết luận tác động F1 khi không có đối chứng. Dừng trước prepare.

## Điều kiện quyết định tiếp

Chỉ xem xét mở lại 3b sau khi có bằng chứng guard bao phủ đường gửi thật, không có delivery sai trong các ca kiểm, không làm kẹt workload bình thường và các prefix dùng lại có nguồn đáng tin cậy. Nếu cần runtime mới, trình phạm vi migration và cách kiểm tương đương trước khi chạy.
