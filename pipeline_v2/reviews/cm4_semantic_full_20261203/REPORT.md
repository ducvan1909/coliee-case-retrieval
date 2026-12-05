# Kiểm tra ngữ nghĩa toàn luồng run053591

Ngày03/12/2026. Phạm vi là toàn run `cpu-fresh-053591-20261201-01`, không phải toàn bộ benchmark7708án. Đọc toàn A,4gold,15query,150shortlist passages,145accepted decisions và identity/rule refs; verify286/286source refs. Hai reviewer độc lập phụ trách source/queries và decisions; Main đối chiếu retrieval/rerank, đọc150passages, kiểm duplicate candidates và tổng hợp. Đây là đánh giá nguồn của reviewer, không phải lượt judge/model mới hoặc sửa gold.0inference/deploy/submit/remote writes. Chỉ thêm script/artifact trong thư mục review này.

Hậu kiểm code: prompts/citation_contract/passage_review/dual_search/reranker_protocol khớp codepin run. `source_gate.py` hiện trong checkout khác codepin (thêm protected segmentation/batch guards); đã lấy nguyên bản từ base bundle vào `source_gate_original.py`, SHA `944ff49c1616a2e8f42194e52e9823173da078d76a8ba2792e9a891ca5528d98` khớp run. Kết luận fragmentation dựa actual savedqueries và nguồn, không áp tình trạng historicalrun mặc định cho checkout hiện hành. Recipe querytext không bị thay ở diff này. Không sửa source_gate production trong audit.

## Kết luận chính

Hạn chế xuyên suốt là **không giữ ổn định đối tượng/tầng viện dẫn và proposition pháp lý**, từ query tới ranking và quyết định cuối. Retrieval tìm được nhiều câu đúng chủ đề hoặc đúng nguyên văn nhưng điều đó chưa xác định được authority đang được A viện dẫn. Có lỗi quyết định dù refs đã chứa attribution và header đủ phân biệt; vì vậy chỉ tăng context hoặc nhắc lại prompt không phải fix đã được chứng minh.

Không đủ evidence tách nguyên nhân nội tại neural model, model size/reasoning/huấn luyện. Không tự suy 'reranker chấm thấp' thành lỗi thuật toán hoặc 'không có gold' thành passage hoàn toàn vô nghĩa.

## 1. Nguồn và query: đã kiểm15/15

[source/REPORT.md](source/REPORT.md) có bảng từngquery và [source/audit.json](source/audit.json) có nguyên văn/offset/hash/context. A có các vấn đề khác nhau: procedural fairness/disclosure thông tin y tế, standard of review, test risk/hardship, bestinterestschildren và giới hạn reweighing.

15queries xuất phát từ6paragraphs15/17/18/20/21/25.10queries từ hai khối quote A21/A25. Không có nguồn cho kết luận mọi vùng chưa thành query đều chưa assessed.

Các mất mát ngữ nghĩa cụ thể:

- **A17:** query đầu giữ WHO/Mexico/disclosure với support324FTR71; query sau chỉ là đuôi reporter. Proposition và identity bị tách thành hai truy vấn. Đuôi reporter trả về cả footnotes/citationlists/patentcost passages.
- **A18:** full delivered paragraph6705:7619 có outer authority Level, medicalreport và para21; actual query7310:7619 chỉ còn LordLoreburn/H.L.quotation. Đây là mất wrapper khi tạo query, không phải full source chưa delivered. Không được biến mọi B trích LordLoreburn thành Level.
- **A20:** đúng need có thật, full421bytes không truncate, nhưng trộn hai authority2008No1014/2005No366 với facts A về establishment/ties. Gold009880 là test H&C khác protectionrisk;036378 là sai threshold ss96/97 thay vì s25. Facts Mexico của A không phải facts bắt buộc của authority.
- **A21:** chuỗi A→Lagacé2008(030760)→Harrington2007(038147). BquotesC không loại A→B. Có query dừng giữa chữ `risk s`, query cuối giữ câu kết/abovepara8 nhưng cần resolve inner identity trước đó. Các needs không có một target-level được giải quyết ổn định xuyên mọi quyết định.
- **A25:** outer Décary/FCAparas11-12 bên trong có Baker/Suresh.6fragments làm outer attribution biến mất trong nhiều query. Tail sau11334:11633 vẫn delivered tới12177, có qualifications/Nadon/citation tiếp; không được tự gọi tail này unassessed hoặc thêm một goldFN.

