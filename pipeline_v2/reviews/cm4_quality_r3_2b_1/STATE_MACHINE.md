# R3.2b.1 · Máy trạng thái mock

Nguồn: adapter chính thức R3.2a.2 RECONSTRUCTED + selector v2 event-linked. Setup chỉ tạo output mới, ngoài hai inventory nguồn; kiểm manifest/inventory và raw prefix trước/sau import. Mỗi scope có BASELINE và CONTEXT: prefix.jsonl, observation/context/source hashes riêng, SQLite native ledger riêng. Header/events prefix không đổi. Một custom `pilot_observation_imported` đánh dấu materialization mock; native RunState không tự biến event này thành search queue. `materialize` replay lại prefix và chạy host RAM, giữ recovery hash và Survey. Không có native provider receipt hoặc grant được tạo.

Session ACTIVE → COMPLETE khi mock conclude_search_query đã có receipt hợp lệ và commit. STOP là latch toàn pilot; không tự xóa. B1 không xác minh tính đúng ngữ nghĩa của mock conclusion bằng Review gốc.

Attempt: chưa có → ADMITTED (reservation đã commit, quota tăng) → SENDING (commit trước transport) → RECEIPT → SUCCESS. Chỉ built-in MockTransport được dùng. Action body, scope/variant/need/model/policy và request_key được ràng buộc; cùng request key khác binding bị chặn. Crash trước admission không có attempt. Crash sau admission/send mà không có receipt: resume đánh dấu UNKNOWN và chặn mọi lần gửi trong pilot, giữ reservation. Timeout cũng UNKNOWN. Thiếu bằng chứng chưa gửi không đủ để retry.

Receipt file được fsync trước cập nhật DB; crash sau receipt trước commit có thể validate request/binding/usage và stored action để hoàn tất SUCCESS/COMPLETE mà không gửi. Receipt thiếu/sai/partial giữ đường chặn, không suy từ usage rằng action đã xong. Resume lặp không tăng requests và không gọi transport. Không có auto retry/fallback/provider-reconciliation trong b1.

SQLite FULL + native Ledger writer lock bảo vệ các tiến trình dùng cùng root; root vật lý nằm trong manifest và manifest SHA ở registry. Copied root không được execute. Đây không phải registry toàn cầu giữa các pilot mới tự tạo độc lập trên các máy/đường khác. AG không được tạo run trùng để vượt guard; native checkpoint phải xác định authority vận hành riêng.

Prefix usage được ghi theo prefix_id duy nhất, không nhân đôi theo variant. Attempt mới giữ reservation và receipt/cost UNKNOWN nếu thiếu; fixture thiếu trường native accounting báo UNKNOWN và giữ request/receipt gốc, không ghi 0 thay dữ liệu thiếu. Token/key ở b1 là khai báo mock, chưa phải bytes fit/tokenizer của native request.
