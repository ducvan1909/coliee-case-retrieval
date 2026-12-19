# R3.2b.2 · Contract vận hành riêng

Plan authority: main `56235d5`, pilot allowlist trong CM4_R32B_PILOT_AG.md tại cùng commit. Quyền vận hành chỉ thuộc AG. Codex xây code và kiểm fixture/mock, không prepare hoặc inference thật. Không thay production/full_case_v1/LOCKED_TEN, model, chunk, reranker, caps hay tích hợp advisory.

## Hai loại artifact không hoán đổi

MOCK_ONLY của b1 vẫn giữ CLI riêng. TEST_NATIVE chỉ dành cho fixture Python có factory thay dữ liệu/transport; không seal vận hành và không có plugin/factory tùy ý qua CLI. NATIVE dùng factory cố định và phải qua exact allowlist năm tuple × BASELINE/CONTEXT, cần toàn bộ need/source/lineage bindings do adapter xác minh. Không đổi profile của root đã tạo.

Native prepare tạo root mới từ official a2 inspection và selector v2. Mỗi phía có raw prefix bất biến, source/observation/PLAN/mapping riêng, native ledger, request artifacts và transport receipts riêng. Prefix không chứa receipt/verdict Review cũ. Native Engine mở bằng constructor hiện hành; frozen header/identity/config vẫn phải khớp, không sửa để qua validator. Native publication là host action sử dụng locked B2 observation và source permit, không gọi retrieval/rerank hay tạo provider receipt lịch sử.

## Quyền và evidence

Native source permit xác minh query case/source hash, approved decision, current closure, supports, canonical query và embedding cap bằng tài sản local. Hit ref/open_ref chỉ là lead, không cấp quyền đọc. Review giữ passage order/Top 10 từ adapter. Model view, schema, InputPolicy, fitting và final-wire visibility do Engine hiện hành xác định; excerpt bị fit loại không được coi đã giao. Chỉ native reply/receipt thành công mới cập nhật delivery, và native action validator mới commit kết luận.

Case Profile OFF và advisory OFF: runner không gọi các module thử nghiệm profile/advisory. Model/tokenizer/renderer/API/schema và technical caps lấy từ PLAN đóng băng, preflight kiểm tương thích; thiếu asset hoặc binding không được thay bằng mock count/READY. Scope fence phải kiểm active query/need/variant/model/session trước admission, transport và effect; không chạy Survey mới, search query khác, helper retrieval/rerank, PROPOSITION hoặc nhánh fallback ngoài phạm vi.

## Định danh và tính bền vững

Native request ID được giữ theo Engine. Hai phía có thể có cùng native ID nhưng registry attempt ID thêm session namespace, transport folders và receipts tách riêng; không dùng cùng ID để suy alias. Registry giữ reservation trước network, prepared payload/schema/prompt proof và receipt/error gốc. Không tự retry/reset. UNKNOWN hoặc attempt chưa đối soát khóa mọi lần gửi trong pilot; resume chỉ xử lý bằng chứng có sẵn, không tự POST lại.

Shared prefix usage ghi theo prefix_id duy nhất, không cộng cả hai child ledgers. Usage/fees attempt mới, lỗi, retry lịch sử, in-flight và UNKNOWN phải giữ; không có phí không có nghĩa bằng không. Physical root/implementation/manifest/source/head bindings chặn copied root hoặc code/input đã đổi. Phạm vi chống trùng là registry của root đã được AG kiểm; không bảo đảm registry toàn cầu giữa những campaign độc lập được tạo ở nơi khác.

## Cần kiểm trong vận hành

Local fixture không chứng minh mô hình/provider sẽ giữ chất lượng hay remote tokenizer attestation. AG phải kiểm lại 51 nhóm/510 ordered refs mỗi phía và năm prefix thật bằng CLI a2, rồi native preflight trên đúng assets/pins; đủ 49 cặp BASELINE/45 CONTEXT cộng theo search query. Chỉ execute sau verify/seal hợp lệ, giám sát request đầu và dừng lỗi/UNKNOWN/phân kỳ/loop. Không mở rộng sang 46 nhóm sau hoặc suy F1 toàn mẫu từ pilot.
