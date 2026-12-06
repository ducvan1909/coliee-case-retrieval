# Đóng full-case interrupted để ưu tiên diagnostic Qwen3.8

## Authorization và phạm vi

Ngày05/12/2026, user chọn ưu tiên đối chứng, xác nhận hướng2 và trả lời **cho phép**: đóng run full-case dang dở ở trạng thái interrupted, lưu kết quả cuối/chi phí, giữ checkpoint/grants, khóa quyền resume rồi nhả đúng owner cho diagnostic. Codex chuẩn bị code/kiểm local; AG thực hiện các thao tác Modal. Không thêm quyền deploy/inference/resubmit vào gói retirement.

Run gốc `cpu-qwen38-053591-current-20261205-01`; successor `cpu-qwen38-053591-gatefix-20261205-01`. Chỉ nhả owner có đủ run_id/manifest/configuration_sha256/nonce đúng proof, không nhả owner chỉ vì tasks0.

## Bằng chứng đã kiểm local

Từ audit AG đã tải: chuỗi2055generations có SHA seal, parent chain và bundle/run binding khớp; head2055 là provider_submitted.588controller effects có587bộ file hoàn tất, chỉ effect588 thiếu raw/returned trong checkpoint.66helper calls có đủ admission/submission/raw/receipt descriptors. Đây là mức hoàn tất theo descriptor, không tự chứng minh mọi byte raw đã tải local.

Effect588 có saved call `fc-01M92EXYKD16B00NGCMYBW5EF9`. Raw AG collect thành công đã kiểm schema request, model/revision Qwen3.8, usage và hash attempt/submission; action `read_query_citation_context` chỉ là bước đọc tiếp, không phải kết quả final. Raw được lưu ở archive retirement riêng; không chèn vào checkpoint cũ để giả run đã hoàn tất.

Local có282raw controller (gồm588collect riêng), floor1.393.879input/17.063output tokens,2.414,655097provider generation seconds. Còn306raw controller và66raw helper chưa tải local, cần AG đọc/kiểm hash để tổng hợp hoặc ghi unknown chính xác. Không lấy các con số floor làm tổng chi phí. GPU/CPU billing và tiền vẫn unknown nếu không có telemetry. Chi phí run pre-provider cũ cũng giữ unknown, không coi0CPUcost chỉ vì0modelcalls.

## Trình tự retirement

1. Kiểm package/pins và diagnostic guard còn hợp lệ; auth đúng workspace/config snapshot, không chạy launcher version mới để collect run v2.
2. Đọc lại owner/grants/restart-chain/tasks/CPUcall terminal; không còn writer active. Revalidate head2055 và member generations, không có checkpoint mới/interrupted publication. Collect cùng saved final provider call, xác nhận raw/hash/schema/model đúng evidence.
3. Lưu immutable archive interrupted ngoài checkpoint đã seal, kèm user authorization, toàn proof trạng thái, final raw, usage/cost và những khoản unknown. Lưu bản local trước mọi release.
4. Ghi terminal markers đơn điệu cho original và successor. Original dùng native configured terminal gate. Successor hiện không có native check terminal marker riêng: nó bị chặn bởi retained-owner proof sau khi owner bị nhả; marker successor là administrative record. Không được khôi phục owner cũ hoặc tự resume sau retirement. Không tạo restart edge giả hoặc sửa existing grants.
5. Recheck proof/owner/snapshot rồi pop **chỉ** global owner đúng toàn bộ dict. Owner đã khác phải dừng. Không xóa grants, per-effect fences, state volume, cache hay checkpoint. Nếu gián đoạn giữa các bước, chạy cùng gói để đối chiếu/reuse archive; không reset.

Đây là quy trình đóng run hành chính interrupted, không phải native complete hoặc thành tích chất lượng COLIEE. Lưu terminal marker không đồng nghĩa model đã chọn đúng candidate cases.

## Giới hạn phối hợp

Owner store không cung cấp compare-and-delete transaction toàn chuỗi thao tác. Vì vậy AG phải thao tác một operator, không có run khác hoặc lệnh resume/deploy chạy đồng thời; recheck sát release giúp phát hiện drift nhưng không hứa bảo đảm atomic lease. Không tự xử lý owner khác hoặc sửa proof để vượt mismatch. Nếu task/call/head thay đổi thì dừng và trả evidence.

## Kiểm tra local

Kết quả kiểm thử/seal ở VALIDATION.json/READY.json. Main chạy17/17tests PASS: mismatch owner/checkpoint/raw/task, archive-before-release, partial write/resume, no-delete-other-keys, duplicate cost/usage tamper và actual native claim-block regression. Reviewer độc lập kiểm13tests ở checkpoint trước và actual snapshot active-writer/unknown-child rejection. Dry-run không SDK/RPC. Không có remote retirement hoặc inference bởi Codex trong lượt này. Remote checkpoint revalidation kiểm head2055bytes/hash/seal và tập tên generation files; full intermediate chain đã được kiểm local theo audit, không tuyên bố đã tải/kiểm lại toàn2055remote files mỗi lần execute.

Sau AG release thành công, chạy wrapper guard diagnostic đã pin theo AG_RUN.md; vẫn giữ Qwen3.8,32controller+1inspection+56embedding tối đa,0automatic retry/reranker. Diagnostic chưa chạy thì không báo complete.
