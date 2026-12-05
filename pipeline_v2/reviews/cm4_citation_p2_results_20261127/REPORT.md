# P2 native 7 cặp — nghiệm thu artifact ngày 27/11/2026

**Chốt phần protocol/decoder và completion của thí nghiệm nhỏ. Chưa chốt chất lượng suy luận hoặc mở full 290 cặp.** AG đã thực hiện inference; lượt Codex này chỉ đọc artifact, đối chiếu nguồn và cập nhật tài liệu, **0 provider calls mới, 0 sửa production code**.

Run: `cache/cm4-citation-p2-native-small-20261126`. [Validation](validation.json), [evidence từng quyết định](source_packets.json), [payload đóng query](query_closures.json), [hash namespace](namespace_hashes.json). Các tệp gốc và lịch sử P0/P1 được giữ nguyên. Đây là development diagnostic đã biết kết quả trước, không phải holdout hoặc phép đo micro F1.

## Phần đã kiểm được

- `load_prepared` PASS: code/policy, full/derived snapshot, preview, external freeze và raw sources khớp binding. Seal result và fingerprint toàn bộ 105 ledger events khớp. Ba namespace P0 v2/P1 parent/P1 continuation khớp toàn bộ byte hashes đã lưu trước P2. Không gọi `run`, transport hay hydrate Modal trong audit.
- **22/22 raw model responses** hợp đúng wire schema trong manifest tương ứng; 22 `success/received/stop`, input-token parity và rendered-prompt hash khớp receipt. Không lấy canonical refs sau decode để validate against wire enum.
- Các receipt ghi đúng model/revision/vLLM đã pin, GPU L40S. Deployment/profile/function ID được AG kiểm trước run; Codex kiểm plan/receipt, không kiểm deployment live lại.
- 14 lượt `candidate_list`, 7 `candidate_review`, 1 `identity_only`; nested `anyOf` có mặt ở **8 request** review/final thực gửi. Kết quả chứng minh backend chấp nhận những schema này và các đường thực đi; không chứng minh mọi nhánh/error/unbound/no-B-pool đều đã thử trên model thật.
- Chuỗi model actions: 7 `open_candidate_passages`, 6 direct negative/unresolved conclusions, 1 `request_identity_check` và 1 frozen final positive, 7 `conclude_search_query` = **22 calls**. Tổng actions 30 gồm cả host actions. Không có thêm read tool calls, retrieval, embedding hoặc rerank.
- Đủ 7 query conclusions và 7 candidate finals, safe boundary, không pending. `experiment_scope_complete=true`, `experiment_review_complete=true`; **`native_case_complete=false`, `native_final=null` đúng thiết kế**. 51 permit/283 cặp ngoài phạm vi chưa xử lý.
- Bảy nhóm refs được quyết định đều nằm trong payload thực nhận của chính lượt quyết định. **27 excerpt rows** khớp SHA-256 nguồn, UTF-8 bytes, offsets và text hash. Trạng thái `bound` vẫn là assertion của model; host provenance PASS không xác nhận semantic identity.

