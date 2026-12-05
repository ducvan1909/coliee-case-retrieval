# Sửa lỗi lazy FunctionCall — 02/12/2026

AG đã thực hiện một lệnh thành công tới CPU call `fc-01M8VAB07MB4KFARJGK784WS35`, deployment v12. Pipeline trả status unknown do `AttributeError` khi đọc object_id trên `FunctionCall.from_id` chưa hydrate. Không có prediction; đây chưa phải kết quả đánh giá hiệu quả survey/retrieval.

Main kiểm trực tiếp read-only: call đã kết thúc, CPU idle; checkpoint145 SHA `36f69687a618a8924e55afb93340a5752a679ee46218f5ecada1c3f231f8dcee` nối đúng gen142, chỉ thêm một blob lỗi. Ledger giữ nguyên563 events/141 requests/139 actions và request141 đang dở. Hai terminal JSON lỗi đã durable; cost trong kết quả là null, không được suy ra0 từ riêng trường này. Đối chiếu ledger/helper/effects cho thấy không có admission/provider call mới trong lần adoption. Token6.778/116 của saved GPU141 là chi phí trước đó, vẫn cần settle; historical unknown95/reserve giữ nguyên.

## Thay đổi

- CallProxy nhận persisted call_id trực tiếp; recover_controller truyền ID đó, tránh truy cập thuộc tính lazy và không cần hydrate riêng.
- Worker thực tế vẫn từ execution bundle692. Thêm bootstrap chỉ bọc Modal FunctionCall.from_id bằng KnownCall có ID đã biết, chuyển tiếp get nguyên vẹn rồi chạy worker cũ. Không thay source solver, spec/profile, nguồn án hoặc ledger cũ.
- Nhánh repair dùng stage paid-run-adopt hiện có, từ145; không thêm stage mới. Hai JSON lỗi chính xác được lưu nguyên byte trong repair-history. Mỗi lần restore xử lý lại các lỗi cũ vì delta checkpoint chưa có tombstone; kết quả mới dùng replace=True tại hai đường terminal. Không xóa sealed snapshot hay grant cũ.
- Một lệnh AG hiện có được trỏ sang gói sửa. Người chạy không tự tạo plan hoặc ghép bundle. Remaining968 controller/5 embedding/6 reranker, execution scope1014 vẫn tính từ baseline95 cũ.

## Kiểm tra

Tái hiện lỗi với Modal SDK1.5.3 thật, FunctionCall.from_id thực sự unhydrated. Trước đây test giả luôn cung cấp object_id nên đã bỏ sót; gate cũ trên dữ liệu thật cũng dùng resolver giả và không kiểm lifecycle SDK này.

[actual_repair_recovery.json](actual_repair_recovery.json) PASS: restore checkpoint145 thật; nạp source effects/recover cũ đối chiếu đúng hash manifest692, dùng handle SDK lazy thật với get mock trả raw đã tải từ saved GPU. Real Engine/tokenizer nhận6.778/116 và action thực thi một lần,141requests/140actions, reported660.577input/13.447output, charged662.481/14.471; giữ563event prefix, historical unknown95, original spec/profile/baseline và delta restore khớp. Network bị cấm,0 model mới. Đó là replay/protocol trên dữ liệu thật, không phải cloud inference hoặc COLIEE quality.

Bộ kiểm cuối34 tests PASS,0 failure/error/skip,31,833s: test_lazy_sdk_repair, ControllerRecoveryTests, test_paid_adoption, test_handoff_operator, test_run_ag. Có subprocess isolated chạy bootstrap với source proxy cũ và SDK thật; có test descriptor lỗi sống lại sau restore rồi được quarantine lại, đồng thời giữ terminal mới. Test host adoption vẫn mock Qdrant/extraction/native execution; full Linux cloud continuation chưa được kiểm bằng các test này. Review độc lập cuối không có stop-ship xác nhận.

Codex chỉ kiểm local/read-only, chưa deploy/upload/submit mới. [AG_QUICK](AG_QUICK.md) là hướng dẫn chạy; dùng saved call mới để collect sau submit. Không chạy lại gói696b terminal; giữ toàn bộ artifact lịch sử.

Gói sửa: `96ca4f73271274c9b70290fc`, manifest SHA `96ca4f73271274c9b70290fc13eb927e4aa46a1ed649b3136134d39c96cd7c33`, package `cache/cm4-prepared/5f5cbbe52e01c1f669493605-a9c755ab5852`. Upload5 files26.673.733byte, archive upload0; old execution692 giữ nguyên. Launcher default đã trỏ đúng package này, dry-run PASS. Live predecessor validator đã PASS trên config sửa và145; không ghi remote hoặc tạo model call.

**Exact-package preflight PASS_REMOTE_PREFLIGHT**: workspace vanmmm400/environment main, model_calls0/remote_mutations0. [READY_SDK_REPAIR.json](READY_SDK_REPAIR.json) ghi liên kết gói/gate/hash cùng giới hạn kiểm tra. AG chạy cùng một lệnh trong AG_QUICK; chưa cần thao tác chuẩn bị nào khác.
