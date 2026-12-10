# Giao AG chạy và giám sát 10 query case — 10/12/2026

Bạn là AG (Antigravity), chịu trách nhiệm chạy, giám sát liên tục và dừng workload đúng phạm vi. Codex chịu trách nhiệm code, sửa lỗi và hướng dẫn. Khi lỗi/lặp buộc dừng, giữ evidence và báo Codex; không tự sửa code, đổi model/caps, tạo campaign thay thế hoặc chạy lại. Người dùng đã giao AG vận hành; không cần hỏi lại trước lệnh run dưới đây.

Đọc `AGENTS.md`, phần hiện hành 10/12 trong `CODEX_HANDOFF.md`, `pipeline_v2/docs/CM4_CURRENT.md`, runbook và [CM4_AG_MONITORING.md](CM4_AG_MONITORING.md). Các mục cloud/controller cũ là lịch sử. Repo: `E:\Git\coliee-case-retrieval`. Mục tiêu: survey nguồn query case → khóa survey → hybrid retrieval/rerank → đối chiếu candidate case và xuất kết quả viện dẫn. Protocol PASS không chứng minh đúng ngữ nghĩa hoặc chất lượng COLIEE.

## Phạm vi đã chuẩn bị

- Campaign duy nhất: `cache/cm4-fresh-10cases`, `full_case_v1`, fresh, tuần tự một case tại một thời điểm, không import checkpoint trước sự cố ổ `G:`.
- Thứ tự khóa: `024310.txt`, `053591.txt`, `016438.txt`, `038947.txt`, `028250.txt`, `006926.txt`, `069739.txt`, `004800.txt`, `014383.txt`, `028159.txt`.
- Controller local OpenRouter/Chutes `qwen/qwen3.8-27b`, FP8, reasoning 0; input/output tối đa 8500/1024 mỗi request. Qdrant local `127.0.0.1:6333`, collection `coliee_m3_full_ef2f4d6950a5b9fd`, 415693 points. Modal chỉ dùng embedding/reranker đã pin trong `cache/HELPER_BINDINGS.json`; không deploy controller/helper mới.
- Tổng request/token/chi phí/wall time không có cap (`unlimited`), kể cả helpers. Vì vậy AG phải giám sát; không suy `max_retries: 0` của logical budget hoặc `local_upstream_retry.max_retries: 2` là trần physical retries hiện hành.
- `loop_guard_mode=stop`, `cycle_limit=3`, `no_progress_limit=6` (defaults của `live.run_loop` mà local runner dùng). Local workflow hook chuyển stall đã xác nhận thành nonterminal pause (`workflow_stall:*` hoặc survey diagnostic `confirmed_survey_stall`); không cố vượt guard. Nếu runtime đã pause thì thu evidence ngay, không resume để lấy thêm hai lượt kiểm chứng.
- Provider wait hiện hành: 30/60/120/300 giây, jitter tối đa +20%, tôn trọng `Retry-After`, poll PAUSE mỗi giây. Lỗi transient đã xác nhận (429/502/503/504, gồm lỗi nhúng hợp lệ) có thể retry tiếp ở mức 300 giây; unknown không được resend.

## Kiểm trước chạy và khởi chạy

Mở terminal chạy và terminal giám sát riêng. Không chạy đồng thời hai writer, không đặt lệnh trong vòng lặp tự restart. Giữ log startup/console và exit code. Không in `.env`, authorization headers hoặc API key vào log/báo cáo.

```powershell
Set-Location E:\Git\coliee-case-retrieval
git rev-parse --show-toplevel
git rev-parse HEAD
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_local_runtime.campaign status --campaign-dir cache\cm4-fresh-10cases
```

Chỉ bắt đầu fresh khi `CAMPAIGN_VALID`, `prepared=true`, runtime `PREPARED`, đúng 10 case. Status kiểm drift campaign; run còn kiểm READY, từng plan/preflight và Qdrant trước thực thi. Nếu có trạng thái đang chạy, request/attempt cũ, PAUSE hoặc lỗi pin, kiểm artifact trước; không coi `NOT_TERMINAL` là chưa từng gửi request. Không sửa manifest/pins để vượt gate. Docker Desktop/Qdrant phải hoạt động; credentials giữ local. Smoke Chutes đã PASS, không gọi lại smoke trả phí theo thói quen.

