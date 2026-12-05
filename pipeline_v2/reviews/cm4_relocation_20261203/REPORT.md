# T1 relocation failure —03/12/2026

AG báo oldcall `fc-01M8XJKDFC5MWYQFFX14Q09SMQ`, run `cpu-matched-053591-20261203-01`, bundle3299d4a43edafd3712164507 lỗi trướcprovider. Localcollectreceipt xác nhận ValueError; AGđãđọc remotefailure-diagnostics vàbáo0controller/embedding/reranker, no correctnesscheckpoint. Codex chưa đọcremote trongđợtfix; phải recheckbằngAGpreflight.

## Lỗi và sửa

Fresh compute tạo codekeys bằngrootruntimeLinux nhưng gọi legacyoriginprojectorWindowspath. Đây là lỗi codebàn giao, localgate cũ chạyroot==origin khôngbắtđược.

cache_bridge nay dùng `code_key_kind=repo-relative-posix-v1`; freshcodekeys relative vàverifier riêng kiểm exactsourceclosure, declaredmanifestpins vàactualbytes. Corpus/model/embedding/reranker/parentspec checks giữ. Legacyoriginprojector vẫnstrict; không nhận runtimepath tuỳý hoặcblessoldresults.

## Kiểm

Implementer4/4relocationPASS60.154s,9/9dualwavePASS0.732s; actualT1 Checkpoints65prepare+T3workerprepare ởcopiedrelocatedroot, socketsblocked, realfresh_compute khôngmock. Main38focusedoperator/profile/retrytests0fail/error2historicalskips18.893s. Retry6tests kiểmoldowner/grant/fenceunchanged, targetabsent, terminaltasks/failedgraphnochildren, noextraprovider/checkpointstate,0controllers/quotaunchanged, same-inputtakeover khôngthêmfence vàproofđổi sauclaimdừngkhôngclear.

Agenttesterđộclập đã kiểminitialtwo-rootbinding/foreignpathnegative nhưng chạmquota trướcfinalfreeze/fullretryreview. KhôngclaimindependentfinalPASS. Mainchạyfinalsealedpackageregressionthaythế; chưaactualLinux/containerverification hoặcsemanticquality.

## Retry cóđiềukiện, khôngreset

Newrun `cpu-matched-053591-retry-20261203-01`, fixedoncefence `matched-preexecution-retry-once:fc-01M8XJKDFC5MWYQFFX14Q09SMQ`. Retainoldglobalowner nonce b56816a4ce9b4083871efa5e235d6ac3 vàoldmatchedgrant. Khôngpop/deletegrant/state,khôngcollectoldcallđểresend.

Before/afterretryadmission, guardrecheck exactoldlaunch/configcanonicalbinding, alltakeovertasksterminal/cùngapp, oldcallFAILURE/nochildren, oldstate chỉexactfailurepath/noacknowledgedcheckpoint, T3freshgrantchưaadmitted vànewtargetabsent. Một thayđổi thìblock. Sameinputretryworkerrestartđòiidentity/tasksproof; completedretryphảicósavedresult. Chỉ khiT1retrycomplete mớireleaseđúngretainedowner rồiT3fresh.

Allowance mỗistagegiữ46embedding/522720inputtokens,24rank/149684224reservedtokens; T1controller0,T3controller1109, caps8500/1024. Oldgrantđượcgiữnhưbằngchứngattempt0provider,khôngresetcampaignhistory. CPUusageoldfailedrun vẫnunknown, khônggọi0inference là0chi phíCPU.

Campaign mới đãseal: `cache/cm4-completion/85841b920603b513edb7f58d.json`, cảretryT1/T3cùngbundle `acaddd3b2bd5a1c548d6b97a`. [Package metadata](prepared-campaign.json), [dry-run](ag-dry-run.jsonl).

AG chạy tại rootrepo:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/85841b920603b513edb7f58d.json
```

Lệnh đọc remoteproof→deployCPU→uploadoverlay→onesubmitretryT1→collect/evaluate→T3fresh khiT1complete. Khôngpopoldownertrướcretry,khôngdeleteoldgrant/state. Nếuproof/state/owner/tasks thayđổi thìdừng,báoexactgate; khôngđổiRUNhoặcfence đểvượt.
 Không dùng campaign71f970... cũ: nó sẽchỉcollectsavedfailedcall,khôngápcodefix. [Runbookhiện hành](../../docs/CM4_AG_RUNBOOK.md).

## READY

[READY.json](READY.json), [exactpackageproof](exact-package-proof.json): **PASS**,164activecodehashes và251active+compatcodepins giữ. Finalmanifest `acaddd3b2bd5a1c548d6b97a95f171d8bf55c933854e6a3ce37ca3a61149f375` làcùngmanifest của retryT1vàT3.4/4actualrelocatedT1/T3testsPASS55.915s,0provider/network; oldsealedpackage/admission/submission/failurereceipts7paths unchanged.

Mainextendedrun28tests banđầu27PASS+1fixtureerror: oldServiceRestartmockconfig thiếu runtime_profile. Đã thêm exactdescriptor vàofixture vàaffectedtestPASS1/1,0.348s; productionguardkhôngnới. [Validation](validation.json). Khôngclaimsingle28PASSinvocation. Retrygate6/6PASS, bao gồmsameinputtakeover vàproofdriftsauclaim.

Bảnfixđãreadyvềcode/localgate; **chưa chạy actualLinux/Modal**. AG phải dùng lệnhmớiởtrên; nếuoldowner/failure/tasks thayđổi,guarddừngvàgiữbằngchứng thay vìreset. CPUtime1738.73s/oldcollect từAGlog khôngtựlàGPUusage và oldcpuusage vẫnunknown.
