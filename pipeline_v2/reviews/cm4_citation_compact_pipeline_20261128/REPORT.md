# Pipeline continuation sau compact canary — 28/11/2026

Đã kiểm actualcanary cjson2:166output/stop/JSONschemaPASS, policyxgrammarTrue/version0.1.33/appsha khớp. Đã triển khai profile fork mới từ c3c1 sang **cache/c3c2**, giữ survey/retrieval/5decisions và kế thừa69requests/64actions. Codex chuẩn bị local, không thêm providercall/deploy. [AG_RUN.md](AG_RUN.md) hướng dẫn chạy một job pipeline bounded, không chạy thêm probe.

## Điểm khác so lần continuation trước

- Profile được giới hạn rõ c3c1knownlength69 +cjson2actualcompactcanary; oldprofilep3c3length68 vẫn hỗtrợ để kiểm regression, không cho fork tự động vô hạn. Parent cuối phải knownlength/error/noaction/noinflight và đầy đủ receipt/usage/helpers, không chấp nhận pending hoặc unknown native call.
- Kế thừa **cumulative_native_components/cost** của c3c1, không nhầm freshdelta của run đó làm baseline. Giữ hai errorreceipts68/69 và rawdiagnostic69; child chỉ không import trailingterminalstop, không sửa parentreceipt hoặc nhập canaryaction.
- 267seeded events với newrun_created/config mới, exacteventprefix và markers/helperhash guards như trước. Failedrawfolder cũ được copy/pin để relativeproof không mất. Source/hash/offsets/coverage/5decisions đều giữ.
- Worker pin same-instance remote.generate.hydrate theoactualcanary và kiểm exactpolicy từ từngresponse, raw được ghi trước check. Policy sai/thiếu bị bác cóknownusage; đúngpolicy nhưnglength vẫnbác. Phases, prompt/model/revision/vLLM/GPU/reranker/citationjudge giữ; noModeljudge mới.
- Childtreatmentsnapshot chỉ đổi **deploymentapp.py** so c3c1, đưa declaredclientdeploymentpolicy/codehash về đúng bản compact đã xác minh; engine.py bằng parentseamedengine, các evidence/host improvements giữ. Baseline maps giữ. Không reseal/mutate oldsnapshots.

## Budget và unknownhistory

Actualknownfloor sau canary:139controller cóusage,2embedding,1reranker;779428input/28775output/componentlatency3921391.614698ms. Cjson1có1submission/cancelAPIack nhưngusageunknown/terminalcancelunconfirmed; giữ1slot/reservedmax6717input/1024output riêng. Chargedcontroller140,khôngcoi139knownreceiptslàtoànbộchiến dịch.

| Component | Phần mới | Guardnative gồm import |
|---|---:|---:|
| Controller |60requests/60actions,510000input,61440output|129requests/124actions,874681input/950691total|
| Embedding |14requests/114688input|15requests/114785input|
| Reranker |7requests/19103744reservedinput|8requests/19660800reservedinput|

Globalnew81requests/19728432input/61440output. Cộng143chargedcomponent slots hiện có và81newmax bằng capgốc224; knownfloor+unknownadmittedreserve+newtokencaps nằm trong original21.491.872input/204.800output. Không release unknownslot, tăngcap hoặc hứa hoàn tất cả28searchneeds/4candidates trongbudgetcòn lại. Khi hếtcap ghi partial.

Outer components/cost là freshdelta; cumulative/inherited giữ riêng. Unknownexternal nằm trongcontinuation.external_accounting, không biến thành nativeaction hoặc nativeunknowncall giả; newworker usage có thểknown nhưng campaigncompletecost vẫnunknown. Validator kiểm cả phần knownfloor lẫn unknownreservation trong bounds.

## Kiểm đã thực thi

**89/89 unit tests PASS**, Main17,491s, [log](local_unit_tests.log). Trong đó11rawcapture/policytests và7continuationboundarytests, không cộng chúng lần hai. Tests kiểm cumulative-vsdelta, exactpolicy/canaryproof, unknownreservation, noresend/source/seed/helper/budget boundaries. Implementer chạy final89suite riêng16,358s.

Freshdisposable actualcheckpoint preflight:0freshcost/requests/embed/rank;69inheritedrequests,267events/5decisions/fullsurvey21403bytes/1query9candidates,firstcandidate047054/input6717. Latest realEngineconstructor +native live.run_loop +socketblockedfakeRPC carryingexpectedpolicy: đúng1newrequest/action→70/65,fresh6717input/30output/125ms,0newembed/rank. Importedprefix2..267giữ; defaultNoneguard bác priorerror/mutatedsame-IDunknown; reopenreadykhôngcall/events mới. Đây là local fakeRPCintegration, không actualchildgeneration hoặc semanticacceptance.

Reviewer advanced vẫn hếtquota; Main review/units/finalpreflight và implementer integration, không claim independentfinalPASS. [validation.json](validation.json) lưu strictfinalbinding/checkpoint/snapshotdiff/unknownreservation/ready, chỉ dùng trước first actualrun.

## Bàn giao

cache/c3c2 được prepare sau codefreeze; không preparelại, không dùng scripted integration trên namespace này. AG kiểm profile/deployedv3/pins/Qdrant và chạy `cli run --run-dir cache/c3c2 --limit 1`. Limit1 là một job, tối đa60newcontrollerrequests. Không redeploy hoặc run/recover oldterminal/probenamespaces.

Nếu outputlength/policymismatch/unknown tái diễn thì giữ raw/usage và dừng báo kết quả; không tự tăngcap/retry/fork tiếp. Canary chỉ chứng minh một actualresponse đạt, không mọifutureoutput; P2semanticriskaccepted giữ, P3wholecase/quality/F1 chưa chốt.
