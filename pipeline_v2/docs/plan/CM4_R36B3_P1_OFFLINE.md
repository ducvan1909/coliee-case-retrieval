# R3.6b.3 và P1 · Một vòng tối ưu runner cuối và audit production Review

## Quyết định 24/12/2026 · Triển khai song song

Người dùng cho phép Codex viết code và kiểm thử nhẹ B3 ngay trong khi B2 tiếp tục validation bản sửa race. Thay các hướng dẫn trước đây yêu cầu chờ B2 xong mới viết code. Không thay điều kiện nghiệm thu. Mốc 6/18 warm contiguous là tiến độ được báo, không dùng để suy ra lượt còn trống.

- **Codex Runtime** tạo worktree sạch riêng, nhánh codex/r36b3-runner từ checkpoint 169a04d4e880330afc9a36c9816b2486841b7102. Ghi riêng SHA checkpoint và revision thực chạy theo freeze. Không chuyển nhánh, thay môi trường, sửa file, root, registry, worker hay fixture của suite B2 đang chạy. Chỉ chạy unit test nhẹ với mock riêng, hoãn khi có tranh chấp tài nguyên.
- **Phân công chạy**. Tiến trình hiện tại giữ toàn bộ bước đang chạy và đã xếp lịch tự động. Codex ghi trong bàn giao phần đã xong, đang chạy, đã xếp lịch và phần độc lập chưa giao. Ghi SHA, freeze, lệnh, root, log, checkpoint, trạng thái in-flight và người phụ trách. Không dừng suite để chuyển việc. Nếu suite đã bao gồm mọi bước, AG chỉ theo dõi đọc và kiểm artifact.
- **AG được phép chạy offline** các phần chưa khởi chạy đã được Codex bàn giao rõ, trên đúng revision và root fixture riêng. Kiểm tiến trình và lịch tự động trước khi chạy. Một phép đo chỉ có một bên chạy. Không tiếp quản root sống, không gửi lại UNKNOWN, không khởi chạy lại để né STOP hoặc lỗi. Nếu không rõ quyền sở hữu thì chỉ đọc và đối soát. Không chạy tải nặng đồng thời với B2 hoặc profiling P1.1.
- **Trước benchmark B3** phải có kết quả B2 đầy đủ cho cả hai lịch, parity và recovery trên bản sửa race. Đối chiếu B3 với SHA cuối B2, tích hợp mọi sửa lỗi liên quan và kiểm lại phần bị ảnh hưởng. Khi B2 chưa đạt, chỉ giữ B3 ở mức phát triển cách ly. Sau khi đạt và nhận bàn giao, AG được chạy kiểm chứng B3 offline theo phạm vi dưới đây mà không cần xin duyệt lại. Chưa mở vận hành thật.

**Cập nhật 23/12 lúc 23:39**. P1 đã nghiệm thu ở mức xác định hướng điều tra. Chuyển phần đo chi tiết sang [P1.1](CM4_P11_CONTEXT_PROFILING.md). R3.6b.2 tiếp tục theo điều kiện bên dưới, giữ nguyên suite cũ và tách bản kiểm sửa race. P1.1 không mở thêm vòng tối ưu runner.

Đã duyệt ngày 23/12/2026. Đọc [quy tắc điều phối](../../../AGENTS.md), [trạng thái hiện hành](../CM4_CURRENT.md) và [contract R3.6b.2](CM4_R36B2_OFFLINE.md) từ main. Các nhánh công việc có thể chưa chứa hướng dẫn mới.

## Bằng chứng và giới hạn

Gói AG tại pipeline_v2/reviews/cm4_r36b_2_performance_ag_20261223/ khớp 7/7 checksum. Trên 144dbb734044c0b3047bf0412a2723f201ada987, lịch liên tiếp có 18 execute mỗi đường, warm có 12 hit và 6 miss. Trung vị parent cold 173,43 giây, warm 268,93 giây. Memory seal trước và sau có 12 và 18 mẫu, asset revalidation có 12, replay oracle có 6. Không cộng median hoặc thời gian lồng nhau. reproduce_audit.py chỉ kiểm checksum. Chưa tái hiện toàn bộ microbenchmark hoặc chứng minh chi phí mỗi request production.

Chỉ offline. Giữ Review gốc, Case Profile và Advisory OFF. Không sửa production, runtime lịch sử, guard, pins, nguồn, snapshot hoặc báo cáo cũ. Không prepare, seal hoặc resume campaign thật, không provider, retrieval mới, inference hay deploy. Giữ operational_ready=false.

## Prompt Codex Runtime · Hoàn tất R3.6b.2 và triển khai R3.6b.3 song song

