# Lần thử cuối — đóng vòng sửa P2 ngày 27/11/2026

**Điều kiện dừng đã xảy ra. Đóng vòng sửa P2 này, không thêm prompt/judge/context iteration và không tự mở P3/full290.** Protocol và canonical host summary hoạt động trên các đường thực chạy; suy luận citation chưa đủ tin cậy để promote.

Kết luận này dựa vào receipt/payload/nguồn thật và [criteria đã khóa trước run](../cm4_citation_last_20261127/evaluation_criteria.json), không dựa vào việc có0select. Codex audit read-only,0providercalls mới/0productionedits. [Validation](validation.json), [source packets](source_packets.json), [semantic review và coverage](semantic_review.json), [closing payloads](query_closures.json), [namespace hashes](namespace_hashes.json).

## Protocol và chi phí đã xác minh

`cache/cm4-citation-last-auto-20261127` đủ6candidatefinals/6queryconclusions, safe boundary, experiment scope/review complete. `native_case_complete=false`, `native_final=null`;52permits/284pairs ngoài scope chưa xử lý. Đây không là output hoàn chỉnh của toàn case021095.

- `load_prepared`, result seal và fingerprint **87 ledger events** khớp. 18admissions/18receipts success/received/stop, raw wire JSON hợp schema, token/rendered hash/model pins khớp.
- **63 decision excerpt rows** khớp raw UTF-8 bytes/sourcehash/texthash/offsets; refs đã dùng thuộc chính lượt quyết định. Năm historical namespaces khớp hashes; audit không sửa run.
- 12candidate-list/6candidate-review; **không identity-only/request-identity-check**. Cả6conclusions là direct negative/unresolved. Không được suy từ đây rằng positive/frozen-final branch đã được kiểm trên model thật trong run này.
- Fixed packet không offer extra reads đúng thiết kế; không retrieval/embedding/rerank mới. 18guard checks warning=false/stop=false. Không retry/error/unknown. Trường console/trace có None không tự biến receipt received/stop thành unknown call.

| Toàn run AG | Giá trị |
|---|---:|
| Requests / actions | 18 /25 (7host imports +18model actions) |
| Input admitted/reported/charged | 49.170token |
| Output reported/charged | 1.729token |
| Input /output mỗi request | 1.134–6.821 /28–200 |
| Provider latency cộng | 170.734,693193ms |
| Transport elapsed cộng | 328.566,781900ms |
| Startup receipt đầu | 140,473644s |

Không gọi18calls ít hơn là tiết kiệm có chất lượng: model không chọn nhánh positive/final-check nào. Run thay cả evidence, catalog, scope7→6 và host summary; không là ablation một biến hoặc phép đo causal speedup/accuracy.

Prediction diagnostic **`[]`**; labels **0cites_B/4cites_other/2unresolved**. Đây là distribution, **không phải accuracy0%, F1 hoặc chứng minh cả6ca sai**. Binary gold cho các ca tranh luận vẫn null; actual train labels không mở trong audit.

## Review theo đúng text đã nhận

| Ca | Model mới | Nhận định và giới hạn |
|---|---|---|
| Q38→020605 | cites_B→cites_other | Không giữ được source-grounded bridge trước đó. A ghi Reed,J. trong Walker/para.4; B tự nhận Reed,J. và model tự xác nhận Bpara4 khớp quote. “Walker” là case name, “Reed” là judge; không phải hai giá trị mâu thuẫn cùng loại. Packet không có bằng chứng độc lập cho assertion “B is not Walker”. Không coi missing caption là proof khác án. Đây là reason failure theo criterion, không official binary-gold adjudication. |
| Q39→008851 | cites_other giữ | Đã nhận fullB0:2264, source end và paragraphs1–6; lỗi trước “B chỉ có1–4” được sửa. Không có7 là manh mối thật, không tự là fact error. Reason vẫn dùng lệch paragraph làm căn cứ khác án; giữ binary chưa xác định thay vì ép đúng/sai. |
| Q49→087624 | cites_other giữ | Attribution đã được giao và còn nằm trong selected a_ref. Model vẫn ghép Cote với124F.T.R.251 rồi bác B vì B là Dubé/trích một nguồn1992. Apara73 dẫn3tests của Cote rồi có citation “124F.T.R.251…per Dubé…para.9”; Bpara9 trích cùng3tests. Cần phân biệt nguồn trung gian B và nguồn B trích, không suy tên case mâu thuẫn tên judge. Assertion unnamed1992 khác Cote không có identity witness trong packet. Lặp lỗi attribution/loại trừ thiếu căn cứ là basis dừng. |
| Q52→038636 | unresolved→cites_other | **Cần chỉnh nhận xét AG:** B thật sự mở đầu “This is an appeal of the order of Prothonotary Hargrave…”, nên không gọi fact “B là appeal” là sai. Gán nó là appeal của chính order A nói tới chưa được chứng minh; A context về reply affidavit, B về maritime priorities. Nếu target thực sự là lower order thì phân biệt lower/appellate decision có thể là căn cứ cục bộ. Vì scope/identity còn cần adjudicate, không dùng Q52 như binary regression hay fact failure đã chắc chắn. |
| Q56→024069 | cites_other→unresolved | Đã nhận B[17]7960:8147 về expert Gimbel, khác procedural context A. Giữ unresolved thận trọng hơn; không suy quality tăng hoặc khác topic tự chứng minh khác án. Raw reason dừng giữa câu, không suy diễn phần thiếu. |
| Q58→041791 | unresolved giữ | Giữ negative-control behavior và uncertainty. Raw query reason lần này có nói relation unresolved; canonical summary vẫn đúng. Không dùng control này để suy các positive/disputed cases đều đạt. |

