# Prompt AG · Kiểm độc lập sau R3.1 Phần B

Đọc AGENTS.md, CM4_CURRENT.md và [mục 6.6](CM4_QUALITY_EXPERIMENTS_CODEX.md) từ main. Chỉ offline. Bảo toàn gói B2, Phần A và Phần B. Xuất sang thư mục local mới, không đổi công cụ, không sửa file đã khóa, không inference, retrieval, prepare, deploy, resume hoặc gọi provider.

## Tiếp tục từ audit đã khóa ngày 19/12

Đã hoàn thành kiểm độc lập trong pipeline_v2/reviews/cm4_r31_ag_independent_audit_20261219/. Giữ nguyên 10 checksum. Không làm lại phần độc lập bên dưới. Dùng checkout cách ly đúng từng SHA và AG_HANDOFF.md trong các thư mục tương ứng dưới pipeline_v2/reviews/. Ghi output mới bên ngoài nguồn.

| Mốc | Commit | Thư mục bàn giao |
|---|---|---|
| R3.1.1 | fdf67e3f9bd9656709624e1a48bc9ee2cc1a7584 | cm4_quality_r3_1_1 |
| R3.1.2 | 69b83f7cb06e0fc14b712b84f2d13e60edf68c59 | cm4_quality_r3_1_2 |
| Q3.1 | 8c23ea32e81e9596b1d5cd33a922f41ef860ec2f | cm4_quality_q3_1 |

Kiểm R3.1.1 trước R3.1.2. Q3.1 có thể làm độc lập. Nếu gặp blocker, trả ngay log và tiếp tục phần không bị ảnh hưởng.

### Trọng tâm kiểm chứng sau bàn giao

1. Kiểm manifest R3.1 gốc có BOM trước. Khi đóng gói inspection, giữ nguồn bất biến. Nếu đường source_root của manifest gốc không tương thích outer source, ghi lỗi cụ thể, không sửa manifest gốc hoặc nới kiểm hash.
2. Dùng PRE_REVIEW_SOURCES_51_GROUPS.csv truy ngược scored_passages trong events.sqlite3 chỉ đọc. Kiểm 3.847 passage và cả hai tập 510 hit. Đối chiếu ref, origins, hash, span, selector M3, decision, preparation, thứ tự và prefix theo schema. Phân biệt preview gốc với preview tính lại bằng producer đúng phiên bản. Không tự tạo capture, session hoặc quyền. Nếu thiếu packet, báo lớp đầu tiên thiếu, producer và ví dụ đã lọc. Không ép gói thiếu thành hợp lệ.
3. Báo số nhóm replay được trên 5 nhóm đầu và 46 nhóm sau, riêng BASELINE và CONTEXT. Kiểm BASELINE trước. Dùng cùng prefix lịch sử cho so sánh cục bộ khi hợp lệ. Sau phân kỳ, không coi prefix BASELINE là state đã quan sát của CONTEXT. Phân biệt thiếu artifact, validator chưa hỗ trợ và trạng thái chỉ có khi chạy mới. Exit 3 INCOMPLETE kèm MISSING.csv khác exit 2 INVALID. Ngay cả exit 0 cũng chưa cấp quyền Review.
4. Q3.1 đối chiếu từng ID của 52 + 20 lượt với TURN_AUDIT_72.csv, kiểm 0 giao, 72 đổi context, 32 đổi lifecycle, hai HTTP 502 riêng. Phân biệt lỗi contract khi bỏ action với ảnh hưởng lên verdict chưa biết. Không giả lập omitted trace thành dữ liệu thật. Phần quality chỉ dùng thông tin đã thấy và quyền có thật tại thời điểm quyết định. Khóa gợi ý trước khi nối nhãn. Tách số episode đủ điều kiện, thiếu grant, gợi ý đúng, thừa, bỏ sót và nguy cơ ảnh hưởng TP. Không coi 5 FN ngoài Top 10 lịch sử là lỗi Review.
5. Báo riêng 050745.txt so với 030760.txt và cặp 003821.txt, 004608.txt so với 063754.txt. Đối chiếu chênh 89 và 110 episode đổi span theo định nghĩa, nguồn và danh sách ID. Nêu điều kiện còn thiếu cho thử nghiệm cô lập và thử tuần tự đủ năm query case. Không chạy thử nghiệm mới.

## Lịch sử kiểm độc lập đã hoàn tất

1. Kiểm độc lập 52 lượt sau kết luận dương và 20 lượt không thêm byte. Tách request duy nhất, giao nhau và chi phí, lần thay đổi state, need, release, quyền đọc, receipt và hành động phụ thuộc. Không chứng minh được tương đương thì để UNKNOWN. Giữ riêng hai HTTP 502. Không loại 125 episode khác need.
2. Xác minh ba FP nghi trùng bản thể bằng nguồn, citation, vai trò, ngày và đoạn đối chiếu khi có. Phân biệt cùng nội dung, cùng quyết định, bản dịch và án chỉ trích dẫn. Báo độ chắc chắn và bằng chứng mâu thuẫn. Giữ nguyên bảng điểm theo ID. Không biến trường hợp nghi ngờ thành TP.
3. Lập danh sách nguồn có thể cung cấp origins, open_ref và trạng thái trước Review cho 51 nhóm. Chỉ kiểm kê, không sinh quyền hoặc phục hồi run. Lưu checksum và kết quả độc lập trước khi đọc output prototype.

## Sau từng bàn giao

- R3.1.1 dùng CLI nguyên bản theo AG_HANDOFF trên manifest gốc cm4_r31_reconciliation_20261219/r31_manifest.json có evaluation nguyên byte. Xác minh checksum trước và sau, 102/102 shortlist, 153/124/29, 510/510 hit BASELINE lịch sử và hai CSV giống bản tham chiếu. Không bỏ evaluation hay strip BOM. Nếu lỗi, giữ log và trả blocker.
- R3.1.2 kiểm từng lớp trên bản sao cách ly theo CLI. Tách BASELINE và CONTEXT, dữ liệu xác minh được, dữ liệu thiếu và trường chỉ có sau inference. Không tự gán state hoặc lấy quyền từ BASELINE cho CONTEXT.
- Q3.1 so đề xuất prototype với audit độc lập sau khi khóa kết quả. Kiểm cả 4 TP, 7 FP, 8 FN theo đúng tầng. Báo trường hợp không đánh giá được và chi phí đọc bổ sung chưa biết.

Mỗi mốc lưu lệnh, commit, input digest, log, diff và báo cáo. Không đợi nhánh kia để trả blocker. Kết luận có thể xây phép thử cô lập nào, còn thiếu gì và cần chốt gì trước inference. Dừng trước R3.2.
