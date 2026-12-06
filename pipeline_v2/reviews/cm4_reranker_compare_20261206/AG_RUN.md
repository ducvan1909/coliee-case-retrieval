# AG deploy và chạy comparison 4B

Gói này replay retrieval đã lưu của query case053591; không chạy full-case agent. Đọc `AG_PROMPT.md`, `REPORT.md`, `READY.json` và [monitoring](../../docs/CM4_AG_MONITORING.md). Chỉ thực hiện sau khi local pins PASS và không có campaign đang chạy/unknown. Không dùng gói benchmark cũ trên vanmmm400.

## 1. Profile và kiểm local

```powershell
Set-Location G:\Git\coliee-case-retrieval
if ($env:MODAL_TOKEN_ID -or $env:MODAL_TOKEN_SECRET) { throw 'Ambient credential overrides; stop' }
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
$agConsole = 'pipeline_v2/reviews/cm4_reranker_compare_20261206/ag-console-module-mode.log'
if (Test-Path -LiteralPath $agConsole) { throw 'Log already exists; inspect previous attempt before continuing' }
.venv/Scripts/python.exe -m modal profile current 2>&1 | Tee-Object -FilePath $agConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed' }
.venv/Scripts/python.exe -B -m pipeline_v2.reviews.cm4_reranker_compare_20261206.verify_ready 2>&1 | Tee-Object -FilePath $agConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Local pins failed' }
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare.cli validate --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json 2>&1 | Tee-Object -FilePath $agConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Input invalid' }
```

Gói input đã được Codex chuẩn bị; không extract lại khi file tồn tại. Nếu chuyển máy, chuyển riêng input đúng SHA trong READY và giữ nguyên source artifact khi cần kiểm. Không cần corpus/Qdrant để chạy đã có input. Tái tạo input từ đầu mới cần corpus + sealed cache. `recover_inputs --fetch` chỉ phục hồi exact missing prepared blobs bằng read-only state volume; không thay thế cache/event chain khác bị thiếu.

## 2. Deploy riêng

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.experiments.cm4_reranker_compare.modal_app 2>&1 | Tee-Object -FilePath $agConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Isolated deploy failed; do not score' }
```

App: `coliee-cm4-reranker-compare-4b-20261206`. Classes: `TokenInspector`, `Parity06B`, `Replay4B`. Cache riêng của comparison. Cho phép download exact model revision vào cache này. Không deploy file production `deployments/modal_cm4_reranker/app.py`, không sửa baseline protocol và không deploy controller/CPU coordinator cũ. Lưu deploy log, app URL và actual function IDs. Deploy PASS không chứng minh GPU chạy được.

Bắt buộc module mode (`deploy -m`): image chỉ có package path dưới `/root/pipeline_v2`, còn file mode đăng ký bare module `modal_app` không import được ở layout này. AG đã dừng trước deploy ở gói cũ; seal cũ giữ tại `pre-module-fix/68d5c45c953b94e1/`. Lệnh hiện hành và READY mới thay thế hướng dẫn cũ; allowance và worker pins giữ nguyên. Recheck app/campaign/unknown call ngay trước chạy, không suy snapshot preflight cũ thành live state hiện tại.

Mở terminal giám sát riêng với cùng process profile/environment, bắt đầu stream trước `run` và giữ đến sau collect. CLI flags dưới đây đã kiểm bằng local `--help`; không dùng default chỉ lấy100dòng cuối:

```powershell
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
.venv/Scripts/python.exe -m modal app logs coliee-cm4-reranker-compare-4b-20261206 --follow --timestamps --show-function-id --show-function-call-id --show-container-id 2>&1 | Tee-Object -FilePath pipeline_v2/reviews/cm4_reranker_compare_20261206/ag-app-full.log
```

## 3. Chạy một campaign duy nhất

Allowance:1 inspector +2parity0.6B +22score4B =25method calls,0retry.4B batch1,0.6B batch8,BF16,L4,cap8192,khôngtruncate. Inspector chọn median và longest theo actual max pair token count4B; hai request này đi đầu và tính trong22, không cộng thêm warmup. Baseline parity so top10 có thứ tự, fail thì không gửi4B.

Sử dụng một output cố định và campaign directory cố định. Không đổi tên để vượt marker sau lỗi. Giữ logs full trong thư mục review này; trước chạy xác nhận không có operator khác chạy cùng gói từ checkout/máy khác. Marker local không cung cấp remote multi-machine locking.

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare.cli run --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --output-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/execution --campaign-dir cache/cm4-reranker-compare-20261206-campaign 2>&1 | Tee-Object -FilePath $agConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Stopped: inspect saved receipts/call IDs; no resubmit' }
```

