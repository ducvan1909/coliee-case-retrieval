# R3.6b.2 implementation contract

Đối chiếu code tại `BENCH_CODE_FREEZE.json` và kế hoạch main `a4239964391b3343808a0be06c5d620d05e46253`. Tài liệu mô tả contract triển khai; kết quả benchmark và nghiệm thu cuối phải đọc từ artifact tương ứng. `operational_ready=false` ở mọi đường CLI.

## Phạm vi và entry points

Giữ sáu session descriptor của `approved.json`: query case 016438 SQ5 prefix723, query case 053591 SQ3 prefix385 và SQ8 prefix957, mỗi scope có BASELINE và CONTEXT. Tổng29 +29 candidate-session. SQ8 dựng từ prefix riêng; Engine hoặc suffix mới của SQ3 không được chuyển sang SQ8. Giữ native Review, policy, caps, guard, Case Profile OFF và Advisory OFF.

Public CLI thuộc package `pipeline_v2.experiments.cm4_r36_runner` có `prepare`, `preflight`, `verify`, `seal`, `status`, `status-fast`, `execute`, `stop`, `resume`, `worker-status`, `worker-stop`. Đây là lifecycle fixture OS-temp có HTTP mock, không phải authorization vận hành campaign. `execute --session <id> --worker cold|warm --command-id <id>` nhận tối đa một request giả. `cold` là mặc định. Các control cũ `registry-smoke` và `native-fixture` được giữ riêng.

Các API nội bộ chính:

| API | Contract |
|---|---|
| `persistent.dispatch(root, desc, mode='execute', fault=None, backend='cold', command_id=None, timeout=900)` | Public lifecycle giữ coordinator lease; dispatch kiểm package/scope và điều phối một command qua journal. Chỉ mode execute được hỗ trợ tại API này. |
| `persistent.inspect_worker(root)` | Trả metadata và trạng thái owner lease; loại capability khỏi kết quả. PID là quan sát, không phải bằng chứng ownership. |
| `persistent.retire(root, timeout=30)` | Yêu cầu đóng worker bằng generation/capability. Busy hoặc chưa chứng minh đóng trả UNKNOWN; không kill để giành quyền. |
| `persistent.reconcile_pending(root, verified_reconcile_results)` | Chỉ đối soát command cũ sau native recovery và fresh full-status proof. Không phát HTTP. |
| `SessionCache.open(factory, ...)` | Giữ factory context của đúng một binding, kiểm proof trước reuse; cold factory vẫn là đường dựng ban đầu và rebuild. |

Worker bị ràng buộc root, owner, session descriptor đầy đủ, variant, generation, worker/server SHA, runtime, observation và prefix. Server kiểm root vật lý, owner marker, catalog và runtime/assets views được duyệt trước khi import namespace runtime lịch sử. Native worker kiểm lại package, seal, source/runtime pins và scope ở từng command. Mạng bị chặn; IPC dùng JSON trên filesystem, không dùng socket hoặc pickle.

## Leases, startup và tài nguyên

| Lease | Chủ giữ và phạm vi |
|---|---|
| `coordinator.sqlite3` | Public lifecycle controller giữ trong thao tác điều phối; không đủ để chứng minh worker con đã chết khi controller mất. |
| `worker_dispatch.sqlite3` | Serialize dispatch client và pending-command handling. |
| `worker_owner.sqlite3` | Worker giữ từ trước import nặng/package checks, qua vòng chờ command và toàn bộ cleanup/cache.close. OS giải phóng khi process chết. |
| `worker_operation.sqlite3` | Giữ trong native command, GC/observer và persist durable reply; status proof publisher chỉ chạy khi operation đã quiescent. |

SQLite dùng `BEGIN EXCLUSIVE`, connection rollback/close tường minh. Không dùng PID để giành lease. `STARTUP.json` được ghi trước spawn. Worker công bố `OWNER` STARTING rồi IDLE khi sẵn sàng; chưa IDLE không được dispatch. Startup quá deadline hoặc marker chưa đối soát không tự sinh worker thứ hai. Trường hợp không đủ proof có thể cần xử lý blocker thủ công; không có tự reset marker để vượt gate.

