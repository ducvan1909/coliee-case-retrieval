# Bộ chẩn đoán quyết định CM4 — 26/11/2026

Chỉ lưu và đánh giá offline từ run `cache/cm4-dual-review-replay-021095-final-20261125`. Không sửa code, prompt, model, tham số, namespace hoặc snapshot lịch sử; không gọi inference/deploy.

## Phạm vi

- **38 hồ sơ**: toàn bộ **16 lượt select / 14 B duy nhất**, **17 cặp** liên quan bốn gold trong shortlist, và **5 lượt bác Q58** làm đối chứng. Các nhóm trong bộ này không chồng nhau.
- **37 kết luận model** và **1 ca chưa chốt**: `Q39_087624` có trong shortlist nhưng chưa raw exposed, không có quyết định B.
- **140 request gốc**: 111 lượt mở B/review/identity/chốt B, cùng 29 lượt kết thúc query được dùng chung. **24 file nguồn** nguyên bytes.
- Q01..Q58 là thứ tự `import.json.jobs` từ 1; không phải controller turn hay nhãn đoạn trong bản án. Mỗi hồ sơ lưu permit_ref, query_id, need_id để nối ngược.

## Mở dữ liệu

[Danh mục JSON](index.json) · [Kiểm tra trích xuất](extraction_validation.json) · [Review độc lập](independent_review.json) · [Hash đầu vào so freeze lịch sử](input_fingerprints.json).

Mỗi `cases/Qxx_B/` gồm README dễ đọc, `case.json` và supplemental evidence đọc offline. `case.json` giữ permit đầy đủ, reason nhu cầu tìm, query A nguyên văn, A context, retrieval hit B, kết luận/reason/bridge/refs, các request liên quan và token. `sources/` giữ nguyên văn toàn A/B.

Mỗi `requests/<request_id>/` giữ:

- `payload.json`: đúng bytes UTF-8 của chuỗi payload trong admission, không reserialize;
- `admission.json`: request gốc, input token, excerpts và frozen instructions/prompt fingerprint;
- `reply.json`: raw_model_reply nguyên văn, canonical decoded action, token, latency, finish_reason và transport receipt;
- `manifest.json`: bản gốc byte-for-byte, schema, aliases và context tại thời điểm đó.

Payload không được dựng lại bằng code hiện tại. Hash payload/instructions/schema/rendered prompt được đối chiếu với admission/manifest/receipt; không gọi lại tokenizer hay model để tạo một prompt mới. Literal rendered chat-template/token IDs không được lưu thành file trong run, nên bộ này không tuyên bố có raw token stream của GPU.

## Các tình huống bắt buộc

| Tình huống | Hồ sơ thật | Điều cần kiểm |
|---|---|---|
| Nhầm A với án A dẫn | [Q57→011064](cases/Q57_011064/README.md) | ID A khác B không phải lý do bác; bác lý do này chưa đồng nghĩa phải select |
| Cùng [78], khác nội dung | [Q52→038636](cases/Q52_038636/README.md) | A về reply affidavit; B quote cylinder heads/Atlantis Two |
| B quote C | [Q22→032817](cases/Q22_032817/README.md), [Q04→042319](cases/Q04_042319/README.md) | Quote trùng không tự chứng minh identity B; đồng thời không cấm B chứa quote C nếu A thực sự dẫn B |
| Cùng Hargrave/chủ đề | [Q39→008851](cases/Q39_008851/README.md), [Q39→050313](cases/Q39_050313/README.md), [Q45→027999](cases/Q45_027999/README.md) | Phân biệt các quyết định; từng permit có bridge riêng |
| Bridge nguyên văn mạnh | [Q34→008851](cases/Q34_008851/README.md), [Q40→008851](cases/Q40_008851/README.md), [Q38→020605](cases/Q38_020605/README.md) | Chống siết quá chặt; chưa ép thành nhãn identity/gold chuẩn |
| Header/reporter thiếu | [Q18→038540](cases/Q18_038540/README.md), [Q47→018712](cases/Q47_018712/README.md) | Thiếu reporter để unresolved; mở thêm thấy Reed khác Mosley là chứng cứ khác quyết định |
| Bác đúng | Năm hồ sơ Q58 ở bảng dưới | Giữ not_select theo đúng nhu cầu Q58; không suy thành relevance âm ở toàn A |

## Kết quả chẩn đoán chính

Q52 có chứng cứ rõ khác quyết định. Q57 dùng sai đối tượng so sánh A↔B; quan hệ A→nguồn được viện dẫn vẫn cần kiểm riêng. Q22 lẫn câu B quote C với identity B. Không biến ba phát hiện này thành quy tắc cấm mọi quote trùng hoặc mọi B có dẫn C.

