# Nghiệm thu replay Qwen3-Reranker-4B

Ngày06/12/2026. Chỉ đọc kết quả đã chạy;0newRPC/0provider. Không sửa input,labels,receipts,READY hoặc báo cáoAG lịch sử. `verify.py` tính lại hai evaluation reports exact bằng evaluator và kiểm riêng admissions/submissions,parity,tokenlengths,callIDs,pins.

## Kết luận

4B cho tín hiệu cải thiện rõ **passage hữu ích trong shortlist** trên query case053591, chưa chứng minh cải thiện truy hồi gold file hay quyết định identity cuối. Giữ top10; chưa promote mặc định. Nên dùng4B làm treatment ở query cases khác và kiểm chi phí/batch riêng trước khi thay production. Không tăngtopk hoặc sửa prompt dựa riêng một regression.

| Chỉ tiêu | 0.6B | 4B |
|---|---:|---:|
| Positive slots theo nhãnAG |89/220|132/220|
|P@10 known-positive floor|0.404545|0.600000|
|MRR@10 known-positive floor|0.610606|0.735606|
|Unknownslots|1|2|
|Goldfilecoverage|2/4|2/4|
|Unioncandidatefiles|145|131|

P@10 tăng19.55điểmphầntrăm,43slotpositive;16searchquerytăng,5hòa,1giảm. Các22searchquery cùng một query case và nhiều source spans liên quan; không phải22querycases độc lập. NhãnAG là344booleans/346reviewitems,2unknownomitted; không có per-item reasons hoặc bằng chứng blindchronology trong artifact local, nên chỉ xác nhận phép tính từ nhãn,khônggọi đây là goldsemantic độc lập.

Kiểm nguồn có chọn lọc hỗ trợ rằng một số gain làthật: f673da85,034220[30]bytes22030:22818 và047054[15]4276:5085 giữ câu “It is certain, with Baker…” cùng leadFCApara11; f4431bad,043919[44]22007:22513 giữ quote “alert, alive and sensitive” cùng FCApara12;5b053ced,030760[24]10139:10851 và038147[7]1955:2300 khớp wording nguồn. Đây là bằng chứng giúp tìm/đốichiếuauthority; candidate case trích thirdcase vẫn có thể hữu ích nhưng không tự là authority query case dẫn. Review độc lập có chọn lọc chưa chấm lại346items; lượt reviewer cuối dừng do quota.

Hai regression theo nhãnAG cần giữ riêng:8335f9a2P@10 từ10/10xuống4/10;09efad2fRR từ1xuống0.1. Không dùng trung bình để che mất query cụ thể.030760 queryLagacé e9ad001a cải thiện11→6;036378 queryhardshipfe1d4395 cải thiện17→11,vẫnngoàitop10;009880 chỉ có một passage trong sai queryscope,47→55. Những giới hạnpool/query/passageselection vẫn còn,khôngdo modelsizeđơnthuần.

## Runtime và chi phí

PASS25distinctcalls=1inspect+2parity+22fourB,0errorfiles/0retrytheomanifest; mỗiarmmộtcontainer. Hai baselineparity exactscores0difference.4Bpairtokens khớpinspector toàn1643pairs,max639,khôngtruncate;14sourcepinsPASS. Các kết luận làsavedreceipts/logs,khôngliveRPCxácminhstatehiệntại.

4B514425inputtokens,133.852sscoretime/22calls,peakallocated~7.600GiB; whole scoretime gồm tokenization/padding/copy/forward,khôngphảipureGPUcompute. Hai matchedrequests:6.935svs2.431s(2.853x),6.788svs1.673s(4.058x). Đây làso cấu hình4Bbatch1với0.6Bbatch8,khôngisolatesize-onlythroughput và không đủướcfullrun0.6B từ2calls. Startup/download/transport đo riêng;khôngcộngload_secondsđược lặp trênmọireceipt thành nhiều coldloads.

AG báo appmetered$0.10989479 gồmcompute/egress,volumechưatách; chưa thấyrawbillingexporttrongartifactlocalhoặcconsolelogđãgửi nên **chưaindependentlyverifiedbilling**. Khôngsuycredits/billed0thànhmiễnphí. Chưalivecheckscale0;logcuối ghiappcomparison0tasks làhistoricalsnapshot.

## Bước hợp lý tiếp theo

Giữ nguyênproduction hiện tại. Trước broad rollout,chốt reviewrubricauthority/proposition và lưu reasons/source refs cho labels; thửmatchedfrozenpools trên querycaseskhác,khôngchọnriêngcasesgain,giữtop10 và báo case-levelgoldcoverage/semanticutility/identity riêng. Tuning4Bbatch nên làexperimentriêng dựaactualtokenlengths/VRAM,so sameinputs vàrankingparity,khôngđượcnhậmbatch1đãtốiưu. Chưatriểnkhaihoặcgọithêmmodeltrongnghiệmthunày.
