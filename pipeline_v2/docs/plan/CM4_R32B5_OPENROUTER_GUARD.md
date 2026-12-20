# R3.2b.5 · Kiểm OpenRouter và điều kiện tiếp tục đến pilot

Đã duyệt ngày 21/12/2026 theo [mục 6.13](CM4_QUALITY_EXPERIMENTS_CODEX.md). Mốc R3.2b.5 chỉ kiểm offline. Không prepare, gọi provider, chạy retrieval, inference hoặc mở ba worker trong mốc này. Giữ nguyên pins, runtime đóng băng, snapshot và báo cáo lịch sử. Giữ advisory OFF, không migration.

## Prompt Codex · Kiểm đường gửi và recovery không mạng

Làm trên codex/r32b-runtime-compat từ b7305b04d4e69f8657db637bc25d66c0efefa2ef. Đọc AGENTS.md, CM4_CURRENT.md từ main, REPORT.md, TRACE.md và AG_HANDOFF.md của R3.2b.4, native_factory.py của runner tại 2e852b4. Main giao implementer adapter kiểm trong cm4_r32_runtime_compat và tester độc lập phụ trách tests. Không thay oracle Modal cũ.

1. Lần đường Engine → durable_api_transport → DurableLocalAPI → OpenRouterQwenTransport trên đúng ba snapshot. Tái dùng formatter, tokenizer, serialization, attempt.json, receipt và ledger thực của code. Chỉ mô phỏng tại biên HTTP, cấm mạng ở mọi đường và không dùng credential thật. Nếu thiếu asset thì ghi rõ phần chưa xác minh.
2. Cài guard trước khi tạo hoặc phát tán tham chiếu tới transport. Kiểm trước ghi nhận delivery và tại ranh giới HTTP cuối, kể cả đường send_frozen, retry, fallback và recovery nếu có. Ràng buộc request, phiên, revision, manifest, schema, alias, raw body và đoạn thực gửi. Phân biệt hash của JSON chuẩn hóa với byte HTTP đã serialize. Không sửa body hoặc receipt để làm cho khớp.
3. Thử đường hợp lệ, mất một phần/toàn bộ excerpt, cùng chữ khác nguồn, tráo vai trò, đoạn gộp, đổi body sau kiểm, stale receipt, phương thức đã lưu trước khi cài guard, thiếu proof, 502, timeout, malformed có response, crash trước/sau intent, sau ghi attempt, sau nhận response và trước commit. Không cho gửi trùng hoặc retry UNKNOWN. Báo số lần HTTP giả và delta delivered, quyền cite, state, accounting trên từng phiên bản. Không đồng nhất malformed với chưa gửi. Giữ max_upstream_retries=0 cho đường pilot.
4. Kiểm cả đường fit bình thường với tokenizer đã pin khi có thể. Phân biệt guard bỏ lọt, chặn đúng và chặn nhầm. Khi không thể bao phủ đường gửi hoặc recovery, báo blocker, không tự chọn migration. Kiểm cuối, commit, push, bàn giao CLI và ma trận tại pipeline_v2/reviews/cm4_quality_r3_2b_5/. Chờ kết quả AG trước khi mở 3b.

## Prompt AG · Đối chiếu độc lập khi nhận CLI

Giữ gói audit cũ. Dùng nguồn chỉ đọc, tokenizer đúng hash và output mới. Kiểm ngoại tuyến guard trên dữ liệu lịch sử có đủ binding. Báo coverage từng tầng, không tái tạo chữ ký hoặc receipt thiếu. Phân biệt kiểm body đã lưu, chạy lại fitter và mô phỏng transport. Đối chiếu 1.733 request, 1.735 attempt, 5.650 lượt ref, sáu malformed, hai retry và năm prefix. Không dùng dữ liệu không đủ để kết luận PASS. Không gửi lại request. Ghi lý do cho mọi sai lệch, chi phí CPU, RAM và độ trễ. Dừng trước prepare.

## Điều kiện chuyển mốc đã duyệt

1. Codex và AG ghi rõ commit, ba phiên bản, đường gửi và recovery đã kiểm, phạm vi dữ liệu, kết quả và giới hạn. Chỉ mở 3b khi hai báo cáo trên cùng bản code xác nhận cả ba phiên bản chặn sai lệch trước gửi hoặc trước delivery tương ứng, không bỏ lọt đường thiếu proof, không gửi trùng và không làm kẹt tải bình thường. Đối chiếu lịch sử không thay thế kiểm guard. UNKNOWN ở kiểm tra bắt buộc vẫn chặn.
2. Khi đạt, Codex tiếp tục ngay [R3.2b.3b](CM4_R32B3_RUNTIME_PINS.md) trên commit đã nghiệm thu. Kiểm guard trong từng worker từ khởi tạo tới resume. Bàn giao commit, CLI và bằng chứng độc lập cho AG. Codex không vận hành thật.
3. AG kiểm runner tích hợp, registry, isolation, phạm vi từng phiên, accounting và guard sau restart. Chỉ khi đạt mới thực hiện [quy trình pilot](CM4_R32B_PILOT_AG.md). Giữ Review gốc, Case Profile OFF, advisory OFF. Dừng sau 5 nhóm đầu, 10 phiên logic.
4. Không cần người dùng duyệt lại giữa các mốc. Không suy PASS từ im lặng hoặc chỉ từ test fixture. Lỗi trong phạm vi thì trả evidence cho Codex sửa và kiểm lại. Nếu cần thay kiến trúc hoặc migration, dừng và trình phương án riêng.
