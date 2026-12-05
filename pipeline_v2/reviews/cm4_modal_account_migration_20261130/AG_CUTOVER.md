# AG — chuyển dữ liệu và chạy tiếp trên vanmmm400/main

Đích đã đăng nhập/deploy và capture4 IDs. Code migration mới đã chuẩn bị tại local; **chỉ AG chạy remote**. Không cần Docker. Không dùng các lệnh submit recovery377 cũ hoặc sửa pin trong sealed artifacts.

## 1. Kiểm plan và tài khoản đích

```powershell
Set-Location G:\Git\coliee-case-retrieval
$cutModule = 'pipeline_v2.reviews.cm4_modal_account_migration_20261130.cutover'
$cutRun = 'cache/cm4-account-cutover-20261130'
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
.venv/Scripts/python.exe -B -X utf8 -m $cutModule inspect --run-dir $cutRun
if ($LASTEXITCODE -ne 0) { throw 'Prepared account plan differs; stop.' }
```

Profile/workspace `vanmmm400`, environment `main`, không token environment overrides hoặc operator/worker cạnh tranh. Kỳ vọng `PREPARED_ACCOUNT_MIGRATION_NOT_SUBMITTED`, `admitted:false`, `source_terminal_bound:false` ở lần đầu. Target `cpu-account-vanmmm400-20261130-01`, bundle `f1288b9994cdaf82415c1bd7`, SHA `f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a`. Plan đã chuẩn bị, không `stage`/`prepare` lại.

## 2. Chỉ deploy lại CPU app với code migration mới

```powershell
.venv/Scripts/python.exe -m modal deploy --env main -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU update failed; no upload/submit.' }
```

Không deploy lại3 GPU apps, đổi model/revision/GPU/scaler/prompt/chunk/reranker. CPU function ID phải vẫn là `fu-jFvyrwfnzo3v2gMypEmJzj`; submit sẽ hydrate và kiểm lại. Nếu ID thay đổi, báo Codex, không sửa target record/constant để bỏ qua pin.

## 3. Upload dữ liệu sang account mới, chưa chạy inference

```powershell
.venv/Scripts/python.exe -B -X utf8 -m $cutModule upload --run-dir $cutRun
if ($LASTEXITCODE -ne 0) { throw 'Transfer may be partial; preserve admissions/receipts and report. No force/overwrite.' }
```

Account mới chưa có dữ liệu, nên lần đầu phải truyền tar12.428.840.960 byte, snapshot5.054.873.088 byte, source archive558.274.560 byte và metadata/overlay, tổng khoảng18,1GB. Dùng tar/snapshot đã có local, không pack lại corpus, embed/rerank hoặc reingest.11 file transfer có từng admission/result riêng; hoàn thành file nào giữ receipt file đó. Chạy lại upload chỉ skip receipt đã khớp; nếu có admission mà thiếu result thì dừng để kiểm remote file, không ghi đè hoặc tự đoán đã upload thành công.

Snapshot được chuyển cùng verified.json và manifest5ac3... đúng chain. Tar đặt dưới cùng5ac3... để target code overlay tham chiếu physical archive đã có; không trỏ private Volume account cũ. Source tar giữ generation/seal, manifests lịch sử, target record và2870 source files. Đây là network/storage transfer,0 model requests và0 CPU function spawns; billing upload/storage/build báo unknown nếu không có số đo.

## 4. Đọc trạng thái terminal thực của input nguồn cũ

ACK cancel trước đó chưa phải terminal receipt. Trước **target inference**, kiểm riêng trên account cũ, không nhả owner/grants:

```powershell
.venv/Scripts/python.exe -m modal profile activate aitestvip1
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.confirm_source_stopped --confirmed-no-active-workers
$cutSourceCheck = $LASTEXITCODE
.venv/Scripts/python.exe -m modal profile activate vanmmm400
if ($cutSourceCheck -ne 0) { throw 'Old input terminal proof missing. Keep transferred data; no target submit. Send stdout/stderr to Codex.' }
```

Tool chỉ đọc exact old call graph `fc-01M8N28TZ6B67MDT50NG2YKYSP`, yêu cầu root đúng và mọi node terminal, latest/seal300 chưa đổi, đúng old owner, operator xác nhận không worker hoạt động. PENDING, unknown status, rỗng hoặc expired/mất kết nối không được coi là terminal. Không chờ vô hạn, không cancel lại hoặc pop owner. Kỳ vọng file mới `cache/cm4-account-source-terminal-20261130.json` với `SOURCE_INPUT_TERMINAL_AND_CHECKPOINT_PINNED`. Nếu file đã có, đọc và báo thay vì overwrite. Không nhận terminal là biết đầy đủ billing/unknown lịch sử.

## 5. Bind proof, submit đúng một lần rồi collect cùng call

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -B -X utf8 -m $cutModule bind-terminal --run-dir $cutRun
if ($LASTEXITCODE -ne 0) { throw 'Source/target proof mismatch; no submit.' }
.venv/Scripts/python.exe -B -X utf8 -m $cutModule submit --run-dir $cutRun
if ($LASTEXITCODE -ne 0) { throw 'Admission/upload/spawn may be uncertain. Do not submit again.' }
.venv/Scripts/python.exe -B -X utf8 -m $cutModule collect --run-dir $cutRun
```

Submit kiểm đủ11 transfer receipts, code/target pins và source-terminal proof; service kiểm toàn corpus/source/snapshot và identity trước provider. Tạo grant một lần từ source checkpoint, không cấp lại ngân sách vì Dict mới rỗng.

Worker nhập source semantic events2–1583 dưới header đích có lineage; receipt cuối success/received giữ nguyên. Chạy normal local `conclude_candidate/cites_other`043919 trước request mới, không append request_reconciled và không gửi lại call98. Kế tiếp chạy tới engine terminal/budget/lỗi với tối đa **931 controller requests mới**, helpers còn **7 embedding/8 reranker** theo cumulative journal23/24, không tính lại16 cache cũ.

Mất terminal/chờ GPU: chỉ `collect` lại cùng `$cutRun`/call, không fixed host deadline hoặc spawn mới. Có admission nhưng thiếu call ID: giữ và báo. Lỗi service giữ owner/grant/checkpoints để chặn double execution; không xóa, đổi run ID, tăng caps, release hoặc tự retry.

## 6. Báo cáo rồi dừng

Báo thời gian/bytes từng upload, CPU deploy và target call ID; source-terminal proof, migration source/prefix proof, IDs/model pins, actual new helper calls, cache consume theo durable receipts, token/latency cả lỗi và retry. Source baseline398requests/392actions; sau pending local action phải398/393,142decisions/125unresolved/prediction004268 trước inference mới. Source campaign floor2.726.808input/56.375output; không cộng lại98 calls hoặc32 helpers trong invocation mới.

Giữ unknown cjson1/dee22 riêng. Báo prediction/remaining/unresolved/blocked, timing extraction/snapshot/import/model startup/provider/wait/checkpoint và billing nếu có. Không mở gold hoặc sửa suy luận semantic trong lượt này. Local tests PASS chưa chứng minh cloud execution hoặc COLIEE quality PASS.
