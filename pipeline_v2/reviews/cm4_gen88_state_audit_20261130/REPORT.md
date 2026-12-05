# Gen 88 đủ và replay đạt; còn gate xác minh code CPU cũ

Ngày 30/11/2026. Codex kiểm offline; không gọi Modal, deploy hoặc inference. Báo cáo này thay hướng dẫn tải backup trước đó. Không sửa checkpoint, DB, receipt unknown hay báo cáo lịch sử.

## Đã kiểm từ dữ liệu thật

- Gen 88 SHA `44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444`: **5.140 file / 1.149.283.953 byte**, không thiếu/sai/thừa; **1.621 conventional seals** khớp.
- DB SHA `3715a3745a4314bc8aaf3d9277fe3861f6ccd5fd6b46f3eb2e9f35b3ef677676`, 346.779.648 byte, **1.696 events**. Hash DB không đổi sau audit.
- Replay toàn bộ và incremental projection cho cùng usage/final/prediction/canonical event hash. Prefix events kế thừa gen 300 được giữ; pending action cũ đã chạy đúng một lần trước 27 action mới.
- **426 requests / 420 actions**, 0 retries; 27 controller response mới có raw capture, schema/aliases, prompt/schema/cap và exact tokenizer parity khớp. Lượt 28 chỉ có attempted payload: cũng kiểm được payload/schema/tokenizer, chưa coi là model đã nhận.
- **153 citation decisions / 132 unresolved**, prediction `004268.txt`; đây là trạng thái của model, chưa phải gold/F1. Không có pending/in-flight/active action.
- Cache đối soát bằng durable receipts: legacy 2/4 và wave 8/16 đã consume; **10 còn lại**, không có ambiguous match. 32 helper records vẫn là 16 embedding/16 reranker; không tính chi phí lại khi đọc cache.

Main audit actual hoàn tất trong 100,111s. `audit.json` chứa source hashes, event seq, request/call IDs, manifest/raw hashes, counters và chi phí. Reviewer độc lập đọc DB/caches và xác nhận các số trên; exposure qua seq1693→1696 không đổi: 611 delivered/catalog refs, pending0. Unknown chưa được dùng để tạo action hoặc exposure.

## Chi phí và allowance

Invocation mới đã biết: **113.348 input / 2.217 output**, provider latency **241.243,808ms**, 27 success + 1 unknown, 0 helper mới. Campaign known floor **2.840.156 input / 58.592 output**. Reserve cuối **2.325/1.024**, unknown `cjson1` và embedding `dee22` vẫn riêng; billing chưa biết.

Còn **903 controller requests / 904 actions / 8.907.924 input / 10.111.228 total**, **7 embedding / 8 reranker**, embedding input259.863 và reranker reserved66.469.888. Không reset budget khi tạo successor.

## Vì sao chưa đưa lệnh chạy model

Receipt seq1695 vẫn unknown/call_id=null, không có action; terminal seq1696 failure/transport_unknown. Guard hiện hành cố ý chặn khi receipt/usage chưa rõ. Runner smoke resume chỉ nhận nguồn sạch; recovery cũ bị pin gen377 và yêu cầu raw success của same-call. Dùng chúng cho gen88 hoặc giả success/usage0 sẽ làm sai contract.

Chuỗi checkpoint86→87→88 hỗ trợ mạnh rằng checkpoint trước SDK của lượt 28 đã thất bại. Tuy nhiên coordinator import helper từ **mount của deployment CPU**, còn bằng chứng source đã kiểm trước đây là bundle/local. `add_local_dir(copy=False)` không bake các helper vào image, nên Sandbox chỉ từ image ID không chứng minh mount cũ. Code không có root cause gốc của failure; bản sửa telemetry/diagnostics local chưa được deploy.

## Bước kế tiếp có giới hạn

Chuẩn bị probe cho AG: giữ nguyên deployment CPU cũ, pin lịch sử version/time/function ID, làm ấm tối đa một CPU container **không gửi function input**, chạy stdlib hash-only command trên các production Python files trong `/opt/cm4`, so với manifest f128 đã seal. Sau đó trả min_containers về0 trong finally. Đây là mutation autoscaler tạm, có thể có CPU billing; **không gọi là read-only toàn bộ hoặc 0 container start**. Không đọc credential/log/prompt hoặc gọi solver/GPU/model.

Nếu deployment đổi sau thời điểm cutover, có concurrent input, source hash khác hoặc không khôi phục min0 được, proof phải bị bác và báo đúng. Không redeploy bản sửa trước probe. Attestation của unchanged deployment là bằng chứng hồi cứu dưới invariant version/mount, không phải đọc lại memory của container cũ; riêng proof PASS vẫn không tự cấp phép resend.

Main chạy **31 test offline PASS0,239s** (21 probe,4 audit,6 budget); CLI help và AST hash-only command197paths đạt. Command Windows dài10.841chars, dưới giới hạn. Probe chờ started_at>0, kiểm identity/history/stats và luôn cố cleanup kể cả warm RPC mất return, hash lỗi hoặc Ctrl+C. Review phát hiện và đã sửa adapter dùng sai event loop: dùng Modal synchronizer.create_blocking đúng cơ chế CLI SDK, thay asyncio.run.

Giới hạn kiểm thử: test fake xác minh adapter đi qua managed bridge; thử integration loop thật trong sandbox Windows bị treo ở socketpair/accept trước RPC và đã được dừng, **không tính PASS**. Chưa thử probe trên Modal; kiểm nghiệm cloud thuộc bước AG. Không coi fake tests hoặc attestation là resume/semantic PASS. Nghiệm thu độc lập bản cuối ghi trong validation.json.

Reviewer độc lập nghiệm thu bản cuối: **21 test PASS0,565s**, không còn finding chặn trong phạm vi offline. Có kiểm thêm hash script stdlib thật, warm-applied rồi interrupt vẫn cleanup, fresh function lookup bắt drift. `TaskInfo.id` có trong SDK schema nhưng server presence chưa thử; nếu thiếu, probe sẽ fail-closed. [AG_RUN.md](AG_RUN.md) là lệnh hiện hành.

Sau gate này mới có thể chuẩn bị contract/event riêng cho pre-effect-aborted và successor có lineage, giữ bản unknown gốc và conservative accounting, chặn reusing request ID cũ. Chưa triển khai event đó, chưa bỏ unknown guard, chưa có lệnh recovery/inference mới.
