# Nguyên nhân lỗi ngữ nghĩa — 053591, 01/12/2026

Phải tách ba việc: điều gì làm phát sinh phán đoán sai, điều gì tăng rủi ro gặp bằng chứng dễ nhầm, và vì sao host giữ kết luận sai trong prediction. Không có ablation đủ để quy toàn bộ kết quả cho một nguyên nhân duy nhất.

Đã kiểm 11 code SHA khớp manifest run `48db6ff83182ea36c05b844b`; hai reviewer đọc riêng decision và survey/retrieval. [causal-evidence.json](causal-evidence.json) giữ hash, nguyên văn windows và kết quả tái tạo offline từ [causal_audit.py](causal_audit.py). Không gọi model/Modal, sửa production, hay thay quyết định lịch sử.

## 1. Nguyên nhân trực tiếp trong các quyết định sai: model thay đối tượng cần chứng minh

Task cần chứng minh authority được A viện dẫn chính là B. Trong reasons, model thay điều đó bằng các tiêu chí dễ hơn:

| Ca | Phép đối chiếu model thực hiện | Vì sao sai |
|---|---|---|
| 094029 chọn nhầm | Câu trong A trùng câu B gán cho Décary | B đang trích FCA 2002; câu trùng nối hai văn bản tới C, chưa nối A tới identity B Harrington 2006 |
| 030760 bác nhầm | B có citation tới án 2007 nên A không dẫn B | A đang dẫn Lagacé 2008, đoạn 23–24; bên trong B có thể tiếp tục dẫn C |
| 038147 bác ở một need | A 2010 khác B 2007 | So A chính nó với B, thay vì authority A viện dẫn với B |
| 076206 bác với lý do yếu | Đương sự A là Mexico, B là Jamaica | Facts của A không phải facts của án được A dẫn; outcome benchmark đúng không xác nhận reasoning đúng |
| 034951 chọn nhầm | Tự đồng nhất hai reporter khi nội dung gần nhau | Refs không chứa mapping reporter; model bổ sung identity không có nguồn |

Đây là kết luận về lập luận được ghi lại, không phải phép đo cơ chế nội tại của neural model. Có bằng chứng model không duy trì ổn định đối tượng/tầng viện dẫn; chưa có bằng chứng tách được do model size, chế độ reasoning, huấn luyện hay tác động từng câu prompt.

## 2. Prompt viện dẫn mới thực sự đã được dùng

`cm4_modal_runtime/worker.py:170` chọn `citation_v2`; `prompt_profiles.registry` thay instructions của candidate/final identity phase, và `passage_review._identity_view` dùng cùng version. Các file này khớp manifest run.

`cm4_citation_probe/prompts.py` đã dặn đầy đủ: quote trùng không đủ, B trích C không chứng minh A dẫn B nhưng cũng không tự loại B, so authority A dẫn với B, không so A ID với B ID, không đoán reporter/metadata.

Vì vậy chưa có cơ sở kết luận thiếu đúng một câu nhắc. Vấn đề là model không thực hiện ổn định phép phân biệt đã được yêu cầu. Thêm lại cùng cảnh báo không phải sửa có bằng chứng.

## 3. Host đang tạo các lựa chọn bị cắt; model chấp nhận chúng làm query

Đây là cơ chế host đã tái tạo được:

1. `survey_policy.py:371` chia vùng A thành windows tối đa **1024 byte**, chỉ giữ UTF-8 hợp lệ, không giữ ranh giới từ/câu/quote.
2. `source_gate.py:349,370` tách sentence/list segments trên phần đang nhìn thấy. Đuôi window chưa trọn câu vẫn có thể thành selectable segment.
3. `source_gate.evaluate_bound` cho phép `search_needed` khi model khai `sufficient_for_search=True`, dù `context_complete=False`. Đây là cho phép discovery với ngữ cảnh chưa đầy đủ; host không kiểm ngữ nghĩa câu đã trọn.
4. Model có lựa chọn đọc thêm/need_more_context nhưng đã phê duyệt các mảnh đang xét.

