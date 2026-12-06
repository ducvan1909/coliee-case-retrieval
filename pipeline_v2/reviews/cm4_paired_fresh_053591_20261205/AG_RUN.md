# AG: fresh query case 053591 với context mới

Thực hiện duy nhất gói này từ `G:\Git\coliee-case-retrieval`. Đọc `REPORT.md`, `READY.json`, `VALIDATION.json` và [quy trình monitoring](../../docs/CM4_AG_MONITORING.md) trước khi chạy. Không tự rebuild bundle, sửa pins/config/caps hoặc mở thêm run.

Phạm vi: một fresh query case `053591.txt`, run `cpu-qwen38-053591-paired-20261205-01`, configured v3 / `paired_source_v1` + `writer_source_v1`, bắt đầu trước survey rồi dual retrieval/review đến kết quả cuối. Giữ Qwen3.8, helpers, pool 50/top 10 passages và caps 1.109 controller / 46 embedding / 24 reranker; max input 8.500, output 1.024. Các call lỗi/invalid/unknown/retry vẫn tính vào chi phí/allowance. Không tự tăng budget hoặc retry ngoài contract đã seal.

## 1. Kiểm gói và điều kiện bắt đầu

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_paired_fresh_053591_20261205.run_ag --dry-run
```

Phải exit 0, đúng run/version/policies/caps và `network_requests: 0`. Dry-run kiểm local, không chứng minh owner remote đang rảnh.

Gói execute chỉ chạy khi `global-cpu-owner` rảnh, chưa có fence/state của run mới, đúng workspace `ducvan122006/main` và nguồn archive còn khớp. Nếu owner còn do run cũ hoặc diagnostic giữ: **dừng và báo blocker**. Không gọi retirement, diagnostic, recovery launcher hoặc `owners.pop` từ gói này. Không suy tasks=0 thành được phép nhả owner. Không chạy đồng thời với operator khác.

## 2. Deploy CPU và submit một lần

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_paired_fresh_053591_20261205.run_ag --submit-only
```

Lệnh kiểm owner/namespace/archive trước deploy hoặc admission; deploy **CPU app mới**, bind actual target IDs, upload overlay/spec/reference nhỏ rồi submit đúng một CPU call. Không redeploy controller/embedding/reranker. Archive corpus/index 12,43 GB dùng lại từ upload đã kiểm trên cùng account; worker vẫn verify dữ liệu trước provider. Không import survey, decisions, paid cache hoặc checkpoint run cũ. Qdrant snapshot được tái dùng nếu verified; nếu chưa có, worker restore/verify từ archive rồi lưu snapshot trước provider.

Lưu stdout/stderr và toàn bộ `execution/cpu-deploy.log`, deployment/target/upload/admission/submission receipts. Sau khi có `execution/submission.json`, ghi saved call ID vào báo cáo và chuyển ngay sang monitoring. Không gọi lại submit để chờ kết quả. Nếu admission đã có nhưng không có saved call ID, coi outcome unknown và dừng, không resend.

Nếu `--submit-only` báo `SAVED_CALL_ONLY`, chỉ monitor/collect call đã lưu. Sau submission không redeploy, đổi target hoặc tạo run ID khác.

## 3. Theo dõi toàn bộ log xuyên suốt run

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_paired_fresh_053591_20261205.run_ag --monitor-once
```

Lệnh trên backfill full logs nên có thể lâu khi nhiều call. Không chờ backfill xong mới kiểm vòng lặp. Lệnh sẽ in `CHECKPOINT_TRACE_SAVED_LOG_FETCH_PENDING` sau khi đã lưu trace và trước khi tải logs; AG có thể đọc trace ngay trong lúc phần tải log còn chạy. Poll nhanh bằng lệnh sau tại các boundary và khoảng 15–30 giây khi có output:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_paired_fresh_053591_20261205.run_ag --trace-only
```

`--trace-only` chỉ đọc checkpoint đã kiểm seal/hash, không tải call logs và không tự dừng. AG phải đọc đầy đủ trace mới và full logs thu riêng. Không chạy hai process cùng đọc/ghi checkpoint-cache một lúc: chờ trace-only trả xong trước khi bắt đầu monitor-once; nếu monitor-once đang tải logs thì chỉ bắt đầu trace-only sau dòng `CHECKPOINT_TRACE_SAVED_LOG_FETCH_PENDING`. Lặp full-log backfill theo diễn biến và khi terminal trong task giám sát riêng, vẫn tiếp tục kiểm trace nhanh. Không chỉ đọc dòng cuối, chờ terminal hoặc thay bằng ETA. Theo dõi CPU/coordinator, controller, embedding/reranker, checkpoint/effect/action/progress_guard, validation errors và unknown receipts. Call graph là best effort; thiếu child trong graph không chứng minh không có child đang chạy. Cần đối chiếu cả descriptors/call IDs của checkpoint và logs.

`--monitor-once` lấy logs gắn saved CPU, descendants và call IDs từ submissions trong checkpoint đã kiểm hash. Container startup/system logs có thể không gắn call ID: **AG phải thu thêm app logs** theo khoảng thời gian của run, không dùng mặc định chỉ 100 dòng cuối. Chạy đoạn dưới trong một shell riêng cho gói này; không in credential. Tên app lấy từ frozen PREPARATION, không tự đoán app ID:

