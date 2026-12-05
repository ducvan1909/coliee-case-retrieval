# AG — chạy tiếp từ checkpoint887 và tính các query thiếu

Chuẩn bị hoàn tất ngày **30/11/2026** theo user “triển khai đi/tiếp tục”. Đây là lượt chạy thật kế nhiệm smoke, **không thêm smoke hoặc CPUcanary riêng**. Codex chỉ sửa/kiểm local; AG deploy/upload/đọccheckpoint và inference theo các lệnh dưới.

Final bundle `6fbbc6ddbbfff9e3bd23a2ff`, manifest SHA256 `6fbbc6ddbbfff9e3bd23a2ff5fb47849a59e650584176f1d6ad02e57a17250a4`, local `cache/cm4-modal-overlay-20261130-full-resume`. Plan local `cache/cm4-cloud-full-resume-20261130`; target run cố định `cpu-full-20261129-01` (tên namespace giữ từ lúc chuẩn bị, không phải ngày thực thi). Không đổi runID hoặc tạo bản plan khác.

## 1. Read-only trước chạy

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_full_resume_20261129.validate
if ($LASTEXITCODE -ne 0) { throw 'Final overlay/source binding changed; stop, do not auto-prepare.' }
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Profile phải `aitestvip1`. Đảm bảo không worker/AG khác dùng các service. `global-cpu-owner` phải trống; giữ nguyên `native-grant:6d9093eb2b93dfcc9caaa9218e55c1d5ba5255d3eb593e169d7dd17bee9699ca` của smoke và không được có `native-successor:` cho parent này. Không pop grant/owner, không chạy script release của lỗi mount cũ.

Giữ Input tar diskfix `5ac3a7ee7e9d0cf687f34730`, Input manifest của smoke `188d41bd41447fa4647d689a`, State snapshot/data-key index và State `runs/cpu-mount-20261129-201223` gen20. Không download/copy snapshot5GB hoặc repack/uploadtar12GB. Native nguồn đã có887events/224requests/219actions; không lùi vềc3full870.

## 2. Khóa checkpoint thật bằng đọc metadata, không spawn CPU/GPU

```powershell
$fullModule = 'pipeline_v2.reviews.cm4_cloud_full_resume_20261129.cli'
$fullRun = 'cache/cm4-cloud-full-resume-20261130'
.venv/Scripts/python.exe -B -X utf8 -m $fullModule bind-source --run-dir $fullRun
if ($LASTEXITCODE -ne 0) { throw 'Source gen20/latest/seal/result not confirmed; stop without inference.' }
```

Lệnh đọc State metadata gen20/seal/latest và native-result blob, ghi `source-inspection.json` cùng `full-launch.json` vào thư mục local. Đây là read-only Volume RPC, **0modelcall/0CPUfunctionspawn**, không phải một vòng smoke. SourcecheckpointSHA trong plan-template cố ýnull trước bước này; không tự điền hash giả hay lấy hash file khác.

Nếu latest đã thành21, blob/seal/result sai hoặc có M3runtimefile thì dừng, không rewind/rebind tự động. Nếu mất terminal lúcbind mà đã có một tronghai file output, giữ và báo để đốisoát, không xóa rồi chạy lại. Việc kiểm toàn bộblobs/887events/raw/effects sẽ diễn ra tiếp bên trong chính job chạy thật, trước effect provider đầu tiên.

## 3. Deploy CPU và upload code overlay nhỏ

```powershell
$fullBundle = 'cache/cm4-modal-overlay-20261130-full-resume'
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; stop and report.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $fullBundle --reuse-bundle 5ac3a7ee7e9d0cf687f34730
if ($LASTEXITCODE -ne 0) { throw 'Partial upload possible; preserve state, no force overwrite/retry.' }
$fullUpload = Get-Content -LiteralPath "$fullBundle/upload.json" -Raw | ConvertFrom-Json
if ($fullUpload.bundle_id -ne '6fbbc6ddbbfff9e3bd23a2ff' -or $fullUpload.archive_upload_bytes -ne 0) { throw 'Unexpected bundle or archive upload.' }
```

Overlay200KiB, payload hai manifest + overlay19.512.690B cộngreference nhỏ. Không redeploy GPUmodels hoặc sửa model/tokenizer/reranker/K/scaler. CPUfunctionID phải vẫn `fu-O4N52KjXa9x8FWLc9H4EeP`; dispatch kiểm trướcspawn. Không chạy lại cácAG_RUN preflight/smoke cũ saudeploy.

## 4. Submit đúng một run kế nhiệm và collect cùng call

