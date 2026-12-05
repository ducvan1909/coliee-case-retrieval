# Báo cáo riêng: điểm yếu của lượt replay — 04/12/2026

Run: `cpu-query-replay-cpfix-053591-20261204-01`; bundle `84d9a2ad857dfcbbeaf9c3cc`. Đây là audit artifact đã chạy, không sửa production/gold/owners, không deploy hoặc inference. Kết quả chính thức: partial; TP1/FP6/FN3; F1 18,18%. Không coi hoàn tất workflow của một query là đủ bằng chứng ngữ nghĩa.


## Kết luận chính và cách đọc báo cáo

Lượt chạy đã kết thúc và thu đủ artifact, nhưng chỉ hoàn tất review 19/21 nhu cầu. Có ba nhóm hạn chế cần xử lý độc lập:

1. **Model suy luận sai hoặc khẳng định vượt bằng chứng:** nhầm tầng viện dẫn, tự nối reporter/judge, dùng câu trích giống nhau để khẳng định identity.
2. **Pipeline chưa đưa đúng bằng chứng hoặc chưa giữ đúng trọng tâm:** context của query generation không được chuyển đầy đủ sang review; thiếu identity/ngày của A; packet identity bị đóng với ít lựa chọn; permit mới vẫn đi cùng anchor của query trước.
3. **Giới hạn retrieval, dữ liệu và đánh giá:** query A[20] không kéo được hai án đích; các query khác tìm được nhưng passage rơi ngoài shortlist; near-duplicate file làm benchmark file-ID khác với đánh giá authority; một case replay chưa chứng minh cải thiện tổng quát.

**Mức độ kết luận:** “đã xác nhận” nghĩa là thấy trực tiếp trong source, artifact hoặc actual model input/raw reply. “Cơ chế có thể góp phần” nghĩa là cấu trúc có thể gây lỗi nhưng chưa có đối chứng để đo tác động. “Chưa chứng minh” không được dùng làm căn cứ tự động sửa model, top-k hoặc gold.

| Mã | Điểm yếu | Tầng | Bằng chứng chính | Mức kết luận |
|---|---|---|---|---|
| W01 | Scope survey cũ giữ nguyên, thiếu supports/grouping | Chọn nguồn | 21/21 search needs không có supports; replay không được thay source choices | Đã xác nhận giới hạn phạm vi test |
| W02 | A[20] trộn hai authority với facts; query đích không tìm thấy hai gold | Query/retrieval | Hai branch đều vắng 009880/036378 ở các channel đã lưu | Đã xác nhận biên mất; nguyên nhân từng thành phần chưa đo |
| W03 | Passage có liên quan vẫn rơi ngoài top 10 | Rerank/shortlist | Best ranks của ba FN: 49/13/15; paragraph 23 của030760 ở đúng need Lagacé rank 14 | Đã xác nhận biên mất; chưa cô lập lỗi scoring |
| W04 | Context phục hồi khi sinh query không đi hết tới judgment | Evidence packet | Packet Lord Loreburn không có lead-in Level; source review chủ yếu giữ proposition | Đã xác nhận input thiếu; tác động từng nhãn cần phân xử |
| W05 | Metadata A không có trong các packet identity đã kiểm | Evidence packet | Năm packet nghi ngờ không có ngày/identity A | Đã xác nhận trong mẫu kiểm; không khái quát mọi request |
| W06 | Identity packet chỉ cho kết luận ở lượt cuối | Action/schema | `identity_only` chỉ có `conclude_candidate` | Đã xác nhận; model vẫn có thể chọn unresolved |
| W07 | Model bịa hoặc suy diễn identity bridge | Suy luận | 5 positive pairs có reason unsupported/invalid | Đã xác nhận reason lỗi; không đồng nghĩa cả5 label sai |
| W08 | Permit mới xuất hiện cùng query anchor cũ và thiếu compute readiness | Điều phối/input | Hai lượt defer234/235 giữ risk/hardship anchor khi chọn need A[25] | Đã xác nhận input; tác động cần đối chứng |
| W09 | Có thể finish khi còn deferred needs | Completion policy | Lượt515 thấy deferred_count2, finish/resume đều được phép, raw chọn finish | Đúng contract hiện tại nhưng chưa bảo đảm exhaustive review |
| W10 | Ref/scope PASS bị hiểu nhầm thành semantic identity PASS | Validation | Host kiểm provenance; identity role do model gán | Ranh giới thiết kế đã xác nhận |
| W11 | Một positive sai có thể tồn tại trong union cuối | Final selection | Prediction union các `cites_B`; quyết định từng need đã khóa | Cơ chế đã xác nhận; không coi mọi mixed label là mâu thuẫn |
| W12 | File-ID, unresolved và chi phí dễ bị diễn giải quá mức | Evaluation/observability | 050745 gần trùng030760;103 unresolved;515 calls không phải 515 judgments | Giới hạn đánh giá đã xác nhận |

