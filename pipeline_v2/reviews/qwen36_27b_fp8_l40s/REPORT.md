# Qwen3.6-27B-FP8 trên Modal L40S

Ngày 12/11/2026, người dùng giao Codex trực tiếp triển khai Qwen3.6-27B-FP8 trên một L40S Modal và kiểm tra sau triển khai. Lần kiểm này gửi một request tổng hợp, giới hạn 64 token đầu ra và cấu hình 0 retry.

- [Deployment Modal](https://modal.com/apps/ducvan122006/main/deployed/coliee-qwen36-27b-fp8-l40s) là `ap-ExJxc0Awcq1fBfCMuINCnH` phiên bản `v1`. Class `Qwen` dùng Modal SDK, một L40S, chế độ text-only, ngữ cảnh tối đa 8.192 token, một request xử lý tại một thời điểm và 60 giây trước khi thu hồi container rảnh.
- Runtime xác nhận `quantization=fp8`, vLLM `0.19.1` và `StructuredOutputsConfig(backend='xgrammar')`. Checkpoint từ Qwen được khóa ở revision `a56219b8202864dc6d3e565be5ff1eea01f54cb4` và lưu trong Modal Volume `coliee-qwen36-27b-fp8-hf-v1`.
- Log ghi 27,64 GiB VRAM khi nạp model và 10,82 GiB dành cho KV cache. vLLM dùng kernel W8A8 Block FP8 mặc định cho các kích thước thiếu cấu hình tối ưu trên L40S.
- [Kết quả request](canary_20261112T050453Z.json) đạt. Prompt yêu cầu verdict ngoài schema và một trường thừa. Engine trả `{"verdict":"unknown"}` với `finish_reason="stop"`, 30 token đầu vào và 7 token đầu ra. Thời gian trong phương thức generate là 8,89 giây. Thời gian từ khi bắt đầu hàm khởi tạo đến khi engine sẵn sàng là 318,05 giây. Tổng thời gian chờ phía client là 413,98 giây.
- Phạm vi kiểm là một schema tổng hợp. Cần dữ liệu riêng để đánh giá độ ổn định với schema M4 và chất lượng COLIEE.
- Lúc 12:13:38 +07:00, lệnh `modal container list --app-id ap-ExJxc0Awcq1fBfCMuINCnH --json` trả `[]` sau khi request hoàn tất.

| File | SHA-256 |
|---|---|
| `pipeline_v2/deployments/modal_qwen36_27b/app.py` | `e5c41e25a8ccabd052ffba781c55346e910273f5be0a16c1a0bbd8d18db239f7` |
| `pipeline_v2/deployments/modal_qwen36_27b/canary.py` | `53e19a69b1e48aa219685c4820f1d8956eb25872c6cb09b8133342a4407d17f9` |
