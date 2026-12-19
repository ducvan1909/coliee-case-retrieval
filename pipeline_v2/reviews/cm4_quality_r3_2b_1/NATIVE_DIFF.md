# R3.2b.1 · Chênh so với Review gốc

| Lớp | Có trong checkpoint mock | Còn phải nối ở R3.2b.2 |
|---|---|---|
| Nguồn | Official pool inspect + provenance/boundary/source gate replay, prefix bất biến và hai child ledger | Native Engine constructor đối chiếu frozen config/identity/assets, publication qua native permit/reducer |
| Queue/state | Observation file và custom mock marker, materialize bằng host RAM | Native search queue trong RuntimeSnapshot, không dùng marker mock làm native result |
| Fence | Scope/variant/need/model/action/quota, stop/UNKNOWN, registry lock và copied-root guard | Bind exact original Review payload/schema/frozen prompt và enforce tại mọi đường native/recovery/helper |
| Quyền đọc | Không cấp grant, review_ready=false | Native source verification/read capabilities/evidence_packet/action_contract và visibility của final wire |
| Fit | Token và request key khai báo mock | Original InputPolicy/tokenizer/schema/caps, post-fit bytes đã giao; record bị fit loại không thành received |
| Receipt | Durable MOCK_RECEIPT bound request + reservation | Native transport receipt và Engine.reply/execute_pending, không copy receipt/verdict lịch sử |
| Chi phí | Prefix dedup, attempt reservation, mock usage/cost UNKNOWN giữ nguyên | Usage native gồm errors/unknown/in-flight, delta mới và prefix chung đúng một lần |
| Vận hành | Setup-mock/simulate/status/resume/stop | Prepare/preflight/verify/seal/execute/status/stop native riêng, không tự retry, không full-case runner |

Nghiệm thu mock không chứng minh runtime sẵn sàng, quyền đọc hoặc chất lượng COLIEE. Không có inference thật trong checkpoint này.