**Thứ tự ưu tiên đề xuất:** W04–W08 và W07 trước; W02/W03 kiểm bằng đối chứng riêng; W09 cần chốt chính sách hoàn tất. W10/W12 cần báo đúng ý nghĩa, không tự biến host thành bộ phán xử luật. Đây là đề xuất, chưa triển khai sửa đổi.

## Phạm vi evidence

- Terminal review SHA256 `b0fdeebd5b6f601463adae9924a2290dabd18116f6b39accc83db0782576a76d`; result SHA256 `423b95eff39839847b04ae0f2f102a7ea30820dc12cbf9c535aa57e4777e258d`.
- Audit trước giữ 420 checkpoint đầu có seal/parent chain, 42 hybrid results, 21 prepared pools, 21 cached results; xem [inventory retrieval](G:/Git/coliee-case-retrieval/cache/cm4-replay-postrun-audit-20261204/inventory.json) và [số liệu từng tầng](G:/Git/coliee-case-retrieval/cache/cm4-replay-postrun-audit-20261204/retrieval-stage-audit.json).
- Audit này đọc thêm checkpoint chọn lọc và blob sealed, khôi phục **18 actual model payloads** từ effect attempts. Kiểm payload SHA256 và rendered-prompt SHA256 với frozen request spec; raw replies được giữ nguyên. Không nhầm `manifest.context` nội bộ (rộng hơn) với actual payload đã compact model nhận. `packet-inventory.json`, `effect-selection.json`, `defer-packet-index.json` và `verified-payloads/` lưu đường kiểm chứng. Một số manifest bổ sung chỉ dùng tìm trạng thái chuyển tiếp, không tính là actual payload đã kiểm. Các đường dẫn packet trong đoạn này thuộc thư mục `G:/Git/coliee-case-retrieval/cache/cm4-replay-deep-audit-20261204/`.
- Đọc toàn bộ 182 decision records/128 unique candidate files, kiểm 10 positive pairs và đối chiếu exact packets của các lỗi nghi ngờ. Hai review độc lập phụ trách semantic và kiến trúc; không suy ra tỷ lệ semantic accuracy cho toàn bộ 182 từ mẫu packet.

## 1. Survey/nhu cầu: giới hạn kế thừa, chưa phải test fresh pipeline mới

Replay giữ 54 lựa chọn nguồn từ survey cũ: 21 search, 33 screened. Cả 21 search needs không có `a_supports`, không grouping. Nguồn/hash/offset hợp lệ, nhưng giữ nguyên lựa chọn này cũng giữ nguyên vấn đề scope/attribution cũ. Query regeneration không được sửa lại source choice. Vì vậy lượt này không kiểm nghiệm được lợi ích của attribution composer khi supports rỗng, hoặc chất lượng một fresh survey mới.