## 2. Retrieval/rerank: đã đọc150/150shortlist passages

Đã tải và kiểm SHA/bytes45saved artifacts (15hybrid+15prepared+15result), verify150passages với rawcase/source hash/span/text. [retrieval-packets.json](retrieval-packets.json) giữ đủ từngpassage và context trước/sau; không chỉ previews. Phép semantic inspection không thay reranker scores.

| A query span | Kết quả ngữ nghĩa trong top10 |
|---|---|
|5861:6217|Correctness/proceduralfairness/H&C đúng chủ đề nhưng có applicantarguments, generalrules và latercases; không đồng nghĩa identityNo601.|
|6219:6620|WHO/medicaldisclosure/Mexico match mạnh;034951 là later2013case có Downsyndrome, không có bridge324FTR71. Cùng case còn chiếm hai passage slots.|
|6620:6703|Nhiều footnotes/reporter lists;012647/036291 patentcost. Query giữ reporter mà mất proposition nên semantic relevance yếu ở một số hit.|
|7310:7619|LordLoreburnquotation xuất hiện trong nhiều citationchains;086229 có cả outer đoạn lập luận gần A, nhưng selfidentity Level/innerHL phải tách, không tự chọn từ quote.|
|8168:8589|Cả10passages tập trung establishment/severingties/hardship; nhiều là officer/applicant statement. Chưa có originalauthority test H&C-vsPRRA của hai gold.|
|8591:8868|030760 exactpara23 chỉ hạng10.081803/063218/010575/089102 nói hardshiptest không phù hợp cho bestinterestchild: từ giống nhưng legaldistinction khác với risk/H&C trong A21.|
|8868:9212|038147 đúng originalpara1 hạng1; nhiều hit khác là genericPRRA/H&Cproceduralopening, hoặc latercasesquotingLutfy. Hai missinggold có trong pool nhưng dướicutoff.|
|9212:9615|Top3 là ba bản cùng openingPRRAdecision; các hit khác protectionrisk chung.050745 có exactouterLagacépara24 ởhạng7, nhưng nestedtargetHarrington cần resolve rõ.|
|9774:9918|038147originalpara8 hạng8;026543 hai versions trực tiếp quoteHarrington7-8; các hit khác Stratas/Buio/hardship cùng chủ đề chưa phải identity.|
|10475:10635|Broad BIOC/Bakerparagraph75 dominates; query bị cắt tạiD.L.; chưa đủ giữ outerDécary.|
|10635:10892|Có exactEnglish/FrenchDécaryparagraph11 nhưng trong laterBquotingC; có cả heading-only hit062391.094029 đứng đầu không vì thế thành Décaryauthority.|
|10892:11045|BakerBIOC quotations và laterFCAinterpretations; phân biệt SCCBaker với outerDécary và Bquotingcase.|
|11045:11225|Nhiều exactDécary11/12 từ nhiều B; statement nhắcSuresh không biến authority outer thànhSuresh.|
|11225:11334|109byte genericreweighing rule; nhiều exactquote/nearparaphrase. Retrieval rất khớp câu nhưng identity thiếu trong query riêng.|
|11334:11633|BIOC/alertalive match cao; có trích Legault/Hawthorne/Baker, các mắt xích khác nhau không tự đồng nhất.|

### Đối với hai missinggold

[Điều tra rank đầy đủ](../cm4_missing_gold_deep_20261203/REPORT.md) đã chứng minh A20 mất trướcfusion: caseBM25rank331/209, passageBM25rank573/347, denserank299/383. Các đoạn pháp lý đã indexed, đều là bestpassage nội bộ dướiA20; không phải corpus bỏ sót hay chọn nhầm lead dưới query này. Đối chứng trừ reporter hoặc facts riêng lẻ đều chưa vào top100.

