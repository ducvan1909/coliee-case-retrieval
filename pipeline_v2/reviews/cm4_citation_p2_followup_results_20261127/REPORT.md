# P2 phase/context — kết quả thực và nghiệm thu 27/11/2026

**Chốt protocol/host và khả năng endpoint chấp nhận schema đã gửi. Chưa chốt semantic acceptance hoặc độ trung thực của mọi closing reason; chưa mở P3 inference/full290.** Lượt Codex này chỉ audit artifact và cập nhật tài liệu: 0 provider calls mới, 0 production edits.

Run AG: `cache/cm4-citation-p2-phase-context-20261127`. [Validation](validation.json), [source packets](source_packets.json), [so sánh raw excerpts/metadata/closure](comparison.json), [closing payloads](query_closures.json), [namespace hashes](namespace_hashes.json), [review độc lập](independent_review.json).

## Đã xác minh trực tiếp

- `load_prepared`, result seal, snapshot binding và fingerprint **105 ledger events** khớp. **22/22** raw wire responses hợp schema trong manifest, `success/received/stop`; input count, rendered hash, instructions và model/revision/vLLM pins khớp receipts. Deployment/profile do AG kiểm trước run; audit không hydrate hoặc gọi Modal.
- **27 decision excerpt rows** khớp raw UTF-8 bytes/source hash/text hash/offsets; mọi refs đã dùng thuộc chính lượt quyết định thực nhận. Bốn namespace lịch sử khớp hashes đã khóa. Namespace run mới không bị thay đổi bởi audit.
- 14 candidate-list, 7 candidate-review, 1 identity-only. Có 8 request mang citation-final nested anyOf, và **7 review request** mang schema read-case nested anyOf mới. Endpoint đã chấp nhận schema; **0 output dùng nhánh đọc**, nên execution end-to-end các read routes trên model thật vẫn chưa kiểm.
- Chuỗi thực đi: 7 open, 6 direct conclusions, 1 request-identity-check +1 frozen conclusion, 7 query-close =22 model requests. Tổng30 actions gồm8 host imports/search-result imports. Không read/navigation mới, retrieval/embedding/rerank mới, retry/repair/error/unknown.
- Scope và review complete cho 7 cặp ở safe boundary. `native_case_complete=false`, `native_final=null` đúng phạm vi; 51 permit/283 cặp ngoài scope chưa xử lý. 22 guard checks `warning=false`, `stop=false`.

