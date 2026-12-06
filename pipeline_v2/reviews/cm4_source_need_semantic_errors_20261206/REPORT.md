# Thử semantic decision errors trên query case021095

User yêu cầu các trường hợp mà model đã chọn sai search_needed/no_search_needed theo ngữ nghĩa. Đã tìm được audit lịch sử có selectedsource/requestedargs/reason và đối chiếu bytes/hash nguồn thật. Gói mới chỉprepare/localcheck; AG chạy inference và chấm.

## Sáu lỗi nguồn được chọn

| Focal | Lỗi lịch sử | Đánh giá source |
|---|---|---|
| FN1 — T096,36035..36119 | no_search/facts: câu hỏi relevance bị gọi factualquestion | Tiêu chí2củathree-partCotelegaltest. |
| FN2 — T096,36119..36292 | no_search/facts: seriousprejudice bị gọi factualquestion | Tiêu chí3của cùngtest, córeporter124FTR251. |
| FN3 — T101,37126..37285 | no_search/facts: proceduralcriteria được gọi khônglegalproposition | EliLillycriteria b/c, cầngiữvớicriteriaa/rootneed. |
| FP1 — T137,45890..45949 | search: 'This issue is determinative...' được gánruleLemieux | Ownconclusion củaquerycase, citationrule nằm ởcâukhác. |
| FP2 — T136,45949..46128 | search: affidavit khônggiảithíchmissinginformation | Ownapplication/factualfinding, khôngđộclập nguồnLemieux. |
| FP3 — T135,46128..46237 | search: admittingaffidavit gâyprejudice choRespondent | Ápdụngtestvàovụnày, khôngcâutríchrule củaauthorityphíasau. |

FNđúngkhôngnhấtthiết mởquerymới mỗicriterion: giữđủtesttrongneed/group làkỳvọng, khôngépnhãnsearchperfragment. FPđúngchỉphạmvitừngcâu, khôngkếtluậncảparagraph99khôngcósource need. Signal_ref/interface lịch sửcũngảnhhưởngFP1, khôngquytoànbộmodelalone.

## Thiết kế

6focalspans×2visibilityconditions=12packets, mỗipacket baseline/treatment=24requests. FN: residualhistoricalwindow vàfulllegalunit cólead-in. FP: historical1024bytewindow cócâucitation vàfocalonly. Trongmỗipairpolicy, context/selectors/native schema giốngnhau; chỉguidancekhác. GiữQwen3.8 model/caps/currentruntimepins,0retry/embed/rerank/deploy.

Có auditdecisions nhưng originalsessioncache khôngcònlocal, nên **khôngreplayexacthistoricalrequest**. Metadatalịchsửgiữtokenizerqwen36; cácspanđólàlỗitrace cũ, chưachứngminhQwen3.8hiệntạicònsai. BaselineQwen3.8cầnkiểm trước; baselineđúng thìghi khôngtáihiện, khôngclaimpolicy mới cải thiện.12packets chỉ6focals/3paragraphgroups, tươngquan, khôngindependentsamples.

Reusecodeopt-in vànativefixtuređãkiểm trong cm4_source_need_decision, khôngsửaproduction/policyhayschema đểthíchnghinhãn. Modelkhôngnhậnreference/category/historicalreason/expecteddecision. Visiblewindows/focaltext/hash/offsets phảiexact. Alternativeactions khôngexecuted, stage2NOT_READY. KhôngbậtBM25/densequerycasecontextretrieval.

## Kiểm và phạm viAG

prepareactual24requestsPASS,giữsourcehash021095a2d761...; nativeformatter/capskhôngcắtđoạnđểfit. COST_BUDGETghi24controller/1inspect,136724input/24576outputtoken allowance,0retry/helpers/stage2. CPUdecoder evidence đượcbindnewplan; localsource/labelvisibilityreview độc lập kiểmtrướcREADY. XemVALIDATION/DECODER_AUDIT/READY kếtquảcuối, khôngsuyschemaPASSthànhngữnghĩaPASS.

AG thực hiện theoAG_RUN và chấm theoAG_PROMPT,kiểmowner/runtimepins,trảrawreceipts/nativeeffective vàbảngsource-groundedreview. Chi phíinvalid/unknowngiữ, GPUbill/moneyunknownkhôngghi0. Codex khôngModalRPC/inference tronglượtprepare.