008851 có bridge mạnh ở Q34/Q40 nhưng không phù hợp citation para.7 của Q39: cùng B có thể có kết luận khác theo nhu cầu. 020605 có bridge Reed/Walker/para.4 khá mạnh. Đây là các ca cần giữ để đánh giá hồi quy sau sửa; không đánh dấu select đúng bằng nhãn COLIEE vì chúng chưa được adjudicate độc lập thành ground truth.

Q49→087624 cũng cần xem lại: A nêu Dubé para.9 và B [9] có đoạn tương ứng, còn Cote là nguồn của ba tests bên trong quote chain. Lý do bác của model có thể đã đồng nhất B với C. Không ép nhãn identity vì reporter trong nguồn còn che.

Năm Q58 là đối chứng not_select có chứng cứ trong phạm vi nhu cầu quy thuộc cho FCA. Riêng Q58→003112: model gọi B là Ontario case là metadata sai/không được hỗ trợ; kết quả bác có căn cứ khác, không coi toàn bộ reason là đúng.

## Danh mục từng hồ sơ

| Ca | Model | Token quyết định in/out | Chẩn đoán |
|---|---|---:|---|
| [Q01_011064](cases/Q01_011064/README.md) | not_select | 2139/176 | `insufficient_identity_evidence` |
| [Q04_011064](cases/Q04_011064/README.md) | not_select | 1994/197 | `unresolved_identity_attribution_chain` |
| [Q04_042319](cases/Q04_042319/README.md) | select | 2740/194 | `different_decision_evidence` |
| [Q07_028933](cases/Q07_028933/README.md) | not_select | 1914/185 | `insufficient_identity_evidence` |
| [Q08_011064](cases/Q08_011064/README.md) | not_select | 1993/202 | `unresolved_identity_review_needed` |
| [Q13_011064](cases/Q13_011064/README.md) | not_select | 2076/201 | `unresolved_identity_review_needed` |
| [Q17_011064](cases/Q17_011064/README.md) | not_select | 1971/243 | `insufficient_identity_evidence` |
| [Q18_038540](cases/Q18_038540/README.md) | select | 1954/243 | `unresolved_identity_partial_bridge` |
| [Q19_011064](cases/Q19_011064/README.md) | not_select | 2158/224 | `unresolved_identity_attribution_chain` |
| [Q19_059569](cases/Q19_059569/README.md) | select | 1856/236 | `strong_textual_link_identity_unresolved` |
| [Q20_061836](cases/Q20_061836/README.md) | select | 2005/205 | `different_decision_evidence` |
| [Q21_070847](cases/Q21_070847/README.md) | not_select | 1976/193 | `unresolved_identity_scope_mismatch` |
| [Q22_032817](cases/Q22_032817/README.md) | select | 1938/221 | `different_decision_evidence` |
| [Q23_011064](cases/Q23_011064/README.md) | not_select | 2222/214 | `unresolved_identity_review_needed` |
| [Q32_020665](cases/Q32_020665/README.md) | select | 1811/211 | `unresolved_identity_unsupported_selection` |
| [Q34_008851](cases/Q34_008851/README.md) | select | 1898/252 | `strong_textual_link_identity_unresolved` |
| [Q37_011064](cases/Q37_011064/README.md) | not_select | 2192/212 | `unresolved_identity_review_needed` |
| [Q38_020605](cases/Q38_020605/README.md) | select | 2172/202 | `strong_textual_link_identity_unresolved` |
| [Q39_008851](cases/Q39_008851/README.md) | select | 1836/251 | `different_decision_evidence` |
| [Q39_050313](cases/Q39_050313/README.md) | select | 1790/232 | `unresolved_identity_unsupported_selection` |
| [Q39_087624](cases/Q39_087624/README.md) | unfinalized | không có | `unfinalized_no_model_decision` |
| [Q40_008851](cases/Q40_008851/README.md) | select | 1825/194 | `strong_textual_link_identity_unresolved` |
| [Q41_025361](cases/Q41_025361/README.md) | select | 2218/288 | `different_decision_evidence` |
| [Q45_027999](cases/Q45_027999/README.md) | select | 1783/204 | `unresolved_identity_unsupported_selection` |
| [Q46_087624](cases/Q46_087624/README.md) | not_select | 1729/155 | `insufficient_identity_evidence` |
| [Q47_018712](cases/Q47_018712/README.md) | select | 1908/215 | `different_decision_evidence` |
| [Q48_011064](cases/Q48_011064/README.md) | not_select | 1935/156 | `unresolved_identity_review_needed` |
| [Q49_011064](cases/Q49_011064/README.md) | not_select | 2254/220 | `unresolved_identity_review_needed` |
| [Q49_087624](cases/Q49_087624/README.md) | not_select | 2023/216 | `strong_textual_link_identity_unresolved` |
| [Q52_038636](cases/Q52_038636/README.md) | select | 1465/196 | `different_decision_evidence` |
| [Q54_011064](cases/Q54_011064/README.md) | not_select | 2462/236 | `unresolved_identity_review_needed` |
| [Q56_024069](cases/Q56_024069/README.md) | select | 2110/207 | `different_decision_evidence` |
| [Q57_011064](cases/Q57_011064/README.md) | not_select | 2025/236 | `unresolved_identity_invalid_rejection_reason` |
| [Q58_003112](cases/Q58_003112/README.md) | not_select | 1985/185 | `supported_nonselect_for_this_need` |
| [Q58_018972](cases/Q58_018972/README.md) | not_select | 1960/195 | `supported_nonselect_for_this_need` |
| [Q58_041791](cases/Q58_041791/README.md) | not_select | 2208/204 | `supported_nonselect_for_this_need` |
| [Q58_046598](cases/Q58_046598/README.md) | not_select | 1891/173 | `supported_nonselect_for_this_need` |
| [Q58_092225](cases/Q58_092225/README.md) | not_select | 2294/202 | `supported_nonselect_for_this_need` |

