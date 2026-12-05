# Resume887 và full bounded run đã triển khai local — 30/11/2026

Theo user “triển khai đi/tiếp tục”, đã hoàn tất code, kiểm local và chuẩn bị lệnh AG chạy tiếp một án từ smokecheckpoint. Không lặp smoke, không freshrestart từ870, không tănggrant. [AG_RUN](AG_RUN.md), [validator](validate.py), [validation](validation.json). Đường dẫn module/run vẫn chứa20261129 vì khởi tạo trước nửađêm; overlay và localdispatchnamespace final dùng20261130.

## Thay đổi và cách giữ lịch sử

`resume.py` + `resume_service.py` bổ sung migration cóproof: sourceState latestgeneration phải20/hash thật/OLDbundlebinding; kiểmtoànbộblobs,size,seals; source887events, exactoriginal2–870 vàunknown871, bốnturnhoàn tất, rawcapture/effect/callID/prompt/schema/model/policy/output/usage liênkết nhau, source70decisions/62unresolved vàlastreceiptaccepted. Bấtkỳunknownpending/inflight/active/final/extraeffect/rawrequest/linkedM3attempt nào không khớp đều dừng trướcprovider.

SourceDB chưa có local thật. CLI `bind-source` choAGđọc metadata/seal/latest/native-resultblob trênVolume, khóaSHAthật tronglocalconfig; khôngspawn thêmCPU/GPU. Jobfullsauđó phục hồi/kiểm887/rawproof trướceffect ngay trongcùnginvocation, khôngđòihỏi thêmcanary. Template checkpointSHA đểnull cóchủý; authorizationcóprovider bịbác khiSHAthiếu.

Targetrun mới `cpu-full-20261129-01` importnguyênsourceevents2–887 vàoEngineconstructornew, giữcontext/receipts/coverage/decisions/counters/sourcehash/provenance;khôngthêmunknownclose hoặc tínhlại4calls. Sourcecheckpoint/run/receipts/grant không sửa. Sourcearchivedwork (cảpreviewDB/raw) nằmngoài targetcheckpointroots đểkhôngcopy/hash lạiDBnguồn mỗi lầnprovidercheckpoint. Proof/hashreference giữlineage trongtargetstate.

Oldnativegrantparent giữ; một atomic `native-successor:parent` khóa sourcecampaign vàođúngtargetrun/newmanifest/genhash. Sourcebịconsumedmộtlần; kểcảinvocationgiốnghệt cũng khôngđượcadmitlạimặcđịnh. KhôngTTL/pop/resetallowance. Khôngclaimexactly-oncespawn: crashsauRPCtrướccallID vẫnunknown vàphảidừng/đốisoát.

`native.py/runtime.py/worker.py/app.py` nối stage `resume-native`, spec `cm4-cloud-resume-v1`, gate migrationready hashkhớpmớiđượcchạy. Cumulativecontrollercaps1329/1324 giữ; baseline224/219,remaining1105/1105, input9.789.679,total11.010.994. Campaignknownfloor1.637.426in/41.605out vàchargedcontroller295 (291+4) mangsangrunmới;costdelta chỉtínhlượtnew. Helpersgiữ23/24vàallowancefilecũ;nguồnhelperphải0đểmigrationnàykhôngbỏreceipt/reservation.

Worker kiểminitialcache **3ready/16missing/1blocked**, compilepayloadadmitfalse trướchelpers/model, sauđótính16miss tạicleanboundary. Nativeacceptedactionmớipublish/consume,khôngmarkcacheđãsàngthànhevidencedelivered. Model/semanticphases/citationcontract/prompt/reranker/index/K khôngđổi;unknownAspan/dee22reserve69/cjson1 giữnguyên.

`cloud_wave.py/cache_bridge.py` thêm aggregateburstcapacity: kiểm tấtcảnewphysicalembeddingreservations trướcspawnđầutiên vàrankrequests/reservedtokens saumảngprepared trướcburst rank;existing/deduplicatedsamecall tínhmộtlần. Hếtcap dừngbudgetpartial rõ thayvìspawnhalfburst rồi mớibáocaperror. Allwaves dùngchungjournal23/24;failedcheckpoint latchkhông bịcatchperitem rồichạytiếp. Sourcecũ4gw3 khôngcharge lại.

## Kiểm đã chạy và giới hạn