Kiểm lại local, không inference:

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_p2_followup_results_20261127.audit
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_p2_followup_results_20261127.compare
```

Audit yêu cầu current binding còn khớp. Nếu code thay đổi sau checkpoint này, giữ artifacts lịch sử; không sửa seal để làm loader cũ PASS.

## Kết quả và usage

Prediction diagnostic vẫn **`["020605.txt"]`**. Labels hiện tại **1 cites_B /4 cites_other /2 unresolved**; chỉ Q52 đổi từ cites_other sang unresolved. Binary prediction không đổi; không suy quality/F1 tăng từ label này.

| Toàn run AG | Giá trị |
|---|---:|
| Requests success/stop | 22/22 |
| Input admitted/reported/charged | 65.846 token |
| Output reported/charged | 2.091 token |
| Input mỗi request | 1.134–7.333, cap8.500 |
| Provider latency cộng | 247.425,654426 ms |
| Transport elapsed cộng | 421.362,884800 ms |
| Startup receipt đầu | 153,275175 s |
| Retry/error/unknown/extra reads | 0/0/0/0 |

Input tăng **4.163 token** so P2 trước (61.683); output tăng2. Không cộng startup lặp hoặc diễn giải chênh lệch latency của hai run có cold-start là speedup. `repeated_source_refs=3` là overlap raw windows, không phải đọc thêm ba lượt. Chi phí không được gọi tiết kiệm vì model không chọn các reads.

## Review từng quyết định theo payload thực nhận

**Cả 7 tập raw excerpt/hash/text/span bằng P2 trước, nhưng toàn payload không bằng nhau:** v2 mới có index B, targets gần A và task/summary phase khác. Không coi đây là ablation một biến hoặc suy causal từ thay đổi Q52. Thiếu extra read không tự là lỗi nếu evidence đã đủ; Q38 là ví dụ đủ cầu nối mà không cần đọc thêm.

| Ca | Model | Nghiệm thu căn cứ |
|---|---|---|
| Q21 →070847 | cites_other | Target A cục bộ ghi Dubé para.2; B tự nhận Hargrave và trích Dubé. Có căn cứ phân biệt target này, không suy rộng toàn A không dẫn B. |
| Q38 →020605 | cites_B | Reed/Walker/para.4 và quote khớp vẫn là bridge có căn cứ. Không gọi đây là binary gold mới; nhãn source-grounded diagnostic. |
| Q39 →008851 | cites_other | Reason lần này **nói rõ B chỉ có [1]–[4]**, trái với index B `[1,2,3,4,5,6]` đã nhận trong cùng review payload. Raw `[0,1451)` chỉ chứa phần đầu qua [4], source extent2264bytes. Đây là factual inconsistency trong reason, không chỉ thiếu tool. Index không có7 là một manh mối cấu trúc model được phép xét; không bắt buộc raw EOD và không host tự kết luận khác án. Binary case vẫn chưa adjudicate. |
| Q49 →087624 | cites_other | Vẫn ghép “Cote =124F.T.R.251” từ A anchor `[35751,36035)` và reporter support `[36244,36258)`, rồi dùng B trích nguồn khác để bác B. Target gần A `[35297,36741)` đã offer nhưng **nội dung attribution không được đọc**. Trong raw nguồn ngoài packet có continuation “per Dubé…para.9”; không được giả model đã thấy nó chỉ vì có target. Anchor+support gốc không tự là drift; B trích C không tự loại B là nguồn A dẫn. |
| Q52 →038636 | unresolved | Nay thừa nhận A không có date/vessel để so B: xử lý thiếu evidence thận trọng hơn. Không đủ căn cứ gọi binary accuracy tăng; prediction vẫn not_select. |
| Q56 →024069 | cites_other | Dựa vào khác procedural/substantive context nhưng B[17] vẫn chưa nhận nội dung. Index cho biết marker17 có, không cho biết paragraph nói gì. Chưa đủ căn cứ assertive khác quyết định; reason dừng giữa câu nên không suy diễn phần thiếu. |
| Q58 →041791 | unresolved | Giữ uncertainty và binary negative control. Facts court/judge có nguồn; không ép unresolved thành different chỉ vì thiếu bridge. |

Các ca tranh luận vẫn binary chưa xác định. Không biến kiểm hash/schema hay source-grounding review thành gold attribution/identity labels.

## Closing phase: đã sửa một lỗi, còn lỗi khác

Cả7 closing payload có accepted_conclusion đúng relation/reason từ record đã khóa; không còn “No excerpts provided”. Đây là cải thiện thật về task phase và continuity. Host giữ đúng prediction/outcomes.

Tuy nhiên không đồng ý với phần AG gọi closing phase **“đạt hoàn toàn”**:

- Q52 accepted `unresolved`, nhưng close reason nói facts “do not match” vì A thiếu identifiers. Đây là đổi **thiếu thông tin thành mâu thuẫn**, dù host vẫn `partially_resolved` và giữ unresolved candidate ID.
- Q58 close reason chỉ thuật lại not_select/court-level differences, không giữ rõ uncertainty của locked relation; string dừng ở “are待”. Q38 có cụm “it cites B” hơi mơ hồ chủ thể, còn phần bridge A quote thì đúng.
- Q39/Q58 close reason và Q39/Q52/Q56/Q58 decision reason chạm240ký tự. Raw response vẫn stop/valid JSON; không phải length-truncated JSON, và audit không suy diễn continuation.

Host structured outcome là nguồn trạng thái; prose của model vẫn có thể giải thích quá mức. Không xóa/đổi historical model reason để làm summary trông đúng hơn.

## Quyết định cho P3

Hạ tầng P3 vẫn **20 jobs planned, không admission/jobs directory, execution-ready=false**. Audit không đổi manifest/gates đã seal. Các gate P2 acceptance, adapter, cohort, baseline, budget và config còn pending. Chưa có căn cứ mở P3 paid inference hoặc full290 chỉ từ run này.

Đã chứng minh tool/schema được cung cấp và host hoạt động; thêm tool/context option nữa chưa có bằng chứng sẽ chữa lỗi. Bước tiếp cần chốt cách kiểm source scope/attribution và uncertainty trên tập nhỏ đã adjudicate, tách thiếu raw evidence khỏi việc hiểu sai evidence/metadata đã nhận. Không tự thêm judge, prompt v3 hoặc bắt mọi ca đọc đủ tools. Đường read chưa đi là **chưa kiểm**, không tự là failure; các lỗi reason cụ thể phía trên mới là căn cứ chưa nghiệm thu ngữ nghĩa.

P3 offline package/snapshot/evaluator giữ nguyên, không bỏ các cải tiến host/evidence. Chưa triển khai patch tiếp theo hoặc chuẩn bị lượt inference mới trong audit này.
