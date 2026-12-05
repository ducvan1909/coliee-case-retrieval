# Full run bị CPU preemption sau khi đã chạy thật — 30/11/2026

Lần này **migration/cache/full helper đã chạy được**, không còn lỗi requestmanifest. TheoAGsystemlogs, Modalthu hồi CPUcontainer đầu ở02:04:58+07:00 sau~87phút vàtựrestartcùnginput. Containerthaythếbịglobalownerchặn, nênkhôngchạytrùng/khôngtínhtiềnwave16lầnhai. CPUcall `fc-01M8M648MMYK2SQ1VFP47NGWF1` trảRuntimeError từreplacementowner guard; collection failurekhôngphảibằngchứngkhôngcómodelwork.

Savedlocaladmission/config/submission/collectfailure đãđốisoát. Rawgen20nayđãcólocaltừAGsourceproof: Codexre-run `inspect_restored` trên887events/raw4/effects4/sessionmanifest4 **PASS**,dbSHA90e4a23d.../prefix8a1515bd... đúng,56diagnosticfileshashkhớp. Rawgen377/latestDB/blobs/logs vẫnchỉAGđãkiểm,chưaởsharedworkspace;[audit](audit.json) phâncấpchứngcứ. Khôngsửaproduction/owner/grant hoặcgọiremote tronglượtaudit.

## Đạt được trước khi ngắt — số liệu gen377 theoAG

- **16embedding +16rerank hoànthành**,0invalid/unknownhelper;16cacheitemmaterialized,semantic_mutations0. Embedding1497input;rank321.803rawinput/468.737padded/8.372.224reserved;output0.
- **75controllerrequests thànhcông và75actions**,334.817input/6197output;generateproviderwall793,847s,khônggọiGPUkerneltimethuần. Requestmới76/tổng300 bịngắt lúcchờ15,351s,cócallID nhưngchưa córawproviderresult.
- Decisions70→100: thêm27unresolved/3cites_other;prediction004268.txtgiữ,pending_selection. Khônggold/F1/semanticacceptance. Khôngcoiunknown/thiếuevidence lànegativegold.
- Modeltiêuthụnốt3cachegw3 cũ (tổng4/4);**0/16cache mớiđượcmodeldùng** trướcngắt. Đây làpaidmaterializedpending,khôngphảidữliệumất hoặcđãassessed,khôngtựkếtluậnlãngphí. Resumephảigiữbindings/receipts/journalđểdùngchứkhôngtínhlại.
- Sourceprefix887exactđượcAGđốisoát;gen377seal `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0`,1492file,seq1190. `stage_failed/KeyboardInterrupt` vàcontroller_unknown/failureevents đãdurable;khôngxóafinalfailuređểlàmsạchlịchsử.

## Timing

Wave2284,163s (~38phút):embedding+lexical1709,407s,denseCPU32,112s,rank542,573s. Embeddingproviderreported1,223s/rank22,663s cộngtheoRPCkhôngphảithờigianGPUbusyđãinstrument. AGlogcho thấycapacityL4wait/coldstart/khởi tạochi phốiphầnchờđầuwave;khôngsuyra1604sđềuqueuehoặcgánsumoverlap25.830,820s thànhwall/billing.

Controller76compile442,439s;75remotewaitcompleted1720,143s +15,351sinflight;75action11,878s. Clientcollect5261,836s (~87m42s). Nhữngspanlồngnhau/kháctimestamp,khôngcộngbừa. `remote_wait` gồmprovidercheckpoint/RPC/serialization/chờ,`generate` làPythonwall,không đoGPUutilization. Startup/realpoolsettings/runtimeoverrides/costCPU/RAM vẫn cần telemetry;billing/peakRAMunknown.

Pipeline tínhđược16queries trêncloud;densekhôngphảibottleneckchờL4. Chưa chứngminhtoànrunspeed/100%GPUbusy,cầnđoqueue/chckpoint/lifecyclekhôngbỏquaCPUcostcáclầnfail.

## Ngân sách và unknown

Derived từ sốAGbáo,caps1329request/1324action/input10.827.749/total12.076.464 giữ. Gen377usage300request/294action,charged1.379.288input/34.621output (đãgồmdựphòngunknown6401/1024): còn **1029request,1030action,input9.448.461,total10.662.555**. Khôngphải1105nhưlúcđầu;không cấp lạiallowance.

Helpercòn **7embedding/259.863input**, **8rank/66.469.888reserved**. Campaignknownfloor **2.295.543input/47.802output** =1.637.426/41.605 +334.817/6197 +1497 +321.803. Chargedslotcontroller371,embed30,rank28. Đây làknownfloor,khônggồmcostthựcchưabiếtcủaunknowncontroller300/cjson1 vàembeddingdee22reserve69. Khôngcộngreserve6401/1024thànhreportedusage.

LastGPUcall **fc-01M8MB3VT4B96TA1X6JNY0T9SQ**/requestca87bd95...cóthểđãhoànthành trênGPU dùCPUgetbịngắt. Phảilấyresulttừđúngcallđó,nếustop/usage/model/schema/promptbindđủmớiđốisoátrecoveryaction. Khôngtạogenerationthaythếvìchưathấyresult. Nếuexpired/length/error,giữraw/unknown/chiphítheođúngreceipt;khôngépaction.

## Việc tiếp theo đã chuẩn bị

[AG_RUN read-only](AG_RUN.md) và `collect_evidence.py`: getexistingGPUcall→lưurawchưađispatch;exportlatest377/fullblobsto local với4downloadworkers/hashsize/seal. **0newinference/0CPUfunctionspawn/noownergrantmutation**. 4testsPASS/0,034s,fakeget/Volume: samecall/noresend,unknownkhôngzero,checkpointseal/blob/latestguard. Sourcefunctionkhôngcóspawn/remote/cancel/ownerpop;đãkiểmstatic.

Đây làevidencehandoff,khôngphảiresumeđãimplement. Khôngtựreleaseownergen377 hoặc dùnglạireleasehelperchoerrorsbeforeprovider. Lầnnàyđãcósuccessorgrant/providerwork/unknown300,phảikhácquytrìnhlỗimanifest/mountcũ. Bước sửa tiếp làpreemption-awarecontinuation/reconciliation cólineage,mang16newcache,journal,counterstíchlũy vàterminalevents;chưaquyếtđịnhcáchreplaykhi chưađọcgenuine377+lastGPUresult.

ActualModalpreemption/autorestartđượcAGsystemlogxácnhận,không phảioperatorresubmit. `retries=0` trongcode đãkhôngngănsựrestartnày trongrunthật;khôngcoidisableapplicationretrylàđãxửlýpreemption. Guardhiệnan toànvềtrùngcallnhưngchưacóautomaticlivenessrecovery. Khôngđổimodel/prompt/K/scaler/goldđểxửlývấnđềlifecycle.