Final Main: **73 modal-runtime tests:71PASS/2SKIP** trong120,275s; **12 retrieval/compute regression PASS**; **5 full dispatch tests PASS** trong0,863s. Tổng **88PASS/2SKIP,0fail**. HaiSKIP do Windows không cấpprivilegetạoactualsymlink;platformflag/descendantguardchạy. Firstregression+dispatch2initial là14PASS1,982s; sauđómởdispatchthành5vàchạyPASS,kếtquả cuốikhôngcộnglặptest.

Implementer8migrationtestsPASS (7/72,998s +settingsguard/0,091s). Tests lấy parent870 thật +**bốnturnsynthetic** đểkiểmmechanics887, exactimport/idempotency/cost/unknown/rawcrosslinks/modelwrongpins/budget/refusal. Khôngclaimđãkiểmrawcloud887thậtlocal. Testfixture cólỗimockmutablealias banđầuđãsửa, khôngphảiproductionevidence.

Testeradvancedreviewđộclậpthiếtkế+finalintegration,10focusedassertions và12finalfocusedtests/1,097sPASS: sourceCP20restore/hash/sourceunchanged/later21reject, sourceM3guard,successoruniqueness,oldgrantretained,1105scope,checkpointfault/noresend/globalcaps/wholeburst. Hai gap settings vàcontract/resultfloor đượcđóngtrướctestcuối. Reviewerkếtthúc sauđó vìappnetworkpermissionbịthu hồi; khôngdùngđó làmclaimremoteacceptance. Main chạyfulltestcuối trêncodefinal,0provider.

Syntax/bundlecode/overlay/sourcehistory/pinvalidatorPASS. Localplan chỉpreparedtemplate:0admission,0configremote,0upload/deploy/provider. Khôngsửaoldreports/oldbundles hoặcgold. Lượt này khôngđánhgiácitationsemantics/F1/chấtlượngmodel, khôngđoGPUutilization/cost/throughputfull16.

## Artifact và chi phí chuẩn bị

Finaloverlay `cache/cm4-modal-overlay-20261130-full-resume`, bundle **6fbbc6ddbbfff9e3bd23a2ff**, manifestSHA **6fbbc6ddbbfff9e3bd23a2ff5fb47849a59e650584176f1d6ad02e57a17250a4**. So với smokebundle chỉ8productionfiles đổi (trongvalidation). Overlay204.800B;payloadhai manifest+overlay19.512.690B+cùngarchive-reference231B. Dùngtaroriginal12.428.840.960B đãuploaddiskfix;khôngcopy/repack/hashlại12GBlocal,dữliệuhashkếthừa/cloudextractphảiverifyfull. Data key giữ9de317.../snapshot5,05GBreuse.

Localprepareoverlay178,664s làCPUinventory/packing metadata, khôngphảiinference/GPUlatency. Migration hiện kiểmđọclại/replaynguồn ởnhiềuboundary choindependentprocessproof; startupCPU cóthểtốnphúttrướcprovider. KhôngđượccoikhoảngnàylàGPUtime,khônghứaspeeduptrướcsốđolive.

MỗihelperRPC vẫncheckpointtrước/sau submissionvàraw; 16queryburst khôngđồngnghĩaGPU100%busy. Thời giancommit/poolscale-down/queue/coldstart vẫnphảibáoAG;khôngtựtăngmincontainers/đổiscalerhoặcgiữmodelwarmvôhạn. Existingprofile/pinsgiữđúngphạmviuser.

## Trạng thái sẵn sàng

AG_RUN gồm read-only profile/state/localvalidate → **bind-source đọccheckpointthật** →CPUdeploy/update nhỏ→submitmộtrunfull→collectsamecall. Sourcegategenuinebấtkỳlỗinào chặninference,khôngrewind/freshrestart. Không thêmngân sách; khôngautoretry/resumejobadmitted,khôngxóasuccessorgrant.

Jobchạyđếnengine/budgetterminal hoặc lỗi. Unknownnguồnvẫnunresolved nênkếthúccôngviệcđộclậpcóthểpartialexternalunknown,khôngkhẳngđịnhwholecasecomplete. Mọirunlỗi/prefetchpaid-unused/revisioninvalidations vẫncharge/report. ActualLinuxmigration+materializationfull **chưa chạy**, cầnreceiptAG; đây làcode/localhandoffđãhoànthành.
