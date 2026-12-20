# R3.2b.5 · Đề xuất kiểm guard trên đường gửi OpenRouter

Chờ duyệt kiểm offline. Ưu tiên giữ ba phiên bản đã khớp pin cho đối chứng. Chưa có căn cứ phải di chuyển dữ liệu lịch sử do lỗi delivery. Không sửa pins, runtime đóng băng, snapshot hay báo cáo cũ. Không mở controller ba worker, prepare, provider, retrieval hoặc inference. Giữ advisory OFF.

## Prompt Codex · Kiểm đường gửi và recovery không mạng

Làm trên codex/r32b-runtime-compat từ b7305b04d4e69f8657db637bc25d66c0efefa2ef. Đọc AGENTS.md, CM4_CURRENT.md từ main, REPORT.md, TRACE.md và AG_HANDOFF.md của R3.2b.4, native_factory.py của runner tại 2e852b4. Main giao implementer adapter kiểm trong cm4_r32_runtime_compat và tester độc lập phụ trách tests. Không thay oracle Modal cũ.

1. Lần đường Engine → durable_api_transport → DurableLocalAPI → OpenRouterQwenTransport trên đúng ba snapshot. Tái dùng formatter, tokenizer, serialization, attempt.json, receipt và ledger thực của code. Chỉ mô phỏng tại biên HTTP, cấm mạng ở mọi đường và không dùng credential thật. Nếu thiếu asset thì ghi rõ phần chưa xác minh.
2. Cài guard trước khi tạo hoặc phát tán tham chiếu tới transport. Kiểm trước ghi nhận delivery và tại ranh giới HTTP cuối, kể cả đường send_frozen, retry, fallback và recovery nếu có. Ràng buộc request, phiên, revision, manifest, schema, alias, raw body và đoạn thực gửi. Phân biệt hash của JSON chuẩn hóa với byte HTTP đã serialize. Không sửa body hoặc receipt để làm cho khớp.
3. Thử đường hợp lệ, mất một phần/toàn bộ excerpt, cùng chữ khác nguồn, tráo vai trò, đoạn gộp, đổi body sau kiểm, stale receipt, phương thức đã lưu trước khi cài guard, thiếu proof, 502, timeout, malformed có response, crash trước/sau intent, sau ghi attempt, sau nhận response và trước commit. Không cho gửi trùng hoặc retry UNKNOWN. Báo số lần HTTP giả và delta delivered, quyền cite, state, accounting trên từng phiên bản. Không đồng nhất malformed với chưa gửi. Giữ max_upstream_retries=0 cho đường pilot.
4. Kiểm cả đường fit bình thường với tokenizer đã pin khi có thể. Phân biệt guard bỏ lọt, chặn đúng và chặn nhầm. Khi không thể bao phủ đường gửi hoặc recovery, báo blocker, không tự chọn migration. Kiểm cuối, commit, push, bàn giao CLI và ma trận tại pipeline_v2/reviews/cm4_quality_r3_2b_5/. Dừng trước 3b.

## Prompt AG · Đối chiếu độc lập khi nhận CLI

Giữ gói audit cũ. Dùng nguồn chỉ đọc, tokenizer đúng hash và output mới. Kiểm ngoại tuyến guard trên dữ liệu lịch sử có đủ binding. Báo coverage từng tầng, không tái tạo chữ ký hoặc receipt thiếu. Phân biệt kiểm body đã lưu, chạy lại fitter và mô phỏng transport. Đối chiếu 1.733 request, 1.735 attempt, 5.650 lượt ref, sáu malformed, hai retry và năm prefix. Không dùng dữ liệu không đủ để kết luận PASS. Không gửi lại request. Ghi lý do cho mọi sai lệch, chi phí CPU, RAM và độ trễ. Dừng trước prepare.

## Quyết định sau khi có hai báo cáo

Chỉ đề xuất mở lại 3b nếu cả ba phiên bản chặn mọi thử nghiệm sai trước egress hoặc trước delivery tương ứng, không bỏ lọt đường không có proof, không gửi trùng và không làm kẹt tải bình thường. Worker tích hợp sau đó vẫn phải kiểm registry, isolation và fence toàn phiên trước pilot. Nếu thiếu điểm chặn tin cậy, trình phương án runtime con mới, đối chứng ghép cặp và kế hoạch migration riêng.
