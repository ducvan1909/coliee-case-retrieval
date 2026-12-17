# Q2.3d — invariants và phạm vi an toàn

Base `a6679419f57ec9d9f68bb8e7808c1594e885f041`; chỉ collector host đổi production. Không thay Engine, projection, field eligibility, model payload/schema, admission, checkpoint gốc, usage, Source Gate hoặc pins. Đường gọi Q2.3c `runner.runtime` vẫn gọi `collect → write_snapshot` như trước.

## Nguồn và phần có thể thay đổi

| Nguồn | Contract / cách quan sát |
|---|---|
| Native `events.sqlite3` | Ledger có hai trigger append-only chuẩn. Cursor đọc suffix qua head đã chụp trong SQLite read transaction; bảng schema/trigger phải được xác minh |
| Native request/receipt | Cache có RunState riêng; request_result/request_reconciled và mọi event có request ID làm dirty request. Oracle dựng RunState mới từ raw ledger, tránh dùng cùng cached Engine.state |
| Manifest đã admit | Có path/hash/provenance của admission; file có thể mất, hỏng hoặc thay bên ngoài ledger. Khi dirty dùng verifier `_manifest` hiện có, không tự hợp thức hóa bytes mới |
| Attempt/response/retry directory | Không có immutable journal chứng minh terminal file đã ổn định. Kiểm metadata mọi request mỗi lần, kể cả sau success. Late response/retry có thể xuất hiện mà không có event mới |
| Snapshot telemetry JSON | Derived output, atomic JSON với checksum nhúng Q2.3c. Không làm authority hoặc nguồn restore cache; không sửa sealed storage |

Cache chỉ tồn tại trong RAM của Engine, không lưu cursor vào checkpoint/snapshot. Cold restart/resume luôn đọc lại source. Snapshot cũ/hỏng không thể phục hồi một cursor mới rồi bỏ mất event. Crash sau collect nhưng trước persist có thể để file telemetry cũ; native checkpoint không đổi và lần sau dựng lại/cập nhật từ nguồn. `KeyboardInterrupt`/`SystemExit` sau khi áp dụng suffix cũng xóa cache và re-raise; connection đóng trong finally.

## Binding, invalidation và cache integrity

Binding gồm telemetry version, đường native DB đã resolve, compact profile mode/version, transport directory và fingerprint API. Không dùng độ dài history làm chứng minh duy nhất. Đổi binding hoặc DB identity tạo cache mới. SQLite header 100 byte, metadata DB/WAL, schema/trigger, head và record anchor phát hiện thay đổi thế hệ, rollback/truncate và ordinary same-count rewrites; khi không chứng minh được native append-only contract thì full fallback.

Native cache metadata được bảo vệ bằng membership và immutable tuple guards cho những trường collector thực sự dùng; không serialize/hash raw payload/history để dò thay đổi. Khi request dirty, đọc lại source admission/receipt theo seq. Dòng output cache có checksum gắn run/mode/transport, request ID và generation stamp từ request/receipt/file signatures. Không nhận `None` cho ID hợp lệ, row của request khác, row của run khác hoặc tuple cũ sau một generation thay đổi. JSON được materialize thành object tách rời; sửa summary caller không sửa cache.

Lỗi cache thông thường xóa cache rồi tính full; lần kế tiếp cold rebuild. Không sửa source để làm cache hợp lệ. Nếu chính native source hỏng đến mức oracle không đọc được, không bịa số liệu hoặc bỏ gate để tiếp tục.

## Mẫu số và số liệu

Output schema/version Q2.3c giữ nguyên, so toàn bộ object với oracle tại từng checkpoint. Request ID là mẫu số logical duy nhất; retry_of logic khác retry_index vật lý. Attempt file được ghi trước POST vẫn UNKNOWN nếu thiếu response/receipt có binding. Late response không tự biến thành native success; reconciliation giữ sự phân biệt logical outcome và physical evidence. Không nhân token delta logic thành physical bill.

Instrumentation nằm ở `engine.last_compact_profile_telemetry_metrics`, ngoài snapshot/model payload: `event_rows_read`, `request_source_rows_read`, `anchor_rows_read`, `request_rows_recomputed`, `metadata_stats`, `derived_rows_verified`, `path`, `fallback_reason`, `ledger_header_bytes_read`. Tổng native event records thực đọc là ba bộ đếm rows cộng lại; no-op vẫn đọc hai anchors, không báo 0 tổng reads. Benchmark đếm manifest/attempt/response content reads riêng; response có thể được đọc hai lần đúng theo verifier cũ.

## Giới hạn còn lại

- Metadata polling và tuple guards, kiểm checksum/materialize dòng derived, tổng hợp summary và serialize/persist toàn snapshot vẫn **O(N)**. Cập nhật native event và đọc nội dung request mới/dirty là incremental. Không gọi toàn bộ collector hoặc checkpoint là O(1).
- Metadata file dùng inode/size/mtime_ns/ctime_ns. Trên Windows ctime có thể là creation time. Live rewrite/copy/restore bảo toàn toàn bộ các metadata này không được bảo đảm phát hiện; không chỉ giới hạn ở kẻ tấn công. Writer/restore hoạt động ngoài contract cần dừng writer và cold rebuild/cache discard. Không dùng cache làm bằng chứng source integrity. Cold rebuild vẫn xác minh manifest hash bằng verifier cũ.
- Cache chỉ là dữ liệu dẫn xuất trong process; không bảo vệ trước người cố ý sửa đồng thời tất cả guard/checksum để tạo cache giả. Không có cache disk hoặc migration cache qua version.
- Giữ thêm native RunState và serialized derived rows dùng RAM. RAM đo trong process riêng ở từng kích thước; không gọi scan/parse giảm là RAM miễn phí.
- Benchmark là SQLite/manifest/formatter tổng hợp, 10% admissions có attempt và một nửa có response; không chứng minh latency live, savings token/cost hoặc F1. Không gọi provider/tokenizer/service/GPU.

Có thể dùng `collect_full(engine, transport)` trực tiếp khi cần tính lại đầy đủ; xóa riêng thuộc tính RAM `_compact_profile_telemetry_cache` hoặc restart process cũng buộc cold rebuild. Đây là API host/dev; không sửa checkpoint, pins hoặc runtime đang được AG pin để áp dụng bản code mới.
