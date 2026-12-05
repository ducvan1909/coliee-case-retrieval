# P2 phase/context follow-up — triển khai local 27/11/2026

> **Checkpoint actual run mới:**AG đã chạy đủ22requests/7pairs. [Auditactual](../cm4_citation_p2_followup_results_20261127/REPORT.md) chốt protocol cho đường thực dùng, semantic/summaryfidelity chưa đầy đủ; P3/full290 held. Phần dưới giữ nguyên báo cáo triển khai local trước inference.

Đã triển khai bản sửa theo [audit P2](../cm4_citation_p2_results_20261127/REPORT.md), giữ phases, final schema 5 fields, citation reducer, model/caps và các cải tiến evidence/host trước đó. Codex chỉ kiểm local và prepare, **0 inference/deploy/commit/push**. Model thật follow-up chưa chạy; full 290 vẫn giữ.

[Kế hoạch](../../docs/plan/CM4_CITATION_PHASE_CONTEXT_20261127.md), [lệnh AG](AG_RUN.md), [local validation](local_validation.json), [token preflight](token_preflight.json), [prepared validation](preflight_validation.json), [review độc lập](independent_review.json).

## Thay đổi cụ thể

- `prompt_profiles.py`: citation-v2 chỉ dùng nguyên `CITATION_V2` ở review/final. Các phase còn lại dùng nhiệm vụ riêng; candidate-list điều hướng hoặc đóng search theo kết luận đã khóa, không phải thêm một citation judge. Registry version `…-prompt-v2-phase-tasks-v1` được pin. Literal prompt v2, output fields và v1/legacy guidance không đổi.
- `passage_review.py`: v2 candidate card thêm `accepted_conclusion` lấy relation/reason/IDs từ final record thật; pending=null, final unresolved vẫn hiện rõ thiếu căn cứ. Closure không cần nhận lại raw excerpts để tóm tắt quyết định. Reducer/outcomes không thay đổi.
- `citation_navigation.py` mới: index literal line-start `[n]`, giữ riêng mỗi occurrence và UTF-8 byte span. Existing `read_case_passages` thêm route `paragraph_number`/`occurrence` hoặc giữ route `focus`. Chọn rõ một route; thiếu/trùng marker không tự thành `cites_other`. B metadata ghi source hash/bytes/labels và cảnh báo đây không là received raw evidence hay semantic identity.
- A-context có thêm tối đa 6 vùng ưu tiên quanh anchor/support gốc và block liền kề. Q49 route nguồn thật `[35297,36741)` chứa attribution Dubé para.9; Q52 có đường đọc ngữ cảnh order phía A. Không auto rebind/group source hypothesis; các context routes cũ vẫn có.
- Exact B route mở đúng B024069 `[17]` ở `[7960,8147)`, không dùng keyword search thay thế. Full requested span tiếp tục dùng cơ chế receipt/readiness/retention/release/continuation hiện có. Helper được đưa vào `engine.code_binding()`; code/prompt/schema đổi cần namespace mới.

Đây là thêm cơ chế lấy evidence và sửa nhiệm vụ phase. Không tự sửa kết luận model, không bắt mỗi ca đọc thêm, không hardcode ID/expected label của bảy ca trong production. B có marker trùng không chứng minh hai đoạn là cùng án; B trích C hoặc metadata thiếu không tự loại B.

## Kiểm local đã thực thi

**128/128 tests trong suite +1 bài restart bổ sung PASS =129 checks khác nhau**, 0 errors/failures/skips ở các lượt chốt, code binding ổn định; suite 507,789 s và bài bổ sung 99,244 s trên máy local. Gồm alignment, 7 ca thật chạy native với scripted controller, regression citation/evidence-packet/phase/live/runtime/query-review và progress-guard. Labels scripted chỉ dùng kiểm protocol, không là semantic gold.

Luồng có read mới thực hiện exact B[17], missing marker B[7], A-context Q49/Q52 và continuation trước các finals. Kiểm accepted summaries cho select/other/unresolved/pending, completed-result không resend, source bytes, original closure 58, pending/unknown/resume và không gọi selector/assessment cũ. [Bài restart bổ sung](restart_validation.json) ngay sau exact-read action kiểm pending trước receipt, preview không tạo delivery, khôi phục target/draft khi mở lại, receipt mới chuyển read request sang received và không tự tạo citation edge. Không cộng nó vào số 128 của suite đã load trước đó.

Reviewer độc lập đã chạy thêm 36 checks (11 navigation/alignment +25 evidence-packet), không cộng số trùng này vào 129. Review không thấy blocker production và đã kiểm gates cuối. [Development checks](development_checks.json) giữ các lỗi assertion/fixture ban đầu và log, không sửa historical receipts để làm kết quả mới trông tốt hơn. [Final acceptance](final_acceptance.json) gắn code binding với local tests và prepared namespace.

**Tokenizer/template thật: 60 payload**, input **1.105–7.333 token**, gồm 14 final payloads từ hai đường scripted. Mẫu output reason240 tối đa96token, dưới cap1024. Đây là sample fit của đường đã kiểm, không là upper bound mọi lựa chọn đọc/retention hoặc bằng chứng model tự hoàn tất schema. Nested read schema mới vẫn phải thử decoder trên Modal thật.

Không suy luận hiệu quả semantic từ local labels hoặc token sample. Metadata index B là exposure mới, có thể cho model biết marker không có mà không đọc raw; phải phân biệt điều này với model đã nhận end-of-document. Những ca có thể tranh luận vẫn giữ uncertainty, gold chỉ ở evaluation.

## Namespace mới và bàn giao

`cache/cm4-citation-p2-phase-context-20261127`: **7 cặp/0 provider requests/0 delivered raw refs**, preview đầu **1.140 token**, full58 closure giữ nguyên, 51 permits/283 pairs ngoài scope chưa xử lý. Budget200, input8500/output1024, schema policy `citation_native_refs_v2`, citation prompt `citation_v2`, navigation `citation-literal-navigation-v1`.

Prepare sử dụng tokenizer thật và remote factory bị chặn để bảo đảm không lookup/provider call. Seal/binding/raw/freeze checks PASS; bốn namespace P0v2/P1 parent/P1 continuation/P2 baseline khớp toàn bộ hashes lưu trước sửa. Không resume old P2 bằng code mới; báo cáo cũ vẫn là checkpoint hợp lệ, còn loader cũ yêu cầu binding trước đó nên không dùng để inspect current code.

Đối chiếu toàn bộ code binding với P2 baseline chỉ có bốn thay đổi: prompt_profiles, passage_review, engine (thêm helper vào binding) và helper citation_navigation mới. Các module host/progress/query_review/runtime_snapshot/evidence_packet/model_view khác giữ hashes như baseline.

AG chạy [lệnh namespace mới](AG_RUN.md), ghi đầy đủ usage và receipts kể cả lỗi/repair/retry. Gate kế tiếp: actual decoder/completion, closing reasons, source scope và độ đủ căn cứ của bảy quyết định. Không tự mở full290 hoặc chấm F1 chỉ từ protocol PASS/số selects. Các thay đổi phase và navigation cùng một treatment; chưa tách causal contribution từng phần.