Ở A21innerquery,009880/036378 quafusion36/37 nhưng rerank45/58 trên59passages.036378 chỉ đưa đoạn thủ tục[1609,2039) vào rerank; các đoạn phân tích risk/hardship không được đưa vào.009880 đoạn2 vẫn có substantive distinction, không phải hoàn toàn procedural/irrelevant. Fallbackcase-local chỉ chạy khi không cólead nào; do đã cólead nên không bổ sung. Chưa có phép rerankgoldlegalpassage mới để khẳng định thaylead sẽcứu.

## 3. Quyết định cuối: evidence audit145/145, không phải accuracy145

[decisions/audit.json](decisions/audit.json) giữ một row cho mỗi acceptedpair với originalreason/label/refs, nhận định identityevidence, reasonquality và reviewerbasis.286refs đều verified;17reasons dài đúng240chars nên không suy phần reasoning bị thiếu. Dữ liệu đủ kiểm reason/source, chưa phải fullrawpayload/internalreasoning của397calls.

Tách hai trục: **label có phù hợp evidence không** và **reason có dùng premise đúng không**. `unresolved` có thể là lựa chọn an toàn dù premise sai; `cites_other` cần evidence chỉ tới authority khác, không chỉ thiếu selfreporter.

Các lỗi rõ, có nguồn:

| Pair | Hạn chế |
|---|---|
|A21outer→030760|HeaderLagacé2008 và para23khớp; model nhận ra rồi bác vì B tiếp tục dẫn2007C. FN có evidence mạnh.|
|A21para8→038147|Exactpara8khớp, nhưng bác vì A2010 khácB2007. Querykhác lại chọn cùngB đúng; caseTPchepairerror.|
|A25Décary→094029|BheaderHarrington/FC2006; matchingwordsBexplicitlyattributesDécary/FCA2002. Model dùng BquotingC để chọnB. FP.|
|A17→034951|Tự nối324FTR71 với2013temporaryreporter từ topicmedicaldisclosure; refs không có bridge. FPbenchmark, positive unsupported.|
|A20→076206|Gán factsMexico của A cho authority được A dẫn rồi bácBvìJamaica. Outcome nongoldnegative không cứu premise sai.|
|A15→009546|Reason nóiNo601suppressed dù citation còn nguyên trong Aref. Unresolved chưa được chứng minh sai label, nhưng readingpremise sai.|
|A17tail→065650|Ngày officerdecision2004 bị gọi là judgmentyearB. Không được dùng sai vai trò ngày làm identityproof.|
|A25intro→064787|Reason tự gọi DLR139 làBaker dù fullAcontext chỉDécaryouterquotation. Nonselection chưa chắc sai, targetnarrative sai.|

Có40rows ở các queryBaker/Suresh mà narratives đơn giản outerDécary thành directinnerBaker/Suresh. Đã đọc từngreason/identityevidence, giữ cờ layerambiguity trong artifact; **không phải40labels sai**, không phải40case unique. Những BFCkhác có thể vẫn bị loại đúng nếu identitykhôngphù hợpouterFCA.

95rows còn lại có individualevidencebasis, gồm mismatch judge/date/court và insufficientidentity. Chúng không được blanketgán correct. Một số có reason phần đúng phần sai: ngày arrival/hearing/officerdecision bị dùng như judgmentdate, hoặc không có selfreporter bị coi như contradiction. Classification là reviewerassertion trên availableevidence, không thay gold.

### Prompt và host có giải quyết được chưa?

`citation_v2` **đã dặn**: quote không đủ chứng minhidentity; BquotesC không chứng minh A→B nhưng cũng không tự loại A→B; so authorityAđangdẫn vớiB, không so AIDvớiBID. Vì thế không kết luận chỉ thiếu một câu nhắc. Host kiểm refs/provenance/readiness/modelassertions, không tự adjudicate nội dung ngữ nghĩa.

Commit khóa theo query/candidate; final lấy unioncites_B.094029mộtneedbácđúng nhưngneedkhácchọnsai vẫn vào output.038147mộtneedbácsai nhưngneedkhácchọnđúng che lỗi ở metriccấpcase. Không thể thay bằngnegativeglobal vì A có thể thật sự dẫn B ở chỗkhác; cần resolve contradiction theo cùng authoritytarget/sourcecontext.

