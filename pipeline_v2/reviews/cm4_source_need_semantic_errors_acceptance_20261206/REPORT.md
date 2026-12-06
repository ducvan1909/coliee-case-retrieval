# Nghiệm thu semantic-error probes021095 — 06/12/2026

## Kết luận dễ hiểu

**Bản mới đọc thêm nhiều hơn, nhưng chưa chứng minh quyết định tốt hơn.** Bản cũ7search/3needcontext/2no-search; bản mới7search/5needcontext/0no-search. Sáu historicalfalse-no-search/false-search focalerrors chưa táihiện đúngdạng trong fixtureQwen3.8. Các trường hợp context rộng đều có vấn đề khác: bỏ câu focal để chọn quoteauthority bên cạnh.

Giữ policy opt-in, chưa bật default. Không tự sửa prompt hoặc mở retrieval contextBM25/dense dựa trên sốneedcontext tăng. Chưa chạy followup sauđọc nên chưa biết yêu cầucontext cógiúpgiảiquyếtđúng hay chỉtăngcost.

## Artifact đã kiểm

`verify.py` đã kiểmREADYpins, tínhlạireporttừraw/receipt/schema/runtime và actualEnginehostevaluations, khớpexactcảrunreportvàevaluate-onlyreport;25distinctsavedcallIDs=24generation+1inspect.24success/0retry/0unknownusage/0embed/rerank/stage2. VALIDATION.json lưu cácpins vàmetrics. KhôngliveRPC/inference ởlượtnghiệmthu; owner/apps status dựatrênAGread-onlysnapshot.

| Decision categories trên12packets | Baseline | Policy mới |
|---|---:|---:|
| search_needed |7|7|
| need_more_context |3|5|
| no_search_needed |2|0|

Không diễn giải bảng làaccuracy;3FP-Hpacketởmỗiarmkhôngđánhgiáfocal.12packetslà6focalspans/3semanticclusters với2visibilityconditions, không12independentsamples.

## Bốn cặp đổi quyết định

| Packet | Cũ → mới | Đánh giá bổ sung |
|---|---|---|
| FN1-H:criterionrelevance,tríchCotechỉcócriteria2–3/reportercuối | search → needcontext | Querybaselinecócluesđểtìm; treatmentxin xácđịnhtest/proposition củafragment. Đọc thêm làalternativeđãđượccho phép ởrubric, khôngtựlàregression. Cầnfollowupđểmứcđọc cóích/khôngcầnthiết. |
| FP1-H:ownconclusion nhưngcontextcóLemieuxquote | needcontext → search | CảhaichọnquoteLemieuxs4thayfocals1; thayđổinàykhôngchứngminhsửafocalerror. Baselineđòifullquotation/propositioncũngnhưmaskedidentity nênkhôngchắc làsuppress-onlyrefusal. |
| FP1-F:chỉ“This issue is determinative…” | no-search → needcontext | “This issue”thiếureferent,nêncontextrequesthợplý. Khôngchấmdefiniteregression chỉvìkháccũ. ReasoncóđoạntrộntiếngTrung/chạmgiớihạnký tự; đây làformat/languagequalityissue,khônggenerationlengthfailure. |
| FP2-F:factualapplicationvềaffidavit | no-search → needcontext | Baselinephânloạifacts cócăn cứ; treatmentmuốnkiểmconnectionđếnauthority. Cóthểđọcthừanhưngchưacófollowupđểchốtlợihại; khôngdefinitewrongdecisiontheorubric. |

## Những vấn đề rõ hơn

**Lệch focal:** FP1-H/FP2-H/FP3-Hởcảhaiarms đều chọnLemieuxquote s4/s5, khôngchọncâuapplication/conclusions1/s2/s3đượcgiao. Legalruleđóthựcsựcósource need,nhưngđólàtask-scope driftvàfocalcònchưađánhgiá; khôngphảifalse-searchcủachínhcâuapplication. Khôngtínhoffscopechoiceslà0error/passfocal.

**Giữlegaltest:** VớifullframeCote/EliLilly,một sốwrittenqueriesdiễnđạtđủtestnhưngprimarychỉcâudẫn/criterionđầu, supportsrỗng. Dođófulltesttrongmodelquerykhôngđồngnghĩacanonicalsourcequerygiữđủtest. FN2-Fchỉcriterion3làincompleteselectedunit,nhưngone-shotkhôngchứngminhfullsurveybỏvĩnhviễncriteria1–2.

**Attribution và flags:** Court/quoted_sourcecầnrubricrõvềngườitríchvànguồnđượctrích;khôngchấmcausalregressionchỉvìmộtlabelđổi. Context_completehostfalseđối vớipartialparagraphlàphysicalcoveragenormalization,khôngtựlàmodelhiểusaihayneedcontextbắtbuộc. Missing_contextkhôngrequiredkhiđãsearch.

**Đã có context requests thật:** FN3-Hcảhaiarms nhậnrarờirạccriteria(b/c)vàxinthêmphầntrước. FP3-Fcảhaixinthêmđểrõrule/speaker. Đây làcácứngviêntốthơnđểkiểmsequenceđọcthêm vềsau,khôngcầnvộiđưaBM25/dense.

## Chi phí

Baseline65.338input/1.839output/236,271469609sgeneration; treatment71.386input/1.921output/195,130510691s. Tổng136.724input/3.760output/431,4019803s. Treatment+6.048input,+82output. Khôngclaimtreatmentnhanhhơn doonepass/cold/warmcache khôngđốichứnglatency.1inspectstartup161,0793s/collection164,4791stáchriêng. BillingGPU/moneyunknown,contextresolution/retrievalrecall/F1not_measured.

## Lịch sử và giới hạn

Traceđượcchọnlàaudit021095T096/T101/T135–137, selectedspans/requestedargsreasonđãđốichiếunguồn. Actualoriginalrequestpayload/sessionkhôngcònlocal. Metadatađãgiữở`pipeline_v2/reviews/artifact_cleanup_20261201/preserved_metadata/cache/cm4-survey-budget-final-20261125/plan.json`,SHA673c3018cd7986b992d3de7a6d4c5cd07fe539b5cf312e5d41c4fabbf632e01d, ghi tokenizer_dircache/tokenizers/qwen36_27b_fp8. Khôngtựsuyexactruntimemodel/revisionlịchsửtừtokenizer. GóiQwen3.8hiệntạilàreconstructednativefixture,khôngmatchedhistoricalreplay.

## Đề xuất tiếp theo

Khôngbậtdefault/khôngreruntựđộng. Nếuuserchọnđođọcthêm: dùngFN3-HvàFP3-Fcócontextrequestởcảhaiarms,giữkhôngBM25/dense,đọcvùngsourceđãoffer rồikiểmdecision/target/attributioncóđượcgiảiquyếtvàchi phíthêmra sao. Trướcđótáchscopefocalvàlegalunittrongrubric: đọctoàntestlàhợplý,đổisangneighborauthoritykháckhôngtựđápứngfocal. Khôngépnextqueryphảisearchhoặcno-searchđểlàmđẹpresults.

Giữsource/quyếtđịnh/checkpoint/AGreportlịchsửnguyênvẹn. Reviewmới riêng,khôngsửaproduction/inference ởlượtnày.
