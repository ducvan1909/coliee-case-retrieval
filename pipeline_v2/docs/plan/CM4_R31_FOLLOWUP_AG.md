# Prompt AG · Kiểm độc lập sau R3.1 Phần B

Đọc AGENTS.md, CM4_CURRENT.md và [mục 6.6](CM4_QUALITY_EXPERIMENTS_CODEX.md) từ main. Chỉ offline. Bảo toàn gói B2, Phần A và Phần B. Xuất sang thư mục local mới, không đổi công cụ, không sửa file đã khóa, không inference, retrieval, prepare, deploy, resume hoặc gọi provider.

## Làm ngay khi được giao

1. Kiểm độc lập 52 lượt sau kết luận dương và 20 lượt không thêm byte. Tách request duy nhất, giao nhau và chi phí, lần thay đổi state, need, release, quyền đọc, receipt và hành động phụ thuộc. Không chứng minh được tương đương thì để UNKNOWN. Giữ riêng hai HTTP 502. Không loại 125 episode khác need.
2. Xác minh ba FP nghi trùng bản thể bằng nguồn, citation, vai trò, ngày và đoạn đối chiếu khi có. Phân biệt cùng nội dung, cùng quyết định, bản dịch và án chỉ trích dẫn. Báo độ chắc chắn và bằng chứng mâu thuẫn. Giữ nguyên bảng điểm theo ID. Không biến trường hợp nghi ngờ thành TP.
3. Lập danh sách nguồn có thể cung cấp origins, open_ref và trạng thái trước Review cho 51 nhóm. Chỉ kiểm kê, không sinh quyền hoặc phục hồi run. Lưu checksum và kết quả độc lập trước khi đọc output prototype.

## Sau từng bàn giao

- R3.1.1 dùng CLI nguyên bản theo AG_HANDOFF trên manifest gốc cm4_r31_reconciliation_20261219/r31_manifest.json có evaluation nguyên byte. Xác minh checksum trước và sau, 102/102 shortlist, 153/124/29, 510/510 hit BASELINE lịch sử và hai CSV giống bản tham chiếu. Không bỏ evaluation hay strip BOM. Nếu lỗi, giữ log và trả blocker.
- R3.1.2 kiểm từng lớp trên bản sao cách ly theo CLI. Tách BASELINE và CONTEXT, dữ liệu xác minh được, dữ liệu thiếu và trường chỉ có sau inference. Không tự gán state hoặc lấy quyền từ BASELINE cho CONTEXT.
- Q3.1 so đề xuất prototype với audit độc lập sau khi khóa kết quả. Kiểm cả 4 TP, 7 FP, 8 FN theo đúng tầng. Báo trường hợp không đánh giá được và chi phí đọc bổ sung chưa biết.

Mỗi mốc lưu lệnh, commit, input digest, log, diff và báo cáo. Không đợi nhánh kia để trả blocker. Kết luận có thể xây phép thử cô lập nào, còn thiếu gì và cần chốt gì trước inference. Dừng trước R3.2.