A[18], A[21], A[25] có outer authority và quotation lồng nhau, nhưng nhu cầu cũ bị chia nhỏ. Đôi lúc query mới khôi phục tên outer authority (ví dụ Level cho anchor bytes7125–7213), trong khi review vẫn bắt đầu từ anchor/supports cũ. Context hiểu được lúc tạo query không tự chuyển thành packet quyết định.

**Phân loại:** output chọn scope của model survey cũ + giới hạn replay đóng băng lựa chọn; không quy thành lỗi của model sinh query mới hoặc coi code attribution không chạy.

## 2. Query và lexical/dense: target A[20] vẫn chưa được phục vụ tốt

A[20] bytes8168–8589 có cả hai reporter `[2008] F.C.J. No.1014` và `[2005] F.C.J. No.366`, cùng facts Canada/Mexico. Source query giữ toàn đoạn; generated query tiếp tục cùng sự trộn này. Cả009880/036378 đều không xuất hiện trong ba raw channel đã lưu của hai branch ở query `72c5140db8b7`.

**Đã chứng minh:** mất ở retrieval trước fusion đối với query đích này; không phải do controller reject. **Chưa chứng minh:** từng thành phần facts, authority suppression hoặc cách diễn đạt query đóng góp bao nhiêu; chưa có term/query ablation. Sinh câu dài hợp lệ chưa giải quyết được quan hệ authority.

Dual retrieval hoạt động thật:42 embedding calls cho21 parent needs;21 reranker calls. Không phải nhánh query model bị bỏ qua.

## 3. Fusion, passage selection và shortlist

Đếm case-query occurrences trên 21 parent needs (có ở một trong hai branch); đây không phải21 gold targets độc lập. Bảng không chứng minh từng gold là authority đúng cho mọi query mà nó xuất hiện.

| File | Case BM25 | Passage BM25 | Dense | Sau branch fusion | Dual union | Pool rerank | Shortlist | Select |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|009880|1|2|2|1|1|1|0|0|
|030760|9|9|9|7|7|7|0|0|
|036378|3|4|2|3|3|2|0|0|
|038147|3|3|3|3|3|3|2|2|

Đã chấm 1.452 passages; cutoff cuối top 10 passages rồi deduplicate cases. 009880 best rank49,030760 rank13,036378 rank15. 030760 ở đúng need Lagacé có paragraph 23 khớp A nhưng rank 14;050745 gần trùng được rank 2 nhờ một passage khác chỉ hỏi chung về wrong standard/risk/hardship. Cùng paragraph 23 của050745 lại rank 33. Đây là bằng chứng ranking chưa bảo toàn tốt passage/identity liên quan; chưa cô lập nguyên nhân ở model reranker, suppression, input passage hay scoring objective.

Điểm cần sửa trong cách diễn giải kết quả:009880/036378 vào pool ở A[21] không có nghĩa chúng phải đứng đầu vì A[21] có target khác. **Biên mất sau rerank là quan sát; không tự động là semantic error của reranker.**

Không quy lỗi lần này cho dedup:210 passage slots có8 duplicate-case slots; khi dùng nguyên score cũ nhưng chọn10 unique cases trước, vẫn không thêm gold nào. Best case ranks009880/030760/036378 là43/12/15. Phép kiểm chỉ đổi cách đọc kết quả offline, không thay runtime hoặc chạy model.

## 4. Input cho quyết định: các thiếu hụt pipeline đã xác nhận

