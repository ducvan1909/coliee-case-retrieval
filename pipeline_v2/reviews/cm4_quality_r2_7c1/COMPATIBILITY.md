# R2.7c.1 — tương thích

| Thành phần | Contract và kết quả |
|---|---|
| AG Part B schema | Các khóa history/input/sidecar/locators thực phù hợp importer; rich fixture có extra prepared/branch/passage/admission metadata, binding/checksum tính lại, export → build → import PASS |
| Mapping trước rerank | Enumerate original prepared.passages đúng admission documents; giữ index/case_rank/hit_ref/hash/span, không lấy observation sau rerank |
| Duplicate documents | Text giống không gộp index/ref; drift query/documents hoặc đổi ref/order bị từ chối |
| Provenance | Giữ historical UNKNOWN độc lập với proof mới VERIFIED_PRE_SEND, không tự nâng mapping lịch sử |
| CONTEXT | Bật thì yêu cầu ba arm trên mọi search query; default tắt vẫn hai arm |
| Import coverage | Inputs được chọn phải phủ đúng scope history đã lọc; không dùng gold để lọc |
| reuse_identical | Alias chỉ sau SUCCESS cùng measurement/scope/query/documents/passages/pair_tokens/scorer/mode và lineage |
| dry-run | proposed_reservations logic giữ nguyên; physical_forecast mới dùng helper thực của execute; real_execution_eligible vẫn NOT_CHECKED |
| Accounting | Physical reservations khớp send mock, prior FAILED_SAFE không thành alias; retries0/inflight1 và sáu null+ack giữ nguyên |
| State | Crash receipt-before-alias, corrupt SUCCESS, UNKNOWN, version/arm order, resume/collect và hai process reuse PASS |
| Evaluator | Khóa snapshot trước gold, dùng source SUCCESS cho alias; oracle PASS; missing receipt arm UNPAIRED không winner; historical drift thiếu reference giữ UNKNOWN |
| Journal cũ | Schema SQLite không đổi nhưng identity/code/commit đổi nên không resume xuyên commit; không migration hoặc sửa pins/manifest |

Lineage tightening không đổi forecast canonical vì các arm cùng search query do importer tạo có cùng proof. Blueprint giữ fixed inventory identifiers và metadata cardinality; mọi nội dung scorer đều được tạo giả. Các con số pairs/batches khớp cardinality phần B; token chỉ hằng số mô phỏng. Input/journal lớn nằm trong RESULTS/ ngoài Git, không copy state AG.
