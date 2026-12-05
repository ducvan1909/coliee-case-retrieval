# Chuẩn bị chuyển tài khoản Modal — 30/11/2026

Tài khoản đích chưa tạo; người dùng sẽ đăng nhập sau. Đã chuẩn bị [AG_RUN backup](AG_RUN.md) và [kế hoạch cutover](PLAN.md). **Chưa đổi profile, deploy, gọi Modal RPC/inference hoặc chạy migration.**

Đã thêm hai công cụ review-local, không sửa production pins/config hoặc sealed artifacts:

- `export_checkpoint.py`: pin old profile `aitestvip1`, gen300/SHA/bundle,2.870 file/533.013.483 byte; kiểm latest/seal trước và sau tải. Tạo path/mkdir tuần tự trước pool; explicit resume hash/skip file hợp lệ, không overwrite corrupt hoặc metadata. Token environment overrides bị bác mà không in credential.
- `export_snapshot.py`: backup snapshot5.054.873.088 byte cùng verified receipt và source manifest. Pin local source receipt SHA trước remote reads; kiểm metadata/data key/content hashes. SDK không có read offset: resume kiểm lại prefix qua stream rồi append suffix, không ghi đè; full file đúng hash skip network.

**15 test offline PASS**:10 checkpoint tests0,397s và5 snapshot tests0,045s. Reviewer độc lập chạy10 checkpoint tests0,389s và5 snapshot tests0,047s, không thấy blocker cho phạm vi backup. Fake Volume và snapshot nhỏ được dùng trong tests; chưa có actual gen300 hoặc5GB snapshot local.

Gen300/raw98/provider totals/cache consume/remaining budgets hiện là dữ liệu AG báo; chưa ép thành kết quả DB đã local xác minh. Điều kiện cần trước runner tiếp theo là export đủ rồi phân loại request/receipt/action98. Source CPU còn pending ở backend; hủy poll local không phải hủy remote, nên old fencing/quiescence là gate cutover.

Review tìm thấy không thể chỉ đổi controller ID hoặc profile: worker/future wave còn dùng IDs từ legacy plan. Account đích cần bốn runtime IDs mới trong execution-target record riêng, trong khi historical receipts/cache giữ IDs/seals cũ. Profile/model configs/app names giữ để không đổi embedding fingerprint. Source/target budgets và campaign cost phải nối tiếp; Dict mới không cấp allowance mới.

Lệnh hiện hành cho AG chỉ đọc account cũ, backup checkpoint và snapshot rồi dừng. Sau người dùng đăng nhập mới và có DB nguồn, mới triển khai/bind migration spec, source lineage và target pins. [Validation](validation.json) ghi phạm vi kiểm; không gọi backup PASS là actual account migration hoặc semantic COLIEE PASS.
