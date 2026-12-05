# Chạy tiếp án065831 từgen272 bằng checkpoint delta

Gói đã chuẩn bị và kiểm binding: bundle `5e2156f4de392ff75f5bec36`, manifest SHA `5e2156f4de392ff75f5bec36558ff349d806663dde8ed426b7f38bd8ec7b9eb1`, 206 code pins. Upload **11 file / 39.336.689 byte**, gồm overlay686.080byte và evidence. Chưa admission/upload/deploy bởi Codex. Không prepare lại.

CPU gate thực tế đã PASS (`fc-01M8PKZE7MFAWRYE7MCGDSXSKK`), không chạy gate/smoke nữa. Lần này **chạy solver/model thật để hoàn thành phần còn lại của cùng án**, kế thừa2053events/515requests/509actions. Không chạy lại89calls hoặc bắt đầu án mới. Budget còn814controller requests/815actions,7embedding/8reranker và5materializedcache chưaconsume; đây là trần, không phải số lượt phải chạy hết.

## 1. Kiểm trước chạy

Trong `G:\Git\coliee-case-retrieval`, chạy tuần tự:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_clean_boundary pipeline_v2.reviews.cm4_gen272_clean_20261130.test_run pipeline_v2.experiments.cm4_modal_runtime.tests.test_gen272_rehearsal pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_rehearsal pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_checkpoints pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_ipc pipeline_v2.experiments.cm4_modal_runtime.tests.test_image_graph -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_clean_20261130.run inspect
```

Yêu cầu profile/workspace/environment `vanmmm400/main`, không env token override/operator cạnh tranh, apps tasks0/containers rỗng. Không in token. Không prepare lại/đổi pin để ép inspectPASS; plan và code phải khớp. Không cần chạy lại testactualworker dài hoặc tải/audit backup2GB: actualbootstrap/compile/newadmit+restore đã kiểm local và receipts ởreviewvalidation. Nếu thư mụcplan có admission thì bỏsubmit, chỉđượccollectsamesavedcall.

Bản cuối: 43 kiểm tra nhanh PASS3,963s; một test dùng worker và dữ liệu thật PASS325,681s, mạng bị khóa. Test dài nhập2053events, kiểm5cache/costfloor, dựng payload và admissionID mới, rồi restore delta giữ đúng516requests/509actions và một abort cũ. Native spec validation chấp nhận cấu hình hợp lệ và bác tăngbudget/đổi model. Hai subagent chạm usage limit; Main tự hoàn tất nghiệm thu, chưa có independent final review cho branch mới.

## 2. Cập nhật deployment CPU và upload gói nhỏ

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_clean_20261130.run upload
```

Đây là cập nhật CPUapp hiện có để thêm đường nối solvergen272, không tạo lại hệ thống. Giữ endpoint `fu-jFvyrwfnzo3v2gMypEmJzj` và GPUapps/model/config hiện hành. Chỉ upload manifest/base/overlay/archive-reference +6evidencefiles +launch. Không upload tar12GB/snapshot5GB hoặc gen272; giữ dữ liệu đã upload, sourceStateVolume dùngread-only. KhôngdeployGPU/reingest/freshreset/tăngcaps/minGPU. Deploy/upload lỗi: giữreceipts, dừng báo, khôngforceoverwrite/namespacekhác.

## 3. Submit một successor rồi chờ cùng call tới terminal

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_clean_20261130.run submit
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_clean_20261130.run collect
```

Run mới `cpu-delta-gen272-20261130-01`, stage `continue-clean-boundary`, plan `cache/g272c/plan.json`. Đây là một CPUjob điều phối controller và các helper theo nhu cầu, không chia thêm smoke/canary/2arms. Giữ processcollect/poll đúngcall, không fixedhostdeadline hoặc timer tựcancel. Modal functiontimeout hiện86400s là cấu hình provider đang có, không mở rộng trong đợt này. Nếu cần dừng theo yêu cầungười dùng, báo request/action/effect cuối và unknowncost trước khi recovery; không auto-resend.

Server kiểm oldCPUcall/input TERMINATED, source latest272+seal/DB, cloudgatePASS và testedbackendpins. Nó claim key riêng `native-clean-boundary:9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11`, ghi nguyên oldglobalowner tronggrant rồi chuyển `global-cpu-owner` từoldrun sangsuccessor. **Đây là handover có kiểm, không phải xóa/reset grant.** Hai grant lịch sử và CPUgategrant giữ nguyên; newper-sourcegrant giữ trênmọioutcome. Unknown/failure giữ newglobalowner đểinspect; complete/partialclean mới release đúngownervaluecủajob. Không tự pop bất kỳkey nào bằngAG.

Restore source một lần, importevents2..2053, giữabort1697 đúngmộtlần và unknownreserve2325/1024. Tiếp tục từrequestmới cóIDmới; khôngreconcile giả/quyếtđịnh lại89calls/action2053. Dùng5cache cũ đúngbindings; helper mới chỉ khi cần, trongquota7/8. Không đổi model/prompt/phases hoặc thêmmodeljudge. Cómodel/helper/CPU/Volumebilling; báo cả lỗi/unknown/cost, không gọi dừngsớm làtiếtkiệm.

Nếu localadmission có mà submission thiếu/callIDkhôngrõ, hoặc serverclaim đãcó/owner/sourcechanged: giữeverything,dừngbáo; không submit lại. Nếu localcollectmấtkếtnối nhưng cósubmission: chạy lại **collect** cùngcall. Collectfailure hoặc resultunknown/failure: báo nguyên receipt vàdừng, không tự mởsuccessor khác. Không sử dụng plan c80/gen88 hoặc gateplan để chạy solver.

## 4. Khi terminal

Giữ `cache/g272c/{admission,submission,result}.json`, upload receipts, collectfailures nếu có. Báo status/stopreason/error, `whole_case_complete`, prediction, newcontroller count/token/providerlatency/transport, helpers/cacheusage, campaignknownfloor/unknownreserve/billingunknown. Tách chi phí mớivới lịch sử; không cộng lại376.952input/7.253output của89calls.

Nếu whole_case_complete=true vàkhôngpending/inflight/effectunknown, đây là mốc chạy xong để Codex lấy terminalartifact và đánhgiá gold precision/recall/F1 cùnglossfunnel và quyếtđịnh chọn/bác. Gold chỉ mở ởofflineevaluation sau seal, không đưa vào requestmodel. Nếu partial/blockedquarantine/budgetexhausted thì báo đúnglýdo, khônggọi làcomplete. Không chạy evaluator local cũ dànhcache/c3full trênruncloudmới; mappingterminaldelta/artifacts cầnđúngnamespace.

Không tải toànrun2GB hoặc toànchain mỗi lần poll. Chỉcollectcùngcall, metadata nhỏ/logtail khi chẩnđoán cần thiết; không cancel để lấyảnhchụp. Khi hoàn tất báo Modalidle/autoscaleCPU0 nếuquansátđược, không đổiGPUscaler hoặc grantđểépsạch.
