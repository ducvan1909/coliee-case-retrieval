# Điều tra hai gold bị mất — 053591

Ngày 03/12/2026. Run lịch sử `cpu-fresh-053591-20261201-01`, bundle `48db6ff83182ea36c05b844b`. Chỉ đọc dữ liệu nguồn và remote artifact; tạo script/báo cáo chẩn đoán trong thư mục review riêng. Không sửa production, sealed snapshot, prediction hoặc đánh giá lịch sử. Không deploy/submit/inference, không ghi remote.

## 1. Query đúng nhu cầu A[20]: full ranks

Query nguyên văn A bytes `[8168,8589)`, SHA `ac2d0c476efdc29bcf00300858b0fc6b1dbaa43ba2e28cf1360eb65eb2b227dc`. Đủ 421 byte, embedding lịch sử 143 token; không cắt đuôi. Một query chứa hardship proposition, facts Canada/Mexico và hai reporter. Không có tên án đầy đủ vì source đã suppress.

Các hạng dưới đây là hạng **án unique**, trên cùng query và snapshot; passage channel lấy passage có điểm cao nhất của mỗi án. Đây là phép đo offline, không tăng cấu hình top-k production.

| Kênh | 009880 rank / điểm | 036378 rank / điểm | Điểm án thứ 100 |
|---|---:|---:|---:|
| Case BM25 | 331 / 28.425103 | 209 / 36.855881 | 42.390318 |
| Passage BM25 | 573 / 32.107855 | 347 / 38.696460 | 51.397787 |
| Dense cosine | 299 / 0.650116 | 383 / 0.632275 | 0.711194 |

Best passage của cả BM25 và dense cho 009880 là `[1355,1682)` (đoạn 3), cho 036378 là `[3505,3894)` (đoạn 9). Đây là các đoạn pháp lý thực, đã có trong index. Dense raw-passage ranks lần lượt 806 và 1177, dưới cap raw 4096 nhưng không qua giới hạn 100 unique cases. Không phải mất vì corpus thiếu án, thiếu đoạn pháp lý hoặc query bị token truncate.

### Kiểm tính tương đương

- SparseSession kiểm full/sparse seals và source database; full manifest `7bdf2bb5dda4b324147f5332f4c4a0ed95b15a953b2d3c40fe9f184ca74d45b0`, sparse manifest `d273aa5272ebd240628f63bcaea941bf13d1cdbf1f66bec33fc31e4f2feac2b5`.
- Tái tạo BM25 bằng đúng các đóng góp float64 và thứ tự term của production; cả ID và điểm top100 hai kênh khớp chính xác với artifact cloud.
- Qdrant local không chạy. Đọc embedding query lịch sử, SHA raw `f7e67022485a0b364601345893f3f16296fbc8a7fd0df5bca50e0e20940f0897`; kiểm rendered input hash và query raw seal. Quét toàn 415693 vector NPZ, kiểm hash shard/fingerprint/IDs/input hashes, shape, hữu hạn và normalization. Loại 33 passage của A còn 415660, 7707 án.
- Tính cosine float64 CPU: 100/100 hạng án đầu khớp cloud, sai số điểm tối đa `1.2870781951335175e-07`. Không khẳng định bit-exact Qdrant tại mọi tie ngoài top100.
- Hậu kiểm độc lập từng file vector với **inventory bundle gốc**, không chỉ JSON cạnh NPZ: toàn12992 files (6496NPZ+6496JSON), 4466141805byte, khớp size/SHA256. Bundle manifest khớp SHA đầy đủ `48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9` từ checkpoint cloud. [vector-pin-verification.json](vector-pin-verification.json) và script `verify_vector_pins.py` khép giới hạn jointly-modified NPZ/JSON local; không chỉ suy identity corpus từ top100 giống nhau.

Chi tiết: [lexical/audit.json](lexical/audit.json), [lexical/historical-comparison.json](lexical/historical-comparison.json), [dense-results.json](dense-results.json).