```powershell
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.experiments.cm4_local_runtime.campaign run --campaign-dir cache\cm4-fresh-10cases
$agCampaignExit = $LASTEXITCODE
Write-Output "campaign_exit=$agCampaignExit"
```

Lệnh run chờ đến complete/pause/block. stdout/stderr từng case được lưu tự động tại `logs/<query-id>/<invocation>.log`, cạnh đó là `.exit.json`; terminal chính có thể ít output. Không chờ lệnh này xong mới xem log. Exit 0 chưa đủ kết luận full complete: đọc `CAMPAIGN_RESULT.json` và trạng thái từng case.

## Theo dõi trong terminal thứ hai

Mỗi khi case chuyển, lấy lại thư mục active. Ví dụ đọc một lần (lặp kiểm tra bằng thao tác giám sát, không chạy lại inference):

```powershell
$agCampaign = Join-Path (Get-Location) 'cache\cm4-fresh-10cases'
$agState = Get-Content -Raw -Encoding UTF8 (Join-Path $agCampaign 'STATUS.json') | ConvertFrom-Json
$agState
if ($agState.run_relative) {
    $agCase = Join-Path $agCampaign $agState.run_relative
    Get-Content -Encoding UTF8 (Join-Path $agCase 'STATUS.json') -ErrorAction SilentlyContinue
    Get-Content -Encoding UTF8 (Join-Path $agCase 'work\native\trace.jsonl') -Tail 12 -ErrorAction SilentlyContinue
    Get-Content -Encoding UTF8 (Join-Path $agCase 'work\checkpoints.jsonl') -Tail 8 -ErrorAction SilentlyContinue
}
```

Đọc full log/trace từ đầu, theo dõi phần mới ít nhất mỗi 30–60 giây và ngay khi có warning/error/phase change. Lệnh Tail trên chỉ là kiểm nhanh, không thay việc đọc toàn bộ. Có thể `Get-Content <exact-current-log> -Tail 30 -Wait` ở terminal quan sát; Ctrl+C trong terminal quan sát chỉ thoát tail. Ghi quan sát vào `cache/cm4-fresh-10cases/AG_MONITORING.md` gồm thời điểm, case, phase, request/call IDs, canonical need–candidate, source revision, evidence/coverage/obligation mới, cảnh báo và hành động. Không spam báo người dùng mỗi poll; báo chuyển biến đáng kể, dừng hoặc hoàn tất.

Đối chiếu `work/native/trace.jsonl`, `work/native/session/events.sqlite3` (ledger), `work/checkpoints.jsonl`, `work/native/openrouter_requests/<request_id>[-retryN]/{attempt,response,wait}.json` và helper journal/call receipts trong `work/`. Đọc SQLite bằng kết nối read-only hoặc backup API nhất quán; không copy riêng file DB đang ghi rồi bỏ WAL. `checkpoints.jsonl` là mốc thời gian; state thật ở session/journals, không chỉ file này. Tên file log hoặc alias r24/r25 không phải canonical need ID. `STATUS.json` là quan sát có thể chậm; ledger/receipts mới là bằng chứng admission/execution. Đọc metadata/call logs của đúng helper đang chạy nếu cần, không gọi thêm inference để kiểm tra.

## Khi phải dừng

1. Dừng ngay khi source/model/target/pin mismatch, nguy cơ submit trùng, lỗi schema/grammar không được recovery, unknown outcome, hoặc runtime PAUSED/BLOCKED/WAITING_RECONCILIATION. Nếu process đã tự dừng thì chỉ khóa campaign và thu evidence.
2. Với progress warning hoặc chu kỳ trên cùng canonical need–candidate/source revision: đọc các lượt gần nhất. Nếu runtime chưa dừng, sau ngưỡng cycle 3 / no-progress 6, kiểm tối đa hai lượt controller tiếp theo; nếu chỉ đọc lại vùng đã giao mà không đổi evidence cần so sánh, nghĩa vụ đọc, kết luận hoặc bước xử lý, dừng. Action success hay alias đổi không chứng minh tiến triển; một lượt `new_bytes=0` có thể là khôi phục evidence đã mất khỏi prompt, chưa đủ kết luận lặp.
3. Sau **ba physical attempts transient liên tiếp cho cùng request mà chưa có response hợp lệ**, AG đặt PAUSE ngay trong cooldown, không để tự retry vô hạn. Đây là ngưỡng giám sát của AG, không sửa policy đã pin. Schema/generation recovery có giới hạn riêng; khi exhausted/pause không tự chạy lại.
4. Nếu trace/ledger/call progress không đổi 120 giây, kiểm phase, request timeout và helper call metadata ngay. Cold start hoặc request in-flight có bằng chứng chưa phải lặp. Nếu không xác định được trạng thái, đặt PAUSE, thu evidence và báo unknown; không tiếp tục mù hoặc tự resend.

