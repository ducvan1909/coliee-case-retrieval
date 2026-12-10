# AG tiếp tục campaign sau lỗi survey span — 10/12/2026

Đây là bàn giao hiện hành thay lệnh fresh trong [prompt 10 query case](CM4_AG_10CASES_PROMPT.md). Giữ toàn bộ quy tắc giám sát/dừng/báo cáo ở prompt đó và [CM4_AG_MONITORING.md](CM4_AG_MONITORING.md), với đường campaign mới bên dưới. Codex chuẩn bị/sửa code và kiểm local; AG chạy inference, giám sát và báo cáo khi dừng. Không deploy hoặc smoke trả phí lại.

Bằng chứng kiểm code/continuation: [CM4_SPAN_RECOVERY_VALIDATION.md](CM4_SPAN_RECOVERY_VALIDATION.md). Kết quả offline không chứng minh chất lượng semantic của những request AG sẽ chạy tiếp.

**READY cho AG:** code `e898683`, target thật đủ 10 PLAN/PREFLIGHT + READY/HISTORY_IMPORTED; review gate PASS. `OFFLINE_REOPEN_VALIDATION.json` tại campaign con xác nhận preview request ordinal4/input6087, ledger13/usage3/3/context và baseline cost nguyên vẹn, 0newadmission/provider/helper. Có thể chạy lệnh resume dưới đây sau kiểm status/pins; không chạy parent.

## Sự cố và cách giữ lịch sử

Campaign cha `cache/cm4-fresh-10cases` dừng ở query case `024310.txt`, sau 3 controller requests và 3 actions đã hoàn tất; 9 query case còn lại chưa chạy. Lỗi `survey_progress.diagnostic` đọc sai contract fetched intervals `[case_id, source_hash, list_of_spans]`, gây `int(list)` khi có hai spans, và bỏ sót coverage khi chỉ có một hoặc nhiều hơn hai spans. Bản sửa duyệt từng khoảng hợp lệ, lọc đúng query case/source hash, giữ unread gaps. Fetched không đồng nghĩa assessed hoặc evidence đúng ngữ nghĩa.

Không sửa PLAN/CAMPAIGN/pins hoặc ledger cha. Campaign con `cache/cm4-spanfix-10cases-20261210` có header và code pins mới, descriptor `HISTORY_SOURCE.json` và chứng nhận `HISTORY_IMPORTED.json`. Case đầu nhập nguyên events sau `run_created`, manifests, physical attempts/raw responses; giữ source decisions, offsets, provenance và chi phí cũ. PLAN case đầu ghi `fresh=false`, `inherited_state=true`; 9 case chưa có inference được chuẩn bị fresh. Unique target fence ở campaign cha chặn chuẩn bị nhiều campaign con cho cùng lịch sử.

Baseline phải được giữ: **3 requests / 3 actions**, **16442 input / 829 output / 0 reasoning**, **0 retries / unknown / in-flight / helpers**, known controller cost **$0.001595278**. Tổng chi phí campaign con đã gồm baseline này; khi báo tổng lineage không cộng baseline thêm lần nữa. Thời gian và logs của lần lỗi vẫn dẫn về campaign cha, không coi chúng bằng 0.

## Lệnh AG

Codex phải hoàn tất chuẩn bị/import offline và kiểm gate trước khi giao execute. Nếu `HISTORY_IMPORTED.json` thiếu hoặc gate fail, dừng báo Codex; không tự prepare fresh hoặc sửa file proof/pins.

```powershell
Set-Location E:\Git\coliee-case-retrieval
git rev-parse HEAD
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_local_runtime.campaign status --campaign-dir cache\cm4-spanfix-10cases-20261210
```

Kiểm `CAMPAIGN_VALID`, đúng 10 query case theo thứ tự đã khóa, `historical_state_imported=true` trong CAMPAIGN và PLAN case đầu trỏ đúng descriptor. `NOT_TERMINAL` ở case đầu là lịch sử đã nhập, không phải chưa gửi request. Không dùng lệnh `run` fresh cho case này.

```powershell
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.experiments.cm4_local_runtime.campaign resume --campaign-dir cache\cm4-spanfix-10cases-20261210
$agCampaignExit = $LASTEXITCODE
Write-Output "campaign_exit=$agCampaignExit"
```