## 2. Vì sao BM25 xếp thấp: tín hiệu đã đo

Không đủ cơ sở nói riêng từ Mexico gây nhiễu: term này không đóng góp vào case hạng 1, 2, 100, cũng không vào passage top10 và hạng100.

Facts khác có đóng góp: case cutoff 080686 nhận `establishment=5.0432`, `ties=4.4773`, `degree=2.4422`. 009880 thiếu cả ba term này. 036378 có establishment nhưng không có ties/degree. Đây là phần có thể giải thích được bằng công thức, không phải phán đoán nội tại model dense.

Passage hạng 1 `025649[21873,22540)` và hạng 2 `070360[19876,20512)` chứa nguyên tắc hardship và citation `[2005] F.C.J. No. 366 (QL) at paras. 3-4`. Tổng đóng góp reporter/suppression terms khoảng 27.86/71.64 và 27.55/71.33; riêng `366` đóng 7.6686. Các passage pháp lý tốt nhất của hai gold không có reporter của chính chúng. Các án trích lại authority được lợi từ cả ngôn ngữ pháp lý và chuỗi citation khớp query. Không vì chúng không nằm trong gold mà tự coi toàn bộ các hit ấy vô nghĩa.

Giới hạn: decomposition BM25 chứng minh đóng góp điểm, không tự chứng minh dense dùng cùng cơ chế hoặc một query thay thế sẽ cải thiện kết quả cuối.

### Đối chứng số học: bỏ từng nhóm đóng góp BM25

Giữ nguyên index và scores production; chỉ trừ đóng góp của một nhóm term đã khai báo để xếp lại offline. Không tạo query model mới hoặc thay config.

| Đối chứng | Case rank 009880 / 036378 | Passage unique-case rank 009880 / 036378 |
|---|---:|---:|
| Nguyên bản | 331 / 209 | 573 / 347 |
| Trừ reporter và suppression terms | 308 / 207 | 358 / 252 |
| Trừ nhóm facts đã khai báo | 250 / 105 | 546 / 245 |

Cả hai đối chứng riêng lẻ đều chưa đưa án nào vào top100. Vì vậy reporter match và fact overlap là các phần có tác động đo được, không phải một nguyên nhân đơn lẻ đã đủ giải thích hoặc một fix đã được chứng minh. Tác động dense chưa được ablation.

Nhóm reporter/suppression gồm `1014,20,2005,2008,366,c,f,fragment_suppressed,j,no,ql`; nhóm facts gồm `achieved,applicants,canada,degree,establishment,loss,mexico,return,secondly,submit,ties`. Nhóm thứ hai có cả từ chung, được chọn phục vụ chẩn đoán và không phải phân loại ngữ nghĩa duy nhất. Artifact: [lexical/score-counterfactuals.json](lexical/score-counterfactuals.json).

## 3. Passage đại diện cho query khác A[21]

A[21] `[8868,9212)` dẫn `[2007] F.C.J. No. 882`, tức mục tiêu khác với hai authority A[20]. Hai gold xuất hiện tình cờ trong pool query này: fusion ranks 36 và 37.

| Án | Passage vào rerank | Điểm passage BM25 / rank nội bộ án | Passage pháp lý khác |
|---|---|---|---|
| 009880 | `[653,1353)` đoạn 2, thủ tục và phân biệt risk/H&C | 61.7313 / 1 | `[1955,2500)` rank2, 59.2210; `[1355,1682)` rank4, 31.6388 |
| 036378 | `[1609,2039)` đoạn 4, thủ tục PRRA/H&C | 63.2093 / 1 | `[2756,3160)` rank3, 41.3236; `[3505,3894)` rank11, 13.7188; `[5137,5533)` rank14, 10.7728 |

Các đoạn pháp lý đều indexed, không mất vì chunking. Với 036378, đoạn 7 indexed kết thúc 3160; khoảng 3160:3180 còn heading kế tiếp, không phải thiếu nội dung đoạn 7.