Đặt cả hai PAUSE để chặn case tiếp theo lẫn active case. Lấy lại active path từ trạng thái hiện tại, không dùng biến case cũ sau chuyển case:

```powershell
New-Item -ItemType File -Path (Join-Path $agCampaign 'PAUSE') -Force | Out-Null
$agState = Get-Content -Raw -Encoding UTF8 (Join-Path $agCampaign 'STATUS.json') | ConvertFrom-Json
if ($agState.run_relative) {
    $agCase = Join-Path $agCampaign $agState.run_relative
    New-Item -ItemType File -Path (Join-Path $agCase 'PAUSE') -Force | Out-Null
}
```

PAUSE có hiệu lực ở boundary prepare/execute hoặc trước POST/cooldown poll; không hủy HTTP/helper đã gửi. Chờ receipt/boundary, kiểm lại active status và việc process đã dừng. Nếu bắt buộc ngắt ngay, Ctrl+C ở **terminal chạy đúng campaign** sau khi đặt PAUSE, ghi request/call đang in-flight là unknown cho tới khi có proof; không kill tất cả Python/Docker/Modal app. Với helper đã submit, collect/inspect đúng saved call ID và xác minh terminal; chỉ cancel call đã chứng minh thuộc run cần dừng. Cancel local runner không bảo đảm helper đã dừng. Không dùng `work/native/STOP` cho pause thông thường vì có thể tạo terminal result.

## Báo cáo và tiếp tục

Khi dừng hoặc hoàn tất, lưu `AG_REPORT.md` tại thư mục campaign và gửi người dùng/Codex đường dẫn kèm tóm tắt. Báo rõ:

- Commit HEAD, campaign/plan fingerprints, 10 case theo thứ tự: complete/accepted partial/pending/failed/not started; stage và stop reason. `COMPLETE_WITH_PARTIAL` phải ghi partial nào và deferred searches nào, không báo 10/10 full complete.
- Thời điểm bắt đầu/dừng (UTC hoặc Asia/Saigon ghi rõ), exit code, nguyên nhân, canonical need–candidate/source revision, span lặp, ít nhất chuỗi request chứng minh lặp/lỗi, saved controller/helper call IDs và trạng thái sau dừng.
- Attempted/admitted/submitted/returned/accepted/executed tách riêng; logical requests và physical attempts/retries; input/output/reasoning tokens, known USD, unknown cost/reservation, helper usage, provider latency/transport wait/startup/wall time. Dùng null/unknown nếu không có proof; giữ cả run lỗi, cancel và retry. Không suy Modal billing USD từ thời gian provider.
- Đường dẫn log từng invocation, `.exit.json`, trace, ledger/session, attempt/response/wait, helper journals/receipts, checkpoint markers, STATUS/RESULT/CAMPAIGN_RESULT; vấn đề cần Codex sửa. Giữ nguyên artifact đã pin/seal, không đưa credentials vào báo cáo.

Sau lỗi/lặp, dừng bàn giao để Codex điều tra. Chỉ resume cùng campaign khi nguyên nhân đã xử lý, không có unknown chưa đối soát, code/pins nguyên vẹn và Codex đã hướng dẫn tiếp. Xóa đúng hai file PAUSE đã tạo sau kiểm tra, rồi:

```powershell
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.experiments.cm4_local_runtime.campaign resume --campaign-dir cache\cm4-fresh-10cases
```

Không resume terminal incomplete để vượt guard, không sửa checkpoint cho giống complete. Nếu cần đổi runtime code đã pin, Codex phải lập phương án campaign mới/continuation có provenance và giữ toàn bộ chi phí/evidence cũ; không đơn giản fresh lại các case đã chạy. Chỉ code/hướng dẫn/báo cáo phù hợp mới commit/push sau kiểm; `.env`, cache, dữ liệu lớn và checkpoint nằm ngoài Git.