**Tái tạo A[21]:** window `[8591,9615)` dài đúng 1024 byte sinh ba spans `[8591,8868)`, `[8868,9212)`, `[9212,9615)`, khớp ba saved query scopes. Mảnh cuối kết thúc giữa chữ `risk s`. Gọi `evaluate_bound` offline cho mảnh này với `context_complete=False`, `sufficient_for_search=True` vẫn trả `approved`. Đây là input window bị cắt, không phải output JSON hay embedding âm thầm truncate query.

**Tái tạo A[25]:** window `[10475,11499)` có reporter bị xuống dòng `D.L\r\n.\r\nR (4th) ...`. Regex tách thành `[10475,10635)` kết thúc ở dấu chấm riêng và `[10635,10892)` bắt đầu bằng `R (4th) ... Décary`. Năm segments đầu khớp năm saved queries. Query thứ sáu thực tế có đọc mở rộng, nên không thể nói model bị ép dùng mọi tail 1024 byte.

4 searches từ A[21] và 6 từ A[25] chiếm **10/15 queries**. Đã chứng minh fragmentation và lựa chọn model trên các mảnh ấy. Chưa có ablation chứng minh nó gây bao nhiêu FP/FN; source_need vẫn có ref paragraph lớn hơn, và final packet còn có context supplementation. Không được mặc định tất cả lượt quyết định mất attribution.

## 4. Cơ chế gộp hiện tại không tự phục hồi những mảnh này

`survey_policy.normalize` gọi `group_exact_citations`, nhưng `citation_lookup.approved_citation` cần đúng một typed support `role=citation`. Những needs A[21]/A[25] đang xét không có support đó. Citation recognizer cũng chưa nhận F.C.J. No. trong các ví dụ, còn N.R./F.T.R./neutral citations được hỗ trợ.

Vì thế khối quote không được tự gom thành một authority target. `fit_query_permits` kiểm/chia theo token budget, không suy luận speaker hoặc nối tầng viện dẫn. Không có bằng chứng query bị chia ở đây do vượt embedding token cap. Việc dùng cùng reporter cũng chưa đủ an toàn để tự gộp mọi quote một cách máy móc.

## 5. Query nguyên văn đi xuyên retrieval và rerank

`source_gate.query_text` lấy proposition nguyên văn rồi thêm supports `citation/group_member` chưa có; support chỉ gắn nhãn `attribution` không được nối vào retrieval query. Source-bound cloud path dùng một branch `source`, không tạo thêm một query issue được model viết lại, dù metadata route là `issue`.

Cùng locked query được dùng cho lexical, embedding và passage rerank. Vì vậy mảnh câu generic được giữ nguyên xuyên các tầng; attestation bảo đảm provenance và text parity, không tự làm query giàu identity hơn.

Đây là thiết kế đã xác minh. Việc nó thiên về đưa lên các án cùng trích một nguyên tắc là giả thuyết có evidence định tính từ các hits, chưa có counterfactual đo effect size. Truy vấn chứa reporter rõ vẫn có thể tìm đúng; source-only không tự đồng nghĩa retrieval sai.

## 6. Host chỉ chứng thực nguồn/cấu trúc, nên lý do sai vẫn PASS

Trong citation mode, `passage_review.py:268` ghi rõ roles là model assertions. Mọi received B ref có thể được model chọn làm identity/rule evidence; host không khẳng định nội dung ref ấy thực sự là self-identity.

`citation_contract.validate` kiểm đúng pair, hypothesis, bound status, refs được phép/đã delivered/đúng source, và B đã mở. Nó không chứng minh câu của B thuộc B hay C, hoặc một reporter mapping tồn tại. `evidence_packet.require_ready` chỉ kiểm các read requests **đã được khai báo** không còn pending và model nói ready; không chứng minh đã yêu cầu đủ mọi attribution cần thiết.

Offline, với một packet được dựng từ đúng refs accepted của 094029, validator chấp nhận cả `cites_B` lẫn `cites_other` khi thay label. Đây là minh họa protocol-only, **không phải frozen request được khôi phục hoặc quyết định mới của model**. Không action nào được dispatch.

Giới hạn này là phân công host/model hiện hành, không phải host vô tình dùng lại selector similarity. Nó giải thích vì sao lỗi đi qua validation; không phải nguyên nhân model tạo lỗi ban đầu.

