# Account cutover thành công; request28 chưa rõ submission outcome

Ngày30/11/2026. Đã kiểm receipt local `cache/cm4-account-cutover-20261130/result.json`, submission/plan,11 upload receipts và terminal proof nguồn. Hash và JSON pointers nằm trong `audit.json`. Đây là audit kết quả CPU đã trả, chưa replay full DB gen88.

## Kết quả đã xác nhận từ artifact local

Migration sang `vanmmm400/main` thực sự đã chạy: import1.583events, xử lý pending local action98 trước model mới; baseline398 requests/393 actions. CPU call `fc-01M8NKD0RB3AFSB1VXYZ7C71G6`. Old CPU terminal FAILURE đã được lưu; owner/grants nguồn giữ.11file/18.081.167.625byte đã upload; không cần upload lại hoặc deploy lại để lấy evidence.

Invocation mới có28 requests:27 committed actions,1unknown receipt;113.348 input/2.217 output đã báo,241.243,808ms provider latency đã biết;0helper mới,1cache read. Tổng426 requests/420 actions, prediction004268.txt, whole_case_complete=false và safe_to_resume=false. Còn903 controller requests/904 actions/8.907.924input/10.111.228total. Cache thực tếlegacy2/4 đãconsume, wave8/16 đãconsume; còn10ready/1blocked. Không cộng lại32 helper lịch sử.

Campaign known floor2.840.156input/58.592output. Reserve2325/1024 của requestunknown và hai unknown lịch sử (`cjson1`, embedding `dee22`) vẫn riêng. Billing và CPU peak RAM chưa biết. `error:null` không chứng minh không có lỗi: transport exception đã bị bắt thành receipt unknown và solver trả kết quả bình thường.

## Lỗi đã tái tạo offline; root cause actual còn thiếu evidence

AG báo request `31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5`, effect `000028-5ab037b4ec22e30e`, RuntimeError/modal_submission_uncertain/call_id=null. Gen88/native_finished SHA44a54765... có5.140files/1.149.283.953byte; gen88 chưa được tải về local.

`FunctionProxy.spawn` trong `effects.py` bao checkpoint provider_attempt → SDKspawn → ghi submission/call ID → checkpoint provider_submitted. `ModalQwenTransport._send` đặt submission_attempted trước proxy, nhưng gán receipt.call_id sau proxy. Bất kỳ RuntimeError ở các bước trên đều bị wrap cùng modal_submission_uncertain. Worker checkpoint ACK lỗi cũng ném RuntimeError; IPC chỉ giữ exception class, chưa có cause đầy đủ trong result.

Ba test dùng production proxy/transport và fake provider tái tạo:

| Điểm lỗi | SDKspawn được gọi trong fixture | Journal call ID | Transport call ID |
|---|---:|---|---|
| Checkpoint trước SDK |0|Không|null|
| Bên trong SDK |1|Không|null|
| Checkpoint sau SDK trả handle |1|Có|null|

Không được suy từ receipt hiện tại rằng GPU đã nhận request, quota bị chặn hoặc checkpoint chắc chắn lỗi. Không có submission marker cũng chưa chứng minh chưa gửi. Call graph chỉ bổ sung evidence, không tự bind child bằng thời gian/thứ tự.

## Thay đổi và kiểm tra lượt này

Chỉ thêm review tools, tests, audit và hướng dẫn; không sửa production/runtime, sealed source hay report lịch sử. Quickcollector tải evidence nhỏ có SHA/size và source pin trước/sau; có explicit resume download-only và giữ corrupt file. Full exporter gen88 có sẵn khi cần bảo toàn toàn bộ. Không RPC/deploy/inference từ Codex.

27 tests local PASS0,824s (12 exporter,12 quickcollector,3 failure-boundary). Audit actual local receipt PASS sau sửa đường dẫn field allowance_reset trong chính audit mới. Reviewer độc lập không chạy được vì usage limit; không coi Main tests là independent review PASS. Đây chưa chứng minh cloud collector hoạt động, full replay/resume an toàn hoặc ngữ nghĩa COLIEE đạt.

Theo AG, compile28lượt399,623s; actual GPU generation27lượt241,244s, còn remote wait bao coldstart/checkpoint/SDK. Chưa có đo riêng đầy đủ nên không gán toàn residual cho GPU queue hoặc khẳng định utilization. Chẩn đoán correctness trước, rồi mới quyết định patch observability/checkpoint phù hợp.

## Bước tiếp theo

[AG_RUN.md](AG_RUN.md) chỉ lấy effect28, raw request/manifest nếu có, metadata gen84..88 và CPU call graph rồi dừng. Chưa cấp lệnh inference/resubmit/recovery, không xóa migration grant dù global owner=null. Sau evidence thật mới chốt nhánh lấy same-call result hoặc chứng minh pre-effect failure và thiết kế successor có lineage/budget phù hợp.
