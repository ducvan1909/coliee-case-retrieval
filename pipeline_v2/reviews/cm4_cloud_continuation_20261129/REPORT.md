# Cloud continuation và tái sử dụng dữ liệu — 29/11/2026

Code/local gate đạt; **chưa deploy/upload/inference mới**. Kế thừa c3full bằng child riêng, dùng lại bốn cache gw3 và snapshot Qdrant. [Validation](validation.json), [lệnh AG](AG_RUN.md), [real local preparation](../../../cache/cm4-continuation-local2-20261129/local-preflight.json).

## Thay đổi

- `snapshots.py`: khóa snapshot theo corpus/vector/config/tokenizer/index và retrieval pins. Thay Python hoặc history không làm đổi data key. Kiểm proof full verification cũ, snapshot size/hash/version/collection; ghi reference nhỏ, không copy snapshot 5 GB hoặc sửa receipt cũ. Corrupt proof/snapshot dừng, không âm thầm ingest lại.
- `archive_reference.py` và CLI `upload --reuse-bundle`: overlay mới tham chiếu tar vật lý đã upload ở diskfix. Truyền manifest, base manifest, overlay và reference; không upload/copy lại tar 12 GB. Cloud vẫn giải/kiểm base → overlay → toàn inventory cuối.
- `cache_bridge.py`: xác minh portable bindings của gw3 trước khi lookup; giữ nguyên sealed keys/artifacts. Menu chỉ có permit đang hợp lệ và cache sẵn sàng. Không đưa B vào context trước action native được chấp nhận. Các kết quả cũ không bị tính phí lần hai.
- `cloud_wave.py`: closure wave singleton, submit embedding trước/overlap lexical CPU, dense CPU, reranker wave rồi cache. Một journal dùng chung allowance cho mọi wave, checkpoint admission trước spawn, lưu call ID, raw trước validation, receipt trước bước tiếp. Lỗi checkpoint latch và thoát cả wave; không bị catch per-item rồi gửi tiếp. Có reuse vector/hybrid/prepared khi gián đoạn.
- `continuation.py`: parent 870 event không đổi. Child thay run_created cho namespace mới, nhập nguyên event 2–870 rồi thêm event 871 `action_result/unknown`, `result=null`, `final=null`. Đây là operational quarantine, không phải receipt embedding, evidence, kết luận pháp lý hoặc xử lý xong need. Row approved, survey, 69 quyết định và usage giữ nguyên.
- Unknown chặn theo gate/query/source anchor/stable ID/group; semantic defer/revision không xóa được unknown. Không cho finish complete; chỉ dừng partial nếu hết việc độc lập. Campaign vẫn giữ unknown controller cjson1 và embedding dee22.
- `native.py`, `worker.py`, `runtime.py`, CPU app: continuation spec, prepare 0 provider, stable Linux paths, grant keyed theo parent spec thay vì bundle code. Controller ceiling = usage parent + remaining allowance. Không fresh restart hoặc coi allowance là counter bắt đầu lại từ 0.

## Kết quả local

**52 modal-runtime + 12 retrieval/compute regression = 64 test PASS.** Prefix thật: exact event 2–870, child 871, source DB hash không đổi, seed lặp không thêm event; catalog/delivery/candidates/assessments/source_gate/survey/conclusions/usage giữ nguyên.

Prepare thật bằng Engine, source sessions, tokenizer và prompt/schema hiện hành: **100,776 giây**, payload **4.169 token**, ready, prediction `004268.txt`; 220 request/215 action kế thừa, ceilings 1.329/1.324, controller remaining 1.109/1.109. Cache **4 ready / 16 missing / 1 blocked**, không cache read/publication trong prepare. Chặn network/provider entrypoints; 0 entry attempt, 0 request, 0 token provider. 112 file gw3 và parent events DB được hash trước/sau, không đổi.

100,776 giây là toàn local preparation gồm init, kiểm nguồn, đọc/nhập prefix và compile; không phải latency mỗi turn, GPU benchmark hoặc số đo Linux mới. Không tuyên bố speedup/billing/end-to-end quality.

Lượt prepare đầu thực sự phát hiện `proposition=None` trong alternate context của registry. Đã sửa bộ chặn unknown để xử lý row thiếu proposition và thêm hồi quy; giữ failed child/receipt tại `cache/cm4-continuation-local-20261129`, overlay đầu giữ nguyên. Final là `continuation2`. Hai lỗi import đường dẫn test và một lỗi assertion fixture trong quá trình phát triển đã sửa; kết quả cuối bên trên, toàn bộ 0 provider.

Review độc lập kiểm snapshot/archive, fault injection ở admitted/spawned/raw/receipt, và full wave với actions gw3/real DualSearch nhưng fake helper/CPU. Baseline và resume ngay sau vector/hybrid/prepared cho cache kết quả bằng nhau, đúng số submit, rerun không gửi thêm. Đây là protocol/offline evidence, không phải model inference. Reviewer hết usage sau báo cáo full wave; fix proposition cuối do implementer + Main test và real prepare kiểm, không claim independent final integrated acceptance.

## Bundle và giới hạn

Final `cache/cm4-modal-overlay-20261129-continuation2`, SHA256 `61edec936aeced3ff9aad1c92b0fd9a73d2aca8fe93049305dd6e3580df3e4df`, bundle ID `61edec936aeced3ff9aad1c9`; overlay **163.840 byte**, upload ba payload file **19.470.972 byte** cộng reference nhỏ. Tar cũ **12.428.840.960 byte**, không copy/repack/hash lại toàn tar local; dữ liệu hash kế thừa, full cloud extraction phải kiểm lại từng file.

Data key giữ `9de317a25978d2e085185e043d8aa02e9c78c00cf0203140582ef297c768324e`, khớp snapshot diskfix cũ. Cloud snapshot hiện hữu vẫn cần được resolver kiểm trực tiếp; Codex chưa fetch hoặc chạy snapshot reuse trên Modal.

Phạm vi lệnh AG lần kế: deploy CPU, upload code reference, đúng một **continuation-preflight 0 model call**, collect cùng call rồi dừng. Không lặp dense replay4, không bật materialization 16 query, không GPU deploy/scaler hoặc native inference.

Native provider smoke hiện giới hạn bốn controller call mới, cache-only, mặc định materialization false; chưa có lệnh bật trong handoff này. Clean pause có checkpoint nhưng worker vẫn fail-closed nếu đã có native state: chưa cung cấp auto-relaunch sau pause hoặc container crash. Chưa nghiệm thu resume native xuyên container với provider thật; journal có cùng-call recovery offline nhưng không suy diễn thành quyền tự chạy lại.

Historical unknown giữ nguyên làm tổng campaign cost chưa xác định; known floor cũ **1.622.433 input / 41.336 output** không đổi. New controller delta và helper physical journal được báo riêng, floor chỉ cộng delta một lần. Toàn case, P/R/F1, suy luận model và tốc độ/cost scheduler trên Modal chưa được đánh giá trong lượt này.
