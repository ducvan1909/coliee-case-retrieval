# Chạy tiếp án từ gen88 — một successor, 30/11/2026

Source probe SDK3 đãPASS; không probe/tảibackup/cutover lại. Bước này **có inference thật**, tiếp tục query065831.txt từhistory cũ. Chỉ deployCPU mới, dùngGPU deployments hiện có, không đổi model/prompt/phases/chunk/reranker hoặc resetbudget.

## 1. Preflight local và profile

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_pre_effect_launch pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime pipeline_v2.experiments.cm4_modal_runtime.tests.test_checkpoint_diagnostics pipeline_v2.experiments.cm4_citation_p3.tests.test_controller_budget -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run inspect
```

Phảivanmmm400/main,0tasks/0containers,khôngoperator/worker khác. Khôngđổiprofile hoặc incredential. Không cóMODAL_TOKEN_ID/SECRET override;helperclientbácnếucó. Testsngắn39PASS; actualevent/proof/normalworker/firstadmit đãMain+reviewer kiểm offline,khôngcần chạy lạiđắt tiền. `inspect` kiểmcode/artifacthashđãprepare; namespace `cache/cm4-pre-effect-run-20261130` phải chưaadmission/submission/result/upload-admission nếuđây là lầnAGđầu. Nếuđãadmission thìchỉcollectsamecall,khôngsubmitlại;khôngxóa/resetnamespace.

Pins:

- Bundle `c80a9a091efc3d15d0c695c9`,SHA `c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6`.
- Target `cpu-pre-effect-20261130-01`,stage `continue-pre-effect`.
- Source gen88SHA `44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444`,run `cpu-account-vanmmm400-20261130-01`,statevolume đãcó.
- Source helper/history/caches khôngsửalabel;reserve2325/1024giữ,cjson1/dee22giữ.
- **Tối đa903controllerrequests mới**,cumulativecontrollercaps cũ giữ,helpercòn7embedding/8reranker. Khônghứa sốlượtthựcchạy hoặc tốcđộ/chi phí trước kếtquả.

## 2. Deploy chỉCPU và upload gói nhỏ

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run upload
```

KhôngdeployGPUapps. TargetCPUfunction phải giữ `fu-jFvyrwfnzo3v2gMypEmJzj`;submit/servicehydratekiểm. Controller/embedding/reranker IDs theo targetvanmmm400 cũ,servicevalidatesource/model/config. Lỗi deploy dừng,khônggọi upload/submit.

Upload đúng **29file/44.532.780byte**,gồmmetadata/overlay573.440byte+24evidencefiles+launchconfig. **Khônguploadtar12,4GB/snapshot5GB/sourcebackup1,15GB**. Archive táidùng `/inputs/bundles/5ac3a7ee7e9d0cf687f34730/bundle.tar`;sourcegen88restoretrực tiếpStateVolume;snapshotreuseexisting,noreingest. Giữupload-admission/resulttừngfile;partialreceiptchưarõthìdừng/inspect,khôngforceoverwrite. Nếuuploadđãcomplete,cùngtoolskipreceipthợplệ;khôngtựchọnnamespacekhácđểresetgrant.

## 3. Submit đúng một CPU call và collect cùng call

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run submit
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run collect
```

Submit kiểmglobalowner/per-gennewgrantabsent,oldaccountmigrationgrantkhớpvàCPUidle;admissionghi **trướcspawn**. Serviceclaimglobalowner+per-gen `native-pre-effect:<gen88sha>` mộtlần,giữgrantcũ. MissingcallID/unknownspawnthìdừngvàbáo;khôngsubmitlại. Collect pollsamecall khôngfixedhostdeadlineGPU; mấtlocalpoll thìchỉchạy lạicollect,khôngcancelprovider/copyrun để retry. Không tựđặtlocaltimeout rồiresend. Lỗi/unknown/invalid/partial terminal báođúng,khôngbiếnthànhcomplete hoặc tựtăngbudget.

Trước firstnewgeneration,workerimportevents2..1696,lưuabortevent1697vàcheckpoint;oldunknownreceipt/costreservekhôngđổi. Khôngdispatchactiontừunknown,nofakeproviderresponse,newrequestIDkhác/retry_ofNone. SourceDB/manifest/raw/cache lưuarchive;futurewaveschỉdùngremaininghelpercaps,khôngtínhtiềncachecũlạilần.

## 4. Báo cáo cuối

Báo CPUcallID/run/bundle,sourceimport/abortevent/grant,budget/exposure/caches vàstages/checkpoints. Phân biệtcumulative426requestbaselinevớinewcontrollerrequests/actions,tokens/latency/newhelpers/cachehits;reportedvschargedreserve/historicalunknowncost/campaignfloor. Báocảrunlỗi/partialvàchi phíkhoảngchưabiết. Xácnhậncheckpointfixtelemetry/diagnostics đượcdeploy; nếulỗicheckpoint lấydiagnostic phase/source/code nếuđượccheckpointbảotoàn,khôngretrymodel.

Giữprediction/modelreason riênggold;chưatựchạysemantic/gold/F1evaluator. `whole_case_complete=false` hoặc blockeddee22 cóthểchohonestpartial,khôngépcomplete/unreadpairsnegative. Cuốikiểmapp/containerlistvàownersread-only,khôngpop/resetgrant đểcho runlại. Khôngdừngjob đangchạytrừuser yêu cầu; nếubịngắtgiữadmission/reserve/checkpoint/callIDvàreportunknownusage.