Warm giữ một Engine của một session tại một thời điểm. Đổi session/backend/revision yêu cầu worker cũ retire có bằng chứng; khi đang busy thì chặn. Cold cũng dùng cùng owner/command protocol nhưng đóng sau một command, không giữ Engine. Đóng factory context, SQLite và mmap trước khi nhả lifetime owner lease. Một warm worker idle vẫn giữ RAM và tài nguyên đến khi retire hoặc process kết thúc.

## Command identity, ACK và recovery

`worker_mailbox/` chứa launch/owner metadata, `PENDING.json`, command, reply và ACK theo command ID. Capability chỉ là dữ liệu IPC local; không đưa các file chứa capability vào báo cáo/Git.

Dispatch lưu trước command: session, generation, backend, owner, descriptor, worker SHA, head và danh sách attempt ID đã có. Server chỉ xử lý command có đúng generation/capability/binding, không có vòng tự sinh action/request tiếp theo. Mỗi execute gọi native core tối đa một bước, giữ reservation, delivery guard và owned transport mới ở biên request.

Reply bền vững được ghi khi còn operation lease. Client kiểm command ID, generation, session, backend và worker SHA trước ACK; ACK lưu digest reply rồi mới xóa pending pointer. Một command ID có durable reply được trả lại với `replayed_response=true`, `new_http_mock_calls=0`. Kết quả đó là trạng thái tại command cũ; không được ghi đè snapshot/head mới hơn. Command đã admitted nhưng thiếu reply không được gửi lại, kể cả khi worker chết hoặc controller không nhận kết quả.

`resume` giữ nghĩa chỉ đối soát: retire worker, dùng native/guard receipt proof để hoàn tất known outcome, rồi lấy full-status proof mới. `reconcile_pending` chỉ ACK khi có đúng một attempt mới thuộc session so với danh sách trước command, tất cả attempts COMMITTED, receipt được registry validate và đúng native request/session, native/registry/attempt head trùng, worker SHA đúng, database SHA hiện hành đúng proof, không native pending hoặc candidate bị chặn. Zero proof, UNKNOWN, sai binding hoặc nhiều attempt không được tự bỏ qua. Một reply đã có vẫn phải qua kiểm binding. `new_http_mock_calls=0` cho command phục hồi.

STOP, reservation, terminal và unresolved attempt vẫn được native/public preconditions kiểm trước request. UNKNOWN giữ nghĩa không biết outcome; không biến missing response thành cơ hội cấp budget hoặc gửi mới. Các precondition error public trả JSON và exit khác0. Các giới hạn startup, timeout và recovery được báo thành blocker, không tự fallback sang một request cold mới.

## Disposable state và incremental proof

Cache không cấp quyền read/cite, delivery hoặc verdict. Quyền tiếp tục do native state, Source Gate, fitting, receipt/delivery và commit contract quyết định. Không đánh dấu COMPLETE do đủ bước hoặc action success; cần bằng chứng kết thúc search query của native và registry.

Trước reuse, runner kiểm typed memory seal toàn bộ RuntimeSnapshot projection và các action-local caches đã liệt kê, rồi kiểm SHA toàn bộ bytes native database so với checkpoint trước. Memory projection dùng **toàn bộ `vars(RunState)`**, không dùng `state.snapshot()` rút gọn. Các key có tag kiểu; tuple/int/string không bị nhập nhằng bằng `str(key)`. Không có shortcut tin identity của mutable object.

Cuối bước, runner đọc raw `(seq, record)` SQLite rows theo thứ tự, so nguyên prefix đã lưu, yêu cầu sequence liên tục1..N, chỉ deserialize phần đuôi mới và so với các event native đã áp dụng. Đây là tối ưu deserialize/state projection; vẫn có full database read/hash, không phải incremental I/O thuần. Sửa giữa prefix, rút ngắn, lặp/thiếu/đảo event, thay bytes giữ metadata hoặc lệch RAM/durable proof phải bị chặn.

