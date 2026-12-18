# R2.7e — proof contract

Các proof dưới đây là evidence về dispatch, không là nhãn gold hoặc kết quả chất lượng. Thiếu evidence độc lập thì BLOCKED_UNKNOWN; intent/admission/call ID thiếu riêng lẻ không là proof chưa gửi.

## Nguồn tin cậy

Trust policy ở ngoài snapshot và child, do bên vận hành quản lý độc lập với packet evidence. Nó khóa capture SHA, bundle SHA, inventory SHA, commit015320c, source code đã audit, scorer/backend identity, dispatch window, issuer/public-key scopes và registry root chuẩn hóa. Proof ký cả policy_sha256: đổi registry, key, cửa sổ hay backend không được tái sử dụng proof cũ.

JSON có chữ ký không tự chứng minh sự thật backend. Issuer chịu trách nhiệm tính đầy đủ/authenticity của export, process monitor và storage/rollback evidence. Không tạo issuer mới hoặc tự ký cờ unsent để hợp thức hóa thiếu chứng cứ. Không có nguồn xác minh đáng tin thì giữ BLOCKED_UNKNOWN.

Real dùng Ed25519 public key32bytes đã pin SHA256, verifier import lazy; thiếu cryptography thì BLOCKED_PROOF_CAPABILITY trong reason và không gửi. Codex không cài dependency vào môi trường AG. HMAC-SHA256 chỉ dùng cho mock; mock key/capture/bundle không mở nhánh real. CLI không có chức năng ký evidence. Fixture có signer giả chỉ để fault injection.

## Envelope

Mỗi envelope gồm issuer, payload, signature base64. Bytes được ký là JSON payload UTF-8, sort_keys=true, separators=(',', ':'), ensure_ascii=false, allow_nan=false.

Payload ràng buộc kind, parent_digest, parent_key, policy_sha256, attempt_id, logical_id, request_id theo công thức protocol gốc, backend exact và mode. records chứa evidence riêng cho kind. Issuer phải nằm trong policy, đúng mode và được phép ký kind tương ứng; key không được nằm trong parent/child/registry.

Packet gồm capture và resolution. Không nhận boolean safe/unsent, tasks=0 hay việc không thấy log như bằng chứng đầy đủ.

## Capture integrity

CAPTURE_INTEGRITY phải có writer_stop_id, storage_epoch, rollback_source, rollback_start_event/rollback_end_event và kết quả NO_ROLLBACK được nguồn độc lập xác minh, files_digest khớp toàn capture manifest, wal_inventory khớp các WAL/SHM đã chụp.

Manifest chỉ tự kiểm hash không chứng minh không rollback. AG phải xác minh writer dừng, snapshot nhất quán và khả năng mất file/volume rollback bằng evidence ngoài snapshot. Toàn bộ file, kể cả hidden/WAL/SHM, phải nằm trong inventory; adapter chỉ mở bản làm việc tạm đủ WAL bằng SQLite mode=ro, không immutable và không mở ghi DB cha.

## Resolution

- BEFORE_SPAWN: monitor_source, stop_event_id, process_identity, dispatch_audit_sha256 đã pin, stop_timestamp_utc và phase đã xác minh BEFORE_ADMISSION, HYDRATE_METADATA hoặc AFTER_ADMISSION_BEFORE_SPAWN. Evidence phải xác định trực tiếp điểm ngắt trước scoring spawn trên code được audit. Admission thiếu call ID mà không có witness này vẫn UNKNOWN.
- BACKEND_NEGATIVE: export source/auth scope, retention/time window với UTC offset và skew hữu hạn, chuỗi pagination không hổng/chu kỳ, các positive controls call_id+request_id đã biết và toàn bộ dispatch window tới confirmed stop. Bản export có interrupted request hoặc mâu thuẫn local send evidence không được kết luận chưa gửi. Issuer phải chứng minh phạm vi backend đầy đủ, không suy từ không thấy task.
- COLLECT_CALL: call_id, backend_locator, request_confirmation_id đúng request/backend/attempt và capture. Không dùng call đã thuộc SUCCESS khác hoặc mâu thuẫn submission local. Chỉ collect, không submit. Receipt phải qua request fingerprint/model/revision/vector/token/call/attempt binding và hash trước khi kế thừa.

Thiếu nguồn độc lập, phạm vi export không đủ, sai hash, thời gian/pagination/positive controls không hợp lệ hoặc có mâu thuẫn đều dừng. Receipt đúng format nhưng không có provenance hợp lệ cũng không mở đường gửi.

## Dispatch audit và durability

Xem DISPATCH_AUDIT.json. Thứ tự gốc: file intent fsync → SQLite INSERT INTENT/commit FULL-WAL → client metadata hydrate → admission write_once file fsync → scoring spawn → submission/call ID file fsync → server result validation/client result → raw receipt file fsync → SUCCESS DB commit. Hydrate không nhận query/documents để scoring.

write_once và durable chỉ fsync file; không chứng minh directory metadata hoặc nhiều file đồng thời bền vững qua mất điện/volume rollback. Vì vậy thiếu admission sau restart không tự chứng minh chưa spawn. Toàn bộ registry+child bị rollback đồng bộ ngoài trusted anchor cũng không được công cụ tự coi là run mới.

## Receipt local và cửa sổ orphan

Khi dùng --receipt, file phải là raw receipt theo schema harness gốc (có logical/attempt/mode/call identity), giữ nguyên bytes. SHA phải khớp local_receipt_sha256 trong COLLECT_CALL đã ký hoặc file tương ứng trong snapshot capture đã xác thực. Chỉ khớp model/request/vector không đủ chứng minh nguồn. Nếu không có SHA độc lập, chỉ có thể collect trực tiếp backend bằng call ID đã xác minh; không tự bọc/sửa JSON để vượt gate.

Nếu crash sau lưu recovered_receipt.json nhưng trước meta DB, status chỉ nhận lại orphan khi bytes khớp SHA độc lập nêu trên. Orphan tự tạo hoặc sửa score bị chặn trước khi ghi meta hay gửi. Trường hợp collect trực tiếp backend rồi crash ở cửa sổ này mà chưa có digest độc lập sẽ BLOCKED_UNKNOWN; công cụ không tự tin hash của chính file orphan. Giữ nguyên mọi file để đối soát thêm.
