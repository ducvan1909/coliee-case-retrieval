> AG execution after this local handoff failed on Linux relocation before provider dispatch. See [relocation fix and guarded retry](../cm4_relocation_20261203/REPORT.md). The original campaign/packages remain sealed evidence; do not resubmit them to apply new code.

# Hoàn thiện CM4 và bàn giao AG —03/12/2026

**Phần triển khai và chuẩn bị chạy của kế hoạch đã hoàn tất local.** Kết quả inference T1/T3 và nghiệm thu chất lượng phải được AG/user tạo bằng lệnh bàn giao; chưa có thì không claim retrieval/F1 tăng. Codex không deploy/upload/submit/inference trong lượt này.

## Phần đã đóng

- P1: exact acceptedreason+source, durableoriginalaction; recover missingrequested_args chỉ vào hostcopy. Presentrequested_args cùngreason nhưngsaiattribution/source/decision/paragraph cũng bịreject, khôngchỉ so mộtfieldreason. Context/ledger/model schema khôngđổi.
- P5: retiredoldfreshfactories; currentnativevalidator/directworkerchặnv1, privatehistoricalreconstructionkhônglàexecutionfactory. Canonicalfreshpathduy nhất profilev2 với surveypriority/multi-span/sentence,group3/windows2.
- P6: compute7modules,rawcapture,budgets,workerprimitives vàcheckpointtracking chuyểncanonicalruntime.4explicitentryroots+recursiveimportclosure thaybroadPythonglob;163activemodulescóT1/T3. Không activeimportđến6retiredpackages.
- Archiveexact trướcxóa41oldsourcefiles/312.735byte trong6retiredpackages. [23filegate](p6/deletion-results.json), [18filegate](p6/remaining-deletion-results.json). Bảo toàn oldsealedbase/bundles/paidreceipts/reports/source/index/gold. Explicitarchive reader hỗtrợoriginalrevisions,khôngglobalimportfallback hoặcautoexecution. Overlaycompatibilityfiles chỉgiữimmutablebaseinventory, khôngactiveconfig. Các source-only fixtures/tests và report lịch sử được giữ; muốn tái hiện code đã retire phải restore explicit vào checkout mới, không chạy historical tests bằng current active tree.
- P2/P3/P4: dualwaves/cache/accounting/native; source rerank,pool50,top10passages→casegroupinggiữ; stageidentityseal vàcheckpointregistry. P4a5duplicatepairsxong, khônggold/ID/runtimealias.
- P7: T1matchedretrieval+zero controller, T3freshreview, onecampaignoperator vàgoldofflineevaluators. Per-stagerecallcounts vàfinalselection/costphânbiệt. T1samepointwiseunionrankonce,rồiáp scoreschoownpool50/top10; khôngtăngtop-kcủa armnào.
- Allowance theo user: embedding46/522.720inputtokens; reranker24/149.684.224reservedtokens; controller1109/caps8500/1024/modelpinsgiữ. FreshRUN+oncegrantgiữ; T1diagnosticgrant riêng vìđây làphépđo đượcgiao,0controller.

## Kiểm thử

- Main42operator/runtime/closuretests:0failure/error,1historicalskip,11.343s. Nhóm32profile/dual/runtime/closuretests:PASS21.440s.
- P6postdelete36closure/dual/journal/deltatestsPASS; actualfreshworker/profile/fresh11testsPASS65.770s;13handofftestsPASS1skip6.105s (implementerreceipt).
- Reviewer: earlier12/12completiongatesPASS78.077s; finalT1/T3/closuregroup20/21PASS146.220s, phát hiện1lỗi thật đọcledgeridentity. Đãsửa đọc `run_created.config.identity` vàkiểmrawhash; affectedrestorationtestPASS1/1,14.031s. Khôngclaimmộtlượt21/21PASS. [Finalreviewreceipt](final-independent-receipt.json).
- Cácgategồm tamper/durableorigin/missingargs; oldfreshfactory/nativevalidator; embedding/rankspawn/raw/receipt, fusionbeforeprepare/afteridentity,cachepublish/wavecomplete/unknown; registryJSON/binding/SHA; archiveoriginal9gw3revisions; oldsealedcollect; T1single/dualpool/top10/sharedscores/onephysicalrank/reuse/quota/unknown;campaignsavedcall/unknown/dryrun;evaluationTPFPFN/costcomponents.
- Restorefixture dùng actualacceptedledger065831vàlegalspansgốc,khôngtựnghĩquyếtđịnh053591. Original053591T1restorefirstsurvey sẽ doAGđọcsealedrun vàverifyterminalreviewSHA, khôngdùngfixturethaykếtquảthật.

