# Cloud continuation preflight đã đạt — 29/11/2026

**Chốt gate CPU continuation: PASS_CLOUD_CONTINUATION_PREFLIGHT.** Saved result của call `fc-01M8KQ0TN1CTK5MVTTN0FBSBQ7`, run `cpu-mount-20261129-201223`, khớp admission/submission, manifest, descriptor parent và campaign. [Audit cuối](audit-final.json), [script kiểm read-only](audit.py).

Đây là audit artifact local; Codex không deploy, upload, release owner hoặc gọi provider/Modal trong lượt này. Không sửa production code, không prepare bundle/config/grant mới và không mở gold.

## Kết quả xác nhận từ saved receipts và nguồn local

- Manifest `188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a`, bundle `188d41bd41447fa4647d689a`, đúng code mountfix.
- Snapshot reuse `legacy_data_match`, cùng data key và source bundle diskfix `5ac3a7ee7e9d0cf687f34730`; snapshot SHA `d224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7`, 5.054.873.088 byte. Receipt cho thấy không full ingest; lookup17,536s gồm snapshot hash15,068s, hai số có quan hệ bao gồm, không cộng lần hai.
- Native payload ready **4.169/8.500 token**, bằng local preview. **0 controller/embedding/reranker call mới, 0 provider token**.
- Seed receipt descriptor hash khớp descriptor tính từ parent gốc. Kế thừa870event, operationalunknown871; controllerbaseline220request/215action vàceilings1329/1324 đúng, không fresh restart/reset allowance.
- Parent có **69 kết luận cặp thuộc8query: 1cites_B/7cites_other/61unresolved**, prediction `004268.txt`. Receipt cloud vẫn prediction này. Không có quyết định model mới trong preflight; chưa khẳng định đã kiểm trực tiếp69row trong cloud childDB vì DB chưa download.
- Cache **4ready/16missing/1blocked**, cache_reads0, 4materialized_not_yet_consumed. Model chưa nhận hoặc xét bốn kết quả đó; không biến cache sẵn thành assessed/citation đúng.
- Block `dee22e95cb2544cf84323d88ecb2a2ae`, reserved69, resendfalse. Kiểm local M3 ledger vẫn started/tokensnull/receiptnull và hash không đổi. Query A `065831.txt` source hash `08c6f76c2686603667857d7519c2291dde5571f74455b0f33c5e841360fc136b`, span byte `[10601,10747)`; hash riêng span nằm trong audit. Unknown cjson1 và campaign floor **1.622.433input/41.336output** giữ nguyên.
- 112 file gw3 và parent eventDB khớp hashes đã ghi trước đây. Upload receipt `archive_upload_bytes=0`, đúng reuse tar cũ. Release audit đúng oldcall/owner và checkpointempty; không phải permission resend unknown model work.

## Số đo và giới hạn chứng cứ

AG báo deploy6,542s; upload19.471.203B/10,655s; client collect**362,483s (~6phút02giây)**. Preflight78,004s là substage trong wall time đó. Không cộng substage vào tổng. Saved receipt khớp11pendingpoll/0connectionerror. Lượt lỗi mount trước vẫn giữ **130,985s clientwait**; tổng hai lượt clientwait**493,468s**, không phải CPU-seconds hoặc GPU runtime. Billing/peakRAM chưa đo.

Khoảng6phút là cold setup/extract/hash/snapshotrestore/sourceguard/prefix/prepare của CPU coordinator. Không phải thời gian từng query, tốc độ GPU, benchmark scheduler hoặc bằng chứng toàn pipeline đã nhanh hơn. Chưa có inference để đo throughput/idle/GPU queue hoặc chất lượng COLIEE.

Checkpoint gen3/preflight JSON và data-key index, cũng như tasks0/container0/Dictownerempty, là AG báo đã đọc trên State/Modal. Raw remote files/logs và cloud childDB chưa được Codex fetch độc lập; audit không nâng chúng thành bằng chứng đã tự kiểm. Snapshot metadata ở saved function result được kiểm binding/hash mong đợi, không rehash5GBsnapshot trên remote trong lượt này.

Audit đầu `audit.json` giữ nguyên như artifact trung gian: field `parent_candidate_conclusion_count=8` khi đếm top-level query groups. Audit cuối sửa cách đếm nested cặp thành69 và ghi parent_query_count8; nguồn/call không thay đổi. Dùng `audit-final.json` cho kết luận hiện hành.

## Bước tiếp theo

Không lặp CPU preflight/deploy/upload chỉ để thêm PASS. Hạ tầng đã sẵn sàng để **thử native có model thật với tối đa4controllercall mới**, dùng bốn cache cũ; 0embedding/reranker mới và chưa materialize16query. Mục đích là kiểm receipt/action/evidence-publication/budget/checkpoint thật và đo host/providerwait, không phải kỳ vọng4call sẽ chốt toàn án hay chắc chắn đọc được cache.

Đây là đề xuất bước kế, chưa tạo hoặc submit inference grant/config trong audit này. Nếu triển khai smoke, dùng cùng cloud run/checkpoint và bundle đã đạt; không fresh-case restart, không tăng allowance. Sau smoke phải đọc result/effects/state trước khi quyết định tiếp: worker hiện vẫn fail-closed với native state tồn tại và chưa có auto-resume xuyêncontainer được nghiệm thu. Không mở full16/wholecase hoặc lặp canary vì CPU gate đã đạt.
