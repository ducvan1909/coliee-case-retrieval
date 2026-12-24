# P1.2c–d · Đối chứng M1 khi chuẩn bị request

Đã duyệt 24/12/2026. Đọc [phân công](../../../AGENTS.md), [CM4 hiện hành](../CM4_CURRENT.md), [ma trận gốc](CM4_P12_CONTROLLED_BENCHMARK.md) và [bảng cải tiến](CM4_BRANCH_IMPROVEMENTS.md) từ main.

## Phạm vi đã nghiệm thu

P1.2a tại 58383f0b7fcb1973a8de1e3d11de42c3d866c8ce. P1.2b tại pipeline_v2/reviews/cm4_p12_controlled_ag_20261224/ khớp 4/4 checksum. Chấp nhận 25 điểm, mỗi điểm 5 lượt mỗi chế độ baseline, profile và allocation, không sai parity. Giữ nguyên năm điểm UNSUPPORTED và lỗi phase-survey trong gói cũ. 99,76% là tỷ trọng khi bật profiler tại một điểm. Không dùng làm dự báo savings. M1 tránh sao chép payload request, vẫn đọc receipts và duyệt từng receipt.

## Prompt Codex · P1.2c

Tạo worktree riêng và nhánh codex/p12-m1-paired từ full SHA P1.2a ở trên. Không chạm worktree hoặc pins B2/B3. Đọc git show 53761fc và báo cáo cm4_review_efficiency_m1. Giao implementer và tester_advanced. Dùng .venv/Scripts/python.exe. Không chạy benchmark đầy đủ thay AG.

1. Commit đối chứng C0. Chỉ sửa fixture, test và hỗ trợ so sánh trong pipeline_v2/experiments/cm4_p11_context_profiling/ và gói mới pipeline_v2/reviews/cm4_p12_m1_paired/. Tái hiện lỗi phase-survey, gắn đúng input policy với model-controlled source fitting. Không hạ guard, đổi policy production hoặc đổi mode để vượt lỗi. Xác nhận đi đúng đường Survey. Kiểm 25 cấu hình cũ giữ nguyên định nghĩa. Năm điểm UNSUPPORTED giữ nguyên, không ép cho qua.
2. Commit thử nghiệm C1 từ C0. Chỉ chuyển logic M1 từ 53761fc5801dcd7b1dcf92b3a73ed31838c5e533 vào pipeline_v2/experiments/cm4_modal_runtime/controller_budget.py và pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py cùng test thích hợp. Không kéo theo Compact Survey hoặc các nhánh khác. Không đưa bản sửa lên main hay thay campaign. Không thêm bộ đếm gia tăng, tối ưu receipts, resume hoặc telemetry trong vòng này.
3. Xác minh C0 dùng đường cũ và C1 thực sự gọi StateView.request_budget_limits khi admit=True. Dùng kiểm riêng ngoài phép đo tốc độ. Giữ hành vi với state thường, generation cũ, request thiếu, field thiếu, local/provider, short circuit, thứ tự lỗi, retry, UNKNOWN và overage. Chạy kiểm đối chiếu M1, hồi quy P1.2, smoke ngắn Review và Survey. Đối chiếu cả giữa C0/C1 và giữa bật/tắt profiler. Không bỏ qua sai khác evidence, giới hạn, quyền, payload, token, admission, trạng thái hoặc exception.
4. Bàn giao hai full SHA thực thi, diff giới hạn, phiên bản công cụ, schema, checksum, test, REPORT.md và AG_HANDOFF.md. Cho AG lệnh Windows dựng hai root từ cùng seed, xác minh fixture tương đương, chạy xen kẽ, ghép mẫu và báo delta. Cung cấp CLI cần thiết từ C0 để AG không phải viết script. Commit tài liệu cuối riêng nếu cần, push và dừng.

## Prompt AG · P1.2d

Sau bàn giao, tự kiểm checkout C0/C1 và chạy benchmark độc lập khi tài nguyên rảnh, ưu tiên B2/B3. Không coi tiến trình kết thúc là bằng chứng B2/B3 đạt. Không chạy inference hoặc prepare campaign thật.

1. Khóa 25 ID PASS theo MATRIX_PLAN.json và kết quả gốc, seed 1729, cùng tham số, số lần lặp, thiết bị, tokenizer và môi trường. Dùng root mới tách biệt. So nội dung và trạng thái fixture ở đầu mỗi cặp. Xác minh cả hai đường budget đang chạy. Điểm Survey sửa được báo riêng ngoài 25. Không dùng timing cũ thay C0.
2. Đo 5 lần mỗi điểm mỗi nhánh, ghép theo ID, mode, seed và lượt lặp. Đảo thứ tự C0/C1 giữa các lượt. Tách warmup, baseline không profiler, profile và allocation. Giữ lỗi và retry. Đối chiếu parity trước khi tính tốc độ. Sai semantics hoặc sai nhánh thì dừng phần bị ảnh hưởng, trả bằng chứng cho Codex. Không tự sửa code.
3. Chỉ số chính là median wall của prepare có admission khi tắt profiler. Báo cả hai median, delta từng cặp, CPU, RAM, allocation, số deepcopy, thời gian kiểm budget, overhead và chi phí còn lại. Tách restart khỏi steady. Giữ p95 UNKNOWN với 5 mẫu. So riêng chuỗi 53 đến 2.005 event và trường hợp state tăng. Nêu cả điểm chậm đi, không gộp mẫu thiếu hay suy ra savings live.
4. Lưu pipeline_v2/reviews/cm4_p12_m1_ag_<date>/ với bảng cặp, parity, số liệu, môi trường, lệnh, SHA, checksum và REPORT.md. Đánh giá M1 có đủ giải quyết tăng trưởng theo lịch sử hay không. Dừng sau đối chứng. Main quyết định tích hợp hoặc tối ưu thêm sau khi xem dữ liệu.

P1.3 mới là định hướng. Không mở replay lịch sử hoặc vòng tối ưu runner mới. Đánh giá chất lượng sau B3 không phụ thuộc P1.2d.
