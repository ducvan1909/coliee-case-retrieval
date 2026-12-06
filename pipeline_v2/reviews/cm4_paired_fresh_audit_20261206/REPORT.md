# Đánh giá fresh 053591: lỗi suy luận và điểm yếu pipeline

Ngày 06/12/2026. Run `cpu-qwen38-053591-paired-20261205-01`; manifest `7f705375360e7e5683b6ff7cba1748832bb260c4f0df9826281cef2349dcc8ae`.

Audit chỉ đọc artifacts đã có, viết báo cáo và scripts trong thư mục review mới. Không sửa production, gold, checkpoint, grants hoặc quyết định lịch sử; không gọi inference, embedding, reranker hay Modal mới.

## Kết luận

Run đã hoàn tất workflow và không tái diễn vòng lặp hàng trăm lượt. Tuy nhiên, có **hai vấn đề độc lập**: mất recall ở query/retrieval/shortlist, và chọn nhầm authority ở bước quyết định. Context mới giữ hai phía tốt hơn, nhưng chưa bảo đảm giữ đủ một đơn vị viện dẫn; model cũng vẫn suy luận sai khi bằng chứng phản bác đã hiện rõ.

**Phát hiện mới:** cả 4 file gold từng vào pool rerank qua ít nhất một query, nhưng chỉ 2 file qua shortlist. Riêng query đúng paragraph [20] vẫn không tìm được hai file thiếu trong kết quả 50 cases của cả hai nhánh. Vì vậy không thể nói chúng không được tìm thấy ở mọi query, cũng không thể quy toàn bộ lỗi cho reranker.

**Phần suy luận:** trong 16 positive decisions, review độc lập tìm được 7 bước suy luận sai rõ, 2 trường hợp attribution/pinpoint mơ hồ, 1 bridge chưa đủ, và 6 quyết định có cơ sở hoặc liên quan file gần trùng. Đây không phải semantic accuracy của toàn bộ 211 quyết định. Không đồng nhất 9 file ngoài gold với 9 authority sai.

## 1. Kết quả và bằng chứng đã kiểm

Đã kiểm chuỗi 2.985 sealed generations và tái dựng 3.589 events; đối chiếu result/raw/submission/bound plan/terminal review. Đã kiểm 440 source records với toàn văn gốc, hash và UTF-8 offsets. Reviewer độc lập đối chiếu actual model-visible payload của cả 16 select, không chỉ đọc refs trong terminal report.

| Chỉ tiêu | Kết quả |
|---|---:|
| Survey | Full 12.790/12.790 byte; 49 assessment turns + 1 closure |
| Gate entries | 64: 22 search_needed, 42 no_search_needed |
| Search query | 22, không còn pending/unfinished |
| Passage được rerank | 1.643 |
| Shortlist | 220 passages; 211 case–query pairs; 145 candidate files |
| Quyết định | 16 cites_B, 75 cites_other, 120 unresolved |
| Prediction | 11 file |
| Trúng gold theo file ID | 030760.txt, 038147.txt |
| Thiếu gold | 009880.txt, 036378.txt |
| Precision / Recall / F1 | 18,18% / 50% / 26,67% |

Prediction: 001136, 009546, 030760, 034675, 038147, 038483, 050745, 060350, 065916, 086229, 094029.

`gold_included:false` chỉ cho biết solver/export không chứa gold; không ngăn evaluator đọc gold riêng để tính điểm. Nhận định của AG rằng flag này làm chưa thể tính gold là quá rộng. Nhưng một query case không chứng minh cải thiện tổng quát hoặc kết quả đối chứng E1/E2.

Workflow complete vẫn đi cùng 120 unresolved và 20/22 query có ít nhất một unresolved. Đó là những quyết định thiếu chứng cứ đã được finalize, không phải 120 nhãn chắc sai; cũng không nên viết rằng mọi liên kết đã được giải quyết.

## 2. Hai án thiếu mất ở tầng nào?

Bảng dưới đếm file gold xuất hiện ở **ít nhất một query**, chưa khẳng định query đó đang tìm đúng authority tương ứng:

| Tầng | Số file gold còn xuất hiện |
|---|---:|
| Kết quả hai nhánh dual, sau fusion nội nhánh, 50 cases/branch | 4/4 |
| Union hai nhánh | 4/4 |
| Pool 50 cases đưa passage vào reranker | 4/4 |
| Passage đã được chấm score | 4/4 |
| Top 10 passages cho reviewer | 2/4 |
| Selected cuối | 2/4 |