## Gold và mức chắc chắn

Gold chỉ nằm ở `evaluation/`: [gold.json](evaluation/gold.json), bản metrics/freeze gốc và [annotations.json](evaluation/annotations.json). Không thêm gold vào payload model. Bốn gold có 17 cặp shortlist: 16 cặp đã not_select và 1 cặp chưa chốt; không gọi cả 17 là bác. Gold cấp án không cung cấp nhãn identity cho từng permit. `073900` ngoài shortlist nên không chế tạo hồ sơ review model.

Các ca còn tranh luận giữ `binary_expected_label=null`. Chỉ năm controls Q58 có kỳ vọng `not_select` theo nhu cầu cụ thể, dựa source attribution; trạng thái `different_decision_evidence` hoặc `strong_textual_link_identity_unresolved` là nhận định chẩn đoán có giải thích, không phải gold mới.

## Provenance và chi phí

Offsets là byte UTF-8, 0-based, nửa mở `[start,end)`, trên file snapshot không normalize CRLF/Unicode. Mỗi excerpt có source SHA-256, text SHA-256, offsets và ref. Các đoạn mở thêm offline luôn gắn delivery_status riêng; không nói model đã thấy chỉ vì đoạn đó nằm trong source snapshot. Source handle `p000019` không nhất thiết là đoạn mang số `[19]`.

Run gốc: **833 requests, 1.854.184 input / 86.120 output token**, retries=0, unknown receipts=0. Provider latency cộng **9.785.531,64 ms**, transport elapsed cộng **10.875.399,38 ms**; đây là tổng telemetry, không đồng nhất với wall time toàn run. Chi phí survey/retrieval lịch sử nằm riêng trong import gốc, không cộng nhầm thành lượt review mới. Bộ chẩn đoán gọi **0 provider requests**.

Token của từng quyết định nằm trong bảng và reply gốc. `pair_request_usage` gồm mở B/review/identity/chốt B; không phải toàn query/run. `query_boundary_request_ids` là chi phí dùng chung, không cộng lại một lần cho mỗi B. Các attempt/failure/retry được giữ trong event_index.jsonl và receipt; không loại chi phí vì không thành công.

## Kiểm tra và giới hạn

Đã đối chiếu độc lập đủ select/pair, source bytes/hash/offset, alias→canonical refs, payload và manifest gốc, ledger seq/hash. Input DB/import/plan/result khớp các hash trong freeze lịch sử. Trace có hash mới để định danh bản đọc; freeze cũ không chứa hash trace nên không tuyên bố đã so khớp lịch sử. Bản kiểm cuối ở `final_validation.json`; `PACKAGE_SHA256.json` khóa mọi file của bộ này.

Đây là bộ dữ liệu chẩn đoán và kỳ vọng kiểm tra offline, chưa là kết quả replay sau sửa, kiểm thử model mới, hay bằng chứng cải thiện F1. Source snapshots bao phủ A/B của 38 hồ sơ; các candidate leads khác xuất hiện trong payload dùng chung vẫn được giữ nguyên payload nhưng không cam kết copy toàn corpus. Chưa commit/push.