1. Candidate review khởi đầu từ proposition/supports, không phải toàn paragraph query generator đã thấy.177/182 final scopes giữ đúng proposition ban đầu; không đồng nghĩa177 đều thiếu context, nhưng làm context phục hồi ở generation không tự được dùng lúc quyết định.
2. Cả năm exact packet semantic nghi ngờ không có ngày/identity của A. Do đó B năm 2011/B năm 2012 sau A năm 2010 là counterevidence có trong corpus nhưng **không thể nói model bỏ qua ngày A đã thấy**. Đây là thiếu input; model vẫn phải tránh tự khẳng định identity không có căn cứ.
3. Packet `febe72105817` chỉ có A7310–7619 (Lord Loreburn/H.L. p182), không có lead-in Level. Target đã gắn `bound` nhưng bound là assertion có nguồn/span, không chứng minh model đang nhận diện đúng tầng authority.
4. Lượt `identity_only` chỉ còn action `conclude_candidate`; không có đọc thêm/return ở chính lượt đó. Model còn lựa chọn `unresolved`, nhưng không thể tự bổ sung attribution thiếu trong lượt đã đóng packet.
5. `identity_refs` là role model gán; host kiểm received refs,case,hash,scope,không kiểm truth ngữ nghĩa. Một B passage có thể hợp lệ ở role identity mà không thực sự nhận diện B. Đây là ranh giới thiết kế, không phải verifier độc lập đã xác nhận identity.

Không có evidence compaction cắt mất text đã được chọn trong năm packet. Vấn đề quan sát được chủ yếu nằm ở **chọn scope/evidence trước khi compact**, không đủ cơ sở đổ cho compact hoặc token truncation. Các raw reply đã kiểm kết thúc `stop` và parse được.

## 5. Lỗi suy luận khi model có thể tránh suy diễn

| Pair | Suy luận không được evidence hỗ trợ | Phân biệt với giới hạn input |
|---|---|---|
|017879 /87934ecb8f4f|B nói rõ trích Federal Court of Appeal; model cũng thừa nhận nhưng vẫn dùng quote giống nhau để select B.|Lỗi suy luận attribution rõ, độc lập với ngàyA bị thiếu. Không dùng hard rule B dẫn C thì luôn loạiB.|
|050890 /5c45b3d65499|Khẳng định Mancia/B có reporter324FTR71; exact packet không cung cấp phép nối đó.|Có thể identity thật cần mapping khác; đã xác nhận bịa bridge trong reason, chưa mặc nhiên mọi label sai.|
|009546 /d5f7f3524b3f|Khẳng định judge khớp dù phíaA chỉ có citation2008FCJ601, không có judge.|Model phải giữ uncertainty thay vì tự tạo identity link.|
|021169 /5303aee1cc8b|Gọi B là Level mà không có identity evidence; passage38 chỉ cùng nguyên tắc.|Full corpus B2011>A năm 2010, nhưng Adate không được đưa vào packet; đây vừa unsupported model assertion vừa missing input.|
|086229 /febe72105817|CảA/B trích Lord Loreburn nên kết luận B chính là source.|Reason sai tầng; pipeline cũng bỏ outer Level. Chưa kết luận label sai nếu B thực ra chính là outer Level.|

10 positive pairs/7 files:3 pairs có evidence identity tốt (050745,038147×2);2 plausible chưa xác minh outer Level (086229×2);5 có invalid/unsupported reasoning trong bảng. **Không chuyển thành “5 label sai” hoặc “6 benchmark FP đều sai authority”.**050745 gần trùng gold030760 là vấn đề file-ID benchmark, giữ nguyên gold/score.

103 unresolved / 182 pairs (36 target bound, 67 unbound) không phải103 lỗi suy luận.62 không dùngBrefs,102 không dùngidentityrefs là refs cuối được chọn, không chứng minh input không có B evidence. Schema có thể buộc unresolved khi target unbound; chưa đọc đủ103 exact packets để biết do thiếu input hay model đánh giá quá thận trọng.37 reasons dài đúng240ký tự; cap này giới hạn giải thích audit, chưa có bằng chứng nó gây nhãn sai.

## 6. Hoãn và finish: lỗi suy luận cục bộ, khả năng gây lẫn của input, và policy cho phép partial

Đã đọc actual payload/raw của hai lượt:

