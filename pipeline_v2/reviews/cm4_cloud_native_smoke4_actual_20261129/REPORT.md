# Native smoke4 thực tế đã đạt — 29/11/2026

**Chốt integration smoke4 đạt theo saved receipt và báo cáo AG.** CPUcall `fc-01M8KTP75ZAS3FPHCG8SQH2TGE`, samecloudrun `cpu-mount-20261129-201223`, bundle `188d41bd41447fa4647d689a`. `partial/error=null` là dừng đúng scope4, không phải wholecase complete. [Audit local](audit.json), [script](audit.py). Không sửa production hoặc gọi remote/model trong lượt audit này.

## Đã xác minh độc lập ở artifact local

- Scope plan/admission/submission/result/configupload khớp:4controllermax,0embed/rank/materialization, khôngretry/freshrestart; CPUcall và bundle/run/configSHA đúng.
- **4request/4action mới**, **14.993input/269output**, provider-reported generate walltime **47.509,594ms**. Counter224/219 trừ prefix220/215 khớp delta chính xác; unknowncontrollerreceipts/tokens/latency mới0. Unknowntooltime1 là lượt parent cũ, không chuyển thành zero.
- Một cache lookup thành công: **1consumed/3ready/16missing/1blocked**, không helperphysicalrequest/token mới. Newtoolcounter+1, elapsedtool delta**41,357ms**; receipt cho thấy truy xuất cache không gọi embedding/reranker.
- Campaignknownfloor **1.637.426input/41.605output** = prior1.622.433/41.336 +14.993/269, không cộng lạiprefix. Campaigntotal vẫnnull vì hai unknown lịch sử; dee22/reserve69 không bị gửi lại. Prediction vẫn`004268.txt`, chưa suy ra chất lượngselect.
- Hash112gw3files và parent originaleventsDB khớp previouslocalproof; mọi productioncodeSHA còn đúngbundle đãdeploy. Snapshot data-key referencehit cùng5,05GBhash/sourcebundle đãpreflight.
- Native result `safe_to_resume=false`, `whole_case_complete=false`, `fresh_case_restart=false`; không tự coi cleanpause là được submit lại.

## AG đã kiểm remote nhưng raw file chưa nằm trong shared workspace

AG báo4rawcontrollerreceipts/finish_reasonstop,4effectattempt-submission-raw-returned đủ,0unresolvedeffects, checkpointgen20 với887events. Bốn action: search cache → open004268 → conclude004268unresolved cho query mới → open028827. Bản ghi mới là1unresolved/not_select; kết luận cũ của004268 thuộcneedkhác vẫngiữ, không phải retraction tự động. Totalcitationdecisions69→70, querygroups8→9, unresolved61→62. Cloudprefix/sourcehash/unknown871 đượcAGđốisoát.

AG báoglobalownerempty/tasks0/container0; nativegrantparent6d9093... vẫngiữrun/configmanifest, khôngpop. Các data này cùngrawchildDB/effects/trace/checkpointmanifest chưa có trong `cache/cm4-cloud-native-smoke4-20261129` (local chỉ7JSON dispatch/result). Vì vậy auditCodex không claim đã tự đọc887rows hoặc hash4provider_result từdisk; báo cáo AG là nguồn cho chi tiết đó. Muốn migration/resume phải lấy và kiểmcheckpoint thực, không chỉ dựa narrative.

## Timing và cách đọc

AG client collect**558,318s (~9phút18giây)**. Savedcontrollerusage transportdelta**261,776s**; providerreportedgeneratewalltime**47,510s**. TraceAGremote_wait**261,103s** dùngtimerbiênkhác, không trộn chúng thànhhaiđoạn rời.

AG report modelstartup165,784s ởcall1, compile4vòng18,970s, receiptpersistence18,071s, action0,574s, guard/transitions~0,11s, startup/prefixreplay48,840s vàscopeclose5,688s. CPUextract/verify/Qdrant/nativeinit trướctrace còn~191,6s theo log xấp xỉ. Các con số này lồng nhau và một số dùngtimestamp khác; không cộng tất cả thànhmộttổng hay gọi làbillingCPU/GPU.

Hai diễn giải cần chỉnh so với báo cáo AG:

1. `latency_seconds` trong deployment đo Pythonwalltime của `generate`, gồm SamplingParams/structuredgeneration/hostoverhead/vLLM; **không phải GPU kernel time thuần**. Không có CUDAevents/utilization nên chưa đoGPUbusy/idle chính xác.
2. `controller_remote_wait` bọc transport; `FunctionProxy.spawn` và `CallProxy.get` nằm bên trong và đồng bộcheckpoint trướceffect, saucallID, sauraw. Vì vậy phép trừ remote_wait−startup−generate còn cảcheckpoint/serialization/RPC/queue, **không tách được queueGPU** hoặc networkoverhead riêng từ47,81s residual.

Kết quả cho thấy cache consumer và steady-state host path đã làm việc, không cònguard3giờ trong4vòngnày theoAGtrace. Tuy nhiên smoke ngắn bịsetupCPU/modelcoldstartchi phối; chưa đo throughput16query/reranker/embedding, billing hoặc wholecasecitation/F1. Không cần giữGPUấm vôhạn hay tuyênbốđạttốiưuGPU chỉ vì smokePASS.

## Bước tiếp

Không lặp smoke4 hoặc submit lạinamespace. Hạ tầngcómodel/cache/checkpoint đãqua kiểm integration; bước kế để chạyđầyđủ là **triểnkhai continuation từ checkpointcloudseq887**, giữbốnrequest/cost đãcharge vànativegrant, rồi bật boundedmaterialization cho16missingneeds trong allowancecũ.

Đây chưa phải chỉ đổiflag4: hiệnworkerrefuseexistingnativejob, runtimeflags/logs vàcachednative-result chặnrelaunch, Checkpoints binding khóa bundlehash, nativegrant khóa parent/run/config. Nângcode/đổiinvocation cần migration có audit/prefix/hash/receipt/unknownbudgetproof, khôngpopgrant/xóanative-result/freshrestart hoặc lấylạiparent870 làm mất4lượt mới.

Smoke đã dùng4slot, remainingcontroller **1.105request/1.105action**, embedding23, reranker24; remaininginputcontroller9.789.679, total11.010.994 theooriginalceilings224/219usage. Đây là số dẫn xuất để triểnkhai tiếp, khônggrantmới. Modelreasoningrisk accepted giữ, không thêmsemanticrepair/judge hoặc goldpayload.
