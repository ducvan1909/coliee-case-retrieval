# Checkpoint delta đã triển khai local — 30/11/2026

Không deploy, upload, gọi Modal/model trong lượt Codex này. Source gen88, các checkpoint/report/plan đã seal và unknown usage lịch sử giữ nguyên. Gói full-checkpoint c80a9a và gói delta thử đầu bfb922... không được dùng để chạy với source đã đổi; namespace cuối ghi trong validation/AG_RUN.

## Thay đổi thực tế

Thêm `delta_checkpoints.py`: base snapshot + delta SQL logic + CAS artifact + manifest parent hash có seal. V1 reader/writer vẫn giữ cho nguồn cũ và compaction/export rõ ràng. Lần đầu capture một append store mới vẫn snapshot DB đó một lần; các barrier sau chỉ SELECT đuôi event sau cursor, kiểm schema/head/anchor và xuất seq/payload bytes nguyên gốc. Không rglob, backup hoặc hash lại controller DB toàn bộ ở các barrier thường. Snapshot DB phụ M3 chỉ khi registry báo thay đổi; không bỏ state của embedding/helper/reranker.

`checkpoint_tracking.py` theo dõi correctness writes dưới mutation/barrier lock của worker một owner, đăng ký artifact và dirty store. IPC gửi registry trước barrier và đợi ACK thành công; cursor/danh sách pending chỉ tiến sau ACK. Các emitter controller manifest/raw/provider result/seal, helper RPC/cache, embedding events, M3 SQLite+vector shards+JSON và retrieval diagnostics đều được bao phủ. Store lạ/không có adapter không được giả là controller tail. Writer/commit lỗi sẽ latch failure, không tiếp tục provider hoặc tự resend.

Một số source writer nằm trong hash bindings của sparse/index/cache đã trả tiền. Lần tích hợp đầu làm Sparse artifact dependencies differ; đã khôi phục chính xác byte/hash của `retrieval/cache.py`, `retrieval/common.py`, `m6_hybrid.py` và helper `storage.py` rồi dùng wrapper opt-in trong worker để đăng ký writes. Không thay frozen compute/profile bindings hoặc rebuild/index/recompute cache. Kiểm sparse implementation và legacy helper bindings đều PASS.

Archived parent `work/pre-effect-source/restored/work` là reference đến V1gen88 có hash/seal. Base scan prune cây đó thay vì backup lại các DB source; restore kiểm và dựng từ parent CAS. Corpus/index/Qdrant snapshot tiếp tục reuse như trước, không vào checkpoint mutable. Parent cũ chưa xóa/GC.

Giữ nguyên ba effect barriers attempt → call ID → raw result và flush accepted receipt/action trước provider kế tiếp hoặc terminal. Không có modelresponse/exposure/action giả từ partial raw. Các barrier cho cùng consistent cut khi worker tạm ngừng correctness mutation. Unknown thật vẫn giữ cùng call, không giải quyết spawn/call-ID gap bằng suy đoán.

Heartbeat/stdout/stderr không nằm trong correctness generations. Có terminal telemetry export tách riêng với seal/hash/correctness-head; failure chỉ báo diagnostic, không mở quyền dispatch. Crash có thể mất telemetry chưa export. Compaction là thao tác explicit tạo V1 snapshot, giữ chain cũ; chưa tự chọn ngưỡng hoặc retention khi chưa đo đủ workload.

## Benchmark dữ liệu thật, local

Source DB hash `3715a3745a4314bc8aaf3d9277fe3861f6ccd5fd6b46f3eb2e9f35b3ef677676`,1696events, giữ nguyên sau benchmark. Mỗi điểm dùng cùng prefix/tail event và các marker nhỏ; V1/V2 restore ra cùng seq và raw record bytes. Base cost đo riêng, không trộn vào steady barrier.

| Điểm run | DB ở workload | Median V1/barrier | Median delta/barrier | Blob mới ở barrier có event tail |
|---|---:|---:|---:|---:|
| Đầu | 2.957.312 byte | 0,057 s | 0,015 s | 182.752 byte |
| Giữa | 121.638.912 byte | 1,290 s | 0,039 s | 1.167.012 byte |
| Cuối | 346.763.264 byte | 4,130 s | 0,045 s | 1.716.604 byte |