- New request234 `99d9bf1e…`: thấy permitA[25]“alert,alive,sensitive” tới trẻ em; model hoãn vì không nói về risk distinction.
- New request235 `c1cf4710…`: thấy permitA[25]tòa không cân lại weight; model hoãn vì cần keywords procedural fairness.

Cả hai actual payload vẫn có `query_anchor`A[21]bytes9774–9855 và excerptA9212–9918 của query risk/hardship vừa review. Chọn permit là công việc tìm authority của từng nguồn, không đòi mọi permit phục vụ chủ đề query trước. Model đã dùng sai tiêu chí trong reason; input cũng giữ trọng tâm query cũ trong khi hiển thị permits mới. Đây là cơ chế gây lẫn có evidence, nhưng chưa có đối chứng cho tỷ lệ tác động.

Các permits không hiển thị retrieval_query đã sinh, cache readiness hoặc shortlist đã materialize. Tool search chỉ nhận source_need_ref: model không cần tự viết query nữa, nhưng vẫn có lựa chọn defer vì search_terms_unclear. Vì thế phải tách (a) model không dùng đúng phạm vi task và (b) affordance/visibility chưa phản ánh compute đã sẵn sàng. Không khẳng định việc thêm cache field chắc chắn sửa được.

Request 515 `1d2ef60f…` raw là finish_case_review(reason=complete_policy). Payload ghi source_gate_permits{},deferred_count2,complete_policy_allowedtrue; có cả hai resume actions. Tool finish cho phép full/partial coverage. Model chọn dừng; host chuyển stop sangpartial_source_survey, giữ unresolved needs. Đây **không phải model/runtime báo hoàn tất toàn án sai**. Pipeline hiện không bắt buộc exhaustive consumption các cached needs trước partial finish.

Hai deferred shortlists không chứa ba FN file hiện tại. Buộc tiêu thụ nốt chỉ giải quyết completeness của lượt chạy, chưa có evidence cứu recall ba FN.

## 7. Chi phí và giới hạn đánh giá

Phát sinh 515 controller requests, không phải 515 legal judgments:182 open passages +182 conclude +48 identity packet requests +24 read A context +19 identity reads +19 search +19 context pages +19 query conclusions +2defer +1stop. Query generation21 calls tính riêng. Cumulative544 controller includes29 survey historical.

New tokens2.125.654input/30.645output gồm generation18.356/1.220,review1.642.729/29.425,helpers464.569/0. New controller transport5943,07s,provider báo3402,45s; chênh2540,62s chưa được quy riêng cho polling/checkpoint/queue. Không gọi tất cả là GPU compute/model reasoning. `repeated_source_refs=650` không phải650 tokens hoặc chi phí thừa đã đo.

Replay là một case discovery, source selection cũ,19/21 consumed và nhiều uncertainty. Không phải controlled before/after đủ kết luận model/query mới làm chất lượng tốt/xấu nói chung. File-ID benchmark còn chịu nearalias050745/030760. Checkpoint/decoder/P10 protocol đã hoạt động trong lượt này; không có evidence schema truncation hay hết quota gây stop.

## Thứ tự xử lý đề xuất, chưa triển khai

1. Packet judgment: đảm bảo evidence outer attribution và A self-identity thực sự được đưa tới lượt quyết định; tránh đóng identity_only khi packet còn thiếu phần cần phân xử. Giữ semantic target do model quyết định, không thêm field lý do hoặc một lượt model bắt buộc mới.
2. Phân xử suy luận: dùng exact packets đã bắt được làm regression gồm positive/negative/unresolved; đánh giá model có thôi bịa reporter/judge và giữ đúng outer/inner target. Không chỉ thêm lời nhắc vốn đã có, không hardcode từng case.
3. A[20]query: thử rất ít query source-grounded để tách hai authority khỏi facts, đo channel ranks dưới cùng cutoff trước khi đổi top-k. Đây là test bổ sung cần authorization riêng cho inference/helpers nếu chạy thật.
4. Passage/rerank: giữ nguyên queries/candidates, kiểm score passage nhận diện/quote đúng với top 10 passage chung chủ đề; phân biệt target match với topical similarity và nearalias. Chưa tăng cutoff.
5. Workflow/UI: làm rõ permit hiện hành so với queryanchor trước, và decision policy cần exhaustive review hay cho phép partial. Đây là thay đổi contract cần chốt; không âm thầm bỏpartial hoặc giả complete.

