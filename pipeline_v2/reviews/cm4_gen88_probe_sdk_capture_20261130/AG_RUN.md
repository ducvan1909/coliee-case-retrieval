# Probe SDK capture, namespace sdk3 — 30/11/2026

Thay lệnh cli2 đã lỗi; giữ cả2namespacefailure cũ. Không redeploy checkpoint fix hoặc app trước probe; cần source mounted của deployment cũ. Không backup/download/cutover/upload18GB, function input/solver/model/GPU, old recovery hoặc sửa owner/grant/receipt/budget/Volume/Dict.

## 1. Kiểm offline trước CPUwarm

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_sdk_exec_streams pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_cpu_source_probe pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_container_exec_parser pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_audit -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen88_probe_sdk_capture_20261130.managed_loop_smoke
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
Test-Path cache/cm4-gen88-cpu-source-probe-20261130-sdk3
```

Tests41PASS; managed-loop smoke phải in `PASS_REAL_MODAL_MANAGED_LOOP_AND_PIPE_FAKE_ROUTER_ZERO_REMOTE_CALLS`. Smoke dùng fakeclient/router,không gọi mạng/readcredential. Nếu loop không xong trong15s, dừng đúng localsmoke process và báo, chưa warmCPU; không đổi code để bỏ kiểm. Tránh blocking parenttimeout vô hạn.

Phải vanmmm400/main,4apps0tasks/0containers, outputmớiFalse. Chỉ chạy khi operator xác nhận exclusive idle và CPU static scaler min0/max1/window2, không manual override/operator khác. Không in token/env values hoặc tự cancel/set lại để ép preflight.

## 2. Chạy một probe

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen88_state_audit_20261130.cpu_source_probe --confirm-idle-exclusive-default-scaler --output cache/cm4-gen88-cpu-source-probe-20261130-sdk3
```

Tool dùng SDKexec trực tiếp,không `modal container exec` để thu output. Pin manifestf1288b99...,197codefiles, CPUfunctionfu-jFvyrwfnzo3v2gMypEmJzj,appcoliee-cm4-full-runtime-v1;history phải trước06:48:33.330Z và khôngđổi;taskđúngapp/id/started;statsbacklog/runninginputs0.

Tạm minCPU1,hash-onlycommand,stdouts/stderrPIPE+wait;receiptghi trướcvalidation. Sauđótrảmin0/quiescence. **Có CPUcontainerstart/autoscalermutation/CPUbillingunknown;không gọi làread-onlytoànbộ.0functioninputs/model/GPUcalls.** Không tự thêm skip-hash/skip-validation hoặc retry khi stderr/error/nonzero/incomplete stream.

Nếu dừng dùng Ctrl+C để finally cleanup,tránh hardkill. Nếu cleanup khôngxácnhận hoặchardkill:giữreceipts,kiểmđúngprofile/main/functionID,dùngexactmanual_cleanup_command trongadmission/cleanup hoặc hằngMANUAL_CLEANUP củatool,trảCPUmin0rồikiểmapp/containerlist. Khôngstop/cancel input/container hoặcfreegrant. Báo rõnếumin0/quiescencechưaxácnhận,CPUcóthểtiếptụctínhphí.

## 3. Báo rồi dừng

Báo `hash-exec-receipt.json`: exit_code,phase,error_type,stream_complete/stream_errors,streams bytecounts/SHA,elapsed; báo sourceattestation filecountmatch/mismatch/hashrecordSHA nếuđạt;history/function/container/stats/min0/quiescence/walltime. Đọc bounded stdout/stderr local khi lỗi để phân biệt remote commandfailure với streamfailure;chỉ báo phần lỗi liên quan,không dump source/log/env/credential.

PASS phải có `ATTESTED_OLD_DEPLOYMENT_MOUNTED_SOURCE_ONLY_NOT_RECONCILED`,exec0/cả2streamscomplete/source197hashmatch/historyunchanged/min0+quiescence. Nếu failkhôngsửacode/retrythêm/namespacekhác;gửievidencevềCodex. Giữgen88/unknownreserve2325/1024,cjson1/dee22,remaining903/7/8,cache10ready/1blocked/grants. Chưachorecovery/resend/reconcile dùprobePASS.
