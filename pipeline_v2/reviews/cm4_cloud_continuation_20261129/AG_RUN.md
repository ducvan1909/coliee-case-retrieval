# AG — kiểm continuation trên Modal, 0 model calls

Chỉ chạy CPU preflight mới rồi báo/dừng. Codex đã kiểm local 64 tests và real Engine preparation 4.169 token PASS. Không chạy inference, materialization 16 query, GPU deploy/scaler, fresh restart hoặc resume namespace c3full.

Final bundle `cache/cm4-modal-overlay-20261129-continuation2`; manifest SHA256 `61edec936aeced3ff9aad1c92b0fd9a73d2aca8fe93049305dd6e3580df3e4df`, bundle ID `61edec936aeced3ff9aad1c9`. Bản `continuation` không có số 2 là failed-preview binding cũ, không dùng. Tar/snapshot đã upload nằm ở diskfix bundle `5ac3a7ee7e9d0cf687f34730`; giữ Input/State Volume và mọi namespace cũ.

## 1. Read-only trước triển khai

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_continuation_20261129.validate
if ($LASTEXITCODE -ne 0) { throw 'Frozen overlay/history check failed; do not rebuild automatically.' }
.venv/Scripts/python.exe -m modal app list
.venv/Scripts/python.exe -m modal container list
```

Profile yêu cầu `aitestvip1`; nếu khác dừng. Đảm bảo không có worker/call đang chạy và global CPU owner không còn giữ từ lần trước. Nếu có owner không rõ, đọc/báo owner và checkpoint, không pop hoặc chiếm lại. Input Volume phải còn `bundles/5ac3a7ee7e9d0cf687f34730/bundle.tar`, `manifest.json`, `base-manifest.json`; State Volume phải còn snapshot và verified receipt của bundle này. Nếu thiếu, báo/dừng thay vì upload 12 GB hoặc dựng DB lại.

Kiểm thêm nếu cần tái chạy local: `unittest discover -s pipeline_v2/experiments/cm4_modal_runtime/tests -t .` (52 tests, gồm đọc prefix thật khoảng 70 giây) và hai module `cm4_gpu_schedule.tests.test_local_fast`, `cm4_gpu_schedule.tests.test_compute_adapters` (12 tests). Không bắt chạy lại real local preview namespace đã có.

## 2. Deploy CPU và upload phần thay đổi

```powershell
$contBundle = 'cache/cm4-modal-overlay-20261129-continuation2'
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; stop and report.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $contBundle --reuse-bundle 5ac3a7ee7e9d0cf687f34730
if ($LASTEXITCODE -ne 0) { throw 'Partial upload possible; preserve state, no force overwrite or automatic retry.' }
$contUpload = Get-Content -LiteralPath "$contBundle/upload.json" -Raw | ConvertFrom-Json
if ($contUpload.bundle_id -ne '61edec936aeced3ff9aad1c9' -or $contUpload.archive_upload_bytes -ne 0) { throw 'Unexpected bundle or large archive upload.' }
```

Upload ~19,47 MB gồm hai manifest + 160 KiB overlay + reference nhỏ. Không copy snapshot hoặc tar cloud sang bundle mới; resolver kiểm original base manifest và archive size, extraction kiểm toàn bộ file hashes. Không `prepare`, `prepare-update`, pack hoặc reseal artifact trong AG run này.

## 3. Submit đúng một CPU continuation-preflight

```powershell
$contStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$contRunId = "cpu-cont-$contStamp"
$contLaunch = "cache/cm4-modal-launch-cont-$contStamp"
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli submit-continuation-preflight --bundle-id $contUpload.bundle_id --run-id $contRunId --launch-dir $contLaunch
if ($LASTEXITCODE -ne 0) { throw 'Submission may be unknown; preserve admission, do not submit again.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli collect --launch-dir $contLaunch
```

Nếu terminal mất kết nối chỉ `collect --launch-dir` đúng thư mục trên, poll cùng call; không tạo run/call khác. Giữ call ID, admission, submission, failure receipt và logs nếu lỗi. Chưa cấp quyền inference, 0 controller/embedding/reranker calls.

## 4. Báo rồi dừng

Đạt khi `PASS_CLOUD_CONTINUATION_PREFLIGHT`, snapshot `lookup_kind` là `legacy_data_match` hoặc `data_key_reference` (không ingest lại), data key đúng, source bundle diskfix đúng; seed 870 + operational unknown event 871, inherited controller 220/215, ceilings 1329/1324, cache 4/16/1, payload ready ≤8500, prediction `004268.txt`, provider counts 0. Không gọi result này là model-quality hoặc speed gate PASS.

Báo deploy/image/function/call IDs, bytes upload thực, extraction/snapshot hash/restore/preflight/native prepare và tổng wall time nếu logs có; resource/billing nếu có, còn thiếu ghi chưa đo. `0 tokens` không phải `0 CPU cost`. Kiểm task/container/owner sau terminal; failure có thể cố ý giữ owner, không tự xóa owner/lock/checkpoint.

Giữ nguyên c3full, M3 dee22 unknown/reserved69, cjson1 unknown, gw3 và failed local preview. Không retry provider, nới budget/parity, chạy smoke4 hoặc mở 16-query wave trong đợt này. Gửi result/receipt về Codex để chốt bước cloud trước inference.
