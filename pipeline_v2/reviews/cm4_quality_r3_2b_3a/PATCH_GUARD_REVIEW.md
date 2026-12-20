# Thay đổi runtime và guard

Audit qua Git diff raw source, không áp patch vào các snapshot.

| Khoảng phiên bản | Thay đổi liên quan | Phạm vi/đánh giá |
|---|---|---|
| `638ebda` → `a250c88` | source_context_recovery; xử lý context request khi paragraph đã thấy, neighbor context và source_context_unavailable; generation recovery tôn trọng reviewed continuation | Chủ yếu Survey và source-context recovery. Pilot bắt đầu sau Survey, không tự chạy lại các phase này; không tự yêu cầu runtime cũ nhận event/schema mới |
| `a250c88` → `fcd2e0f` | Ledger response-schema authorization/suffix hash; response_schema_recovery proof; migration, case_artifacts, verification và lineage; action_contract chỉ nhận schema-rejected receipt đúng trạng thái, nhận ResponseSchemaError | Quan trọng cho plan continuation có recovery authority, đặc biệt 038947. Kiểm module/hash/API khác với chứng minh replay toàn history; không bật recovery mới cho runtime chưa có module |
| `fcd2e0f` → `56235d5` | Không có diff file Python tracked | Khớp source tại base không giải quyết hai nhóm pin trước đó và không tự cung cấp post-fit visibility guard |
| `56235d5` → `2e852b4` | Engine thêm `_fit_review_evidence_payload`, action_contract thêm literal visible_refs/visibility/validate_visibility; admission current_payload_source_refs lấy từ final wire proof; nhiều thay đổi Review/compaction/runtime_snapshot và counter-budget tối ưu | Source đã khác các pin. Không cherry-pick đè runtime lịch sử. Guard final-wire delivery cần cho contract pilot; ba native probes chứng minh source cũ không chống được final-fit loss fixture |

Runner bổ sung tại 2e852b4 có registry/STOP/resume/fence/pin kiểm cả hai root; đây là guard điều phối, không được dùng để tự khẳng định guard bên trong frozen runtime đã tồn tại. Một controller và ba process có thể giải quyết xung đột import/pin nhưng tự nó không sửa false delivery. Vì vậy không triển khai kiến trúc 3b để vượt gate thiếu post-fit guard.

Các hàm recovery/profile được ghi trong MATRIX bằng signatures và AST inventory; các semantics chưa kiểm sau blocker quyết định giữ UNVERIFIED. Không báo API import thành công là toàn bộ recovery/guard PASS. Khác biệt source ở các nhánh thử khác chỉ là evidence review, không được nhập sang nhánh này.
