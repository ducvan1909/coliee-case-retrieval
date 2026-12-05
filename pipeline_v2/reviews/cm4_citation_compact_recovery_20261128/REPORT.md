# Khôi phục compact canary: lỗi deploy import mode — 28/11/2026

**Canary chưa kiểm được compact JSON.** Theo log AG, deploymentv2 startup crash-loop trước modal.enter vì `ModuleNotFoundError: No module named 'app'`. cache/cjson1 có admission/callID nhưng chưa raw/result; usage chưa biết. Lệnh file-path trong AG_RUN trước do Codex chuẩn bị là sai với layout image hiện hành; đây là lỗi hướng dẫn deploy, không phải lỗi suy luận model hoặc bằng chứng thiếu outputcap.

## Đã kiểm trực tiếp

Image chỉ add_local_file app.py vào `/root/pipeline_v2/deployments/modal_qwen36_27b/app.py`, workdir/root và include_sourceFalse. Modal1.5.3 CLI file-mode dùng basenameapp làm module_name; modulemode import tên package. Local SDKsource `modal/cli/import_refs.py` và `modal deploy --help` xác nhận khác biệt này. [Modal CLI docs](https://modal.com/docs/cli/latest/deploy) cũng phân biệt file và module mode.

Repo đã ghi ca tương tự và lệnh đúng tại [MODAL_ACCOUNT_20261120.md](../cm4_survey_focus_fix_v1/MODAL_ACCOUNT_20261120.md). Lần này đã đối chiếu lại, không dựa vào timestamp/pinfunction giữ nguyên để coi deploy hợp lệ.

`test_packaging.py` sao chép **actual app.py** vào TEMP đúng layout chỉ có packagefile; dùng fakeModaldecorators và chặn socket, không gọi load/model. Importapp thất bại, importqualifiedpackage thành công/Qwen.__module__ đúng. Test thứ2 kiểm lệnh deploy đang dùng trong AG_RUN phải có -m. **2/2PASS**; [log](packaging_test.log). Đây là localpackagingproof, chưa redeploy/containerproof.

Lệnh đúng:

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_qwen36_27b.app
```

Không sửa app.py hoặc originalcompactprobe.py vì cjson1plan đã pin các hashes đó; apphash vẫnf75ce64a...b887e, policy/model/image/prompt/schema/cap giữ. AG_RUN cũ được đánh dấu superseded, không rewrite historicalreceipts.

## Call cũ và accounting

Call `fc-01M8H3KVPRSZEG12P8R2K9T0R9`, request `4fe66a685fa0a01369ab6d2e8a50d50430cf0896fc5d1b9bb515f5d126e9f201`. `audit_pending.py` kiểm plan/admission/submissionseals, literalpayload/spec/source/app/scriptpins; log từ attachment cósourcehash lưu trong [pending_audit.json](pending_audit.json). cjson1không bị sửa bởi Codex; historicalp3c3/t68p1/c3c1hashes giữ.

Knownhistory trước canary:138controller+2embed+1rank,772711input/28609output. cjson1 có thêm1submission/reservation, nhưng providerinput/output/latency là **null/unknown**. Không suy ra0 từ lỗi trướcenter, khôngreleasebudget vì không cócontainer sống. Giữ reservation6717input/1024output và1controller slot;61controller slots còn trước replacement,60sau slotmới. Deployment/startupresource usage cũng chưa định lượng, không gọi crash-loop là tiết kiệm.

Không đổi waitpolicy thành fixedtimeout. Pending vì GPUcapacity vẫn chờ cùng call theo yêu cầu hiện hành. Trường hợp này có lỗi import lặp xác định, nên hướng khôi phục cho AG được giới hạn đúngcall trên; không tự cancel toànapp/containers hoặc dùng elapsedtime làm căn cứ.

## Quy trình khôi phục đã chuẩn bị

`recover.py cancel` xác minh immutableparentbindings/callID trướcRPC, ghi cancel_requested trước khi gọi FunctionCall.from_id(callID).cancel(terminate_containersFalse), lưuAPIack/error ở **cache/cjson1-recovery**. Không sửa parentlock/admission/result, không spawn/newgenerate, không claimcancelterminal hoặcusage0 từAPIack. Repeatedcancelguard bằng outputnamespaceexclusive. `observe` chỉ get(timeout0) cùngcall và lưu raw/knowncost nếu nhận được; TimeoutErrorpending/genericexceptionunknown, không tự gọi cancelled.

AG phải xác nhận task-194 và đúngclientprocess đã dừng trước replacement. `--client-stopped` là attestation thủ công, không phải processproof do script tự tạo. Newprobe chỉprepare khi cancelAPIack đúngcall và attestation có mặt; pin fullparent/recoveryinventory sau khiclientdừng để phát hiện lateupdates. NếucancelRPCkhôngack hoặc không xác địnhclient đãdừng, dừngkhôngredeploy/newgenerate. APIack vẫn không thay thế terminalmodelreceipt.

`probe.py` mới trong folder này là bảnreplacement với namespacecache/cjson2 và policy/runtime/rawcaptureguards giữ nguyên. Cần pin functionhydrate sau **module-mode deploy**, sourcehash/policy/effectiveengine/xgrammarversion vẫn được check trongresponse.1callbudget61→60, retry0, khôngsurvey/retrieval/candidatecommit. Không sửa/đổiVERSION trên oldsealedprobe.

## Phạm vi hoàn tất và giới hạn

Đã sửa activeAGdeploycommand, có packagingregression, helper cancel/observe và replacementprobe riêng. **2packaging +5recovery +14replacementprobe testsPASS**. Main chạy lại5recoverytests(0,492s), haifocusedprobecases trong14case và packaging; không cộng focused checks thành số case mới. Implementer finalreplacement suite14/14PASS82,902s. Kiểm localfake chỉ chứng minh quy trình/guard/accounting, không thực hiệncancel/get/deploy/inference và chưa chứng minh remoteimport hoặc compactgeneration thành công. Tests/validation cuối được lưu riêng, không claim reviewerđộc lập khi agentreviewer đanghếtquota.

[AG_RUN.md](AG_RUN.md) là quy trình hiện hành: exact-callcancel/APIack → stopoldclient → localpackagingcheck → moduledeploy → hydratepin → preparefreshcjson2 → onecanary. CanaryPASSthìAGbáolạitrướckhipreparepipelinefork mới; P3wholecase vẫn chưacomplete và P2riskacceptedgiữ.
