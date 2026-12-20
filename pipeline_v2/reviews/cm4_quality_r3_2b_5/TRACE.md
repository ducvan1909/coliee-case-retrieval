# R3.2b.5 · Đường kiểm và phạm vi

Nguồn quyết định: main `290e81e`, mục 6.13 và CM4_R32B5_OPENROUTER_GUARD.md. Base mã thử nghiệm `b7305b0`. Đọc native_factory.py từ `2e852b4` để xác định đường pilot; không merge nhánh retrieval-quality hoặc mang runtime đã thay đổi sang ba snapshot.

| Tầng | Mã native được dùng | Điều cần chứng minh |
|---|---|---|
| Input | Engine.prepare, InputPolicy.prepare, model_view | Canonical excerpts còn đúng nguồn, ref, alias, UTF-8 span/text và scope sau fit |
| Tokenizer | ModalQwenTransport renderer/tokenizer kế thừa; PinnedTokenizer của source gate | Asset đúng hash; không dùng controller tokenizer thay embedding tokenizer; không tải weights |
| Transport | cm4_local_runtime.runner.durable_api_transport → DurableLocalAPI → OpenRouterQwenTransport | max_upstream_retries=0; native prompt/spec/body/attempt/response/error/accounting được giữ nguyên |
| HTTP | requests.Session.prepare_request → guarded adapter.send | Kiểm PreparedRequest đã serialize; không thay requests.post bằng callback nhận dict chưa serialize |
| Receipt | Native ModelReply/TransportError → Engine.reply | Giữ raw model action dạng string, usage, call ID, response/error; action có thể bị từ chối dù response đã nhận |
| Delivery | IntegratedHarness._write trước request_result/request_reconciled | Proof đúng request/session/admission/revision/manifest và receipt trước khi ghi delivered/cite coverage |
| Resume | Native recover_reply và Engine/Ledger đọc lại | Không POST lại; thiếu proof không được suy là chưa gửi; không sửa receipt hoặc SQLite lịch sử |

Hash canonical JSON của body trong attempt.json và hash raw HTTP bytes là hai giá trị khác nhau. Ledger có thể serialize schema theo thứ tự khóa khác với object ban đầu. Guard không được yêu cầu serialize lại manifest đọc từ ledger phải tạo đúng bytes cũ. Phải kiểm body có cấu trúc với body kỳ vọng, rồi bind bytes thực của PreparedRequest và giữ bytes đó trong proof riêng. Proof không chứa header Authorization.

Mock chỉ ở adapter HTTP cuối. Child process chặn socket/DNS/subprocess để đường rơi ngoài mock không thể gọi provider. Credential trong child là placeholder cố định, không đọc .env hay credential thật. Asset local chỉ đọc; source snapshot materialize từ Git raw blobs và kiểm hash trước/sau.

Malformed HTTP JSON, model action malformed, 502 và timeout là các trạng thái khác nhau. Có response không chứng minh action được chấp nhận; malformed action không chứng minh request chưa gửi. Chỉ ghi nhận evidence theo đúng native receipt và proof của request ấy. Không lấy last_receipt của bước setup để mô tả request đang kiểm. Reservation/usage không đủ bằng chứng phải giữ UNKNOWN; không coi request dừng sớm là tiết kiệm.

Đây là kiểm trên worker owner cách ly, không phải sandbox chống sửa mã Python tùy ý. Không được công bố transport/Engine chưa gắn guard hoặc tái sử dụng method/adapter ngoài owner như một đường đã nghiệm thu. Các đường không có proof, khác session, source drift hoặc receipt không khớp phải fail closed. Prefix lịch sử vẫn cần audit đáng tin cậy riêng của AG.

Chỉ mở R3.2b.3b khi Codex và AG cùng xác nhận đủ điều kiện trên cùng commit và cả ba runtime, theo kế hoạch đã duyệt. Im lặng hoặc test fixture PASS không thay báo cáo AG. R3.2b.5 không tạo controller/registry/ba worker, campaign, prepare, migration hoặc inference.
