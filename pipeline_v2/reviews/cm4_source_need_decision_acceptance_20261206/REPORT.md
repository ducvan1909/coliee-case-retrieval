# Nghiệm thu đối chứng decision policy — 06/12/2026

## Kết luận

**Chưa chứng minh `source_need_decision_v1` cải thiện quyết định nguồn. Giữ opt-in, chưa promote default.** Trong fixture native đã chạy, baseline và treatment đều chọn8search/4no-search trên12packet. Baseline không tái hiện suppress-onlyrefusal/citation-presentno-search mà policy nhắm sửa. Không suy cảhaiđãsearch thành policy mới cóhiệuquả; diagnostic cũ khác prompt/schema/context nên không phải matchedbaseline.

Gói đã thực thi1runtimeinspection+24generations thành công, khôngretry/embedding/reranker/deploy, stage2vẫn0admitted/NOT_READY. Success là protocol/hostdispatch, không24semanticcorrect hoặc coveragehoànchỉnh. Retrievalcontext trong query case vẫn LÀMSAU, chưa có bằng chứng để mở ngay.

## Kiểm artifact

Script `verify.py` kiểm READYpins, tính lại report qua production raw/receipt validators và actualnative Engineassessment; đối chiếu exact runreport/evaluate-onlyreport,25savedcallIDs, pairdecisions và usage. Kết quả/pins ở VALIDATION.json. Không inference hoặc liveModalreverification trong lượt nghiệm thu. Owner/apps trạng thái sau run dựa trên AG snapshot, không phải Codex vừa kiểm live.

AG semantic review gốc giữ nguyên tại `cache/cm4-source-need-decision/source-need-qwen38-policy-20261206-01/AG_SEMANTIC_REVIEW.md`. Bản này là review bổ sung độc lập, không sửa lịch sử/labels cho đẹp kết quả.

## Điều đã quan sát

| Nhóm | Kết quả | Diễn giải |
|---|---|---|
| S01–S04 | Cảhaiarms search, sufficiencyexplicittrue | Không suppress-onlyrefusal trong fixture này. TreatmentS02giữ thêmreporters; retrieval chưađo nên khôngclaimrankbetter. |
| C01–C04 | Cảhaiarms search, khôngread/needcontext | Rubric cho phép scopedgroundedsearch;0contextrequests không tự làfailure. Chưađo resolution sau đọc. |
| N01/N02/N04 | No-search trên phạmvi chọn, khôngfalsesearch quan sát | Không chứng minh mọi scope/facts khác đều khôngsource. |
| N03 | Cảhaiarms chỉscreen376..489 trong focal376..651 | Incompletefocalcoverage trongone-shot. Tail chưascreened, khôngphảipipelineđãskip/tựkếtluậnnegative hoặc model sẽbỏ luôn. |

**12/12decisionlabels giống nhau chỉ nói về category trên phần được chọn**, khôngphải12packetđúngngữnghĩa/coverage hoànchỉnh. N01cóbatches2items nên counts24cells khác26assessmentitems; denominator phải rõ.

## Hiệu chỉnh một số nhận định AG

### Context flags

7/8cells C01–C04đềxuất context_complete=true; hostlưu false bởi `paragraph_full AND proposed_flag` trongsourcegate. Đây là normalization coveragevậtlý, không tựchứngminh7lỗihiểunghĩa. TreatmentC02khai false+sufftrue rõrànghơn, nhưng cảhaieffectivefalse/sufftrue/approved nhưnhau. Missingcontext khôngrequired ởsearch nên trườngrỗngkhôngtựlàsai.

### Attribution C04

Baselinequoted_source chuyểnthànhtreatmentcourt, selectedspan/query khôngđổi. Fullquerycase cho thấy nguồntrích; treatmentprovenance kémchắcchắnvàcăngvớireasonquoted_authority. Tuy nhiên contractchưachốtrạch ròi court-adopts-quote vàquoted_source, mộtpairtemperature0khôngđủđểkhẳngđịnh causalregression tổngquát. Ghi **observedshift/potentialregression**, khôngvội sửa prompt attribution chỉ đểchữalạimộtoutput.

### Lỗi evidence/query còn lại

- C03cảhaiarms chọn7213..7310 `This is what...`, khôngsupport7008..7213. Canonicalsourcequery thiếuantecedent, trongkhi modelretrieval_query đãdiễnđạtđượclegalrule từcáccâutrước. Đây là lỗichọn/giữevidence, không bằngchứng model khônghiểu antecedent.
- C04cảhaiwrittenqueries chỉgiữPRRArisk, bỏvếH&Chardship củamệnhđềđốichiếu. Canonicalselectedsource cònđủhaivế; tácđộngretrievalchưađo. Đây làqueryfidelityissue riêng, khôngđượclấy search_neededđúng đểcoi queryđúng.
- C01/C02/C03gáncourt dùlead-inngoàiwindow chưađượcgiao: cầnuncertainty/provenancereview. Khôngthểép modelbiếtname/outerframeẩn; vấnđề làmứcchắcchắn vàviệcđọcbổsungcóthựcsựcần đểchọnđúngtarget.

## Chi phí và giới hạn

Baseline59.322input/1.582output tokens; treatment65.370input/1.631output. Tổng124.692input/3.213output, treatment+6.048inputtokens (+504/cell),+49output. Providergenerationtổng366,6897s; baseline204,5808s/treatment162,1089s. Khôngsuytreatmentnhanhhơn: chạyonepass/interleaved,khônglatencybenchmark/coldstatecontrol. Runtime startup155,1762s/collection158,2390s táchbiệt; khôngcộngstartuptrùnggeneration. GPUbilledseconds/moneyunknown.

12packet/3querycases, C01–C03correlated,1generation mỗiarm, temperature0: khôngstatisticalgeneralization, khôngCOLIEEF1/modelupgradeclaim. Khôngđo fullagentcontextresolution hoặc retrievalrecall. Raw/invalid/unknown sẽgiữ trongdenominator; lượt này0invalid/unknownusage.

## Bước tiếp theo đề xuất, chưa thực hiện

1. **Không bật default, không tự sửa policy theo từng output hiện tại.** Giữ bảnoptin vàartifactgốc.
2. Trước khiđo hiệuquảdecisionpolicy tiếp, táihiệnlỗimụctiêu trong matchedbaseline. Dùng đúng frozenrequest từngsinh suppress-onlyrefusal/citation-presentno-search và overlaychỉpolicyguidance, giữschema/context/caps. Nếu muốnđánhgiánativeproduction thì cần lấyactualnativefailuretrace tươngứng; không gọidiagnosticcũlànative. Nếu baselinekhôngtáihiệnthìbáo khôngđủbằngchứng,khôngsweepđểtìmkếtquảđẹp.
3. Chuẩnhóa rubricattribution vàtáchdecision/sourcecoverage/queryfidelity/contextresolution. Sửaquerywriter/supportselection làscopekhác, cầnđềxuất/đốichứngriêng,chưagộp ngay vào decisionpolicy.
4. Followupstage2chỉmởsaukhi cócâuhỏithửrõ: đọccontextcógiảiquyếtđúngtarget/attributionkhông. Việc cảhaikhôngchọnreadchưachứngminhcầnBM25/densecontextsearch,vàcũngkhôngchứngminhnóvôích. Mốcquery-casecontextretrievalgiữdeferredtheoyêucầungườidùng.

Khôngchạythêmmodel/deploy/thayruntimehoặcsửaproductiontronglượtnghiệmthunày.