Audit tái hiện, không inference:

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_p2_results_20261127.audit
```

Script yêu cầu current code binding còn khớp. Sau khi code thay đổi, giữ báo cáo này làm checkpoint lịch sử; không sửa seal để chạy lại trên namespace cũ.

## Kết quả và chi phí thực

Prediction diagnostic: **`["020605.txt"]`**; 1 `cites_B`, 5 `cites_other`, 1 `unresolved`. Đây là output model, không phải gold mới.

| Đại lượng | Toàn run AG, gồm mọi request |
|---|---:|
| Physical requests | 22 |
| Retry / unknown / invalid / failure | 0 / 0 / 0 / 0 |
| Admitted = reported = charged input | 61.683 token |
| Reported = charged output | 2.089 token |
| Input mỗi request | 1.214–6.460 token |
| Output mỗi request | 25–200 token |
| Provider latency cộng | 249.896,581402 ms |
| Transport elapsed cộng | 432.482,148300 ms |
| Startup ghi ở receipt đầu | 157,355778 s |

Không cộng startup riêng vào transport hay cộng lại startup metadata lặp trên receipt. `repeated_source_refs=3` do overlap opening/header và hit ban đầu, không phải 3 logical read calls. Không suy luận tiết kiệm hay tăng chất lượng từ việc không đọc thêm.

## Review ngữ nghĩa từ đúng payload quyết định

Các nhãn dưới đây là nhận định về **độ đủ căn cứ của reason**, không ép các ca tranh luận thành đúng/sai binary. Full source ngoài packet chỉ được dùng để chỉ ra vùng cần kiểm tiếp, không giả rằng model đã thấy.

| Ca | Model P2 | Nhận định từ evidence thực nhận |
|---|---|---|
| Q21 → 070847 | `cites_other` | Target cục bộ A ghi Dubé, para.2; B tự nhận Hargrave, phần khớp dẫn Dubé. Có căn cứ phân biệt cho target này, không suy rộng toàn A không dẫn B. Không đổi sang neighbor Hargrave như P1. |
| Q38 → 020605 | `cites_B` | A nêu Reed/Walker, para.4; B tự nhận Reed và para.4 khớp nguyên văn. Cầu nối có căn cứ. Không cần bắt buộc thêm read chỉ để đủ bước. |
| Q39 → 008851 | `cites_other` | A dẫn Hargrave para.7, nhưng B thực nhận chỉ `[0,1451)`, dừng giữa para.4. Chưa thấy para.7 không chứng minh không có. Reason đang dở ở giới hạn 240 ký tự; không suy diễn phần tiếp theo. Chưa đủ căn cứ khẳng định khác án. |
| Q49 → 087624 | `cites_other` | Reason ghép `Cote = 124 F.T.R.251` dù hai A fragments chưa chứng minh association này. B para.9 trích nguồn khác; điều đó chưa loại khả năng A đang dẫn B như nguồn trung gian. P2 thiếu continuation “per Dubé, J., at para.9” từng giao ở P1. Hai A spans là anchor + support gốc, không tự là target drift. |
| Q52 → 038636 | `cites_other` | A chỉ nói Hargrave order; chưa có date/topic phía A. Date/Atlantis Two phía B không đủ cho reason khẳng định khác date/topic giữa A và B. Chưa đủ căn cứ bác. |
| Q56 → 024069 | `cites_other` | Khác bối cảnh procedural/patent là manh mối, nhưng B[17] chưa được giao. Một substantive decision có thể chứa procedural ruling; “likely prior” chưa chứng minh khác án. |
| Q58 → 041791 | `unresolved` | Các facts tòa/thẩm phán của B có căn cứ, chưa có cầu nối. Giữ unresolved hợp lý hơn assertive negative chỉ từ thiếu evidence. Binary negative control `not_select` được giữ; không gọi đổi `cites_other → unresolved` là binary regression. |

Q39/Q52/Q56/Q58 đều có reason đúng 240 ký tự và kết thúc dở câu. Raw JSON/schema hợp lệ, receipt `stop`, không phải `finish_reason=length`. Audit giữ nguyên reason và ghi hạn chế khả năng giải thích; chưa có bằng chứng host đã cắt JSON hay reason sau khi nhận.

**Không thể gọi P2 “5/6 positive P1 bị mất trên cùng evidence”.** Cùng án nguồn nhưng cả 7 tập excerpt spans đều khác P1; P1 đã bổ sung ngữ cảnh offline, P2 dùng packet native ban đầu và model không đọc thêm. Prompt phase, schema và lifecycle cũng thay đổi. Chưa có đối chứng tách nguyên nhân hoặc gold dương cho những ca tranh luận.

## Vấn đề cụ thể ở bước đóng query

Cả 7 closing payload có `excerpts=[]`, nhưng **quyết định trước vẫn có** tại `m6.cm_page.candidates`: `conclusion_status=final`, `review_complete=true`, `decision`, `selected`. Candidate card còn có preview. Không được diễn giải là host đã mất toàn bộ lịch sử/evidence.

Thiếu summary của `citation_relation`, reason và refs/packet/hypothesis của quyết định trước. `last_action_feedback.last_action.reason` rỗng. Quan trọng hơn, actual `candidate_list` instructions vẫn prefix toàn bộ `CITATION_V2`, yêu cầu quyết định A→B và trả `conclude_candidate`, dù lượt đóng chỉ offer **`conclude_search_query`**. Phần navigation/closure phía sau không loại bỏ nhiệm vụ citation mới ở đầu prompt.

Model vì vậy ghi “No excerpts provided…” ở cả 7 closure, kể cả Q38 vừa chọn B. Đây là lỗi diễn giải phase có evidence trực tiếp và nguyên nhân prompt khả dĩ, chưa chứng minh nguyên nhân duy nhất. **Host vẫn giữ positive Q38, outcome `resolved` và prediction đúng reducer**; 5 others `no_supported_source_found`, Q58 `partially_resolved`. Closure reason không xóa accepted edge.

## Bước tiếp theo đề nghị, chưa triển khai trong audit

1. Sửa hẹp nhiệm vụ `candidate_list`: navigation/closure chỉ tóm tắt các kết luận đã khóa, không được giao lại citation judgment. Đưa summary ngắn relation/reason/pending vào card, kèm decision/packet ID nếu cần truy vết. Giữ phases, reducer và số lượt hiện có; không thêm judge.
2. Chốt cách xử lý evidence còn thiếu cho bốn ca Q39/Q49/Q52/Q56 trước khi viết chính sách rộng. Tận dụng navigation/readiness hiện có để lấy đúng cited paragraph, quotation attribution hoặc ngữ cảnh nhận diện A khi cần; không ép mọi ca gọi đủ ba read tools hay đọc một cửa sổ bytes cố định. Nếu không đủ căn cứ, phải giữ unresolved thay vì assertive khác án. Không biến nhận định semantic này thành host regex/veto.
3. Kiểm local token/schema/provenance/closure/resume; sau đó AG chạy namespace nhỏ mới trên model thật với payload và treatment đã pin. Đánh giá quyết định bằng source-grounded adjudication; ca còn tranh luận giữ chưa xác định. Không dùng protocol PASS hoặc số selects để mở full 290.

Đây là đề nghị từ audit, **chưa có production patch hoặc lệnh inference mới**. Evidence manager và host/progress improvements hiện có vẫn giữ nguyên. [Hai subagent của chat](independent_review.json) đã review độc lập nguồn/semantics và actual prompt/schema, không sửa artifact hay gửi request.
