# AG — triển khai runtime cloud, rehearsal CPU không gọi model

> **LỆNH LỊCH SỬ — ĐÃ PACK VÀ DỪNG Ở DEPLOY.** Dùng [AG_RUN sửa image và overlay](../cm4_all_modal_imagefix_20261129/AG_RUN.md). Không pack lại tar 12 GB hoặc xóa bundle `cache/cm4-modal-bundle-20261129-131326`; lệnh mới tái dùng nó với overlay code nhỏ.

Đọc [kế hoạch](../../docs/plan/CM4_ALL_MODAL_RUNTIME_20261129.md). Scope đợt này: pack/upload corpus + index + vector cache, deploy **CPU app mới**, dựng Qdrant trên Modal và replay bốn query gw3 bằng embedding đã có. **Không redeploy ba model GPU, không gửi inference, không resume c3full, không đổi scaler hoặc xóa unknown.**

App mới `coliee-cm4-full-runtime-v1`; Input Volume `coliee-cm4-runtime-input-v1`, State Volume `coliee-cm4-runtime-state-v1`, owner Dict `coliee-cm4-runtime-owners-v1`. Cấu hình thử: CPU 4 core, RAM 16 GiB, scratch 100 GiB; không GPU. Pack cần thêm khoảng 12 GiB đĩa local; upload mạng một lần khoảng 11,5 GiB. CPU restore/verify lần đầu có thể lâu; ghi thời gian, không hứa nhanh hơn local.

## 1. Kiểm và đóng gói local

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime pipeline_v2.experiments.cm4_gpu_schedule.tests.test_local_fast pipeline_v2.experiments.cm4_gpu_schedule.tests.test_compute_adapters -v
if ($LASTEXITCODE -ne 0) { throw 'Local checks failed; do not deploy or submit.' }
$cloudStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$cloudBundle = "cache/cm4-modal-bundle-$cloudStamp"
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli prepare --output $cloudBundle --pack
if ($LASTEXITCODE -ne 0) { throw 'Packing failed; preserve output and report.' }
```

Không pack lại vào cùng output. Preview đã ghi trước đây chỉ là manifest, không phải archive upload được. Không chạy m3 ingestion/re-embedding ở máy local.

## 2. Deploy CPU app và upload

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU app deploy failed; do not submit.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli upload --bundle $cloudBundle
if ($LASTEXITCODE -ne 0) { throw 'Upload failed; preserve namespace; do not force overwrite.' }
$cloudUpload = Get-Content -LiteralPath "$cloudBundle/upload.json" -Raw | ConvertFrom-Json
$cloudRunId = "cpu-$cloudStamp"
$cloudLaunch = "cache/cm4-modal-launch-$cloudStamp"
```

Nếu dependency/image build không thành công, báo lỗi; không đổi phiên bản package/model/Qdrant để chạy qua. Không upload `.env`, labels hay toàn checkout bằng lệnh thủ công. CLI chỉ chọn dependency roots đã quy định.

## 3. Chạy đúng một CPU rehearsal

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli submit-rehearsal --bundle-id $cloudUpload.bundle_id --run-id $cloudRunId --launch-dir $cloudLaunch
if ($LASTEXITCODE -ne 0) { throw 'Submission may be unknown: inspect admission/submission; do not resend.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_modal_runtime.cli collect --launch-dir $cloudLaunch
```

`collect` poll cùng CPU call không có host deadline. Nếu terminal bị đóng, chỉ chạy lại `collect` trên đúng launch dir; không submit lần hai. Nếu chỉ có admission mà thiếu submission/call ID, giữ unknown và báo. Rehearsal không sử dụng ba GPU app dù các app đó đã tồn tại.

## 4. Báo cáo rồi dừng

Báo bundle/manifest hash, file count/bytes; app ID/deployment/image build; call ID; CPU restore duration, verification receipt 415.693 point và snapshot hash; preflight/replay status của đủ bốn item, numeric differences nếu có, timing/RAM/billing nếu lấy được. Trả cả failed build/run, không bỏ chi phí. Model calls/tokens mới phải 0.

Nếu run lỗi, owner lease được cố ý giữ. **Không tự pop Dict, xóa checkpoint, sửa replay oracle, nới tolerance, restart native hoặc gửi lại unknown.** Gửi error/log/receipt và owner record để Codex đối soát. Không dùng old verification receipt làm bằng chứng cloud DB đã đúng.

Điểm dừng là `PASS_CLOUD_RECORDED` hoặc lỗi đầu tiên. Native fresh-case execution chưa nằm trong lệnh đợt này: c3full đang có unknown; live cache import/prefetch consumer và fresh restart cần chọn rõ sau kết quả rehearsal.
