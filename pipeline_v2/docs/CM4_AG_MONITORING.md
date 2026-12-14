# Theo dõi run và dừng vòng lặp vô ích

## Trách nhiệm chuẩn bị và vận hành — 14/12/2026

AG phụ trách cả trước khi chạy: chọn query case trong phạm vi được giao, chuẩn bị campaign/continuation, khóa cấu hình/pins, chạy prepare/preflight/verify/seal, ghi ngưỡng và allowance thực vào gói vận hành theo [runbook](CM4_AG_RUNBOOK.md). Codex chỉ chuẩn bị code nền, kiểm fixture/mock và cách dùng CLI; không cần tạo hay seal run thật trước bàn giao. AG thực hiện deploy/chạy/resume/đánh giá và giám sát bên dưới. Phân công mới không bỏ gate, không cấp thêm ngân sách hoặc quyền đổi model; khi lỗi code thì giữ evidence và trả Codex, khi thiếu authorization thì hỏi người dùng.

Áp dụng cho mọi prompt/lệnh bàn giao AG mới từ05/12/2026. Đây là trách nhiệm giám sát của AG; không thay runtime thành tự gác/chuyển candidate hoặc tự kết luận. Khi hướng dẫn này được viện dẫn trong gói chạy, AG được giao theo dõi và dừng đúng workload của gói nếu gặp các điều kiện bên dưới. Quyền chạy model/deploy vẫn theo scope/allowance của gói.

## Đoạn bắt buộc trong prompt AG

> Theo dõi toàn bộ log xuyên suốt run: CPU/coordinator, controller, embedding/reranker, checkpoint, lỗi/retry/unknown, progress_guard và tiến triển evidence. Lưu full log ra file, không chỉ đọc dòng cuối hoặc đợi terminal. Giữ log monitoring riêng với checkpoint correctness.
>
> Phân biệt canonical need ID, candidate case và source revision; wire aliases như r24/r25 có thể đổi giữa các request. Không kết luận hai need khác nhau chỉ vì alias đổi. Theo dõi stage hiện hành và phase timestamps; pending CPU không tự chứng minh đang survey hoặc gọi model.
>
> Ngay khi progress_guard vượt cycle/no-progress threshold đã seal hoặc quan sát chu kỳ đọc cùng vùng trên cùng need–candidate, kiểm các lượt gần nhất: có evidence/ref/source coverage mới, nghĩa vụ đọc được giải quyết, kết luận hoặc chuyển bước thật hay không. Action success không chứng minh tiến triển. Đọc lại để đưa evidence đã mất vào prompt có thể hợp lệ; không dừng chỉ vì new_bytes=0 ở một lượt.
>
> Sau ngưỡng cảnh báo của gói, nếu thêm hai lượt controller liên tiếp trên cùng cặp chỉ lặp các vùng đã giao, không thay đổi evidence cần so sánh hoặc trạng thái công việc và không tiến tới quyết định, dừng đúng run đó. Dừng ngay với source/model/target mismatch hoặc nguy cơ gửi trùng. Nếu log thiếu để quyết định, thu checkpoint/trace liên quan ngay; không để chạy hàng trăm lượt chỉ vì thiếu telemetry.
>
> Khi dừng: ghi nguyên nhân, canonical pair, request/call IDs, checkpoint cuối, các span lặp và thời điểm. Ưu tiên stop tại boundary trước admission/provider mới nếu gói có đường stop đã kiểm. Nếu phải cancel CPU call đang chạy, dùng đúng saved call ID; không hủy app/workload khác, không xóa owner/grant/state và không tự gọi thêm model. Kiểm child calls đã submit: cancel CPU không tự bảo đảm child GPU đã dừng. Chỉ collect/đọc metadata của cùng child call để đối soát; nếu child còn hoạt động và thuộc đúng run, xử lý theo quyền dừng của gói. Thiếu call ID hoặc usage chưa rõ thì ghi unknown, không resend.
>
> Báo attempted/admitted/submitted/returned/accepted/executed riêng; token/provider latency, transport wait, wall time, startup và billing cũng báo riêng. Giữ chi phí run lỗi/cancel/retry/unknown, không mặc định bằng0. Partial/pending không phải complete. Không tự retry, deploy lại, đổi model/caps hoặc tăng allowance sau dừng. Bàn giao logs/checkpoint/call IDs để Codex điều tra.

## Ngưỡng của từng gói

Gói phải ghi rõ guard thresholds/mode, cặp công việc được theo dõi, đường stop/cancel và allowance trước execute. Với cấu hình hiện có thường cycle_limit3/no_progress_limit6; không coi con số này là override cho mọi run đã seal. Nếu gói không có threshold khác, dùng ngưỡng đã seal cộng hai lượt kiểm chứng như đoạn trên. Thực hiện giám sát ở các boundary và đọc log liên tục khi có output; không thay bằng một ETA dài không kiểm.

Khi chạy nhiều workload độc lập, chỉ dừng call/children đã chứng minh thuộc gói bị lặp. Không clear global owner chỉ vì app idle. Artifacts/gói cũ đã seal giữ nguyên, không sửa AG_RUN lịch sử; prompt bàn giao mới phải dẫn tài liệu này và cung cấp thông số cụ thể.
