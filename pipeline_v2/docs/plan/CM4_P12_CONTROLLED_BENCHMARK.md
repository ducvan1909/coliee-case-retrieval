# P1.2 · Đo chi phí Engine.prepare() trên dữ liệu thử có kiểm soát

**Đã nghiệm thu giới hạn P1.2a–b ngày 24/12/2026.** Xem [kết quả và bước đối chứng M1](CM4_P12_M1_PAIRED.md). Gói AG cm4_p12_controlled_ag_20261224 giữ nguyên 25 PASS, 5 UNSUPPORTED và 1 BUILD_ERROR.

Quyết định 24/12/2026 thay bước replay lịch sử của [P1.1](CM4_P11_CONTEXT_PROFILING.md). Đọc [phân công](../../../AGENTS.md) và [CM4 hiện hành](../CM4_CURRENT.md) trên main. AG đã kiểm 48/48 mẫu, 0 mẫu đạt theo checker hiện tại. Kết quả này chưa chứng minh mất dữ liệu vĩnh viễn. Giữ nguyên gói cm4_p11_readiness_ag_20261224, hoãn builder và adapter lịch sử.

Mục tiêu là xác định thành phần nào làm thời gian chuẩn bị ngữ cảnh tăng khi phiên dài lên. Kết quả chỉ áp dụng trong điều kiện đã đo. P1.2 độc lập với runner và không phải điều kiện mở đánh giá chất lượng. Không sửa production, B2/B3, pins, policy, prompt hoặc nguồn lịch sử. Không dùng campaign thật, mạng, provider, retrieval thật, inference hay deploy.

## Prompt Codex · P1.2a

Tiếp tục codex/p11-context-profiling từ 06a79f0486c89540e814033f70d81ae7e0aeca34. Chỉ sửa pipeline_v2/experiments/cm4_p11_context_profiling/ cùng test và thêm pipeline_v2/reviews/cm4_p12_controlled_benchmark/. Giao implementer làm code và tester_advanced kiểm bản cuối. Dùng .venv/Scripts/python.exe. Tận dụng make-fixture, inspect, profile và summarize. Giữ CLI P1.1 hoạt động.

1. Cung cấp CLI tạo ma trận, dựng fixture có seed cố định, kiểm tính hợp lệ, chạy từng nhóm và tổng hợp. AG dùng CLI trực tiếp, không cần viết script. Mỗi lượt dùng bản sao độc lập ở đúng trạng thái trước prepare. Dùng Engine.prepare() thật, chặn gửi và ghi ngoài root thử nghiệm. Ghi rõ backend, tokenizer, hook nào thật hoặc giả lập và revision thực dùng.
2. Dựng lịch sử hợp lệ qua reducer và các chuyển trạng thái thông thường. Phân biệt lịch sử dài nhưng trạng thái đang xét gần như cố định với lịch sử làm tăng số quyết định, evidence và dữ liệu đang xét. Không suy diễn từ việc chỉ thêm event rỗng. Xác nhận phase, mode, số event thực, candidate case, byte evidence, token trước và sau fit, trạng thái và đường thực thi.
3. Lấy Review steady làm phép đo chính. Chọn một cấu hình chuẩn hợp lệ và ghi lại. Thay từng biến riêng theo bảng. Không chạy tích mọi tổ hợp. Thử Survey và Retrieval tại các điểm đại diện có đường prepare hợp lệ. Không ép sửa state để đạt mốc. Ghi UNSUPPORTED kèm lý do, hoặc ghi biến đồng thay đổi và giới hạn suy luận.

| Biến | Mức dự kiến |
|---|---|
| Event lịch sử | 50, 100, 250, 500, 1.000, 2.000 |
| Số candidate case | 1, 5, 10, 30, 50 khi policy cho phép |
| Evidence | Nhỏ, vừa, lớn với byte và số span thực đo |
| Độ đầy context | 25%, 50%, 75%, 95% ngân sách input, ghi tỷ lệ thực |
| Vòng đời và cache | Tách cold, resume, sync, steady. Mô tả cache nào được giữ, hit/miss quan sát được. Không giả định CompileFrame tồn tại qua request |

4. Tách tạo fixture, khởi động và dựng state khỏi thời gian prepare. Lấy wall/CPU không profiler làm mốc. Đo profiler và allocation riêng trên trạng thái tương đương. Ghi overhead, RSS, thời gian riêng và lồng nhau, phần chưa phân bổ, số event thực duyệt, deepcopy, projection, permission, menu, tokenize, fitting, validation và admission. Không cộng trùng thời gian hoặc thêm tokenize vào đường đo chính.
5. Kiểm đầu ra có và không gắn profiler trên từng cấu hình. Đối chiếu payload, token, evidence, refs, quyền, menu, trạng thái và lỗi. Giữ unfit, lỗi và retry trong báo cáo. Tách mẫu sai parity khỏi kết luận tốc độ. Kiểm seed, sai số đếm, dữ liệu hỏng, cache, nested timing, bất biến nguồn, không egress và hồi quy P1.1. Codex chỉ chạy test và smoke nhẹ. Bàn giao full SHA, REPORT.md, AG_HANDOFF.md, schema, checksum, lệnh Windows và chi phí ước tính theo số lượt. Commit/push rồi dừng.

## Prompt AG · P1.2b

Sau bàn giao, AG được tự chạy trên đúng full SHA trong checkout và root kết quả riêng. Xác minh checksum, CLI, môi trường, smoke và ma trận trước khi đo. Ưu tiên B2/B3. Khi đang có tải nặng trên cùng máy, chỉ chuẩn bị và chờ tài nguyên rảnh. Không can thiệp vào tiến trình khác. Thiếu công cụ thì gửi Codex bằng chứng, không tự viết script.

1. Khóa cấu hình chuẩn, seed, thứ tự và số lần lặp trước khi đo. Đề xuất ít nhất 5 lượt baseline mỗi điểm khả thi, xen kẽ thứ tự để hạn chế nhiễu. Báo từng mẫu và median, chỉ dùng p95 khi đủ mẫu. Ghi riêng warm-up, lỗi, retry, overhead và giới hạn tài nguyên. Nếu phép đo quá nặng, ưu tiên chuỗi event Review trước và ghi rõ phần thiếu.
2. So trong cùng phase, mode và cấu hình. Đối chiếu số đo thực với mục tiêu từng biến. Khi event tăng nhưng payload và số candidate case cùng tăng, không quy toàn bộ chi phí cho event. Kiểm đường dùng chỉ mục so với quét lịch sử. Phân biệt chi phí dựng lại state với chi phí mỗi lượt. Tách giả thuyết khỏi số liệu và không ngoại suy savings live.
3. Lưu pipeline_v2/reviews/cm4_p12_controlled_ag_<date>/ gồm REPORT.md, ma trận dự kiến và thực tế, số đo gọn, parity, lỗi, lệnh, revision, môi trường và checksum. Xếp hạng tối đa ba hướng có bằng chứng, ghi rõ nếu chưa xác định được nguyên nhân. Dừng sau báo cáo.

## P1.3 · Định hướng

Sau P1.2, xem xét đo nhẹ trong lần thử nghiệm chất lượng được duyệt sau này. Ưu tiên thời gian từng phần, số lần tokenize, cache hit, số event, candidate case và token. Cần kiểm overhead và parity trước khi tích hợp. Chưa giao viết telemetry, thay đổi production hay chạy thật.