### Với đúng paragraph [20]: mất trước reranker

Query `eea1aa37a7…`, source `[8168,8589]`, giữ cả hardship proposition, facts về establishment/Canada/Mexico và hai reporter 2008/1014, 2005/366. Model query gần như diễn đạt lại cả đoạn, chưa tách hai authority khỏi facts của query case.

Với query này, **009880 và 036378 không có trong 50 returned cases của cả retrieval_query branch lẫn source branch**, nên không đến union/pool/rerank. Đây là điểm yếu query và retrieval/fusion nội nhánh. Hiện có descriptors của raw lexical/dense wave, nhưng các blob chi tiết chưa được tải local; chưa đủ để quy riêng cho BM25, dense hay fusion nội nhánh. Không dùng ranks của run 03/12 để giả rank của run này.

### Qua các query khác: tìm thấy nhưng không được review

| Candidate | Query/source | Rank case trong nhánh | Pool rank | Best passage rerank | Qua shortlist |
|---|---|---|---:|---:|---:|
| 009880 | 96fe5a0206…, `[8868,9212]`, inner 2007 authority | Model: không có; source: 36 | 48 | 47/62 | 0 |
| 036378 | Cùng query 96fe5a… | Model: 42; source: 37 | 36 | 61/62 | 0 |
| 036378 | fe1d4395e5…, `[9774,9855]`, hardship/risk | Model: không có; source: 16 | 35 | 17/95 | 0 |

Origin traces cho thấy 009880 có passage BM25 rank 40 và dense rank 71 ở source branch 96fe…; 036378 có passage BM25 rank 24 và dense rank 49 ở source branch fe1d… . Rank của channel, case fusion và passage rerank dùng các đơn vị khác nhau, không phải một bảng score chung.

036378 còn có ở model branch query 69fea… rank 48 nhưng union rank 90, và query e9ad… rank 39 nhưng union rank 72: bị pool 50 cắt tại hai query đó. Nó không mất toàn run ở fusion, vì hai query khác vẫn đưa nó vào reranker.

**Không quy lỗi quá mức:** query 96fe… nhắm inner 2007 Harrington, còn 009880 là Lutfy 2005 và 036378 là Mosley 2008. Reranker xếp chúng thấp ở query này không tự chứng minh reranker sai ngữ nghĩa. Bảng trên chỉ xác định ranh giới mất global recall. Muốn sửa đúng tầng phải kiểm target/proposition và passage của đúng paragraph [20].

Một dấu hiệu khác: 030760 có source-branch case rank 1 ở outer Lagacé query e9ad…, nhưng passage tốt nhất rank 11 nên trượt top 10. Nó được chọn nhờ query 69fea… khác. Đây là độ nhạy của passage shortlist và query scope, chưa phải bằng chứng để tăng top-k.

Chi tiết cả 22 query: [RETRIEVAL_STAGES.json](RETRIEVAL_STAGES.json).

## 3. Survey và query: đã có cơ chế nhưng model chưa dùng đúng

| Quan sát | Ý nghĩa |
|---|---|
| Cả 22 needs có `a_supports=[]`; không có action group_source_needs | Attribution/citation supports đã có code nhưng không được chọn trong run. Host không thể ghép supports chưa được chọn vào source query. Đây không phải code ghép attribution làm rơi dữ liệu. |
| 17/22 needs đến từ ba paragraph [18], [21], [25]: 5 + 5 + 7 | Nhiều mảnh của chuỗi viện dẫn bị tìm và review riêng. Một số chỉ còn principle/supra. Không mặc định cả 17 đều thừa: có nested authorities thật; grouping phải đúng authority, không gộp cả paragraph theo chủ đề. |
| Writer context giữ lead-in nhưng source query vẫn rất ngắn | Display context khác retrieval target. Giữ text không tự tạo quan hệ attribution chưa được chọn. |
| Query thêm identifiers ngoài visible source | Need f673da… viết “Baker … 2006 SCC 9 … para 75”, trong khi visible writer text chỉ nói Baker/Suresh/Décary, không có các identifiers đó. Need f443… cũng thêm full title/reporter ngoài source. Đây là lỗi source grounding của model; không phải host tự đổi query. |
| Query [20] giữ facts và hai authorities cùng một chuỗi | Có thể làm tín hiệu tìm kiếm nghiêng về facts/chủ đề hơn authority. Cần đối chứng nhỏ để kiểm; chưa chứng minh chỉ bỏ Mexico sẽ sửa được lỗi. |

