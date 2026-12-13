# AG: collect và tiếp tục reranker 016438 sau lỗi timeout client

Đọc [REPORT](REPORT.md), `READY.json`, [CM4 hiện hành](../../docs/CM4_CURRENT.md), [runbook môi trường](../../docs/CM4_AG_RUNBOOK.md) và bắt buộc thực hiện [quy trình giám sát AG](../../docs/CM4_AG_MONITORING.md). Gói này thay lệnh run/collect trong [handoff nguồn](../cm4_reranker_targeted_016438_20261213/AG_RUN.md) cho workload đã bắt đầu. Không chạy lại CLI `cm4_reranker_targeted.cli run`, không sửa pins/owner nguồn hoặc xóa execution để fresh.

## Trạng thái kế thừa

Query case `016438.txt`, nguồn `selected10-evidencefix-20261213`, input binding `3fe90624729ae61ec0a084f0b70dc02601bae70dd3d16308dfa1ed0e761bc4cf`. Hai inspector đã trả receipt hợp lệ. Call scoring đầu tiên thiếu receipt local nhưng saved log ghi success lúc `12:11:14+07:00` ngày 13/12; log không thay receipt về tokens/scores.

| Cell | Call ID giữ nguyên | Hành động |
|---|---|---|
| `4b-inspect` | `fc-01M9PWYKKDDWDJK1SATJA1FN31` | Reuse receipt |
| `8b-inspect` | `fc-01M9PWYWKDN82VCQS2QH28D4Z5` | Reuse receipt |
| `4b-9dc081ddd437c8a8` | `fc-01M9PWZ5XAGJS6XVJQ3Z1618FE` | Collect cùng call, không submit lại |

Chỉ được submit mới năm cells: `4b-1cac6a61a4bcf13a`, `4b-2b176d24bf1cd63a`, `8b-9dc081ddd437c8a8`, `8b-1cac6a61a4bcf13a`, `8b-2b176d24bf1cd63a`, sau khi ba calls kế thừa đã có receipt hợp lệ và không còn outcome unknown.

## Preflight và collect

Canonical nguồn `cache/cm4-reranker-targeted-016438-20261213/`; continuation `timeoutfix-v1/` trong directory đó. Codex đã prepare offline manifest riêng; không prepare lại sau khi AG collect/run. Code mới ở `cm4_reranker_targeted.continuation`; các file source đã pin bởi owner cũ giữ nguyên.

```powershell
Set-Location E:\Git\coliee-case-retrieval
if ($env:MODAL_TOKEN_ID -or $env:MODAL_TOKEN_SECRET) { throw 'Ambient token override; stop' }
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
./.venv/Scripts/python.exe -B -m pipeline_v2.reviews.cm4_reranker_targeted_timeoutfix_20261213.verify_ready
if ($LASTEXITCODE -ne 0) { throw 'Release pins failed' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.continuation validate
if ($LASTEXITCODE -ne 0) { throw 'Continuation validation failed' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.continuation status
```

Trước mỗi hành động, kiểm operator khác không đang chạy workload. Không xóa owner hoặc PAUSE. Reuse hai apps `coliee-cm4-reranker-compare-4b-20261206` / `coliee-cm4-reranker-compare-8b-20261206` trên `ducvan122006/main`; không deploy. Pin scoring functions lần nguồn: 4B `fu-Pb7AJcGIUzXDFYT0yEJjEQ`, 8B `fu-1hfjXvf25p36p59tbXIXni`. Mismatch phải dừng, không tự retarget.

Mở hai terminal theo dõi trước collect/run, giữ full log mới, không ghi đè log cũ:

```powershell
./.venv/Scripts/python.exe -m modal app logs coliee-cm4-reranker-compare-4b-20261206 --follow --timestamps --show-function-id --show-function-call-id --show-container-id 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/timeoutfix-v1/ag-4b.log
```

```powershell
./.venv/Scripts/python.exe -m modal app logs coliee-cm4-reranker-compare-8b-20261206 --follow --timestamps --show-function-id --show-function-call-id --show-container-id 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/timeoutfix-v1/ag-8b.log
```

Trong terminal vận hành:

```powershell
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.continuation collect 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/timeoutfix-v1/ag-console.log -Append
if ($LASTEXITCODE -ne 0) { throw 'Collection incomplete; no new submissions' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.continuation run 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/timeoutfix-v1/ag-console.log -Append
if ($LASTEXITCODE -ne 0) { throw 'Stopped; do not run again' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.continuation evaluate
if ($LASTEXITCODE -ne 0) { throw 'Comparison incomplete or invalid' }
```

Collect không submit; run chỉ một lần. Sau lỗi/mất kết nối, dùng `collect` và `status` của continuation để đọc đúng saved call IDs, không chạy lại `run` hoặc đổi namespace. Nếu admission thiếu call ID hoặc receipt fail/mismatch/expired, giữ unknown và bàn giao Codex. Không coi log success là đủ điều kiện resend.

## Allowance, pause và chi phí

Tối đa **5 scoring calls mới**, 411 pairs, **106.933 input tokens** theo hai inspector receipts đã có. Hai inspectors không gọi lại; toàn lineage vẫn tối đa 8 calls/464 scored pairs. Cùng revisions/batch1/BF16/L4/cap8192/top10; gold chỉ evaluator. Không controller, embedding, retrieval mới; không retry/deploy hoặc đổi model/GPU/caps. Không hard USD cap; billing gồm startup/idle/errors/unknown phải đối soát, không ghi 0 khi thiếu receipt. Call scoring kế thừa dự kiến 9.855 input tokens nhưng giữ unknown đến receipt. Tổng hai arms nếu đủ receipt đúng inspector: 116.788 input tokens; không tính tokenizer inspect như model generation.

Guard fixed-work: mỗi cell chỉ admit một lần. Poll get mỗi 10s, bắt cả built-in và Modal TimeoutError; timeout polling không phải resend. Tổng wait cap1200s/call; không có controller cycle3/no-progress6. Worker startup900s/scoring600s giữ như source. Theo dõi log và canonical cell/candidate case/source revision; scoring không có tiến triển120s thì kiểm status/log ngay. Lỗi, OOM, source/function/model mismatch, outcome unknown hoặc nguy cơ trùng: dừng admission mới, báo Codex, không tự retry.

Để pause tại boundary và dừng client wait, tạo file nguồn mà continuation cùng kiểm:

```powershell
New-Item -ItemType File -Path cache/cm4-reranker-targeted-016438-20261213/PAUSE -ErrorAction Stop
```

Pause không hủy remote call. Khi cần cancel, chỉ dùng `modal.FunctionCall.from_id(saved_call_id).cancel()` cho call đã đối chiếu admission/submission thuộc gói; không stop app chung. Giữ usage unknown nếu không có receipt, không xóa owner/PAUSE để tự resume.

## Báo kết quả

Giữ nguyên error/client/log nguồn; receipt collect mới được thêm, không thay lịch sử lỗi bằng success giả. Báo submitted3 inherited + tối đa5new, returned/accepted từng call, collect timing, original failed client wait12,047s và token/score/load/VRAM/billing riêng. Không cộng load_seconds lặp theo receipts như nhiều cold loads.

Khi đủ receipts hợp lệ, báo bảng gold ranks/top10 và union recall /4 cho0.6B/4B/8B, gains/losses trên từng search query [7]/[9]/[11]. Shortlist recall không phải final citation F1. Partial phải giữ incomplete; không promote model hoặc chạy lại citation production. Báo đường manifest, continuation owner, execution admissions/submissions/receipts/errors/client, recovered collection records, evaluation và ba logs.
