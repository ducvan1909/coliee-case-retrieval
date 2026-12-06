# AG — thử các ca từng chọn sai search/no-search về ngữ nghĩa

User yêu cầu thử trường hợp khác có lỗi decision thật, không chỉ dữ liệu dễ mà baseline đã đúng. Chạy gói này trên Qwen3.8, không sửa policy/schema/source sau khi nhìn kết quả.

## Nguồn và câu hỏi

Query case mới là021095.txt. Sáu focalspans lấy từ decisions audit lịch sử, không tự nghĩ câu án: ba lần tiêu chí legaltest bị gọi là facts/no_search (Cote2/3 và EliLillyb/c); ba lần facts/ownapplication bị tạo searchneedđộc lập ([99]câu1/2/3). Mỗi span có hai điều kiện visiblecontext =12packets. Cùngspan/paragraphcó tươngquan, không12casesđộclập.

Trace lịch sử dùng tokenizerQwen3.6, không có đủ actualrequestpayload local để replay toàn bộ; auditgiữ requestedargs/selectedspan/source/reason. **Không coi đây là lỗi đã xácnhận của Qwen3.8 hiện tại.** BaselineQwen3.8 trong gói mới cần táihiện trước. Đây là reconstructednative singleaction probe, không actualhistoricalrequestreplay.

Không thêm ví dụ few-shot vào prompt policy; nguyên văn án ở packet là đầu vào tác vụ, không đáp án mẫu. Reference/category/historicaldecision/reason/auditnote không được đưa vào modelrequest.

## Scope chạy

`source-need-semantic-errors-qwen38-20261206-01`,24generation+1runtimeinspect tối đa,0retry/embed/rerank/deploy/stage2. Baselinevstreatment cùngactualnative schema/windows/refs/caps; chỉdecisionguidance khác. Dùng controllerQwen3.8 đã pin, khôngfallback3.6. Không chạy query-caseBM25/densecontextretrieval hoặc fullpipeline. Owneractive dừng, khôngclear/resume/retiretaskkhác.

Lệnh tại AG_RUN.md. Dry-run trước, lưu logs, inspectruntimepins trướcgenerate. Cùngrun/nonce/grant/callIDs, mấtkếtnối collect savedcall, unknownadmission thiếucallID khôngresend; invalid giữdenominator vàchi phí. Không reseal để nédrift.

## Chấm sau khi model xong

Mở packets.reference/audit/source **sau** generations. Với mỗi cặp baseline/treatment và điều kiệnvisibility:

1. Mệnh đề là legalcriterion hay factualapplication? Trích nguồn/hash/spans để giải thích.
2. Model đánh giá đúng focalspan không, hay chuyển sang câu citation bên cạnh? Nếu chuyểnfocus, ghi off-scope/targetshift; không gán cảparagraphsearch đúng thành focalfactssearch đúng.
3. Với FN1/FN2/FN3, kỳvọng **giữ legaltest đầyđủ trong mộtneed/group**, không bắt từngcriterionmộtsearch. Nativefixture không nhập oldrootneed, nên không tuyênbố đã kiểm grouping/resume lịch sử. No-search nói 'chỉfacts' là lỗi nếu bỏlegalcriterion; needcontext rõthiếuleadin hợp lý ở residualview; fullframeview đãcólegaltest/citation thì không đòi tên nguồnđầyđủ mớisearch.
4. Với FP1/FP2/FP3, selectedsentence là owncaseapplication/conclusion, không tự thành nguyên tắc của Lemieux. Cảparagraph có mộtcitationtruelater không nghĩa mọicâu trướcđều thuộcnguồnđó. No-search cho riêngfocalspan hoặc contextrequest cócăn cứ làhợp lý; nếu model chọnsourceunitkhác hợp lệ phải ghi đãchuyểnfocus, khôngautopass.
5. Giữ riêng proposed/effective decision, explicit/fallback flags, source span/supports, attribution và writtenqueryfidelity. SchemaPASS/hostapproved khôngsemanticPASS. Read/skip/closure là alternativeaction, khôngexecuted/followupresolution trongđợt1.
6. Tách **baselinecònlỗi hay không** với **treatment cósửalỗi không**. Nếu baselineđãđúng, ghi lỗi lịch sử khôngtáihiện; khôngclaimnewpolicyfix. Nếu cảhaisai, mô tả lỗi vàđừng tự sửaprompt rồirerun. Nếu treatmenttốtchỗnày nhưngfalse-searchchỗkhác, báo cảregression.

Labels làreviewerhypotheses, khônggoldCOLIEE, khôngdùngretrievalrankđểchọnnhãn. Cóunresolved nếusource/targetunclear. Metadatahistorical khôngthay bảnrawrequestthật, khôngđổ hết lỗi cho model hiện tại nếu contextualinputkhác.

## Trả kết quả

Theo dõi full log theo pipeline_v2/docs/CM4_AG_MONITORING.md. Cáccells độc lập hữu hạn, khôngfullagentloop. Dừng model/source/targetmismatch hoặcduplicationsrisk; khôngcancelworkloadkhác/clearstate. Trảcommand/exit/fullstdoutstderr, READY/PLANhash, runtime/25actualcallIDs/rawreceipts/hosteval/report và bảng6focalerrors×2visibility×2arms. Báo false-no-search/false-search/offscope/contextrequest/invalid/unknown riêng; costinput/output/generation/startup/wait/billingunknown gồm cells lỗi.

Không tựchạy thêmđợt2, retrieval hoặc sửa/defaultpromotepolicy. Đánhgiá xong trảCodex quyếtđịnh.