```powershell
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
Remove-Item Env:MODAL_TOKEN_ID, Env:MODAL_TOKEN_SECRET -ErrorAction SilentlyContinue
$pairedDir = 'pipeline_v2/reviews/cm4_paired_fresh_053591_20261205'
$pairedPlan = Get-Content "$pairedDir/PREPARATION.json" -Raw | ConvertFrom-Json
$pairedScope = Get-Content "$pairedDir/execution/operator-scope.json" -Raw | ConvertFrom-Json
$pairedUntil = [DateTimeOffset]::UtcNow.ToString('o')
$pairedStamp = [DateTimeOffset]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
foreach ($pairedRole in @('cpu', 'controller', 'embedding', 'reranker')) {
    $pairedAppName = $pairedPlan.configuration.target.apps.$pairedRole.app
    $pairedLogPath = "$pairedDir/execution/app-$pairedRole-$pairedStamp.log"
    .\.venv\Scripts\python.exe -B -m modal app logs $pairedAppName --env main --since $pairedScope.started_at_utc --until $pairedUntil --timestamps --show-function-call-id --show-container-id *> $pairedLogPath
    if ($LASTEXITCODE -ne 0) { throw "App log fetch failed for $pairedRole; preserve $pairedLogPath" }
}
```

Đọc tất cả file app log mới và phân biệt workload bằng call/container ID. Không hủy workload khác nếu app có log ngoài run. Lặp thu log theo diễn biến/cold-start và khi terminal để phủ toàn thời gian. `all_associated_logs_fetched` không chứng minh đã có container-only logs. Nếu `checkpoint_trace_error` hoặc lỗi hash/seal/binding xuất hiện, dừng exact saved run và bàn giao evidence; không sửa metadata để tiếp tục. Graph tạm thiếu nhưng logs/checkpoint còn đọc được phải được ghi nhận đúng giới hạn, không coi là bằng chứng mọi child đã dừng.

Phân biệt canonical need ID, candidate case, source revision và vùng evidence hiện diện. Wire aliases có thể thay đổi giữa các request; không coi alias đổi là need mới. Báo stage/phase timestamps, không diễn giải CPU pending thành đang survey/gọi model. Nếu logs/checkpoint chưa xuất hiện ở giai đoạn bootstrap, kiểm phase/deploy/cold-start, không tự coi đó là semantic loop.

Guard runtime vẫn `warn`. Cấu hình hiện hành có `cycle_limit=3`, `no_progress_limit=6`; warning sớm có thể xuất hiện ở 2/5. Tại **ngưỡng 3/6**, kiểm ngay các lượt gần nhất. Nếu thêm **hai lượt controller liên tiếp** trên cùng canonical need–candidate chỉ lặp các vùng đã giao, không thay đổi evidence cần so sánh, nghĩa vụ đọc, kết luận hay trạng thái công việc, AG dừng đúng run. Action success hoặc một lần new_bytes=0 không đủ kết luận lặp; đọc lại để phục hồi context đang thiếu có thể hợp lệ. Không sửa runtime thành tự gác/chuyển/kết luận candidate case.

## 4. Dừng khi xác nhận vòng lặp hoặc mismatch

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_paired_fresh_053591_20261205.run_ag --stop --reason 'Confirmed useless loop; record canonical pair and request evidence in monitoring report'
```

Chỉ gọi khi đã xác nhận điều kiện trên, hoặc source/model/target mismatch/nguy cơ gửi trùng. Ghi canonical pair, request/call IDs, checkpoint cuối và spans lặp. Lệnh dừng phải dùng đúng saved call, giữ containers/owners/grants/state; không hủy app hoặc sibling calls. Không lấy toàn bộ call graph làm danh sách được hủy.

Cancel CPU không bảo đảm GPU child đã dừng. Đọc lại stop receipt, full log và child-call descriptors; chỉ collect/đối soát cùng saved child call để lưu raw/usage. Child còn hoạt động chỉ được dừng sau khi chứng minh thuộc đúng run. Nếu tool chưa đủ bằng chứng hoặc chưa hỗ trợ dừng child, báo `UNKNOWN/child reconciliation pending`, giữ call ID; không tự gọi model, resend hoặc clear owner. Giữ usage lỗi/cancel/unknown, không coi bằng 0.

## 5. Thu kết quả cùng saved call

Khi call đã terminal hoặc cần nối lại việc thu kết quả:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_paired_fresh_053591_20261205.run_ag --collect-only
```

Lệnh chỉ thu cùng saved call và xuất terminal review khi có; không deploy/submit mới. Nếu CPU bị cancel nên không có native result, trả cancellation/exception cùng monitoring/checkpoint/effects để điều tra; không tạo kết quả complete thay thế. Giữ nguyên local execution directory và mọi remote fences/owners/checkpoints.

## 6. Bàn giao kết quả

Trả full logs và exit codes; READY/PREPARATION/manifest hashes; actual deploy/target/upload/admission/submission receipts; saved CPU/child call IDs; monitoring/stop evidence; result/raw/terminal-review hoặc blocker. Báo prediction và full/partial/pending đúng trạng thái thực.

Tách attempted/admitted/submitted/returned/accepted/executed; controller/helper requests, input/output tokens, provider latency, wait, bootstrap/restore/checkpoint/host time, GPU/CPU billing và unknown cost. Chi phí run cũ giữ riêng, không gộp hai lần hoặc bỏ vì run bị dừng. Đây là một fresh run với code mới, không phải phép đối chứng E1/E2 hay bằng chứng chất lượng đã tăng. Không tự chạy thêm query case, GPU smoke, diagnostic hoặc full-case retry sau khi kết thúc.
