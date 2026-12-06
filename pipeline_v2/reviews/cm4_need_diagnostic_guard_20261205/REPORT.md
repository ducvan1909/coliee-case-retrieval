# Diagnostic Qwen3.8: xử lý chặn owner trước admission

## Kết luận từ báo cáo AG

AG báo diagnostic chưa tạo admission/journal,0runtime/controller/embedding/deploy/remote-write. Dry-run Qwen3.8 PASS. Chưa xác minh lại trạng thái live trong lượt Codex này; không coi báo cáo của AG là quan sát Modal mới.

Global owner vẫn thuộc run full-case cũ; successor CPU được AG báo TERMINATED/InputCancellation tại checkpoint2055 và một effect provider_submitted chưa đối soát. Apps tasks0 không chứng minh effect GPU đã được thu, kết quả đã lưu hoặc owner đủ điều kiện nhả. Giữ nguyên owner/grants/checkpoints và chi phí.

## Lỗi wrapper đã xác nhận bằng code

Wrapper diagnostic gốc chạy corpus preflight trước claim. claim tạo thư mục, gặp owner rồi raise; except ghi AG-error bên trong journal chưa có admission. Lần chạy sau claim có thể báo foreign journal contents. Đây là lỗi wrapper của gói đã chuẩn bị; owner blocker không phải lỗi model Qwen3.8.

Tạo wrapper guard mới, giữ nguyên PLAN/READY/controller prompts/schema/corpus/model pins và grants gốc. Không sửa artifact đã seal hoặc đổi run ID để gửi lại. Guard đọc owner store có sẵn bằng create_if_missing=False trước corpus/journal, kiểm lại sau preflight và truyền cùng owners instance vào controller/retrieval. Lỗi trước admission được ghi ngoài journal execution. Guard vẫn không được nhả owner.

Đây là kiểm tra owner rồi thực hiện bước tiếp, không phải atomic global lease mới. Có thể có race nếu một operator khác khởi động full-case ngay sau kiểm tra; vẫn phải điều phối các run không chạy chồng. Không tuyên bố wrapper bảo đảm mutual exclusion tuyệt đối.

## Collect run cũ không tự giải quyết effect GPU

Đọc code configured_recovery_operator.run: collect-only đi tới configured_operator.collect, chỉ collect CPU call đã lưu. Hàm collect không có nhánh thu từng GPU effect/checkpoint hoặc nhả global owner. Nếu CPU call đã cancelled như AG báo, lệnh này có thể chỉ tái hiện RemoteError; không coi đó là phép phục hồi trạng thái hoặc cho phép diagnostic chạy.

Cần đối soát riêng request/admission/submission/callID/raw/receipt của effect cuối và checkpoint head/failure proof. Chỉ sau khi có bằng chứng terminal/không còn writer, chính sách xử lý run và thao tác nhả owner hợp lệ mới mở diagnostic. Lượt này không cấp lệnh clear/reset/resubmit hoặc tự khởi động recovery/inference.

## Kiểm local và giới hạn

Wrapper tests dùng fake owners/provider để kiểm active owner chặn trước corpus/journal, missing store không tự tạo, preadmission error không làm bẩn execution journal và cùng owners được dùng xuyên controller/retrieval. Kết quả cuối được lưu trong VALIDATION.json/READY.json của gói guard. Original19tests/96decoder checks và dense historical evidence giữ nguyên; model/query semantic experiment chưa chạy.

Không live RPC, deploy, inference, cancel hoặc owner mutation bởi Codex trong lượt sửa này. AG làm theo AG_RUN.md mới; diagnostic vẫn bị chặn khi owner còn active.