Mỗi tầng có thể gây lỗi độc lập. Sửa model đơn thuần không mang lại những án chưa lọt shortlist, trong khi sửa retrieval đơn thuần không ngăn chọn sai authority khi bằng chứng đã đủ.

## 8. Final selection: vì sao một positive sai có thể tồn tại đến cuối

Quyết định được khóa theo từng source need/candidate pair. Prediction cuối là union các candidate có ít nhất một quyết định `cites_B`. Vì thế một positive sai ở một need vẫn có thể đưa file vào prediction, dù file đó bị not_select ở các need khác. Đây không tự động là lỗi gộp: A có thể dẫn nhiều authority khác nhau, nên hai need khác nhau có nhãn khác nhau là hợp lệ.

Điểm yếu cần quản lý là **độ nhạy với một positive thiếu căn cứ**, không phải thay union bằng biểu quyết đa số. Với182 pairs nhưng128 unique candidate files, cần báo đồng thời chất lượng pair và kết quả file. Không dùng số10 positive pairs làm số10 authority độc lập.

Code liên quan: [citation_contract.py](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/citation_contract.py), [passage_review.py](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py).

## 9. Tiêu chí kiểm chứng cho bước tiếp theo

| Phạm vi | Đối chứng tối thiểu | Giữ cố định | Đo gì để biết thay đổi có ích |
|---|---|---|---|
| Packet attribution/identity | Packet hiện tại so với packet có outer lead-in, attribution trước/sau quote và A self-identity có nguồn | Cùng cặp A/B, cùng source offsets, model và nhãn benchmark | Identity assertion có evidence; tỷ lệ chọn sai/đúng/unresolved; token input/output, request và latency |
| Suy luận | Dùng mẫu đã bắt lỗi, kèm positive và unresolved hợp lý | Cùng evidence và cutoff | Bớt reporter/judge bridge không có nguồn mà không bác nhầm A→B khi B dẫn C |
| Query A[20] | Một số ít query phân biệt hai authority với facts | Cùng corpus/channel cutoff/model retrieval | Rank của009880/036378 ở từng channel, fusion, pool; không chỉ nhìn final F1 |
| Passage/rerank | So passage paragraph 23/12 với các passage đứng đầu trên cùng candidate pool | Cùng query/pool/model reranker | Passage đích được giữ hay mất; sai khác do passage input/suppression; token và latency |
| Permit navigation | Đối chiếu input chọn permit có/không giữ trọng tâm query cũ và có thông tin query sẵn | Cùng source choices và compute results | Số defer không phù hợp, đủ21 needs được tiêu thụ hay lý do partial có căn cứ |
| Completion | Chốt rõ exhaustive review hay cho partial có chủ ý | Không sửa source/gold hoặc giả hoàn tất | Workflow completion riêng, semantic sufficiency riêng; lý do dừng và work còn lại minh bạch |

Các đối chứng có model/helper calls mới phải được giao và cấp phạm vi riêng; audit này không chạy chúng. Không thêm field reasoning hoặc một lượt giải thích bắt buộc chỉ để làm báo cáo trông đầy đủ hơn.

## 10. Evidence index để tái kiểm tra

