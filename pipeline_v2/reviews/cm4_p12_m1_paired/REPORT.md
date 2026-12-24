# P1.2c — M1 Paired Benchmark Tools

Kế hoạch đọc tại main `f25be1002446cbd974c1be2de162832c5c04672a`: CM4_P12_M1_PAIRED.md, CM4_BRANCH_IMPROVEMENTS.md, AGENTS.md và CM4_CURRENT.md. Worktree riêng `cache/codex_worktrees/p12-m1-paired`, branch `codex/p12-m1-paired`, tạo từ `58383f0b7fcb1973a8de1e3d11de42c3d866c8ce`. Không thay worktree P1.2a, main, B2/B3 hoặc pins campaign.

## Hai checkpoint bắt buộc

C0 là baseline: chỉ sửa input policy của fixture phase-survey và thêm test/hỗ trợ CLI so sánh trong toolkit. Logic controller budget/runtime snapshot giữ nguyên đường cũ. C1 bắt đầu sau C0, chỉ chuyển request-budget projection M1 và call site từ `53761fc5801dcd7b1dcf92b3a73ed31838c5e533` cùng test thích hợp. Không cherry-pick toàn commit, không Compact Survey, incremental budget, tối ưu receipts/resume hay telemetry.

M1 chỉ tránh sao chép payload request qua StateView.request_budget_limits; vẫn lấy receipts và duyệt từng receipt. Đây không phải bộ kiểm gia tăng hoặc lời hứa loại bỏ tăng trưởng theo lịch sử.

## Đầu vào AG đã đọc

Gói `<PRIMARY_REPO>/pipeline_v2/reviews/cm4_p12_controlled_ag_20261224/`: REPORT.md, COMMANDS_AND_ENV.md, MATRIX_PLAN.json và METRICS_SUMMARY.json khớp **4/4 checksum**. Chỉ đọc báo cáo/metadata đã có, không chạy lại benchmark hoặc sửa gói cũ.

Có 25 PASS IDs và năm UNSUPPORTED: events-growing_state-2000, fullness-50, fullness-75, fullness-95, lifecycle-cold. phase-survey là BUILD_ERROR riêng do InputPolicy thiếu binding model-controlled Survey matching. C0 phải khắc phục bằng policy fixture đúng, không hạ guard/đổi mode. Survey sửa được báo ngoài 25 điểm chuẩn; không ép năm unsupported thành supported.

Tỷ trọng 99,76% trong báo cáo AG là quan sát khi bật profiler tại một điểm, không dự báo savings. Chỉ baseline wall prepare có admission khi tắt profiler là chỉ số paired chính. Seed, điểm, lifecycle, policy, tokenizer/môi trường và trạng thái fixture đầu mỗi cặp phải khớp; sai semantics/path phải loại delta và giữ lỗi.

## Phạm vi kiểm Codex

Chỉ unit, regression và smoke nhỏ Review/Survey, không chạy full25 điểm hoặc sweep53–2.005event. AG thực hiện benchmark đầy đủ sau bàn giao và khi tài nguyên rảnh, ưu tiên B2/B3. Không inference, retrieval thật, provider, deploy, prepare/seal/resume campaign hoặc tích hợp lên main.

## Checkpoint thực thi

| Mốc | Full SHA | Phạm vi |
|---|---|---|
| C0 | `d2ec85b40d873ffd4afc8a95726edfdca0eedc1a` | 10 file toolkit; Survey fixture, CLI đối chứng, schema, parity, tài liệu và test; budget/runtime không đổi |
| C1 | `f4412a73b9cbe31d23c78be710fda8efd62329a7` | Hai runtime file M1 và `test_review_budget_view.py`; toolkit C0 giữ nguyên byte |

C0 chỉ là con của base P1.2a. C1 là con trực tiếp của C0. Commit tài liệu cuối tách riêng. Không cherry-pick toàn commit M1 gốc. Logic mới giữ collection path của RunState thường; với StateView chỉ lấy hai admission counters có kiểm generation, không cache, vẫn duyệt receipts. Diff runtime C1: 20 dòng thêm, 4 dòng bỏ; không Compact Survey hoặc tối ưu khác.

## Kiểm đúng đắn local

C0 implementer: 34 test `test_paired`, `test_controlled`, `test_profiling` PASS (62,321s); sau sửa cuối về join/status, 7 test paired PASS (6,416s). Tester độc lập trên bản đóng băng: 18 test paired/controlled PASS (26,931s), xác nhận hai runtime file bằng base, real AG pair-plan metadata PASS. Fullness-25 giữ requested lead_bytes=400 và realized=100; sửa realized thành101 rồi tạo lại checksum vẫn bị chặn.

