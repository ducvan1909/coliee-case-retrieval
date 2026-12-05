# AG — sửa mount root và chạy lại CPU continuation preflight

Lượt trước terminal tại call `fc-01M8KMGJTV3V0HEYNP7Y3R2JN1` với `SnapshotReuseError: Snapshot mount roots cannot be symlinks`. Chưa tới Qdrant hoặc provider. Lần này chỉ sửa `snapshots.py` so với continuation2, không đổi native/cache/model/budget. **Chỉ CPU preflight, 0 model calls.** Không chạy lại lệnh cũ hoặc force overwrite bundle đã upload.

Bundle mới `188d41bd41447fa4647d689a`, manifest SHA256 `188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a`, local `cache/cm4-modal-overlay-20261129-mountfix`. Overlay163.840B, tổng upload khoảng19,47MB; data key giữ nguyên.

## 1. Kiểm read-only và binding mới

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_mountfix_20261129.validate
if ($LASTEXITCODE -ne 0) { throw 'Mount-fix binding/history changed; do not rebuild automatically.' }
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Profile phải `aitestvip1`; cả bốn app tasks0, container0. Nếu khác, dừng và báo, không cancel job khác. Input diskfix tar và State snapshot/verified receipt của `5ac3a7ee7e9d0cf687f34730` phải còn nguyên. Giữ launch receipts và run `cpu-cont-20261129-192937` cũ.

## 2. Giải phóng đúng owner của terminal failure cũ

Codex chỉ chuẩn bị code/lệnh; **AG thực hiện thao tác này** sau khi xác nhận Section1 không worker nào đang chạy, không có AG thứ hai đang thao tác owner. Không xóa toàn Dict và không xóa lockfile/artifact. Script yêu cầu owner khớp cả nonce `cbce9955f8ef4853a1e57bcc7ab4e121`, call cũ trả chính remote exception nói trên và thư mục run State Volume vẫn trống. Timeout/pending/expired/connectionerror/owner khác/checkpoint không trống đều dừng, không pop.

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_mountfix_20261129.release_failed_owner
if ($LASTEXITCODE -ne 0) { throw 'Terminal failure/owner not confirmed; stop without popping.' }
$mountStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$mountRelease = "cache/cm4-mount-owner-release-$mountStamp"
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_mountfix_20261129.release_failed_owner --release --confirmed-no-active-workers --audit-dir $mountRelease
if ($LASTEXITCODE -ne 0) { throw 'Release outcome needs inspection; no retry or submit.' }
```

Lệnh đầu read-only; lệnh sau là một lần release có audit admission/result mới. Nếu owner đã được người khác release, script cố ý dừng để đối soát thay vì coi đó là permission mở run khác. Đây không phải TTL/auto recovery hay quyền resend unknown model calls. Không dùng lệnh release này cho owner của lượt mới.

## 3. Deploy CPU và upload overlay mới, tái dùng tar cũ

```powershell
$mountBundle = 'cache/cm4-modal-overlay-20261129-mountfix'
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; stop and report.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $mountBundle --reuse-bundle 5ac3a7ee7e9d0cf687f34730
if ($LASTEXITCODE -ne 0) { throw 'Partial upload possible; no force overwrite/retry.' }
$mountUpload = Get-Content -LiteralPath "$mountBundle/upload.json" -Raw | ConvertFrom-Json
if ($mountUpload.bundle_id -ne '188d41bd41447fa4647d689a' -or $mountUpload.archive_upload_bytes -ne 0) { throw 'Unexpected bundle or large archive upload.' }
```

Không prepare/pack/copy/hash lại tar12GB, không redeploy GPU app hoặc đổi scaler. Overlay vẫn từ original base để full extract kiểm base→overlay→final; so với continuation2 chỉ snapshots.py đổi.

## 4. Chạy đúng một CPU call mới

```powershell
$mountRun = "cpu-mount-$mountStamp"
$mountLaunch = "cache/cm4-modal-launch-mount-$mountStamp"
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli submit-continuation-preflight --bundle-id $mountUpload.bundle_id --run-id $mountRun --launch-dir $mountLaunch
if ($LASTEXITCODE -ne 0) { throw 'Submission may be unknown; preserve admission and do not resend.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli collect --launch-dir $mountLaunch
```

Mất terminal: collect cùng launch/call, không submit khác. Chưa bật native smoke4 hoặc materialization16, không fresh restart/resume c3full. Unknown dee22/reserve69 và cjson1 giữ nguyên.

## 5. Báo rồi dừng

Đạt khi snapshot legacy/data-key hit, không full ingest, `PASS_CLOUD_CONTINUATION_PREFLIGHT`, payload≤8500, cache4ready/16missing/1blocked, seed870+unknown871, controllerbaseline220/215 vàceilings1329/1324, prediction004268.txt, 0modelcall/token. Ghi deploy/upload/walltime, extraction/hash/restore/preflight/prepare nếu có, owner/task/container sau terminal và CPU billing/peakRAM nếu có. Lượt trước ~128sCPU,130,985sclientwait vẫn phải ghi trong tổng thử nghiệm; billing chưa biết, không tính là0cost.

Nếu lỗi mới: giữ owner/checkpoints/receipt và báo/dừng ở lỗi đầu tiên, không dùng lại script release cũ cho owner mới. Không suy ra đã chạy nhanh hơn hoặc chất lượng model tốt hơn chỉ từ protocol PASS.
