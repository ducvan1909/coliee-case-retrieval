# AG — deploy CPU app sau sửa disk request, dùng lại tar gốc

> **ĐÃ CHẠY XONG — PASS_CLOUD_RECORDED, KHÔNG SUBMIT LẠI.** Deploy/upload và CPU rehearsal `cpu-diskfix-20261129-144108` hoàn tất, đủ 4 query, 0 model call mới. Giữ Input/State Volume và snapshot đã tạo. [Audit actual](../cm4_all_modal_actual_20261129/REPORT.md); các lệnh dưới là lịch sử, không dùng để mở native run hoặc chạy lại dữ liệu đã có.

Đợt trước image build đã PASS nhưng đăng ký Function bị bác vì explicit disk 100 GiB dưới cận server. Đã bỏ `ephemeral_disk`; dùng mặc định, giữ CPU 4 core / RAM 16 GiB. Chưa upload hoặc submit rehearsal/model. **Không chạy lại pack 12 GB, không xóa bundle gốc.** Code mới dùng tar gốc với overlay nhỏ đã chuẩn bị tại `cache/cm4-modal-overlay-20261129-diskfix`.

Tar gốc bắt buộc còn nguyên tại `cache/cm4-modal-bundle-20261129-131326/bundle.tar`, 12.428.840.960 byte. Manifest gốc SHA256 `7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea`. Overlay chỉ thay `app.py`, `bundle.py`, `cli.py`; model/config/corpus/campaign/unknown không đổi. Không tạo overlay mới hoặc sửa code sau prepare nếu validation chưa được Codex cập nhật.

## 1. Kiểm local, không pack lại

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_resource_config pipeline_v2.experiments.cm4_modal_runtime.tests.test_image_graph pipeline_v2.experiments.cm4_modal_runtime.tests.test_layered_bundle pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime pipeline_v2.experiments.cm4_gpu_schedule.tests.test_local_fast pipeline_v2.experiments.cm4_gpu_schedule.tests.test_compute_adapters -v
if ($LASTEXITCODE -ne 0) { throw 'Local regression failed; do not deploy.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_all_modal_diskfix_20261129.validate
if ($LASTEXITCODE -ne 0) { throw 'Overlay or base binding changed; do not upload or rebuild automatically.' }
$cloudBundle = 'cache/cm4-modal-overlay-20261129-diskfix'
```

Profile yêu cầu `aitestvip1`. Validator chỉ hash manifest/code/overlay nhỏ và kiểm size/mtime tar gốc; không đọc hash toàn bộ tar 12 GB. Hash dữ liệu được kế thừa từ manifest gốc, sẽ kiểm đầy đủ khi giải nén trên cloud trước provider stage. Không coi check size/mtime là bằng chứng hash toàn tar.

## 2. Deploy CPU app rồi upload lần đầu

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU image/deploy failed; stop and report, no upload.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $cloudBundle
if ($LASTEXITCODE -ne 0) { throw 'Upload failed; preserve partial remote state and report; no force overwrite.' }
$cloudUpload = Get-Content -LiteralPath "$cloudBundle/upload.json" -Raw | ConvertFrom-Json
```

Upload vẫn truyền tar gốc 12,4 GB một lần; overlay giúp tránh pack/copy lại ở local, không làm mất nhu cầu upload dữ liệu lần đầu. Không upload `archive-source.json` local hoặc dùng tar cũ với manifest mới mà bỏ `base-manifest.json`/`overlay.tar`. CLI upload đủ bốn file theo format mới, không `force=True`.

## 3. Submit đúng một CPU rehearsal và collect cùng call

```powershell
$cloudStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$cloudRunId = "cpu-diskfix-$cloudStamp"
$cloudLaunch = "cache/cm4-modal-launch-diskfix-$cloudStamp"
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli submit-rehearsal --bundle-id $cloudUpload.bundle_id --run-id $cloudRunId --launch-dir $cloudLaunch
if ($LASTEXITCODE -ne 0) { throw 'Submission may be unknown; preserve admission and do not submit again.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli collect --launch-dir $cloudLaunch
```

Chỉ gọi CPU app mới. Không redeploy GPU models, không đổi scaler, không resume c3full hoặc chạy native/fresh case. Rehearsal dùng bốn embedding đã có, **0 model call/token mới**. Collect tiếp trên đúng launch dir nếu mất terminal; không tạo CPU call khác khi admission chưa rõ.

## 4. Báo cáo rồi dừng

Báo app/deployment/image IDs, overlay/new manifest/bundle ID, bytes upload và thời gian; call ID; base→overlay→final verification; Qdrant restore/full verification/snapshot và replay đủ bốn query. Ghi failed build/CPU runtime và billing nếu có, không coi model tokens = 0 là chi phí tổng = 0.

Nếu có lỗi đầu tiên: giữ artifacts, owner/checkpoint và tar gốc; không xóa/repack/retry provider/nới parity. Nếu upload partial hoặc CPU owner đang bị giữ, báo trạng thái thay vì tự overwrite/pop. Kết thúc ở `PASS_CLOUD_RECORDED` hoặc lỗi; gửi báo cáo về Codex.

## Ghi chú resource

Theo [Modal resources](https://modal.com/docs/guide/resources), quota disk mặc định 512 GiB; không đặt request disk tường minh để tránh request nhỏ không hợp lệ hoặc tự tăng memory request qua tỷ lệ 20:1. Quota không phải dung lượng SSD được giữ riêng. Container kiểm dung lượng trống thực trước extraction, floor bảo thủ 64 GiB cho bundle hiện hành; nếu thiếu thì dừng với 0 model call, báo free/floor. Đây chưa phải peak disk usage đã đo.

Guard dung lượng hiện nằm sau global owner claim nhưng trước checkpoint/extraction. Nếu nó dừng thì owner có thể còn giữ, chưa có cloud checkpoint cho lỗi này: giữ CPU call/collect-failure/logs, gửi report; không tự pop owner hoặc submit lại. Native/unknown cũ vẫn chưa được chạy.