Ở `uses % 3 == 0`, runner tạo RuntimeSnapshot mới từ ledger và so đầy đủ projection bằng typed structural equality. Nhánh kiểu đặc biệt fallback fingerprint; không thêm field exclusion để tăng tốc. Exclusion của phép so full-oracle chỉ gồm bookkeeping hoặc lazy materialization: `stats`, `depth`, `generation`, `projection_epoch`, `_identity`, `_snapshot`, `_guard_catalog_refs`, `_guard_fetched`, `_guard_delivered`, `_guard_assessments`, `_guard_assessments_dirty`; `ledger` được loại khỏi projection vì là handle. Memory seal vẫn giữ các field bookkeeping/lazy nói trên, hasher được biểu diễn bằng digest trạng thái. Các runtime attribute mới khác mặc định vẫn đi vào proof và có thể fail closed nếu không seal được.

Streaming fingerprint giữ đúng byte contract của `normalized` + compact sorted JSON cũ. `fingerprint_reference` và `normalized` còn làm oracle kiểm tra. Buffer64KiB, memo literal bất biến tối đa8MiB trong một invocation; không memo mutable graph qua các lần gọi. Structural equality đi qua mọi field; kiểu/key không được fast path hỗ trợ dùng fingerprint hiện hữu.

## Asset checks và retained backings

Mỗi reuse tiếp tục chạy native `SparseSession.revalidate()` đầy đủ, fresh `SourceToolsSession` constructor và fresh `MapFirstQueryTools`/`query_start`, kiểm query source hash và tools fingerprint. Source artifact cache được xóa về trạng thái gần cold. Không thay full-content validation bằng mtime hoặc chỉ `guard()`.

Identity inventory chỉ giải quyết stale **handle** sau atomic replacement. Nó ràng buộc đúng9 backings của hai runtime/assets views đã duyệt:

- SQLite `reader.database` phải là `lexical.directory/lexical.sqlite3`; `PRAGMA database_list` chỉ có main đúng file, không attachment, WAL hoặc journal.
- Hai channel case/passage, mỗi channel đúng memmap slot: indices→`<kind>.indices.npy`, values→`<kind>.values.npy`, offsets→`<kind>.indptr.npy`, cases→`<kind>.cases.npy` trong index directory đã bind.
- Memmap phải mở, class/structure được hỗ trợ, nằm trong assets root; inode/file identity phải có. Hybrid session phải là None; SourceTools dùng snapshot vay mượn và các lớp được hỗ trợ.

Kiểm identity trước và sau full validators. Identity đổi thì đóng đối tượng/handle cũ rồi dựng lại bằng full cold factory trước action; cache miss được ghi nhận. Sai cấu trúc, không chứng minh được identity hoặc content validation fail thì chặn. Inventory9 backings không phải bằng chứng hash toàn asset root; bằng chứng nội dung vẫn do các native validator đầy đủ ở mỗi lượt. Không giảm tần suất kiểm để đạt mục tiêu tốc độ.

## Metrics thực tế

| Field | Phạm vi và cách dùng |
|---|---|
| `controller_cli_wall_seconds`, `controller_cli_cpu_seconds` | Process CLI qua result assembly; không gồm child/server CPU và final JSON rendering/flush. |
| `command_wall_seconds`, `command_cpu_seconds` | Server gọi worker.main, load result, GC và sample memory; không gồm persist durable reply. |
| `post_main_gc_wall_seconds` | Phần GC con nằm trong command; không cộng thêm vào command wall. |
| `idle_memory_after_main_gc.current_working_set_bytes` | Windows RSS sau khi main trả về và GC, còn retained cache; unsupported/counter failure là None. |
| `idle_memory_after_main_gc.lifetime_peak_working_set_bytes` | Peak của cả process lifetime; không phải peak riêng request. |
| `generation_startup.wall_seconds/cpu_seconds` | Module server entry đến READY; chỉ tính một lần theo generation; Python startup trước module entry chưa tách được. |
| `cache_reused`, `cache_miss_reason` | Quyết định thực tế sau validation/rebuild; không suy từ trạng thái cache trước request. |
| `cache_components` | Calls và inclusive wall/CPU cho validation, trước/sau memory seal/ledger hash, backing identity, full asset/source/query checks, full oracle và seal/persist. Thành phần lồng nhau, không cộng trực tiếp. |
| `native_db_sha256`, `native_event_count`, `assets_verified_at_utc` | Proof/attribution của native result; status chỉ đọc không tự tạo timestamp kiểm assets mới. |