Lưu toàn bộ console và app logs xuyên suốt run, theo `AG_PROMPT.md`. Dừng ngay mismatch/OOM/parity/unknown; không sửa batch rồi chạy tiếp. GPU startup fail có thể không có method receipt nhưng vẫn có chi phí; giữ logs/call ID và billing unknown. Không tự chạy lượt thứ hai. Không dừng app/controller workload ngoài gói.

## 4. Khi mất kết nối hoặc fail

Chỉ collect đúng calls đã có submission; không submit request còn thiếu:

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare.cli collect --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --output-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/execution 2>&1 | Tee-Object -FilePath $agConsole -Append
```

Nếu admission không có call ID, ghi unknown và dừng. Không chạy lại `run`, xóa campaign marker hoặc đổi output directory. Collect không biến partial campaign thành complete và không cấp allowance mới.

## 5. Đánh giá

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare.cli evaluate --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --output-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/execution --gold data/task1_train_files_2026/clean_task1_train_labels_2026.json --report-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/evaluation 2>&1 | Tee-Object -FilePath $agConsole -Append
```

Đối chiếu per-query top10, gold ranks, union gold coverage và candidate file union. Gold baseline dự kiến030760/038147; không sửa gold hoặc gộp near duplicates. Kiểm riêng030760 ở query Lagacé,036378 ở hardship/risk và009880 ở query nhắm authority khác. Chỉ coverage tăng không đủ chứng minh đúng authority search query.

Chấm blinded union passages trước khi đọc model membership/score; lưu nhãn riêng, không sửa review packet. Rubric:

- Relevant: passage giúp đối chiếu đúng proposition/authority trong search query, có bằng chứng nguồn cụ thể.
- Irrelevant: chỉ giống chủ đề hoặc trích third-case authority khác với target; ghi lý do và refs.
- Unknown: passage/context không đủ để quyết định. Unknown vẫn giữ denominator, báo coverage chấm riêng.

Nhãn review là đánh giá độc lập, không phải goldCOLIEE. Khi cần kiểm identity, đọc opening/quote lead và attribution quanh passage qua source refs; không bịa case name/reporter bridge. Gói không có controller judge hay thêm model calls cho chấm nhãn. Báo semantic pending nếu chưa đủ nhãn; không suy labels từ filegold.

Lưu nhãn ở `labels.json`: object ánh xạ `review_id` sang boolean (`true` relevant, `false` irrelevant); bỏ key unknown. Chạy evaluator lần hai với `--labels pipeline_v2/reviews/cm4_reranker_compare_20261206/labels.json` và `--report-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/evaluation-labeled` (thư mục mới). Metrics là Precision@10/MRR@10 theo nhãn review. Khi thiếu nhãn, báo known-positive floor và số slot đã chấm; unknown giữ mẫu số, không gọi floor là accuracy hoàn chỉnh.

## 6. Bàn giao kết quả

Gửi actual app/function IDs, input hash,25call accounting gồm inspector và mọi failure/unknown; full logs,raw receipts,usage,per-querycomparison,blind review labels nếu có. Báo walltime/scoretime/startup riêng,peakVRAM và billing metered gồm download/startup/idle/failure. Không so rawscore giữa model,không gọi shortlist coverage là finalF1. Không tự thay production reranker. Giữ profileducvan122006/main và xác minh cuối.

Ghi stdout/stderr của từng Python command bằng `Tee-Object`; không dựa riêng vào `Start-Transcript` trên PowerShell5.1. Giữ nguyên `ag-console.log` của preflight trước. Dừng riêng process log streaming sau khi đã thu đủ log, không nhầm với cancel model call. Không in `.env`, token hoặc credential vào log.
