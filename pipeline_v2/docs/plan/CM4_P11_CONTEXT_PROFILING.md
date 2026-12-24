# P1.1 · Đo chi phí chuẩn bị context trong Engine.prepare()

**Cập nhật 24/12 lúc 17:30**. [Quyết định mới về kiểm đầu vào](CM4_P11_READINESS.md) thay chỉ dẫn tự chuyển sang profiling sau bàn giao P1.1a. AG chỉ chạy kiểm 48 mẫu ở P1.1b.1. Các mục đo bên dưới là mục tiêu cho giai đoạn sau.

Đã duyệt ngày 23/12/2026. Đọc [phân công](../../../AGENTS.md), [CM4 hiện hành](../CM4_CURRENT.md) và [phạm vi P1](CM4_R36B3_P1_OFFLINE.md) từ main. P1.1 độc lập với Codex Runtime. Không chờ runner để làm công cụ hoặc kiểm dữ liệu.

## Kết luận P1

Gói pipeline_v2/reviews/cm4_p1_review_performance_ag_20261223/ khớp 3/3 checksum. Trace selected10-evidencefix-20261213 ghi compile_context tăng về cuối phiên. Query case 053591 có 427 lượt, tổng 1.653,9 giây. Đây là thời gian của cả stage, gồm nhiều công việc. Chưa biết tỷ trọng của query_review.active, deepcopy, fitting hay tokenization. Chưa công nhận dự báo giảm 1.400 giây. Chi phí replay toàn prefix phải tách khỏi chi phí từng lượt đang chạy.

Chỉ dùng fixture và replay offline cách ly, nguồn lịch sử chỉ đọc, chặn mạng. Không sửa production, runner, prompt, policy, pins, ledger gốc hoặc artifact đã khóa. Không prepare campaign, seal vận hành, resume run thật, inference, retrieval mới hay deploy. Không dùng dữ liệu nhãn để chọn mẫu. Không đưa nội dung án, credential, cache lớn hoặc payload thô vào Git.

## Prompt Codex riêng · P1.1a

1. Tạo worktree sạch và nhánh codex/p11-context-profiling từ 7464f84324622f53f08f4a68248ea32ab07a205c. Đọc hướng dẫn mới trên main. Chỉ thêm pipeline_v2/experiments/cm4_p11_context_profiling/ gồm test và pipeline_v2/reviews/cm4_p11_context_profiling/. Giao implementer viết công cụ và tester_advanced kiểm bản cuối. Dùng .venv/Scripts/python.exe. Không đụng worktree chạy R3.6.
2. Cung cấp CLI có hướng dẫn kiểm đầu vào, đo một hoặc nhiều prefix trên bản sao và tổng hợp JSON/CSV. Phân biệt stage compile_context trong live.py với thời gian Engine.prepare(). Tách dựng fixture, cold start, resume, sync và steady state. Dùng trạng thái ngay trước lượt cần đo, không dùng suffix tương lai. Nếu không xác minh được ranh giới hoặc revision thì ghi lý do và loại khỏi so sánh tương đương. Không giả định trace đơn lẻ đủ dựng state.
3. Đo đối chứng không gắn profiler và bản có đo từ cùng trạng thái độc lập. Ghi wall, CPU, RAM, số lần gọi, thời gian gồm hàm con và thời gian riêng, phần chưa phân bổ, overhead. Không cộng trùng hàm lồng nhau. Tách đo allocation nặng khỏi đo thời gian. Phân biệt số byte serialized, allocation ước tính và bộ nhớ thực. Thiếu số đo ghi UNKNOWN.
4. Bao phủ Engine.context, query_review.active và queries, duyệt event, deepcopy, evidence và quyền đọc, menu, payload, fitting, tokenizer, cache, validation và admission. Ghi event thực duyệt, số object hoặc dung lượng copy có thể đo, số vòng fit, tokenize, hit/miss, kích thước payload và số candidate case. Tách phase và mode. Không thêm tokenize vào đường đo chính. Không thay đổi state chung hoặc hook còn sót sau lỗi.
5. So baseline với bản đo trên fixture. Kiểm payload cuối, refs, spans, quyền, action menu, trạng thái, admission, lỗi và số lần tokenize. Chỉ chuẩn hóa biến động đã giải thích. Test nested timing, cache hit/miss, prefix thay đổi, sai hash/revision, thiếu artifact, exception, unfit, cleanup, không egress và không ghi nguồn. Ghi chênh lệch hoặc blocker thay vì suy diễn parity.
6. Bàn giao full SHA, REPORT.md, AG_HANDOFF.md, schema, test, checksum, lệnh Windows dùng placeholder và ví dụ tái hiện phép đo thật trên fixture. Chỉ kiểm local bằng mock/fixture. Commit và push riêng, dừng sau công cụ. Không triển khai tối ưu hoặc chạy audit thay AG.

## Prompt AG · P1.1b

**Bắt đầu ngay.** Dùng công cụ có sẵn, kiểm checksum P1 và lập bảng bốn query case 024310, 053591, 016438, 038947. Xác minh revision thực từ manifest và pins từng nguồn, đối chiếu code liên quan với a7da692 và base 7464f84. Ghi rõ phần khớp, khác và chưa xác định. Đối soát compile_context với request, mode, phase và outcome. Ví dụ 016438 có 266 lượt compile nhưng 264 lượt remote wait. Không ghép bằng vị trí hoặc coi mọi compile là một request đã gửi.

Chốt danh sách mẫu trước khi xem kết quả profiling. Chọn đầu, giữa, cuối theo từng phase có dữ liệu, ghi quy tắc và mẫu bị thiếu. Tách Survey, Retrieval và Review theo bằng chứng thực có. Ghi số event, số candidate case, payload, cache, fit và retry khi có. Không tự viết script. Nếu thiếu công cụ, chuyển yêu cầu cụ thể cho Codex.

**Sau bàn giao P1.1a, tự tiếp tục trên đúng SHA.** Kiểm CLI trên fixture trước. Dùng root cách ly cho replay, không attach tiến trình hoặc chạy tải nặng cạnh tranh với suite Codex. So từng cặp baseline và bản đo. Tách historical trace, replay đúng revision và replay trên code hiện hành. Không gán kết quả cho production nếu thiếu parity. Phân tích trong cùng phase và kiểm ảnh hưởng kích thước payload trước khi quy nguyên nhân cho lịch sử dài. Báo số mẫu, median, p95 khi đủ mẫu, tổng, overhead, CPU/RAM, token, request, thời gian provider và chi phí kể cả lỗi, retry, UNKNOWN. Không ngoại suy mẫu nhỏ thành savings.

Lưu pipeline_v2/reviews/cm4_p11_context_ag_<date>/ gồm REPORT.md, bảng revision, danh sách mẫu, số đo gọn, parity, lệnh, checksum và tối đa ba đề xuất kèm độ tin cậy. Nếu bị chặn, báo phần đã kiểm và đầu vào còn thiếu. Dừng sau audit. Main quyết định bước tối ưu khi có bằng chứng. P1.1 không chặn việc quay lại đánh giá chất lượng sau R3.6b.3.