Không coi cả hai leads là không liên quan. Đoạn 2 của009880 kết thúc bằng nhận định thực chất về khác biệt H&C/removal-risk, sát với A[21]. Với036378, lợi thế BM25 của đoạn thủ tục so với đoạn7 gồm các term năm2007 (+4.4456), grounds (+3.6811), F/J (+3.2936/+3.0080), application (+2.7307), may (+2.4344); đoạn4 có citation tới án thứ ba. Đây là surface match đã tính được, chưa phải bằng chứng rằng đoạn7 sẽ thắng reranker.

`HybridSession._lexical` chỉ giữ passage lead tốt nhất mỗi án/kênh. `m6_hybrid.observation` chuyển leads; case BM25 không có bounded passage/open_ref nên không trực tiếp tạo rerank document. `DualSearch.prepare` lấy các passage leads hiện có, dedup cùng span; fallback case-local chỉ chạy khi không có lead nào. 009880 có passage BM25 và dense cùng trỏ đoạn 2 nên gộp thành một; 036378 chỉ có bounded passage BM25 đoạn 4. Đã có lead nên không tìm thêm legal passage bằng fallback. Reranker chưa được xem các đoạn pháp lý khác.

Scored pool 59 passages: 009880 rank45, score0.99142247; 036378 rank58, score0.96267307; cutoff rank10 score0.99858958. Top10 là10 án khác nhau, loại được giả thuyết passage trùng án chiếm chỗ trong query này. Nhưng A[21] có mục tiêu authority khác, nên rank thấp chưa chứng minh reranker sai ngữ nghĩa.

Chi tiết tất cả indexed passages, source hash/text/offset và term contributions: [lexical/lead-scores.json](lexical/lead-scores.json). Historical rerank: [evidence/a21-result.json](evidence/a21-result.json).

## 4. Kết luận và phạm vi chưa chứng minh

Ở đúng need A[20], cả lexical và dense xếp hai gold ngoài top100; mất trước fusion. Nội dung pháp lý đã indexed và đã được chọn làm best lead nếu xét riêng từng án. Ở query A[21] khác mục tiêu, hai gold qua fusion nhưng chỉ có một passage đại diện mỗi án; cả hai dưới cutoff rerank.

Toàn run15 queries: union mỗi kênh4/4gold, pool4/4, shortlist2/4, chọn cuối1/4. Vì vậy loss boundary aggregate sau rerank và thất bại theo intended need trước fusion cùng đúng, nhưng không được gộp thành kết luận duy nhất 'reranker làm sai'.

Chưa chạy embedding/rerank mới, chưa có counterfactual ngữ nghĩa hoặc end-to-end. Không đề xuất tăng top-k, đổi model/chunk/reranker từ riêng test này.

## 5. Các kiểm tra tiếp theo cần chạy model (chỉ đề xuất)

1. Giữ nguyên corpus, top100, fusion50, rerank10 và model. Dùng hai biến thể có source offsets rõ: một query giữ nguyên proposition pháp lý liên quan, bỏ facts riêng; một query cho mỗi authority với context trực tiếp của nó. Chỉ vài đối chứng đã định trước, không sweep query hàng loạt. So dense+lexical recall và tổng cost, không chỉ nhìn gold rank.
2. Riêng passage selection: giữ nguyên query A[21], rerank các passage đại diện cũ và các passage pháp lý đã indexed của cùng hai án. Đây là gold-aware oracle diagnostic, không phải kết quả integrated retrieval. Nếu đoạn pháp lý không được chấm cao hơn, thêm passage không chữa được ranking cho query đó.
3. Chỉ sau khi có cải thiện retrieval/shortlist, mới chạy review cuối trên cùng setup để đo TP/FP/FN. Không suy 'vào shortlist' thành 'được chọn đúng'. Cần case khác chưa dùng chẩn đoán để kiểm tổng quát trước production.

Các bước model trên chưa được Codex chạy; theo phân công hiện hành, nếu cần sẽ chuẩn bị lệnh cho AG/user. Toàn lượt điều tra này dùng0 request/token inference mới.