Một tiến triển thực: “She concluded…” `[4178,4256]`, từng tạo false search need trước, lần này được đánh dấu no_search_needed với lý do mô tả findings của officer. Chưa thể tách riêng tác dụng của context fix khỏi model/fresh trajectory vì chưa có matched ablation.

Nguồn đầy đủ: [SOURCE_NEEDS.json](SOURCE_NEEDS.json), [SOURCE_GATE.json](SOURCE_GATE.json).

## 4. Lỗi suy luận khi evidence đã đủ

| Nhóm lỗi | Ví dụ đã kiểm | Nguyên nhân trực tiếp |
|---|---|---|
| Candidate trích authority khác nhưng bị coi là authority đó | 001136 ×2, 060350 | Model thay “authority query case dẫn là candidate” bằng “candidate có đúng lời authority”. Header Kelen/Layden-Stevenson và quote lead FCA đều đã visible. |
| Cùng judge/topic được dùng thay identity | 034675, 065916 | Query nêu Lagacé 2008, candidate opening nêu January 8, 2009. Model vẫn chọn; có reason thêm same parties nhưng không có bridge. |
| Facts query case bị gán cho authority | 038483 ở query case [17] | Source nói “In the case at bar”, WHO/Mexico và reporter 2004; candidate là quyết định 2008 về người Jamaica. Model dùng “identical facts” để chọn. |
| Quote match thắng identity mismatch | 094029 | Query Décary, candidate Harrington 2006 đã visible; model vẫn chọn nhờ quote. Đồng thời candidate quote lead thiếu, nên đây còn có packet gap. |
| Bridge chưa đủ | 009546 | Cùng năm, court và rule không chứng minh reporter 2008/601 là candidate. Không tự nối reporter khi source không có phép nối. |

Actual frozen prompt đã cảnh báo quote alone, third-case quotation, shared judge/topic không đủ và phải kiểm counterevidence. Chưa có cơ sở nói chỉ thiếu một câu nhắc. Lặp lại lời nhắc không phải giải pháp đã được chứng minh.

Current `prompt_profiles.py` đã khác pin của run; audit đọc instructions trong manifest đã freeze, không dùng prompt hiện tại để suy input lịch sử. Chưa có bằng chứng phân rã nguyên nhân nội tại theo model size, quantization hay reasoning mode.

Chi tiết actual requests/windows và cách phân loại 16 positives ở [DECISION_REVIEW.md](DECISION_REVIEW.md); raw decisions ở [SELECTED_DECISIONS.json](SELECTED_DECISIONS.json).

## 5. Điểm yếu pipeline tạo hoặc giữ lỗi

### 5.1 Giữ cửa sổ đã đọc chưa bảo toàn đơn vị viện dẫn

**094029:** matching passage `[34242,35527]` bắt đầu giữa quotation. Đoạn [23] từ byte 33472 giới thiệu Décary/FCA 2002 không vào ba requests của cặp này. Retention không đánh rơi đoạn đã đọc; đoạn đó chưa được đọc. Cần kiểm đơn vị gồm quote lead, speaker và citation, không chỉ tăng byte window.

**038147:** positive packet có inner 2007 introduction `[8868,9212]`. Unresolved packet cùng file có outer Lagacé lead và supra quote nhưng thiếu đúng đoạn inner này. Model gán supra cho outer rồi thấy mâu thuẫn judge/date. Đây là loss về quan hệ nguồn kết hợp với lỗi suy luận; không phải model-only với đủ attribution. File vẫn được chọn cuối nhờ query khác nên không gây final FN ở đây.

### 5.2 Shared writer context có thể mang nhiều nhu cầu khác nhau

`writer_source_v1` đóng băng mọi query case excerpt thực visible cho writer rồi chuyển sang reviewer. Đó là đúng contract đã chốt và giữ provenance. Nhưng writer batch có ba primary xa nhau thì mỗi need vẫn nhận cả ba.

Ví dụ need [15] mang context [15], [17], [25]; need [20] cũng mang mảnh Décary [25]. Có 5 needs ngoài paragraph [25] mang context `[10475,10691]` của paragraph đó. Cả 22 needs có context ngoài anchor/supports, nhưng nhiều context là cầu nối hợp lệ; không gọi cả 22 là contaminated.