1. Trên codex/r32b-runtime-compat, giữ suite hiện có. Không restart để đổi số liệu. Hoàn tất lịch luân phiên, so cold/warm/restart và ma trận recovery theo R3.6b.2. Bàn giao riêng full SHA, kết quả và giới hạn cho AG kiểm độc lập. Nếu có sai khác về bằng chứng, quyền, trạng thái hoặc gửi trùng, xử lý trong mốc hiện tại rồi kiểm lại. Nếu chưa chứng minh được tính đúng đắn, báo blocker. Không dùng tốc độ để vượt điều kiện này.
2. Trên worktree B3 riêng, ghi rõ parent và tách thay đổi R3.6b.3. Chỉ sửa pipeline_v2/experiments/cm4_r36_runner/ và thêm pipeline_v2/reviews/cm4_r36b_3_runner/. Main giao implementer và tester_advanced kiểm bản cuối. Giữ cold làm đối chứng và đường phục hồi. Không sửa thư mục báo cáo R3.6b.2 đã bàn giao.
3. Ưu tiên giảm công việc trùng trong một execute. Lập bảng dữ liệu được dùng lại, chủ sở hữu, thời hạn, điều kiện mất hiệu lực và cách kiểm thay đổi giữa lúc xác minh và sử dụng. Xem xét package verification, memory seal, sparse assets và replay oracle. Chỉ dùng lại kết quả trên cùng dữ liệu đã chứng minh bất biến. Metadata file và code pins riêng lẻ không chứng minh nội dung. Nếu thiếu bảo đảm thì kiểm đầy đủ, nếu nguồn không đáng tin thì chặn.
4. Giữ kiểm an toàn trên từng lượt. Chỉ chuyển đối chứng thuần túy ra khỏi execute khi chứng minh lỗi tương ứng vẫn được phát hiện trước hành động có tác dụng. Không đơn thuần tắt seal, giảm tần suất kiểm hoặc bỏ oracle để đạt số đo. Báo cả thời gian đối chứng tách riêng và tổng toàn quy trình.
5. Kiểm cùng workload R3.6b.2, ba prefix, sáu phiên, hai lịch, 18 execute và ba status mỗi lịch cho mỗi đường. Kiểm sửa nội dung giữ metadata, đổi file khi đang đọc, sửa state trong RAM, prefix bị sửa, suffix đứt, đổi phiên, stale status, STOP, crash, lease, UNKNOWN và chống gửi trùng. Giữ giới hạn một HTTP mock mỗi execute. Đối chiếu payload cuối, evidence, grants, receipt, verdict, state, accounting với cold và full replay. Giữ nguyên quyền và provenance.
6. Báo paired delta theo phiên, bước và action, median, p95 khi đủ mẫu, tổng wall, CPU, RAM, hit/miss, restart, lỗi và retry. Mục tiêu giảm median parent warm ít nhất 70% so với cold cùng lịch và status nhanh dưới 2 giây. Báo độc lập từng lịch. Mức 52,03 giây chỉ tham khảo cho cold 173,43 giây. Không dùng số đo mock để suy ra savings live.
7. Bàn giao REPORT.md, AG_HANDOFF.md, CLI tái hiện, phiên bản, checksum, test và số đo thô gọn. Commit/push đúng nhánh. Dừng sau một vòng R3.6b.3 dù trượt mục tiêu.

## Prompt AG · P1 bắt đầu ngay

Audit chỉ đọc đường production Review tại main a7da692 và đối chiếu revision thực tế ghi trong artifact lịch sử nếu có. Ghi full SHA từng nguồn. Phân biệt đường production, cold start, resume, steady state, pilot isolation và replay fixture. Không chờ Codex kết thúc suite để đọc code và log. Không attach profiler hoặc chạy tải nặng cạnh tranh.

1. Truy vết từ entrypoint đến execute và commit. Lập bảng vòng đời worker, Engine, RuntimeSnapshot.sync và _apply, RunState, SparseSession, durable_api_transport. Ghi file, symbol, nơi khởi tạo, tái dùng, invalidation và số lần gọi theo process, phiên, request và event.
2. Xác định deepcopy áp dụng trên toàn prefix hay chỉ event mới. Kiểm chi phí dựng index, xác minh asset, tokenization và tạo transport xuất hiện khi nào. Phân biệt số lần gọi quan sát với suy luận từ code. Không ngoại suy microbenchmark dựng toàn bộ lịch sử thành thời gian mỗi request.
3. Dùng trace và công cụ hiện có. Báo CPU, wall, RAM, I/O, request, token, chi phí gồm lỗi, retry và UNKNOWN nếu có. Tách thời gian provider khỏi host và thời gian lồng nhau. Thiếu bằng chứng thì ghi UNKNOWN. Nếu thiếu công cụ, gửi Codex yêu cầu đo cụ thể, fixture, đầu ra và tiêu chí tái hiện. AG không tự viết hoặc sửa script. Codex chỉ bổ sung công cụ offline cách ly khi cần, kiểm fixture và bàn giao CLI.
4. Lưu tại pipeline_v2/reviews/cm4_p1_review_performance_ag_<date>/ gồm REPORT.md, bảng vòng đời, số đo, lệnh, checksum và xếp hạng tối đa ba hướng theo lợi ích production, độ tin cậy và rủi ro. Không triển khai sửa production.

## AG sau bàn giao và quyết định kết thúc

AG kiểm độc lập từng bản cuối trên đúng SHA và root fixture mới theo mục sau bàn giao của R3.6b.2. Giữ riêng artifact từng mốc. Đối soát sáu phiên, 58 khóa session và candidate case, terminal hoặc blocker, không ép kết luận. Không chạy lại phép đo đã có bằng chứng hợp lệ trên cùng revision và điều kiện.

Main chọn đường đã chứng minh đúng và an toàn, xét tổng thời gian cả giám sát, RAM và độ ổn định. Nếu warm chưa có lợi thế thì ưu tiên cold đủ điều kiện. Nếu cả hai chưa đạt an toàn, báo blocker. Không tự mở R3.6b.4. Quay lại mục tiêu chất lượng citation, TP/FP/FN và chi phí Review. R3.6c, thay đổi production và inference cần quyết định riêng.