Hai barrier marker tiếp theo delta ghi khoảng110/109bytes mỗi barrier, không SQLitebackup. Delta BLOB payload hiện base64 nên lớn hơn raw event khoảng33%; chưa nén hoặc đổi semantic schema. `benchmark.json` có số đo từng barrier, backup/blob/tail counters và restore timing. Mỗi điểm chỉ3barriers, local disk+commit no-op, fixture marker nhỏ; **không phải Modal/network/billing/p95 hoặc GPU utilization benchmark**. Nested phase timings có overlap, không cộng chúng để làm tổngwall.

Full1696-event RunState và incremental RuntimeSnapshot cho cùng usage/final/canonicalprefix, prediction004268.txt. Đây không đánh giá gold hoặc chất lượng liên kết viện dẫn.

## Kiểm thử đã chạy

- **62 test PASS2,328s**:19delta/core/registry/effect crash tests,1IPCworker-parent,3CPUrehearsal/gates,7launch/service,14runtime,12checkpointdiagnostics,6controllerbudget. Phân nhóm có tổng62, không cộng lại các lần rerun.
- Actual gen88 worker+registry+delta+restore **1testPASS185,866s**: import1696+abort1697,426requests/420actions baseline, dryprepare và newadmit427/retry_ofNone,0provider/network; restored usage/oldunknown/newinflight/rawrecords/result và10cache khớp. Firstnewstore có một backup, các barrier sau0backup, fullscan chỉ1. NguồnDBhash không đổi.
- Trước đó có lỗi pin-drift vì Main sửa app trong lúc test; không tính lượt fail đó là PASS. Sparse binding mismatch đã sửa bằng cách bảo toàn source và test lại. Hook retrieval capture cuối được test độc lập; nó không được dùng trong nhánh worker cache-only nói trên.
- CPUrehearsal orchestration có fake storage/owner/modelstate để kiểm luồng, không được trình bày là actualcloud/model test. Các tests khác dùng thật DeltaCheckpoints/SQLite/EffectJournal/FunctionProxy, fake provider/commit khi phù hợp.
- Tester độc lập đã lập writer map và chỉ ra M3 fallback/NPZ paths, rồi usage-limited; implementer bị ngắt quyền kết nối trước khi giao core. Main hoàn tất code và test; **chưa có independent final review bản delta**, không tự thay model. Cloud CPU test là gate tiếp theo, chưa gọi model mới.

## Giới hạn còn giữ

Append store dựa vào schema append-only và writer registry trong worker single-owner. Correctness writers thêm mới phải đăng ký; không hỗ trợ external writer tùy ý sửa file/DB rồi bỏ qua registry. Restore kiểm toàn chain/blobs/parent, không tự rewind khi thiếu/corrupt latest. V2 warm write không hash lại toàn bộ blob cũ; immutability/ownership là điều kiện vận hành. Commit uncertainty latch, cần inspect cùng attempt, không reset process để tiếp tục.

V2 cần reader/export riêng theo định dạng mới; không dùng V1 whole-generation exporter để diễn giải delta. Class `latest/restore/compact` có reader; automatic resume solver sau preemption vẫn không được tuyên bố chỉ vì storage restore PASS. Final telemetry không bảo đảm còn khi hardkill trước export. Chưa đo CloudVolume commit, restore khác container hoặc lỗi platform thật.

## Bàn giao

`AG_RUN.md` chỉ deployCPU/uploadgói nhỏ/chạy **một CPU delta rehearsal không model** để đo commit Volume và restore1696events; chưa chạy903controller mới ở bước này. Modelsubmit có gate receipt CPUrehearsal. Giữ gen88/history/grants/reserve2325/1024/cjson1/dee22/remaining903/7/8/cache10ready/1blocked. Sau actualCPUresult mới quyết định chạy successor thật; không quay về full-checkpoint plan cũ hoặc tự retry khi admittedunknown.

Final bundle `4e15f7e2d0ef8ef173244632`, SHA `4e15f7e2d0ef8ef1732446322178d9e4381f14e1ff02cb752fcbc924e804a5bb`,203productioncodepins. 29uploads/44.605.713byte; `cache/cm4-delta-run-20261130-final` chưaadmission/upload; bản thử bfb922... giữ riêng, khôngoverwrite. Finalcheckcode/artifactbindingPASS. Rehearsalrun `cpu-delta-rehearsal-20261130-01`; successor `cpu-delta-20261130-01` đãprepare nhưng chưađượcchạy tạiCPUgate.