Prompt nói displayed context không mở rộng target. Tuy vậy, các context refs được phép chọn làm query evidence, nên model vẫn có thể nhảy scope. Chưa có ablation để khẳng định FP cụ thể do extra context; đây là rủi ro thiết kế và token overhead đã quan sát, không phải kết luận nhân quả cho mọi lỗi.

### 5.3 Union positive giữ lỗi; thiếu báo xung đột cùng target

Host kiểm refs, roles và binding, không chứng minh identity. Một positive hợp lệ protocol được giữ trong prediction. Cùng bound hypothesis Lagacé 2008 có thể chọn cả 050745 năm 2008 lẫn 034675/065916 năm 2009. Level hypothesis có thể chọn outer Level và inner Rothstein.

Hiện chưa có conflict summary cho các identity khác nhau được chấp nhận ở **cùng hypothesis**. Không sửa bằng majority vote giữa queries: cùng file có thể đúng ở scope này và sai ở scope khác. Cũng không ép một file/target vì có duplicates và multi-authority scope. Trước mắt có thể báo conflict từ metadata sẵn có, giữ nguyên quyết định gốc.

### 5.4 Tool menu cho phép đề xuất không hợp lệ, host từ chối sau lượt có phí

38/897 actions bị từ chối: 16 release_requests dùng sai key; 17 conclude_candidate và 5 request_identity_check còn requested evidence chưa nhận/release. Model dùng target/source alias làm request_key là lỗi tuân thủ protocol. Pipeline góp phần vì field string tự do, release controls vẫn hiện khi không có pending scope và mixed identifier families. Không thấy alias decoder phục hồi sai key.

Host gate chặn đúng; không nên bỏ validation. Đề xuất cơ học: enum theo pending keys, chỉ đưa control khi có scope hợp lệ; giữ route explicit release + conclude. Không ẩn mọi conclusion và không ép model tự kết luận.

Các lượt lỗi dùng 235.788 input / 3.784 output token, 409,19 giây provider / 573,48 giây transport. Có 8 lỗi mà action tiếp theo vẫn lỗi. AG nói mọi lỗi tự sửa ngay lượt sau là quá mạnh; `retries:0` cũng không có nghĩa không mất thêm lượt sửa lỗi.

### 5.5 Reason ngắn nhưng thường chưa hoàn chỉnh

87/211 final reasons dài đúng 240 ký tự, gồm 10/16 positives; nhiều reason kết thúc giữa từ/câu. Raw của 009546 đã kết thúc “Candidate r6 states:”, finish_reason=stop, chỉ 135 output tokens. Không phải chạm 1.024 output tokens hoặc host cắt chuỗi sau khi model trả.

Đây là giới hạn schema/decoder và cách model viết reason, làm audit khó; chưa chứng minh cap 240 gây label sai. Ưu tiên reason compact nhưng đủ một bridge/contradiction trước khi đề nghị tăng cap.

Chi tiết protocol và thời gian: [OPERATIONS_REVIEW.md](OPERATIONS_REVIEW.md), [ACTION_ERRORS.json](ACTION_ERRORS.json).

## 6. File duplicates và gold phải báo riêng

030760–050745 gần trùng, cùng judge/date/counsel; 034675–065916 cũng gần trùng. Với whitespace normalization, SequenceMatcher lần lượt khoảng 0,9621 và 0,9980; bỏ thêm FRAGMENT_SUPPRESSED/whitespace/lowercase cho khoảng 0,99853 và 0,99995. Normalization khác nhau cho tỷ lệ khác nhau, không tự thành quyết định gộp authority.

050745 được chọn cùng 030760 là khác biệt file ID đáng báo; chưa đổi gold hay điểm. 038483 có Level/medical-report context, còn 086229 có Rothstein quote/pinpoint phù hợp nhưng khác outer name. Đó là tình huống nguồn thật có outer/inner ambiguity. Không đếm chín benchmark false positives thành chín semantic errors; chưa thể tính accuracy cho 145 hoặc 211 từ các trường hợp đã review.

## 7. Vận hành: loop đã khác, nhưng latency và monitoring còn yếu

55 request có warning; max cycles=3, no_progress=5. Cả sáu episode AG nêu đều conclude_candidate thành công ngay action kế rồi rời candidate; không có hai lượt tiếp tục lặp sau threshold 3/6. Không gọi stop là phù hợp rule đã chốt. State transition thành công không chứng minh decision đúng.