## Bàn giao

Campaign đã seal: `cache/cm4-completion/71f970457ee019a897087cb9.json`; [metadata](prepared-campaign.json). Cả T1/T3 dùng cùng bundle `3299d4a43edafd3712164507`, manifest SHA `3299d4a43edafd37121645077ee403df9622f71a633a09b59e504f6201a6d37d`. T1 package `8e32a2d7243a7acb2aa558a7-bd953c4dd5e8`; T3 `f997503851fa75a6dd2c284b-97637f2e8053`. Mỗi package5uploadfiles/~22.75MB, overlay3.409.920byte; remoteidenticalfilesreuse, basetar12.428.840.960byte không copy/uploadlại.

Tại root repo, **AG/user chạy một lệnh**:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/71f970457ee019a897087cb9.json
```

[Dry-run đã kiểm,0child/RPC](ag-dry-run.jsonl). Runbook: [CM4_AG_RUNBOOK](../../docs/CM4_AG_RUNBOOK.md). Lệnh tựpreflight/deployCPU/upload/onesubmit/collect/evaluate đúng thứtự T1→T3; chỉcollectnếucósavedcall, dừngnếuadmissionunknown. Không dùng gói allowance/consolidation cũ đểsubmitcode bảncuối.

Kết quả ở mỗi `<package>/execution/evaluation.json`; T3 còn có `terminal-review.json` được fetch theo sealedSHA. No execution/admission/submission directory đã được tạo bởiCodex; dry-run khôngchạylệnhremote.


## Những gì chỉ được biết sau AG

T1actual053591 từngkênh/union/pool/rerank/shortlistgoldcounts+realproviderusage/latency; T3finalselected/TPFPFN/pending+reason/refreview. Cómodelsemanticerrorsđãauditởoldrun; code/protocolPASSkhôngtựchữađượccáclỗinày. FreshT3surveykhácfrozenT1,khôngđượcgọiT3làmatchedretrievalablation. cầnquerychưadùngđiềuchỉnhtrướckếtluậntổngquát.

Remoteowner/call/idle vàLinuxModalstartup chưarefreshtronglocalcompletion. AGpreflightphảidừngnếuowner/grant/statekhôngkhớp; khôngcleartựđộng. Oldpaidruntime đượcgiữarchivebytes/collectcompat,khôngclaimđãrerunpaidcheckpointmodel.

## Gate cuối và READY

**PASS_EXACT_COMPLETION_PACKAGES_AND_ACTUAL_FRESH_WORKER**: hai package inspect/seals khớp,250code+compatibilitypins và163activemodules giữ hash,7protectedsealedfiles giữ. Actualfreshworker trên **cùng byte manifest của cả T1/T3** PASS,4526/8500tokens,67.138s,0provider/network; helperjournal thực46/522720embedding +24/149684224reranker,0controllerbaseline/0cacheimport. [Receipt](actual-package-preflight.json), [worker manifest proof](actual-worker-manifest.json), [READY](READY.json).

Initialprepare nguồn thay giữa chừng bị guardchặn,partialpackagegiữ; finalsourcefreeze đúngreviewdigest. [Prepareattempts](prepare-attempts.json). Mainkhôngrefreshremoteowner; lệnhbàn giao sẽlàbướctiếp theo củaAG,khôngphảimộtcallCodexđãsubmit.
