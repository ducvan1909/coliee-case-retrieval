# AG — chạy tiếp án bằng recovery từ gen377

Chạy theo thứ tự, dừng ngay nếu một bước lỗi. Đây là **một lần chạy tiếp thật**, không thêm smoke. Codex đã kiểm local; AG thực hiện các thao tác Modal bên dưới. Không cần Docker local.

## 1. Kiểm profile, trạng thái và plan đã chuẩn bị

```powershell
Set-Location G:\Git\coliee-case-retrieval
$recModule = 'pipeline_v2.reviews.cm4_cloud_recovery_20261130.cli'
$recRun = 'cache/cm4-cloud-recovery-20261130-final'
$recBundle = 'cache/cm4-modal-overlay-20261130-recovery-final'
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
.venv/Scripts/python.exe -B -X utf8 -m $recModule inspect --run-dir $recRun
if ($LASTEXITCODE -ne 0) { throw 'Prepared recovery differs; stop.' }
```

Profile phải là `aitestvip1`; không có worker/container đang chạy và không có operator khác thao tác owner/grants. `inspect` phải cho `PREPARED_LOCAL_RECOVERY`, `admitted:false`. Không prepare lại hoặc dùng namespace recovery trung gian.

Source là `cpu-full-20261130-02`, gen377 SHA `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0`. Target là `cpu-recovery-20261130-01`. Raw call300 đã có; không observe hoặc gửi lại call đó.

## 2. Deploy CPU và upload overlay nhỏ

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; stop.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $recBundle --reuse-bundle 5ac3a7ee7e9d0cf687f34730
if ($LASTEXITCODE -ne 0) { throw 'Upload may be partial; preserve it and stop.' }
$recPlan = Get-Content -LiteralPath "$recRun/plan.json" -Raw | ConvertFrom-Json
$recUpload = Get-Content -LiteralPath "$recBundle/upload.json" -Raw | ConvertFrom-Json
if ($recUpload.bundle_id -ne $recPlan.bundle_id -or $recUpload.archive_upload_bytes -ne 0) { throw 'Unexpected bundle or archive upload.' }
```

Chỉ deploy CPU app, không deploy GPU hoặc đổi scaler/model/prompt/chunk/reranker. Tái dùng tar 12.428.840.960 byte đã upload và snapshot Qdrant cũ; không reingest. Metadata và code overlay cần upload khoảng20MB. Source checkpoint được đọc từ State Volume trên cloud, không upload lại302MB từ local.

## 3. Kiểm và giải phóng đúng owner đã terminal

```powershell
.venv/Scripts/python.exe -B -X utf8 -m $recModule check-owner --run-dir $recRun
if ($LASTEXITCODE -ne 0) { throw 'Exact old terminal owner not confirmed; no release.' }
.venv/Scripts/python.exe -B -X utf8 -m $recModule release-owner --run-dir $recRun --confirmed-no-active-workers
if ($LASTEXITCODE -ne 0) { throw 'Release needs inspection; do not repeat or pop manually.' }
```

`--confirmed-no-active-workers` là xác nhận của operator: cả worker lẫn operator khác đều đã dừng. Modal Dict không có compare-and-swap trong luồng này; kiểm rồi pop chỉ an toàn với điều kiện không có thao tác cạnh tranh. Tool kiểm đúng old owner nonce `f6a0f59c15bc4b3ea2eafcd8c3ed510b`, old CPU call terminal đúng lỗi replacement-owner, latest377 và nguyên grants cũ. Pending/expired/khác lỗi đều bị bác. Không dùng helper release lỗi manifest trước đây.

Giữ native grant và successor grant cũ; chỉ bỏ đúng CPU owner terminal có audit riêng. Không tăng allowance.

## 4. Submit đúng một recovery rồi collect cùng call

```powershell
.venv/Scripts/python.exe -B -X utf8 -m $recModule submit --run-dir $recRun
if ($LASTEXITCODE -ne 0) { throw 'Admission or upload may be uncertain; no resubmit.' }
.venv/Scripts/python.exe -B -X utf8 -m $recModule collect --run-dir $recRun
```

Service kiểm lại source377/raw/binding, tạo recovery grant một lần, mang32 helper records và16 cache, nhập semantic prefix và append receipt đối soát. Worker thực thi đúng kết luận `unresolved` cho023642.txt của call300 trước request model mới. Không gửi lại call300, không tính lại wave cũ.

Ngân sách controller là cumulative cap gốc, còn tối đa **1.029 request mới**; helper journal giữ cumulative caps23/24, đã dùng16/16 nên còn **7 embedding /8 reranker**. Còn259.863 embedding input token và66.469.888 reranker reserved token. Chạy tới terminal/budget/lỗi của engine; không hứa sẽ dùng hết allowance hoặc giải quyết mọi unknown cũ.

Nếu mất terminal hoặc đang chờ GPU, chỉ `collect` lại cùng run/call; không đặt fixed host deadline, không submit lại. Nếu có admission nhưng không có call ID, giữ nguyên và báo. Nếu recovery lỗi, owner/grant giữ để chặn chạy trùng; **không có lệnh tự release recovery owner hoặc tự retry** trong bước này. Dừng sau lỗi, không đổi target/run, xóa admission/grant hoặc tăng budget.

## 5. Báo cáo rồi dừng

Báo call ID, source/recovery proof, request/action trước và sau nhận call300, raw/receipts, provider tokens kể cả lỗi, cumulative allowance, số helper mới và cache consume theo durable receipts. Đính chính mốc nguồn: legacy1/4 đã consume; wave mới3/16 đã consume,13 chưa. Không dùng số legacy4/new0 từ báo cáo cũ.

Báo prediction và unresolved/blocked reason; giữ unknown cjson1/dee22 riêng. Known campaign floor sau nhận raw300, trước inference mới là2.301.944 input/47.953 output. Phần cost invocation mới không được cộng lại32 helper cũ hoặc call300. Báo timing extraction/snapshot/source proof/checkpoint/model startup/provider/wait và billing nếu có số đo; unknown không phải0. Không mở gold hoặc sửa suy luận semantic trong lượt này.
