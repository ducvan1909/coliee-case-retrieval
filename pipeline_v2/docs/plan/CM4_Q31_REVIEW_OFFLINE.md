# Prompt Codex Review · Q3.1 offline

Đọc AGENTS.md, CM4_CURRENT.md và [mục 6.6](CM4_QUALITY_EXPERIMENTS_CODEX.md) từ main. Dùng codex/review-quality tại 0fc8c7a87b1c0a49b0d8d9bce036d44351542e21. Đọc báo cáo Q2.2c và Q2.3b cùng REPORT_A.md, REPORT_FINAL.md ở hai gói audit R3.1 trên main. Không cần đợi Retrieval.

Main giao implementer module offline pipeline_v2/experiments/cm4_q31_review/ và tester độc lập phụ trách tests/ trong module. Bàn giao tại pipeline_v2/reviews/cm4_quality_q3_1/. Dùng fixture/mock, không sửa Engine, prompt, Case Profile, gate, aggregation, cache hoặc runtime. Không inference. Hai phân tích xuất riêng.

## Chất lượng

- Lần đường request_identity_check đến verdict và host acceptance. Tạo fixture kiểm năm ra quyết định khác năm báo cáo, thẩm phán được trích khác người ký, citation mâu thuẫn, tên bị che, quote lồng, pinpoint ngoài excerpt, số đoạn không phân giải, bản gần trùng khác ID. Có cả đối chứng dương và âm.
- Thiết kế gợi ý kiểm tra bổ sung có evidence ref, chủ thể, trạng thái và lý do. Chỉ gợi ý đọc có mục tiêu khi thiếu căn cứ, không tự loại theo năm hoặc judge. Kiểm cả trường hợp tòa thực sự áp dụng nội dung trích dẫn. Chỉ dùng quyền đọc hợp lệ. Nếu không có quyền ghi rõ thiếu. Metadata kỹ thuật giữ ở host.
- Xuất đề xuất theo episode, span mới dự kiến, số lần đề xuất đọc thừa, bỏ sót cảnh báo và TP lịch sử có nguy cơ bị chặn. Tách nhãn fixture khỏi gold. Không đưa ID gold hoặc kết quả cũ vào logic quyết định.

## Hiệu suất

- Kiểm riêng 52 lượt sau kết luận dương và 20 lượt không thêm byte. Xác minh giao nhau theo request ID. Lần phụ thuộc need, attribution, state, quyền đọc, release, receipt, aggregation và hành động sau. Một lượt không thêm byte vẫn có thể đổi state.
- Dùng fixture đối chiếu trace giữ hoặc bỏ từng thao tác. Báo khác biệt đầu tiên, điều kiện tái dùng và UNKNOWN khi thiếu bằng chứng. Không bỏ episode khác need hoặc cache verdict theo candidate case. Không gọi chi phí quan sát là tiết kiệm. Tách 303 lượt cần thiết kế lại khỏi phạm vi sửa.
- Chạy test, regression liên quan và benchmark CPU bằng .venv/Scripts/python.exe. Bàn giao schema và CLI cho AG kiểm dữ liệu offline, báo rõ dữ liệu chưa quan sát, review diff, commit, push và dừng. Không tích hợp Q3.2.
