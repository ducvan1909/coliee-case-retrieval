# P3 infrastructure — chuẩn bị offline 27/11/2026

> Runtime đã triển khai sau authorization mới: [P3 runtime report](../cm4_citation_p3_runtime_20261127/REPORT.md), [lệnh AG](../cm4_citation_p3_runtime_20261127/AG_RUN.md). Baseline/draft cũ giữ nguyên. Adapter không còn pending ở code hiện hành; P2 semantic vẫn chưa đạt. Báo cáo dưới giữ checkpoint hạ tầng ban đầu.

> **Trạng thái mới sau lần thử cuối:**[P2 stop disposition](../cm4_citation_last_results_20261127/REPORT.md) đóng vòng sửa P2 vì source reasoning chưa đủ. P3 giữ20jobsplanned/noadmissions; không đổi gates/manifest hoặc tự promote model run. Snapshot và hạ tầng offline được bảo toàn.

> **Đã nhận kết quả P2 follow-up:**[auditactual](../cm4_citation_p2_followup_results_20261127/REPORT.md) chưa nghiệm thu semantic/summaryfidelity. P3 vẫn20plannedjobs/noadmission; không thay gates/manifest hoặc mở inference. Các phần dưới là checkpoint chuẩn bị hạ tầng.

Đã tạo package riêng và draft thực, **0 provider calls**. P2 code binding và plan bất biến giữ nguyên; P2 ledger do AG chạy có thể tiếp tục tăng, Codex không ghi vào đó. [Kế hoạch](../../docs/plan/CM4_CITATION_P3_INFRASTRUCTURE_20261127.md), [hướng dẫn](PREPARE.md), [validation](local_validation.json), [draft proposal](draft_validation.json).

## Đã triển khai

`core.py` khóa cohort/source/candidate/settings/code bằng hashes và snapshot. Selection tái lập theo seed, một query cho mỗi exact hash, loại exposed/duplicate aliases. Train inventory chỉ có IDs, không có answers. Snapshot baseline có thể import vào draft mới mà giữ code cũ, không lệ thuộc workspace treatment đã đổi.

`runner.py` có job states planned/prepared/admitted/complete/partial/failure/unknown, immutable artifact/seal theo job và run lock. Completed local jobs được bỏ qua khi resume; admitted/unknown/failure/partial dừng để inspect, không tự gửi lại. Invalid executor output giữ raw response cùng usage hợp lệ, không xóa cost. Accounting phân biệt chưa gửi (incurred0), submitted unknown và known usage. Local caps kiểm trước admission tiếp; không hứa reserve kích thước future call.

`evaluator.py` tách gold offline, tính micro trên đủ query/denominator. Output null vẫn là missing/partial work, không negative. Final metrics chỉ khi đủ complete; observed positives/FP và chi phí lỗi vẫn báo. Không gọi F1 provisional là lower bound; partial TP chỉ góp recall lower khi ghi rõ đã khóa. Paired comparison cần đủ gates và model execution; local fixtures không chứng minh quality/superiority.

`cli.py` có draft/inspect/run/evaluate. **Default model run luôn bị chặn:** P2/config/cohort/budget/baseline đang pending và chưa có native-v2 execution adapter. Đây là hạ tầng offline, chưa phải runner sẵn sàng gửi P3 inference. Shared native/P2 files không sửa để tránh làm invalid run đang chờ kết quả.

## Draft thực đã prepare

- Hiện hành: `cache/cm4-citation-p3-infrastructure-draft-v2-20261127`.
- Inventory 1.522 IDs train từ M0; proposal **10 query/20 jobs**, tất cả `planned`, prediction=null, không admissions/calls.
- Universe **7.708 cases**; solver snapshot **145 Python files**. Model/retrieval pins lấy từ profiles đã lưu, deployment/sampling phải kiểm lại trước inference. Budget để pending, không mặc định thành unlimited authorization.
- Seed `20261127`; query proposal: `065831`, `052509`, `011298`, `068113`, `059852`, `043560`, `000969`, `013724`, `098281`, `039860`. [Draft validation](draft_validation.json) giữ IDs đầy đủ. Danh sách có thể đổi khi người dùng chốt, nhưng phải tạo namespace/manifest mới.
- Snapshot baseline reuse từ draft đầu, không resnapshot theo treatment mới. Baseline legacy hiện tại chỉ là ứng viên chưa duyệt, không historical pre-citation comparator.

Draft đầu được giữ seal. Lần kiểm exposure phát hiện `028933` có trong evidence P1 đã đọc; bổ sung source-ID denylist của P1/P2 rồi tạo v2 trước khi mở bất kỳ outcome P3 nào. Không chọn lại theo gold/score; không gọi tập này clean holdout hoặc coi historical exposure ledger là audit đầy đủ.

## Kiểm thử và giới hạn

Reviewer tester độc lập chạy **31/31 PASS** trên code cuối; Main chạy lại cùng tập và kiểm draft thật. Test gồm selection/duplicate/exposure, manifest/source/snapshot tamper, baseline import qua thay đổi code/chained import/path escape, CLI gold isolation, no-resend, local budget/unknown/failure accounting, full-denominator metrics và gates so sánh.

[Test log](local_tests.log) và [local validation](local_validation.json) ghi bản chốt. Fixture dùng IDs/kết quả synthetic để kiểm arithmetic/protocol; không phải án pháp lý tự chế, source citation gold hay model quality. Actual train gold answers chưa mở trong chuẩn bị này.

Sau khi có P2: chốt/sửa phiên bản citation nếu cần, nối adapter native-v2 với snapshot riêng, xác nhận baseline/cohort/budget/config rồi prepare final runtime. Không tự chạy P3, không dùng P3 draft làm approval full290, không gọi local PASS là G4/G5.
