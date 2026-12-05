# Chạy lại CPU source probe sau sửa parser — 30/11/2026

Namespace cũ `cache/cm4-gen88-cpu-source-probe-20261130` đã failure ở parser, cleanup min0/quiescence xác nhận; giữ nguyên tất cả receipts. Không deploy, tải backup, cutover/upload18GB, submit solver/model, sửa receipt/Volume/Dict/owner/grant/budget hoặc dùng old recovery. Không redeploy checkpoint fix trước probe: cần đúng deployment CPU cũ.

## 1. Preflight và parser test offline

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_container_exec_parser pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_cpu_source_probe pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_audit -q
Test-Path cache/cm4-gen88-cpu-source-probe-20261130-cli2
```

Phải `vanmmm400/main`, tất cả apps0tasks/0containers, testPASS, output mới chưa tồn tại. Chỉ chạy khi operator xác nhận exclusive idle/default CPU scaler min0/max1/window2, không manual override hoặc operator khác. Không xác nhận được thì dừng và báo, không tự cancel/chỉnh setting để ép qua. Không in credential.

## 2. Chạy đúng namespace mới một lần

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen88_state_audit_20261130.cpu_source_probe --confirm-idle-exclusive-default-scaler --output cache/cm4-gen88-cpu-source-probe-20261130-cli2
```

Flag xác nhận điều kiện operator ở trên. Tool tự đặt dấu `--` trước Python flags; AG không tự thay command/script. Source pin f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a,197 production Python files, app `coliee-cm4-full-runtime-v1`, CPU function `fu-jFvyrwfnzo3v2gMypEmJzj`. History phải trước cutover06:48:33.330Z và không đổi qua probe; TaskInfo phải đúng app/ID, started_at>0, backlog/runninginputs0.

Probe tạm minCPU1, chạy stdlib hash-only command qua container exec, rồi trả min0 và kiểm quiescence. **Có thể có CPU container start/billing và autoscaler mutation; không phải read-only toàn bộ. 0 function inputs/model/GPU calls.** Không đọc nội dung source/log/env/prompt để báo ra ngoài; chỉ hash/size.

Nếu cần dừng dùng Ctrl+C để finally cleanup; tránh hard-kill. Nếu cleanup không xác nhận hoặc tiến trình bị kill: giữ receipts, kiểm đúng profile/main/functionID, dùng exact manual_cleanup_command trong receipt/admission hoặc hằng MANUAL_CLEANUP của tool để trả CPU min0, rồi kiểm app/container list. Không stop/cancel input/container hoặc sửa grant. Không báo quiescent nếu chưa xác nhận; min có thể còn1 và CPU tiếp tục tính phí khi cleanup thất bại.

## 3. Báo rồi dừng

Báo result/failure/cleanup, wall time, app/version/function/containerID, matched/mismatched file count và hash record SHA, stats trước/trong/sau, min0 restore/quiescence. Nếu tool failure, không sửa code/pin/namespace hoặc retry thêm. Nếu PASS phải là `ATTESTED_OLD_DEPLOYMENT_MOUNTED_SOURCE_ONLY_NOT_RECONCILED`; vẫn chưa cấp quyền resend/recovery. Giữ oldunknown/reserve/caches/allowances nguyên; gửi evidence về Codex.