`target_status=bound` cũng không chứng minh identity đúng. Explicit packet dùng assertion của model; direct negative còn sinh `bound` nếu model chọn cites_other, `unbound` nếu unresolved. Vì vậy không dùng 67 unresolved/unbound để kết luận 67 lượt đã bị schema ép unresolved từ trước.

## 7. Quyết định riêng từng need và union positives giữ lỗi trong output

Hypothesis key gắn query ID + A byte scope. Kết luận khóa theo query→candidate. Final identity view tập trung cặp hiện tại; không có bước hòa giải mọi kết luận về cùng quotation. `citation_contract.reduce` lấy union mọi `cites_B`.

Điều này giải thích hai hiện tượng:

- 094029 có một need bác đúng nhưng một need chọn sai; select sai vẫn được giữ.
- 038147 có một need bác sai nhưng need khác chọn đúng; metric cấp case che pair error.

Một A có thể dẫn B ở chỗ này và dẫn C ở chỗ khác nên không được lấy mọi nhãn khác nhau làm conflict hoặc dùng negative toàn cục xóa positive. Vấn đề trong ví dụ 094029 là hai snippets đã được đối chiếu và thực chất cùng quotation, cùng B header/passage. Locking không sinh nhãn sai ban đầu nhưng không cho sửa kết luận đã commit bằng evidence sau đó.

## 8. Hai missing gold: mới xác định được loss boundary

A20 dùng nguyên 421 byte gồm hai reporter, không bị window-tail truncation. Cả 009880/036378 vắng ở shortlist. Chưa có local channel union/RRF pool/scored_passages để xác định tầng làm rơi từng gold.

Hai cơ chế có thể ảnh hưởng, nhưng chưa được chứng minh là nguyên nhân riêng của hai gold:

- Một query trộn hai authority targets với facts của A.
- Reranker giữ **top 10 passages rồi dedup cases**, không phải bảo đảm top 10 cases riêng biệt (`dual_search.finish`). Run có 150 saved hits nhưng 145 query-case pairs; passage trùng case đã chiếm một số slots. Chưa chứng minh các slot đó đẩy gold ra.

Không thể nói chắc dense không tìm được, BM25 kém, hoặc đổi reranker sẽ sửa được từ artifact hiện có.

## 9. Giới hạn reason 240 ký tự: audit limitation, causal hypothesis

17/145 reasons dài đúng maxLength240, vài câu dang dở. Schema chỉ yêu cầu label/role refs/một reason ngắn, không bắt model xuất rõ identity của authority A dẫn và ownership của câu trích thành các trường riêng. Model có thể bỏ qua bước đối chiếu mà vẫn xuất đúng schema.

Tuy nhiên 094029 chọn sai với reason162 ký tự và 034951 với225 ký tự. Reason cap không giải thích hết lỗi. Chưa có A/B test chứng minh tăng cap/thêm analysis fields/bật reasoning làm tốt hơn; cũng chưa có evidence lỗi JSON truncation. Không đổi cấu hình hoặc thêm judge trong lượt chẩn đoán này.

## Kết luận nhân quả

- **Lỗi trực tiếp đã thấy:** model lẫn identity/speaker/target và bổ sung phép nối reporter thiếu nguồn.
- **Điều kiện host đã chứng minh:** cắt windows, segmentation sai abbreviation/tail, cho phép model phê duyệt mảnh, source-bound query giữ nguyên qua retrieval/rerank.
- **Cơ chế giữ lỗi đã chứng minh:** provenance validator không adjudicate semantics; decisions theo từng need bị khóa; prediction union positives.
- **Chưa định vị được:** loss của hai gold nằm ở channels, fusion hay reranker; mức tác động của fragmentation, reason cap và năng lực model.

Sửa phần cắt nguồn có cơ sở cơ học rõ, nhưng không đủ hứa chữa các lỗi suy luận đã xảy ra dù header/attribution có trong refs. Đánh giá các hướng thay đổi cần giữ riêng retrieval recall và decision accuracy, không dùng protocol PASS làm đại diện.
