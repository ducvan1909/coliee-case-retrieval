# P1.2c — bàn giao đối chứng M1 cho AG

C0: `d2ec85b40d873ffd4afc8a95726edfdca0eedc1a`. C1: `f4412a73b9cbe31d23c78be710fda8efd62329a7`. Tài liệu này thuộc nhánh thử nghiệm `codex/p12-m1-paired`, không xác nhận đã tích hợp production.

## Điều kiện chạy

AG ưu tiên tài nguyên B2/B3, chỉ chạy benchmark fixture offline khi tài nguyên rảnh. Không inference, prepare/seal/resume campaign hoặc thay pins. Dùng hai checkout độc lập, cùng Python, dependency, tokenizer và thiết bị; không dùng timing P1.2b làm baseline mới.

Khóa 25 ID PASS gốc, seed 1729 và năm lượt. Survey sửa được chạy thêm và báo riêng. Năm điểm UNSUPPORTED giữ nguyên: `events-growing_state-2000`, `fullness-50`, `fullness-75`, `fullness-95`, `lifecycle-cold`. Không thay định nghĩa điểm để vượt giới hạn fixture.

## Đọc kết quả

Điều kiện đầu tiên là semantics và đường budget đều PASS. Mẫu khác evidence, payload, token, quyền, admission, usage/accounting, trạng thái hoặc exception không được tính delta. Giữ lại mọi lỗi, retry, UNKNOWN và bằng chứng sai khác để trả Codex; AG không sửa công cụ hoặc runtime.

Chỉ số chính là median wall `Engine.prepare(admit=True)` khi tắt profiler, ghép theo point ID, lifecycle/mode, seed và repeat. Tách baseline, profile, allocation, warmup và chi phí constructor/reopen/sync. Đảo thứ tự nhánh mỗi lượt. Báo cả slowdown, CPU, RSS, Python allocation, deepcopy, thời gian budget và overhead; năm mẫu chưa đủ p95 nên giữ UNKNOWN. Tách chuỗi state ổn định khỏi state tăng và restart khỏi steady.

M1 chỉ tránh deepcopy toàn bộ requests qua StateView; vẫn sao chép receipts và duyệt từng receipt. Không suy tỷ trọng profiler 99,76% thành savings live. AG lưu gói mới `pipeline_v2/reviews/cm4_p12_m1_ag_<date>/` gồm SHA, môi trường, lệnh, checksum, bảng cặp, parity, số liệu và REPORT.md; dừng sau đối chứng P1.2d.

## Lệnh Windows PowerShell

Thay `<REPO>` bằng checkout chứa Git objects và môi trường đã dùng cho P1.2b; thay `<NEW_ROOT>` bằng đường mới chưa tồn tại. Dùng chính hai SHA thực thi dưới đây; commit tài liệu cuối không thay thế SHA C1. Mọi lệnh công cụ chạy từ C0; worker tự chuyển cwd sang đúng checkout.

```powershell
$repo = '<REPO>'
$py = Join-Path $repo '.venv/Scripts/python.exe'
$c0 = '<NEW_ROOT>/checkout-C0'
$c1 = '<NEW_ROOT>/checkout-C1'
$out = '<NEW_ROOT>/artifacts'
$ag = Join-Path $repo 'pipeline_v2/reviews/cm4_p12_controlled_ag_20261224'
$c0sha = 'd2ec85b40d873ffd4afc8a95726edfdca0eedc1a'
$c1sha = 'f4412a73b9cbe31d23c78be710fda8efd62329a7'
git -C $repo worktree add --detach $c0 $c0sha
git -C $repo worktree add --detach $c1 $c1sha
Set-Location $c0
& $py -B -m pipeline_v2.experiments.cm4_p11_context_profiling pair-plan --matrix "$ag/MATRIX_PLAN.json" --metrics "$ag/METRICS_SUMMARY.json" --c0-checkout $c0 --c0-python $py --c0-sha $c0sha --c1-checkout $c1 --c1-python $py --c1-sha $c1sha --output "$out/plan" --repeats 5
& $py -B -m pipeline_v2.experiments.cm4_p11_context_profiling build-pair --plan "$out/plan/PAIR_PLAN.json" --output "$out/fixtures"
& $py -B -m pipeline_v2.experiments.cm4_p11_context_profiling verify-pair --plan "$out/plan/PAIR_PLAN.json" --fixtures "$out/fixtures/PAIR_FIXTURES.json" --output "$out/verification"
& $py -B -m pipeline_v2.experiments.cm4_p11_context_profiling run-paired --plan "$out/plan/PAIR_PLAN.json" --fixtures "$out/fixtures/PAIR_FIXTURES.json" --output "$out/runs" --allocation
& $py -B -m pipeline_v2.experiments.cm4_p11_context_profiling summarize-paired --inputs "$out/runs/PAIRED_RUNS.json" --output "$out/summary"
```

Dừng ngay nếu một lệnh trả exit code khác 0. `run-paired` tự xác minh lại trước mỗi cặp, không thay thế việc AG kiểm toàn bộ log và báo cáo. Không tái sử dụng thư mục output đã tồn tại sau lỗi.

Smoke nhỏ: tạo plan/output mới và thêm `--points reference-review --survey-extra --repeats 1` ở `pair-plan`. Đây chỉ là kiểm CLI và semantics Review/Survey, không đủ kết luận hiệu năng. Full25: bỏ các cờ giới hạn, giữ năm lượt. Muốn Survey ngoài 25: thêm `--survey-extra` vào plan mới và tách dòng kết quả Survey trong báo cáo.