C1 tester độc lập: 32 test `test_review_budget_view`, `test_runtime_snapshot`, `test_merged_hardening` PASS (1,486s). Đối chiếu trực tiếp hàm C0 lấy từ Git với C1: **10.000/10.000** kết quả bằng nhau, seed24122026, 5.000 trạng thái ngẫu nhiên × StateView/RunState thường. So cả giá trị trả về và loại/thông điệp exception: stale/invalid generation, request/field thiếu, dữ liệu scalar/container sai, local/provider, UNKNOWN và thứ tự cap/short circuit. Test M1 còn kiểm detachment, không deepcopy payload, failed request + retry success, charged accounting và historical overage.

Probe sau commit C1 trên Review thật với admit=True ghi `_usage_reason=2`, `request_budget_limits=3`; C0 accessor=0. Probe nằm ngoài mọi khoảng đo tốc độ. C1 giả nhãn C0 và dirty dependency bị từ chối. Checkpoint source gate kiểm 28 toolkit files chung, runtime tracked source C0=1.036/C1=1.037 (thêm test).

Các lỗi công cụ phát hiện trong review đã sửa trước C0: chuẩn hóa đệ quy có thể xóa khác biệt payload; summary đọc allocation trước baseline do thứ tự khóa JSON; chấp nhận dữ liệu semantic lưu sẵn mà chưa tính lại từ raw evidence; gộp nhầm metadata/cặp revision; chồng chi phí budget inclusive vào remaining; lẫn requested/realized fullness controls; thiếu historical manifests khi capture scratch. Test âm giữ payload, token, source refs, permissions, schema/action menu, usage/accounting, trạng thái, exception và nested evidence timestamps. Normalization chỉ áp dụng đúng đường schema đã ghi ở PAIRED_BENCHMARK.md; giữ nguyên artifact gốc và hash gốc.

Giới hạn fixture: thử thêm suite pre-effect abort nhưng setUpClass yêu cầu actual sealed gen88 source không có local, nên không có test nào của suite đó được thực thi. Không lấy nguồn campaign thật hoặc hạ guard để vượt điều kiện. Một targeted test confirmed invalid request receipt của merged hardening PASS. Hai test validation tạm fail khi runtime C1 chưa commit do source_revision vẫn là C0; phải chạy lại sau C1 pin, không bỏ kiểm hash.

## Kết quả cuối trên SHA đã pin

Ngày 24/12/2026 22:18 giờ Việt Nam: **41/41 test PASS**, 61,011s trên C1 committed; hai fixture-validation test đã PASS sau khi source_revision đúng. Lệnh:

```powershell
& '<REPO>/.venv/Scripts/python.exe' -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_paired pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_controlled pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_profiling pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view -v
```

Smoke CLI hai checkout committed: `pair-plan`, `build-pair`, `verify-pair`, `run-paired --allocation`, `summarize-paired` đều exit0. Chỉ `reference-review` và `phase-survey`, seed1729, một repeat; 2 mẫu × 3 loại baseline/profile/allocation = 6 cặp PASS, cả cross-branch và within-branch profiling parity. p95 UNKNOWN ở mọi dòng. Không dùng timing smoke để đánh giá M1. Thứ tự xen kẽ hai repeat đã kiểm bằng mock orchestration trong unit test; smoke một repeat chạy C0,C1.

`LOCAL_CHECKS.json` lưu kết quả gọn, hash artifact gốc và provenance. Raw artifact đầy đủ nằm trong cache worktree, không đưa dữ liệu lớn vào Git. Các checksum artifact và semantic raw-evidence đã được đọc lại bằng checked_pair sau smoke. Gói có `CHECKSUMS.sha256`; lệnh tái hiện đầy đủ ở [AG_HANDOFF.md](AG_HANDOFF.md), contract/schema ở toolkit [PAIRED_BENCHMARK.md](../../experiments/cm4_p11_context_profiling/PAIRED_BENCHMARK.md). Hoàn thành phần công cụ P1.2c; chờ AG benchmark P1.2d, chưa có kết luận hiệu năng hoặc tích hợp production.

Tester độc lập cuối đọc checksum/raw evidence 12 worker PASS; toolkit tree C0=C1 và C1 diff đúng hai runtime file cùng named test. `SOURCE_CHECKSUMS.json` ghi SHA-256 source bytes tại từng SHA thực thi, tách khỏi checksum gói tài liệu.