## 4. Dữ liệu và exactfileID: hạn chế mới được kiểm

[duplicate-candidates.json](duplicate-candidates.json) so toàn7140pairs giữa120shortlistedfiles bằng word5gram, tạo25candidatepairs để review, không tự canonicalize. Có4pairs toàntext giống hệt sau normalization casefold/wordtokens/bỏsuppression:005464–080686,011383–094500,013935–090357,034926–071884. Điều này mạnh hơn một câuquotegiống; vẫn giữ originals/hashes và không sửa gold.

030760–050745 có cùngLagacé/date03Apr2008/counsel/facts vàparas23-24 gần trùng. Rawformat/headnotes khác. A chỉ nêu judge/reporter/paras, không nêu fileID, nên cần tách authorityidentity với exactdatasetID. Riêng050745 currentquery nằm trong nestedpara7quotation: nếu targetouterLagacé thì negative có vấn đề; nếu targetinnerHarrington thì negative có thể đúng. Không thêm vô điều kiện một semanticFN hoặc relabelgold.

Trong150slots, normalization cho135text-distinct passages khi đếm riêng từngquery. Câuquote giống không tự chứng minh cùngcase. Phát hiện này **bổ sung** nhận định cũ 'A21top10có10IDs': đúng ở cấpfileID, nhưng080686/005464 là một cặp toàntextnormalizedgiống. Chưa chứng minh collapse aliases sẽ đưa goldrank45/58 vào10.

## 5. Điều chưa biết và kiểm tra tiếp theo

Không thể quy toàn bộ cho một tầng hoặc khẳng định đổiquery/context/model sẽ tốt hơn khi chưa chạy đối chứng. Không có accuracyngữ nghĩa145 hoặc benchmarkmới từ audit này. Chưa giải toàn bộ title/reporter bịsuppress; không dùng goldmapping như informationmodelđãnhận.

Các bước test cần chuẩn bị cho AG/user, chưa chạy:

1. **Target/layer trước.** Trên A18/A21/A25 thật, so oldfragmentpacket với packetgiữ target rõ và quotechain có ref nguồn: outerauthority, innerauthority, Bselfidentity, Battribution. Dùng originalB, laterBquotingC và wrapperBquotingC làm các ca đối chiếu; không viết casegiả. Giữ model và caps. Đo target/layeraccuracy, wrongpositive/wrongnegative/abstention và cost, tách khỏi protocolPASS.
2. **A20retrieval riêng.** Chuẩn bị một số ít query lấy từ đúng propositionnguồn, tách hai authority khỏifacts nhưng giữ context risk/H&C thực; không chỉ bỏ một nhóm từ. Giữtop100/fusion50/rerank10. Đo recall từngtầng trên15queriesbaseline và cost, chưa đụng production. Không dùng goldpassage để viết query rồi gọi đó là blindretrieval.
3. **Lead/rerank riêng.** Giữ query/pool, so lead036378cũ với indexedlegalpassages; thêmBoriginal/quotingcases để xem scorer phân biệt proposition và attribution không. Gold-injected là oracle diagnostic, không phải integratedrecall. Điểm0.99không phải probabilityA→B.
4. **Aliasassessment offline.** Xác minh duplicateauthority bằng fulltext/metadata, báo thêm authority-levelcoverage nhưng giữ exactIDgoldmetric. Không merge chỉ vì cùngjudge/year/quote.
5. Chỉ sau các gate trên mới chạy reviewcuối và một mẫucasechưađược dùngchẩnđoán để đoTPFPFN/recall/cost. Không tăngtopk hoặc đổi model/chunk/reranker hàngloạt từ mộtcase.

Ưu tiên số1vàsố2: retrieval không cứu được quyết định sai, và decision hoàn hảo trên shortlistcũ cũng chỉ còn2/4gold. Cả hai hạn chế độc lập đều đã cóevidence; cần test riêng trước khi chọn cách sửa.
