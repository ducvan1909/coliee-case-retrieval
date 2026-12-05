# Giao AG kiểm và triển khai continuation B

**Đã được thay bằng runbook triển khai:** sau yêu cầu “triển khai đi rồi cho ag chạy”, Codex đã hoàn tất code/bundle/actual-source local gates. AG dùng [AG_RUN hiện hành](../cm4_survey_b_resume_20261201/AG_RUN.md), plan `cache/sbr2/plan.json`; không triển khai lại từ bản kế hoạch cũ này.

Đọc và thực hiện [plan chi tiết](../../docs/plan/CM4_SURVEY_B_RESUME_20261201.md). Người dùng đã yêu cầu kiểm lại và tạo plan cho AG làm. Phạm vi là khôi phục B từ reply request13 đã lưu và chạy phần quota B còn lại; không rerun A/B từ đầu hoặc chạy C.

**Chưa có module/CLI/bundle continuation sẵn chạy.** Công việc của AG bao gồm export source B read-only, triển khai adapter/worker/service/operator và tests theo plan, rồi mới prepare/deploy CPU/upload/submit một successor. Không dùng old `run submit --arm B`, không tắt guards cũ hoặc tự clear owner.

Thứ tự bắt buộc:

1. Export/check chain B thực và pin actual tip; xác nhận receipt13success, 13requests/12actions, không in-flight/active/final/unknown, helper0. Giữ nguồn/manifests/receipts/grants nguyên vẹn.
2. Thêm repair event hẹp, chỉ clear `survey_packet_pending=[]`; kiểm ở producer và replay. Không dùng `request_reconciled`/abort/reappend receipt vì receipt13 đã success.
3. Seed child có lineage → repair → execute pending action13 **không model call** → kiểm counters/coverage → checkpoint durable. Gate actual-source và negative tests phải đạt; không chỉ dựa fixture mới.
4. Dedicated resume branch, không fresh/generic historical continuation; không nạp cache `gw3` hoặc response từ A. Bật boundary/cache scheduler, helper accounting/export cho resume và test 0-provider cả đường đóng survey → helper wave. Giữ owner campaign B suốt child, one-successor grants/fence; error/unknown không release.
5. Seal bundle mới, chỉ deploy CPU, upload inventory mới, một child cố định `cpu-survey-053591-B-resume-20261201-01`. Giữ cumulative1109request; sau13đãdùng chỉ còn1096 new requests. Không cộng chi phí79.473/2.222 lần hai.
6. Collect cùng saved call; evaluate/compare có lineage trong artifacts mới, không overwrite original failed B hoặc comparison cũ. Release owner chỉ khi terminal sạch và không còn pending/in-flight/effects unknown. Báo rồi dừng.

Các file/contract/gates/budget chi tiết và CLI phải triển khai nằm trong plan. Nếu evidence lệch, action13 đã chạy, owner thay đổi hoặc source có unknown effect: giữ dữ liệu, báo đúng field/hash và không cho provider đi tiếp. Không tự đổi namespace/cấp quota mới để vượt lỗi.

Main đã kiểm lại **38 focused tests PASS**, source hashes khớp bản **158tests PASS/2 skip lịch sử**. Reviewer `tester_advanced` đã review read-only và xác nhận cần nhánh resume riêng. Điều này chưa chứng minh prefix cloud B khôi phục được; đó là gate đầu tiên của AG.
