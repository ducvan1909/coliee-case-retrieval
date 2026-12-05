# P2 follow-up — đúng nhiệm vụ phase và điều hướng nguồn nguyên văn

## Cập nhật model run 27/11/2026

AG đã hoàn tất22requests/7pairs; [audit kết quả](../../reviews/cm4_citation_p2_followup_results_20261127/REPORT.md) chốt protocol/endpointcompatibility, chưa semantic hoặc closingfidelity đầy đủ. Noexcerptsclosure đã hết; Q52 summary còn biến thiếu thông tin thành mismatch, Q39 reason trái index đã giao, Q49/Q56 chưa đủ căn cứ assertive negatives. Model0reads nên các đường đọc thật chưa thực thi. P3/full290 giữ; nội dung bên dưới là kế hoạch và checkpoint local trước inference.

Người dùng giao triển khai tiếp ngày 27/11/2026 sau [audit P2](../../reviews/cm4_citation_p2_results_20261127/REPORT.md). Giữ tập development 7 cặp, phases, final 5 fields, model/caps và citation reducer. Không thêm judge, semantic host veto hoặc mở full 290. Codex sửa/kiểm local/prepare; AG chạy inference.

## Thay đổi thực hiện

1. Prompt v2 chỉ giao final citation judgment ở `candidate_review` và `identity_only`. `candidate_list` điều hướng và đóng search theo các kết luận đã khóa, không xét citation lại khi không có excerpts. Card có `accepted_conclusion` gồm relation/reason và IDs truy vết có sẵn; pending là null, final unresolved vẫn uncertainty. Không thay reducer hoặc lấy preview làm quyết định.
2. `read_case_passages` ở native citation-v2 có hai route: `focus` cũ hoặc `paragraph_number` với `occurrence` một-based khi marker trùng. Host tìm đúng literal line-start `[n]` trong candidate case/source hash hiện hành. Thiếu marker/occurrence hoặc marker trùng chưa chọn occurrence chỉ trả thông tin cấu trúc; không tự chọn/bác candidate case. Luồng focus cũ giữ nguyên.
3. View cung cấp số bytes và index literal labels của candidate case, ghi rõ metadata không là raw evidence hoặc chứng minh nhận diện. Đây là thông tin mới model được thấy, phải tính vào treatment/token; không gọi thay đổi outcome là kết quả của read tool nếu model chỉ dùng index.
4. `read_query_citation_context` ưu tiên thêm các vùng quanh anchor/support gốc của query case: block có marker chứa span và block liền kề trước/sau. Giữ route cửa sổ/ngữ cảnh chung cũ. Context mới chỉ giúp đọc attribution/nhận diện; không tự đổi selected query case scope/hypothesis hoặc gộp citation chain. Bounded 6 target vùng gần, không bắt mọi ca đọc.
5. Target đọc lưu case/hash/query/bytes, request toàn span và tiếp tục dùng cursor/continuation/readiness theo receipt hiện có. Preview/admission/index không tạo received coverage. Retention và release controls ở cả hai read routes. Helper mới nằm trong code binding; code/prompt đổi dùng namespace mới.

Đây là sửa nhiệm vụ phase và cơ chế lấy evidence, không thay bản literal `CITATION_V2`, không bổ sung checklist output hay model judge. Projection prompt v1/legacy giữ như trước; historical P0/P1 schema/output không sửa.

## Tiêu chí nghiệm thu

Local cần kiểm closure summaries cho select/other/unresolved/pending, decoder/tool read routes không mâu thuẫn, exact bytes/hash UTF-8, marker trùng/thiếu, nguồn thật Q39/Q49/Q52/Q56, requested span không ready trước receipt, restart giữa read action và payload nhận, completed/unknown không resend, closure 58 và 283 cặp ngoài scope giữ nguyên. Đo tokenizer/template thật trên cả đường cũ và đường có đọc thêm, giữ code binding ổn định qua checks.

AG cần thử decoder schema đã đổi và model completion trên namespace 7 cặp mới. Báo mọi requests/tokens/latency/errors/retries; kiểm task đóng query, local source scope, bridge/counterevidence và model đã dùng index hay raw reads. Các ca tranh luận giữ binary chưa xác định, gold chỉ ở evaluation. Chưa đạt semantic gate chỉ từ protocol PASS hoặc số select thay đổi.

## Giới hạn

Literal bracket marker có thể nằm trong quote hoặc lặp; không là semantic paragraph identity. Block và hàng xóm không bảo đảm luôn chứa trọn attribution ở mọi án; có thể cần context route khác/continuation. Index có thể tăng token trên án dài; exact fit vẫn được kiểm ở mỗi prepare, unfit giữ state thay vì bỏ evidence im lặng. 7 cặp là outcome-exposed development, không phép đo F1 hay bằng chứng causal giữa hai thay đổi cùng lúc.

[Report và validation](../../reviews/cm4_citation_p2_followup_20261127/REPORT.md), [lệnh AG](../../reviews/cm4_citation_p2_followup_20261127/AG_RUN.md).

## Checkpoint local hoàn tất

128/128 suite +1 exact-read restart riêng PASS (129 checks khác nhau); independent review không blocker. Tokenizer thật60payload1.105–7.333,14finalsamples/outputmẫu96; chưa actual decoder/model. Namespace `cache/cm4-citation-p2-phase-context-20261127` 7pairs/0calls/firstpreview1.140token, full58closure giữ và283outside. Bốn namespaces lịch sử bytes giữ nguyên; AG thử namespace mới, không resume old P2 bằng code mới và không mở full290.