```powershell
.venv/Scripts/python.exe -B -X utf8 -m $fullModule submit --run-dir $fullRun
if ($LASTEXITCODE -ne 0) { throw 'Admission/submission may be uncertain; preserve artifacts, no resend.' }
.venv/Scripts/python.exe -B -X utf8 -m $fullModule collect --run-dir $fullRun
```

Submit ghi admissionlocal trước uploadconfig/spawn; config `/specs/cm4-full-resume-20261129-01.json`, stage `resume-native`, run `cpu-full-20261129-01`. Job kiểm hash/blob nguồn latestgen20 theo OLDmanifestbinding,887events/4effect+rawsealed/prompt/schema/model/policy/usage vàquarantine871; sourcearchive chỉ nằm scratch ngoài rootcheckpoint mới. Tạo successorgrant độc quyền theo campaignparent, giữoldgrant. Nhập exactsourceevent2–887 vào child mới (chỉrun_created đổi), compilepayload0admit rồi mới helper/model. Nếu nguồn không khớp, job dừng trướcinference.

Không thêm4calls hoặc reset allowance: **còn tối đa1.105controllerrequests/1.105actions**, controllerinput9.789.679/total11.010.994; helpers23embedding/261.360input và24rerank/74.842.112reserved tokens. Outputcap1024/payloadcap8500/retry0 giữ. Đầu run cache3ready/16missing/1blocked; đợt đầu chỉ tính16missing, giữ3cache cũ và1unknown. Nếu model tạo/revise thêmneed thì cácwave sau vẫn dùngchung allowance23/24, không mintmới.

Helperflow: singletonembeddingburst +CPUlexical overlap → dense/passagesCPU → rerankburst →hidden cache →modelacceptedactionmớipublish. Khôngphảitensorbatch hoặcparallelcontroller; khôngauto-search/assess nguồn. Phases/prompt/modelsemantic giữ.

Mất terminal hoặcGPUchờlâu: chỉ `collect --run-dir $fullRun` cùngcall; không fixedhostdeadline/resubmit. Admissionđãcó nhưngchưacallID thì báo/dừng đểđốisoát unknown, khôngprepare namespace khác/xóagrant. Lỗi đầu giữowner/checkpoints/sourceproof/effects/rawreceipts;khôngresubmit/retryprovider hoặc đổi caps. Worker không tựrelaunch jobđãcóstate, successorgrant vẫn khóa mộtlầnkểcảsau lỗi.

## 5. Báo cáo cuối và điểm dừng

Để job chạy tới terminal theo engine/budget hoặc lỗi thật; không tự ngắt sau4turn hoặc16query. Khi chỉ cònblockedunknown màmọiviệcđộclậpkếtthúc, kếtquả cóthểpartial `external_unknown_work_remaining`,khôngphảihoànthànhCOLIEEtoàncase. Nếu controller/helperbudgetcạn, báopartial/budgetđúngcounters,khôngtănggrant.

Báo sourcegenhash/targetgen/prefix887 exact/initialcache3-16-1; request/callID/token/providerlatency/transportwait mới; helperphysical/logical/capacity/reservations/rawseals;cachematerialized-consumed-notyetconsumed/revisioninvalidations; finalprediction/query/candidateconclusions/blockedunknown. Tách prefix220/215, smoke+4 vànewrun; campaignknownfloor bắtđầu1.637.426in/41.605out,chargedcontroller295; tổng vẫnunknown lịch sử, khôngcộng4smoke lần2. Giữ giáprovider/generation/error/retryusagekhôngcoidừngsớm làtiếtkiệm.

Ghi wallsetup/extract/sourceproof/snapshot/hash/compile/guard/checkpoint/embedding/dense/rank/controller/provider/modelstartup nếu cótimers; ghi pool/containerlifecycle/callIDs và cấu hìnhpool hiện hành đọcđược, không tự đổi scaler. `remote_wait` gồmcheckpointcommit, `generate` làPythonwallkhôngGPUkerneltime;khôngquyresiduallàqueueGPUhoặctuyênbố100%GPUutilization. CPUsourceproof chạytrướchelpers nêncóthểmấtnhiềuphút; chưacóbenchmarklivebảnfull.

Lấy result/receipts, kiểm tasks/container/globalowner/successorgrant sauterminal; giữgrant. Billing/CPUpeakRAM chưađo thìghiunknown. Khôngmởgold/evaluator/semanticrepair hoặc run thứhai trongđợtnày. Gửi báo cáo vềCodex;khôngcoiprotocolPASS làF1/semanticPASS.