| Khoản | Đã đối soát |
|---|---:|
| Controller | 897 calls; 4.068.194 input; 55.802 output |
| Embedding | 44 calls; 3.502 input |
| Reranker | 22 calls; 514.425 input |
| Tổng model/helper calls | 963; thêm CPU là 964 |
| Tổng input/output | 4.586.121 / 55.802 |
| Controller provider / transport | 6.621,36 / 10.690,41 giây |
| Worker wall | 12.087,58 giây, khoảng 3 giờ 21 phút 28 giây |
| Tiền, GPU/CPU billing | Chưa xác minh |

1.860 submission descriptors không phải 1.860 calls: 897 controller calls có hai provenance records ở effects/native, cộng 66 helpers. Không cộng hai lần.

Helpers có provider time 38,21 giây nhưng wave wall khoảng 571,94 giây. Code queue GPU rồi làm CPU lexical trước collect nên observed wait không thuần GPU/RPC. Chênh controller transport–provider khoảng 4.069,06 giây cũng chưa đủ phân rã để quy cho một tầng.

Final monitor backfill mất khoảng **64 phút 37 giây**: 47 phút 55 giây dựng checkpoint trace và 16 phút 42 giây tải logs. Đây là việc thu evidence sau inference, không phải thêm một giờ model. Có 964 call-log files nhưng 958 rỗng, 6 có entries; container-only logs cần app logs riêng.

Cache tránh tải lại bytes, nhưng monitor vẫn duyệt mọi generation, dựng lại lịch sử và fetch full time range tuần tự. Quick trace đã tách log fetch nhưng chưa có incremental frontier. Đây là điểm yếu observability/host cost, không phải lỗi suy luận model.

## 8. Thứ tự xử lý đề xuất — chưa triển khai

| Ưu tiên | Việc nên làm | Tiêu chí |
|---|---|---|
| 1 | Thu raw lexical/dense/fusion của đúng query [20] theo descriptors đã seal | Xác định channel → fusion → pool. Không tăng top-k để che loss. Read-only download không cần inference; hiện blobs chi tiết chưa có local. |
| 2 | Kiểm riêng query supra antecedent và candidate quote lead | Dựng packet 094029/038147 từ nguồn thật/offsets; bổ sung đúng cầu nối rồi đo prompt fit. Nếu chạy model đối chứng, dùng gói AG hữu hạn riêng, cùng model/cutoffs. |
| 3 | Rà source/query [18], [21], [25] và [20] | Dùng supports/grouping hiện có, không mặc định mỗi câu là một need hoặc gộp cả paragraph. Thử ít query có nguồn rõ, tách hai authority khỏi facts; đo trước khi chốt fix. |
| 4 | Siết release-request schema/menu | Enum đúng pending keys, control hợp lệ; kiểm regression của 16 release failures và 22 pending-read failures. Không thêm field reasoning hay lượt model. |
| 5 | Báo conflicting identities cùng bound hypothesis và file gần trùng | Tận dụng metadata hiện có, không tự gộp gold, vote giữa scope khác hoặc auto-park candidate. |
| 6 | Đo/tối ưu incremental monitoring và phase timings | Tách frontier, trace projection, log backfill; giữ raw bất biến. Chưa quy chậm cho GPU hay tăng concurrency khi thiếu timing. |

Bảy positive có counterevidence đã đủ phải được đo riêng ở decision step; không coi thêm context hoặc lặp prompt là đã sửa. Không triển khai các đề xuất, mở run mới hoặc đổi phân công Codex/AG trong lượt audit này.

## Evidence và giới hạn

[SUMMARY.json](SUMMARY.json) chứa số tái tính; [RETRIEVAL_STAGES.json](RETRIEVAL_STAGES.json) chứa ranks của 22 queries; [SOURCE_NEEDS.json](SOURCE_NEEDS.json) và [SOURCE_GATE.json](SOURCE_GATE.json) giữ nguồn và queries; [DECISION_REVIEW.md](DECISION_REVIEW.md) cùng [OPERATIONS_REVIEW.md](OPERATIONS_REVIEW.md) ghi review độc lập/request IDs; [VERIFICATION.json](VERIFICATION.json) khóa hashes và các kiểm cuối.

Chưa validate từng raw helper response hoặc billing; một số raw-channel blobs chỉ có descriptors local. Không live RPC để khẳng định owner/apps hiện tại. Source/hash/offset/schema PASS không chứng minh semantic correctness. Chưa có model/query ablation mới; không quy thay đổi chất lượng toàn run cho riêng một thay đổi.
