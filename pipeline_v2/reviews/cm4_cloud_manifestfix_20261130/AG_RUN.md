# AG — manifest path fix, kiểm nguồn887 thật rồi chạy tiếp

Lượt full trước `fc-01M8M4YBPZBHQ699KPH7NA0CCK` dừng trước Qdrant/provider/grant vì đọc manifest sai gốc. Code sửa **chỉ resume.py so với bundle vừa lỗi**; namespace/receipts lỗi giữ nguyên. Bản mới `cache/cm4-modal-overlay-20261130-manifestfix`, bundle **da6553107619334162a05817**, SHA **da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc**. Không chạy lại submit của thư mục cũ.

## 1. Read-only

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_manifestfix_20261130.validate
if ($LASTEXITCODE -ne 0) { throw 'Frozen manifestfix/history check failed.' }
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Profile `aitestvip1`, tasks0/container0, không AG khác thao tác owner/grant. Giữ oldnativegrant6d9093..., source `cpu-mount-20261129-201223` generation20 **48040763fb1706b19f2844aad5a07d646d12afafd4ddc4a32b7c6e6348e81d7b**, source887/costsmoke/unknown69 vàcjson1. `native-successor:` chưa được có; target lỗi `cpu-full-20261129-01` chưa được có State. Nếu khác dừng và báo, không pop rộng hoặc resetgrant.

## 2. Release đúng owner lỗi trước provider

Script chỉ chấp nhận exact oldcall terminal remoteFileNotFoundError đúng missingpath, ownernonce **d6ce501f41bc4e26bc42118a79289943**, oldnativegrant đúng/khôngsuccessor vàkhôngtargetState. Không nhận pending/expired/connectionerror hoặc owner khác. Lệnh đầu read-only; lệnh hai explicit release có audit, yêu cầu không worker/operator khác cạnh tranh.

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_manifestfix_20261130.release_failed_owner
if ($LASTEXITCODE -ne 0) { throw 'Exact terminal owner not confirmed; no release.' }
$mfRelease = "cache/cm4-manifest-owner-release-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_manifestfix_20261130.release_failed_owner --release --confirmed-no-active-workers --audit-dir $mfRelease
if ($LASTEXITCODE -ne 0) { throw 'Owner release needs inspection; do not retry/pop/submit.' }
```

Không xóa oldnativegrant, successorgrant, oldadmission/receipts/sourceState. Script release không dùng cho owner run mới.

## 3. Bind và kiểm đầy đủ gen20 thật tại local trước deploy/CPU spawn

```powershell
$mfModule = 'pipeline_v2.reviews.cm4_cloud_manifestfix_20261130.cli'
$mfRun = 'cache/cm4-cloud-manifestfix-20261130'
.venv/Scripts/python.exe -B -X utf8 -m $mfModule bind-source --run-dir $mfRun
if ($LASTEXITCODE -ne 0) { throw 'Genuine source proof failed; preserve downloaded artifacts, no CPU/provider run.' }
```

Đây là đọc Volume RPC, không spawn CPU/GPU model. Khóa đúnggen20 hash cũ, tải khoảng129MBblob nguồn (bỏpreviewDB trùng) vào `source-proof-input`, kiểm từnghash/size và chạy thật `inspect_restored`:887events/raw4/effects4/manifest4/usage/model/schema/prompt/unknown. Kỳ vọng **PASS_GENUINE_GEN20_LOCAL_SOURCE_PROOF**,887events,0model/0CPUfunctionspawn; lưusourceproofJSON đểsubmitkiểm. Không gán syntheticfixture thànhđãkiểmnguồnthật.

Nếu lỗi ở bấtkỳfield/hash/path, giữpartialdownload/proof và báo **trướcdeploy/submit**; không xóa/rebind/tạo namespacekhác. Nguồn hashkhác20 hoặc latest21 đều dừng. Không lặp `bind-source` sau khi output đã có; không bypasssourceproof.json. Jobcloud vẫn recheck trướcprovider để tránh TOCTOU.

## 4. Deploy CPU, small upload và submit một full successor

```powershell
$mfBundle = 'cache/cm4-modal-overlay-20261130-manifestfix'
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; stop.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $mfBundle --reuse-bundle 5ac3a7ee7e9d0cf687f34730
if ($LASTEXITCODE -ne 0) { throw 'Partial upload possible; no overwrite or automatic retry.' }
$mfUpload = Get-Content -LiteralPath "$mfBundle/upload.json" -Raw | ConvertFrom-Json
if ($mfUpload.bundle_id -ne 'da6553107619334162a05817' -or $mfUpload.archive_upload_bytes -ne 0) { throw 'Unexpected bundle/archive upload.' }
.venv/Scripts/python.exe -B -X utf8 -m $mfModule submit --run-dir $mfRun
if ($LASTEXITCODE -ne 0) { throw 'Admission may be uncertain; no resubmit.' }
.venv/Scripts/python.exe -B -X utf8 -m $mfModule collect --run-dir $mfRun
```

Newtarget `cpu-full-20261130-02`, config `/specs/cm4-full-resume-20261130-02.json`; helper reuse dispatcher cũ chỉ trong commandscope, không sửa plan/constants/receipts cũ. Không `prepare` lại: localplan đãsẵn. Codeoverlay200KiB,upload~19,51MB+reference nhỏ,khôngtar12GB/snapshot5GBcopy. Không redeploy GPU/chỉnhscaler/model/prompt/chunk/reranker.

Remaining giữ **1105controller/23embedding/24reranker**,inputcontroller9.789.679,total11.010.994,output1024/payload8500/retry0. Initialcache3ready16missing1blocked; tính16missing rồimodelreviewtớiterminalengine/budget/lỗi. Không thêmsmoke, khôngdừngsau4calls. Oldnativegrant giữ; sourcecampaign một successor. Unknown cũ giữ, cóthểkếtthúcpartialexternalunknown thayvìwholecasecomplete.

Mất terminal/chờGPU: chỉcollectcùngthưmục/call,khôngresubmit. Nếu admissioncó màcallIDthiếu,giữvàbáo. Sau lỗi đầu khôngtựreleaseownernew/xóagrant/retryprovider/tăngbudget.

## 5. Báo rồi dừng

Báo genuine-local-sourceproof và cloudmigrationproof/hash/prefix887, callIDs/effects/raw/usage/errors/retries; delta controller vàembedding/reranker/paidunused/cachesconsumed;finalprediction/blockedunknown/partialreason;timingextract/sourceproof/checkpoint/modelstartup/transport/provider/billingnếucó. Giữ170,410sclientwait/0model của lầnlỗi trước trong tổngthửnghiệm,billingunknownkhôngphảizero.

`generate` làPythonwall,remotewaitgồmcheckpoint;khônggánresiduallàqueue/GPUidle. Sourceproof download khônginference, nhưng cótime/networkI/O cầnghi. Khôngmởgold/F1 hoặcsemanticrepairtrongđợtnày. Kếtthúc giữsource/grants/checkpoints vàgửi receipts vềCodex;khôngrunnative thứhai.
