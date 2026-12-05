# Tải tiếp checkpoint 377 — 30/11/2026

AG đã lấy kết quả từ đúng call GPU cũ `fc-01M8MB3VT4B96TA1X6JNY0T9SQ`: `finish_reason=stop`, 6.401 input / 151 output token. Thời gian hàm generate là 18,978 giây; đây không phải số đo GPU utilization. Chưa dispatch action hoặc cập nhật ledger.

Raw SHA256: `a8245ee2f5c27ca2dec2c5eecb6e1f06c48bf7c01d15e402fba224caa76a78e8`.

## Lỗi và bản sửa

Lần export trước thất bại sau 431,977 giây. Phân tích AG chỉ ra race Windows Python 3.12: một thread resolve đường dẫn khi thread khác tạo thư mục, khiến prefix đường dẫn thay đổi và bị containment guard bác bỏ. Kiểm tuần tự toàn bộ 1.492 đường dẫn đều đạt; chưa thấy bằng chứng blob hỏng hoặc symlink.

Codex và reviewer độc lập kiểm dữ liệu local: **1.049 file / 11.001.924 byte đúng hash và size**, thiếu **443 file / 291.574.950 byte**, không có file sai hash hoặc ngoài inventory. Gen377 giữ SHA/seal `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0`.

Chỉ sửa review tool `cm4_cloud_preemption_20261130/collect_evidence.py`, không đổi production pipeline:

- Kiểm đường dẫn, tạo đủ thư mục cha và kiểm lại tuần tự trước thread pool. Worker chỉ đọc blob, tạo file độc quyền và kiểm hash.
- Thêm `--resume`: kiểm metadata/seal và hash/size file đã có; bỏ qua file hợp lệ, chỉ tải file thiếu. File hỏng, symlink hoặc file ngoài inventory làm dừng, không bị ghi đè hoặc xóa.
- Giữ metadata, file hợp lệ và failure cũ. Mỗi resume ghi admission/result/failure mới. Lỗi validation trước admission được ghi qua stderr, chưa tạo failure JSON riêng.

**7 test offline PASS / 0,229 giây**. Reviewer độc lập chạy 7 test PASS / 0,205 giây và fixture kiểm tải thiếu, giữ nguyên byte/mtime, kiểm đường dẫn ở main thread, từ chối file hỏng trước khi đọc blob. Chưa chạy downloader mới với Modal thật. [Audit local](audit.json).

## Phạm vi xác minh raw model

Reason dài đúng **240 ký tự**, bằng giới hạn schema hiện hành. JSON hợp lệ, finish stop và output 151 dưới cap 1.024: đuôi `The link is un` chưa chứng minh token truncation. Không sửa raw reason hoặc tự hoàn thành câu.

Kiểm offline envelope, model/revision/GPU/vLLM, finish reason và structured-output policy đạt so với code pin và cloud spec đã tải. Expected input 6.401 hiện dựa vào reservation AG báo; request/manifest gốc chưa có local. **Chưa kiểm đủ prompt/schema/refs/binding, chưa dispatch.** Usage thực tế cần đối soát ledger, không cộng hai lần hoặc xóa lịch sử unknown.

## Bước tiếp theo

AG chỉ chạy [AG_RUN.md](AG_RUN.md) tải tiếp 443 file. Codex lượt này không gọi remote/inference/deploy.

Khi đủ 1.492 file / 302.576.874 byte, kiểm events, manifests, helper journal, 16 cache đã materialize và binding raw call cuối; sau đó mới triển khai reconciliation/resume. Giữ owner/grants và lịch sử lỗi. Pipeline chưa có automatic resume sau preemption.