Lệnh tiếp tục từ trạng thái sau action thứ 3, không POST lại 3 request cũ. Các gate xác minh parent fingerprint, child header/import prefix và raw responses trước chạy. Nếu gặp `Run identity ... differs`, pin drift, missing import hoặc unknown, dừng nguyên trạng và gửi evidence; không bỏ gate.

## Giám sát và dừng

Mở terminal quan sát riêng, đọc full logs/trace phần mới mỗi 30–60 giây và ngay khi warning/error/phase change. Dùng `$agCampaign` trỏ **campaign con**; lấy lại active case từ `STATUS.json` trước mỗi lần đặt PAUSE. Các đường tương đối như campaign cũ: `logs/<query-id>/*.log`, `<case>/work/native/trace.jsonl`, `session/events.sqlite3`, `openrouter_requests/`, `work/checkpoints.jsonl`, STATUS và RESULT. Ghi `AG_MONITORING.md`/`AG_REPORT.md` ở campaign con; dẫn lại báo cáo/log cha cho baseline.

Guard hiện hành: `stop`, cycle 3 / no-progress 6; confirmed stall pause qua workflow hook. Nếu runtime đã pause thì thu evidence, không resume để lấy thêm lượt. Nếu chưa dừng, sau ngưỡng kiểm tối đa hai lượt controller cùng canonical need–candidate/source revision để xác nhận có evidence/obligation/quyết định/bước xử lý mới. Dừng lặp vô nghĩa đã xác nhận; không suy chỉ từ alias hoặc một lượt new_bytes=0.

Provider cooldown có thể tự retry không có trần tổng: 30/60/120/300 giây + tối đa 20% jitter, tôn trọng Retry-After. AG đặt PAUSE sau ba physical transient attempts liên tiếp cho cùng request chưa có response hợp lệ. Khi telemetry không đổi 120 giây, kiểm phase/timeout/helper metadata; nếu không xác định được trạng thái thì pause và báo unknown. Dừng ngay mismatch, nguy cơ gửi trùng, lỗi không recovery hoặc outcome unknown. Giữ caps 8500/1024 mỗi request và model/helpers đã pin; tổng operational limits vẫn unlimited.

```powershell
$agCampaign = Join-Path (Get-Location) 'cache\cm4-spanfix-10cases-20261210'
New-Item -ItemType File -Path (Join-Path $agCampaign 'PAUSE') -Force | Out-Null
$agState = Get-Content -Raw -Encoding UTF8 (Join-Path $agCampaign 'STATUS.json') | ConvertFrom-Json
if ($agState.run_relative) {
    $agCase = Join-Path $agCampaign $agState.run_relative
    New-Item -ItemType File -Path (Join-Path $agCase 'PAUSE') -Force | Out-Null
}
```

Đặt cả PAUSE ở campaign và case; root PAUSE chỉ chặn case tiếp theo. PAUSE không hủy HTTP/helper đã gửi; collect/inspect đúng saved call ID, xác minh terminal hoặc giữ unknown. Không kill Python/Docker/Modal app hàng loạt. Sau lỗi/lặp, báo Codex trước mọi resume/sửa code.

Khi dừng hoặc hoàn tất, báo commit, campaign/descriptor fingerprints, từng case complete/partial/pending/not started, lý do và thời điểm, phase/canonical pair/source revision/spans, request/call IDs, checkpoint/logs, attempted/admitted/submitted/returned/accepted/executed, logical/physical requests/retries, tokens/known/unknown cost, provider latency/wait/startup/wall time. Ghi rõ baseline inherited và phần phát sinh mới. `COMPLETE_WITH_PARTIAL` không phải full complete; chưa kết luận chất lượng COLIEE từ protocol PASS.

## Chuẩn bị offline dành cho Codex

```powershell
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.experiments.cm4_local_runtime.span_recovery prepare --source-campaign cache\cm4-fresh-10cases --campaign-dir cache\cm4-spanfix-10cases-20261210
```

Prepare/import không gọi provider/helper hoặc deploy. Không dùng lệnh này để nhân bản một run còn in-flight hoặc vượt once fence. Giữ mọi artifacts lịch sử ngoài Git; chỉ commit code, test và hướng dẫn phù hợp sau kiểm local.