`total_worker_wall_seconds` và `total_worker_cpu_seconds` lịch sử tính từ import module, tích lũy giữa các warm command. `peak_working_set_bytes` cũng là lifetime peak. `retained_working_set_bytes` cũ lấy trước GC/main-return; dùng trường observer mới để đánh giá RAM giữa lượt. Không dùng các counter cũ như per-step metric. Optional component profiling thêm wrapper overhead; phần chưa tách được ghi UNKNOWN. Public CLI wall gồm điều phối và giám sát; không cộng thêm child wall vào cùng tổng.

## Bằng chứng hiện có và giới hạn nghiệm thu

Implementer đã chạy15 tests thuộc `test_persistent.py` (8), `test_profiling.py` (3) và `test_typed_fingerprint.py` (4): PASS. Bao gồm500 typed-digest cases,500 equivalence cases, mutation/shared/subclass, slot swap, attachment/journal, mapping đóng/thay thế và imported profiler cleanup. Review độc lập và các regression rộng hơn đọc `INDEPENDENT_DESIGN_REVIEW.md` cùng artifact test hiện hành; unit PASS không chứng minh sáu đường native cuối.

`source_smoke/SMOKE_MATRIX.json` và `SOURCE_SMOKE_SUMMARY.json` chứng minh implementation **trung gian** dưới `SMOKE_CODE_FREEZE.json`: prepare/preflight6/verify/seal, SQ3 BASELINE ba warm command, full/fast parity58 dòng, oracle lượt3, retire và command4 qua generation mới. Bốn attempts COMMITTED; cache false/true/true/false, worker đã retire. Tổng smoke2440.73s; fast selected1.969/1.835s, full status khoảng140s. Nguồn code tương ứng đã lưu tại `smoke_sources/`. Không chuyển kết quả này thành nghiệm thu worker benchmark cuối: sau smoke đã đổi fingerprint, backing inventory, metrics và profiler cleanup.

`SOURCE_FP_MATERIALIZED.json` và `SOURCE_FP_STREAMING.json` là phép đo read-only trên projection source SQ3, digest trùng; đó là bằng chứng thành phần, không phải native Engine throughput hoặc chất lượng Review. Profiling bootstrap trước tối ưu dùng legacy policy được ghi nhãn riêng, không thay cho parity lifecycle hiện hành.

Tại thời điểm viết contract, benchmark cuối đang được điều phối riêng: cold/warm cùng chuỗi action, ba vòng18 execute/3 full status trên sáu phiên, lịch contiguous và alternating tách riêng, restart, fault/recovery và đối soát58 candidate-session. Chưa khẳng định mục tiêu giảm70%, parity payload/refs/spans/receipt trên tất cả sáu phiên hoặc terminal cuối nếu artifact cuối chưa chứng minh. Giữ421 requests lịch sử gồm3 retries và token1.787.459 input/45.129 output là accounting contract cần đối chiếu; không tính dừng sớm, unresolved hoặc request UNKNOWN thành savings.

Không có authorization vận hành thật, inference, retrieval/rerank, deploy hay R3.6c. Kết quả fixture, conclusion unresolved theo script và kiểm protocol không chứng minh chất lượng liên kết viện dẫn của model hoặc gold COLIEE.
