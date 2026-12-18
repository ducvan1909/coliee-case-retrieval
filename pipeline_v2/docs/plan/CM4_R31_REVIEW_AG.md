# Prompt AG · R3.1 · Audit hiệu quả Review độc lập

Bắt đầu ngay từ main. Đọc AGENTS.md, CM4_CURRENT.md, [kế hoạch mục 6.4–7](CM4_QUALITY_EXPERIMENTS_CODEX.md) và [quy ước](../CASE_TERMINOLOGY.md). Phần A không đợi Codex. Chỉ phân tích offline dữ liệu đã có. Không gọi provider, retrieval, rerank, deploy, prepare, seal, resume, thay pins, sửa code dự án hoặc chạy lại B2. Không đọc kết quả Codex R3.1 trước khi lưu đối chứng riêng.

## Phần A · Có thể bắt đầu ngay

1. Từ pipeline_v2/reviews/ dùng cm4_quality_funnel_audit_20261216/{RUN_INVENTORY.csv,GOLD_JOURNEY.csv}, cm4_review_decision_audit_20261216/REVIEW_DECISIONS.csv và trace, ledger, payload gốc được liên kết. Dùng cm4_r27e1_b2_run_20261218/ làm nguồn shortlist đã khóa. Kiểm 17 checksum, results_binding, continuation_result_binding và merged_complete. Giữ nguồn chỉ đọc. Ghi báo cáo vào thư mục local mới cm4_r31_review_audit_<timestamp>/, không commit dữ liệu vận hành.
2. Chỉ Production_complete, hai run và năm query case mục 6.2. Kiểm 23 + 28 search query, không gộp E1 hoặc partial. Chuẩn hóa khóa theo mục 6.5. Lưu bảng ánh xạ ID lịch sử. Đối chiếu độc lập hai danh sách refs theo từng search query, tính số hit ra/vào và cặp từ mapping có provenance. Không suy quan hệ candidate case từ tên hoặc score. Tách không đủ dữ liệu khỏi số 0.
3. Xuất GOLD_JOURNEY.csv cho đủ 12 gold, FP_TRACE.csv cho mọi FP và REVIEW_EVIDENCE.csv cho mọi quyết định có thể lần nguồn. Theo dõi pool → shortlist → giao Review → mở → evidence thực nhận sau fit → verdict → host acceptance → kết quả cuối. Xác minh lại mốc lịch sử 4 TP, 7 FP, 8 FN. Báo cả trường hợp mâu thuẫn giữa các need hoặc target. Nếu khác, chỉ ra ID và nguyên nhân, giữ kết quả đo.
4. Phân biệt mất ở shortlist, chưa mở, thiếu đoạn, nhầm chủ thể, nhầm án được dẫn, đọc lặp, kết luận chưa đủ bằng chứng và lỗi tổng hợp. Mỗi kết luận có trace ID, refs, byte offsets và độ chắc chắn. Tách quan sát khỏi suy luận. Xem riêng 053591.txt → 036378.txt, bốn gold tụt hạng và 016438.txt → 026334.txt. Với CONTEXT chỉ mô tả cơ hội mới và nguy cơ mất evidence. Không gán TP giả định.
5. Xuất USAGE.csv cấp attempt và bảng tổng theo query case. Tách request logic, retry, repair, lỗi, UNKNOWN, input/output, cache, CPU, latency, wall và phí. Không cộng trùng request phục vụ nhiều cặp. Tách Review khỏi rerank B2. Đếm lần đọc thêm bytes mới và lần lặp không thêm evidence theo nguồn, kiểm cả action thay đổi state. Phân biệt lặp cần thiết với lặp chưa giải thích. Không lấy chênh 473 và 457 làm số request tiết kiệm.
6. Lưu REPORT_A.md, danh mục nguồn, lệnh tái hiện, checksum và bảng thiếu dữ liệu. Xếp ưu tiên tối đa ba nguyên nhân theo số TP có nguy cơ mất, FP liên quan và tài nguyên thực đo. Nếu chưa có CLI mới, báo PART_A_COMPLETE cùng đường artifact và dừng tại đây.

## Phần B · Sau khi nhận commit R3.1

Đã có CLI tại codex/retrieval-quality `b52f366faf98f9da71712e12339766d13f087d60`, xem pipeline_v2/reviews/cm4_quality_r3_1/AG_HANDOFF.md trên nhánh đó. Giữ nguyên cm4_r31_review_audit_20261218/ và 8 checksum. Xuất phần B sang thư mục mới. Không thực hiện lại phần A.

Đối chiếu riêng 45 EXACT và 6 UNKNOWN của mapping lịch sử với 51 VERIFIED_PRE_SEND của B2. Từ KEY_MAPPING.csv, kiểm lại 236 cặp rời, 220 cặp vào và 237 cặp chung theo search query. Tách refs, thứ tự và evidence đổi trong nhóm chung. Đối chiếu 348 → 291 cặp duy nhất theo query case. Lần riêng hai HTTP 502 tới verdict thành công, giữ usage thiếu là UNKNOWN. Kiểm TP lịch sử có phụ thuộc lượt đọc lặp hoặc quyết định sau không. Không tính chi phí các lượt nghi dư thành khoản tiết kiệm đã xác nhận.

Đọc AG_HANDOFF.md của Codex. Dùng checkout cách ly, CLI offline và output mới. Không ghi đè phần A. Đối chiếu HITS và PAIR_DELTA từng khóa theo cả hai chiều. Giải trình lệch giữa lịch sử, BASELINE B2 và CONTEXT. Báo riêng lớp được tái dựng, lớp chỉ quan sát từ log và lớp UNKNOWN. Nếu binding sai, dừng nhánh phụ thuộc, gửi bằng chứng và lệnh tái hiện.

Xuất RECONCILIATION.csv và REPORT_FINAL.md. Kết luận có đủ điều kiện đề xuất Review đối chứng cố định hay chỉ phân tích shortlist, kèm phần còn thiếu, mức tin cậy, rủi ro chất lượng và chi phí. Không tự chạy R3.2. Kết thúc nêu rõ quyết định còn cần người dùng chốt.