Q49 selected A scope là `[36258,36741)`, khác anchor gốc `[35751,36035)`. Span mới chứa attribution Dubépara9 và phần[74] có authority khác; reason vẫn nói Cote ở vùng trước đó. Đây là dấu hiệu binding/ref–reason cần xem theo nội dung, **không host veto chỉ vì offsets khác**. Auto packet giữ được original anchor; việc chọn context ref là model action, không phải host tự rebind.

## Đã giao thêm evidence, không còn chỉ là một target chưa đọc

Coverage union của admissions xác nhận Q49 A `[35297,36741)`, Q39 B `[0,2264)`, Q56 B có `[7960,8147)`. Hash/spans/text cụ thể và refs nằm trong source_packets/semantic_review.

Phân biệt hai số đo: collector “supplement bytes” tính ngoài original hits; “new bytes vs prior run” tính ngoài **union raw excerpts thực nhận trước đó**, vốn có cả opening/header. Ví dụ Q39 thêm813B so prior receipt, Q52 thêm3401B; không gọi counter1214/4006 của collector là bytes tăng so prior receipts.

Giao được context không chứng minh suy luận sẽ đúng. Q38/Q49 cho thấy những exclusion/attribution premises vẫn thiếu căn cứ dù các đoạn quyết định đã có trong payload. Không suy từ một run rằng model luôn kém hơn, hoặc rằng evidence tự động không có tác dụng ở mọi query.

## Canonical summary đạt, model prose chưa được chữa

Cả6host summaries khớp accepted relations/selected/unresolved/pending. `reason` của query closure là host projection; `model_reason` và `canonical_summary.model_query_reason` bằng nguyên văn args model. Raw edge reason không sửa.

Q56 raw query reason vẫn viết mismatch/not_select dù edge unresolved; host hiển thị unresolved đúng. Đây là sửa cách phản chiếu trạng thái, không evidence rằng model prose hoặc reasoning đã cải thiện. Structured state không bị model prose ghi đè.

## Chốt trạng thái

Theo stop_rule đã khóa: **đóng vòng sửa P2 này vì Q38 bridge bị loại trừ thiếu căn cứ và Q49 lặp lỗi source attribution**. Không cần dựa vào cách AG diễn giải Q52 hoặc coi Q39 là sai để đi đến quyết định dừng.

Không sửa solver tiếp, không prompt-v3/judge/context iteration, không retry semantic sáu ca. Hạ tầng host/evidence giữ nguyên và run được bảo toàn. P3 vẫn20plannedjobs/0admission, execution-ready=false; snapshot baseline hợp lệ. Chưa nối/chạy P3 bằng cấu hình citation hiện tại hoặc mở full290. Việc chọn hướng tiếp theo là một quyết định thí nghiệm mới, không tự coi gate P2 đã đạt.

Kiểm audit lại, không inference:

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_last_results_20261127.audit
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_last_results_20261127.evaluate_stop
```

Main tính lại trực tiếp artifacts, không chạy AG scratch script. Không có independent subagent review mới cho lượt audit này; tester đã báo hết quota ở checkpoint trước. Current code binding còn khớp để audit; nếu code đổi sau checkpoint thì giữ hashes/seals cũ, không sửa lịch sử cho loader PASS.