| Artifact | Nội dung |
|---|---|
| [result.json](G:/Git/coliee-case-retrieval/cache/cm4-prepared/0d9d2632e0d5f468ac7b5e23-51e845e0fbdb/execution/result.json) | Status, final, usage, remaining allowance và component cost |
| [terminal-review.json](G:/Git/coliee-case-retrieval/cache/cm4-prepared/0d9d2632e0d5f468ac7b5e23-51e845e0fbdb/execution/terminal-review.json) | 19 queries,182 pair decisions,source records,source need trạng thái cuối |
| [evaluation.json](G:/Git/coliee-case-retrieval/cache/cm4-prepared/0d9d2632e0d5f468ac7b5e23-51e845e0fbdb/execution/evaluation.json) | Benchmark file-ID và giới hạn đánh giá |
| [retrieval-stage-audit.json](G:/Git/coliee-case-retrieval/cache/cm4-replay-postrun-audit-20261204/retrieval-stage-audit.json) | Count/rank từng gold qua21 parent queries và hai cached needs chưa tiêu thụ |
| [packet-inventory.json](G:/Git/coliee-case-retrieval/cache/cm4-replay-deep-audit-20261204/packet-inventory.json) | Generation và blob descriptors của đợt xuất16 packets ban đầu |
| [effect-selection.json](G:/Git/coliee-case-retrieval/cache/cm4-replay-deep-audit-20261204/effect-selection.json) | Effect attempts dùng khôi phục rendered prompt cho16 packets ban đầu |
| [defer-packet-index.json](G:/Git/coliee-case-retrieval/cache/cm4-replay-deep-audit-20261204/defer-packet-index.json) | Hai packet bổ sung, request index234/235,source need và nguyên raw reply |
| [verified-payloads](G:/Git/coliee-case-retrieval/cache/cm4-replay-deep-audit-20261204/verified-payloads) | 18 JSON payload model thực sự nhận, đã đối chiếu payload/rendered-prompt hash |

Các request cần kiểm trực tiếp:

| Vụ việc | Request ID |
|---|---|
| 017879: B trích FCA nhưng vẫn select | `94043ef0ecfb8b56a38a5eeef81a6f3257c0b74c43c2a742cdba77531063ef5e` |
| 050890: reporter bridge không có evidence | `9b57567a34efde57dd6327a5771b1b811987ce3a4295350ad51458780f178866` |
| 009546: judge bridge không có evidence | `3121a6eff1ab43172590559de301a258767088d68f631909d9fa964227af3b10` |
| 021169: B bị gọi là Level | `6722cda6cc0f39a677983fc47c987bff8de9f5ac4b6ec48509d56d0f7f56e937` |
| 086229: Lord Loreburn/outer Level | `c7d5c930fe3e71611960bc9705b78fd94e88703ff854e70aca70d656cc512a11` |
| Hoãn need alert/alive/sensitive | `99d9bf1e2fd3cd046e2b12dc201db52f55541ca68f25ec08e9d9dc898c46d326` |
| Hoãn need không cân lại weight | `c1cf471062698a3f2f6a6cbf0f7e81f7ea391d09271b91667cae113977819f89` |
| Finish khi còn2 deferred needs | `1d2ef60f754428d5d96e39f532fb0571b6dee2f205aa6d908ecac17a6195dd92` |

Trong cache audit, raw reply của mỗi request nằm ở `work/native/raw_requests/<request_id>/provider_result.json` hoặc `text.txt`; frozen manifest ở `work/native/session/manifests/<request_id>.json`. Không lấy toàn bộ manifest.context làm bằng chứng model đã thấy mọi field bên trong: phần actual payload ở `verified-payloads/` mới là đầu vào cần đối chiếu.

## Phạm vi thay đổi của tài liệu này

Chỉ tạo báo cáo Markdown riêng từ evidence của audit đã hoàn tất. Không sửa runtime, prompt, schema, model, top-k, gold, file aliases, allowance hoặc artifact lịch sử; không triển khai hay chạy inference mới. Báo cáo là đầu vào cho việc chốt hướng xử lý, không phải thông báo các đề xuất đã được triển khai.
