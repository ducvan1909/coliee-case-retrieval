# Scheduler GPU theo đợt — triển khai local, 29/11/2026

**Đã triển khai compute scheduler + hidden cache + durable helper journal và chuẩn bị `cache/gw2` cho AG benchmark bốn query thật.** Codex chưa gọi provider, deploy, scaler API hoặc mở gold. Native c3full vẫn giữ nguyên checkpoint870events/activeunknown; chưa cấp quyền resume. [AG_RUN.md](AG_RUN.md) là lệnh hiện hành cho benchmark, không phải toàn ca.

## Hành vi mới

- `cm4_gpu_schedule/core.py` đóng băng query cơ học từ permit source-bound hợp lệ trong closure. Giữ source hash/byte spans/support/group revision/query/pins; không thêm model approval hoặc consume/search/delivered events. Có20eligible/1blockedunknown, tổng1.908inputtokens; itemunknown69tokens bị loại khỏi submission mới.
- `runner.py` submit các embedding trước, CPU BM25 chạy trong lúc chúng chờ/chạy, thu vector rồi full dense Qdrant/fusion; chuẩn bị tất cả rerank inputs rồi submit liên tiếp vào một pool. Không mở controller khi helper làm việc. Bản đầu dùng singletonburst; tensorbatch lớn chưa được nghiệm thu.
- `RPCJournal` reserve → durable admission →spawn →durablecallID →samecallpoll không fixeddeadline →rawseal →validation/receipt. Không resend admitted thiếuID hoặc invalid; crash giữa spawn/persist vẫn có thể unknown và bị chặn. Per-item/vector/call mapping, physicalRPC/logicalquery/tokens tách rõ; unknown fields không thành0.
- Cache chỉ giữ compute. `HiddenCache` kiểm currentclosure/decision/query/index/model/protocol/source hashes và candidateorder trước publish. `CachedDualSearch` là hook sau native permit gate, không thay gate. `integration.install` từ chối active/pending/inflight/final hoặc pins sai; cachehit không gọi provider. `CacheOnlyBackend` giữ workflowcapacity cho cachehit dù physicalbudget đã dùng hết; statsphysical vẫn riêng. `component_delta/reconcile` xuất cost riêng và đối soát usage theo durable native receipts, không tính từ RAM hitcounter.
- `DualSearch.prepare/finish` giữ query, ordered passages, ranking/dedup/origins/topK cũ. Fullqueryvector adapter `full_search/query_attestation.py` kiểm originaldescriptor/model/revision/tokenizer/tokenids/hash/vector/memorymetrics/rawfile/callID và queryindex. **Không dùng documentvector diagnostic** thay queryvector thật.
- Lưu rawreply, lexical/vector/fullhybrid/prepared/rerankresult và finalcache theo item, đủ truy ngược helpercall đến source/query/rank. Mỗi kết quả hoàn tất tồn tại riêng, không all-or-nothing cả20.
- Cách chia batch được seal **trước admission**; đổi batchsize sau đó bị chặn. Reopen hoàn tất không gọi lại provider. Không phát sinh request mới chỉ vì đổi tên namespace: một grant có một owner; replace chỉ được cho namespace đã xác minh0admission, appendretirement/grantlineage và giữ file cũ.

## Giữ compatibility của index cũ

Trong triển khai phát hiện `optimization_v2.implementation()` hash mọiPython trong thư mục và sparseindex pin `hybrid.py`. Vì vậy đã đưa adapter ra module mới riêng và **khôi phục runtime.py/hybrid.py byte-exact theo frozen snapshot**. Không bypass compatibility proof, không rebuild/re-ingest/re-embed corpus.

Implementer kiểm v2implementation10/10 và sparseindex42/42 hash khớp acceptedproof; constructor thật+guards+compatibility PASS với chỉ kết nối Qdrant được stub. Main đã kiểm lại guarded snapshot/source tools và CPU BM25 trên corpus thật7708cases/415693passages; [local_snapshot_validation.json](local_snapshot_validation.json). Không có live dense/GPU generation trong phép kiểm local này. Luồng mới giữ M6Qdrant serverduration/readdeadline policy khi chạy dense thật.

## Kiểm đã thực thi

**14/14 scheduler tests PASS**, [local_tests.log](local_tests.log): exact replay4search thật với codefrozen/recordedM3diagnostics+recordedrerankscores, hiddenstateinvariance/sourcebinding/stalepermit rejection, crash trướcID/mixedsuccess/samecallpending, missingtokenreservation, batchpartitionresume, phasecleanupattempt và nativegate/cachebudgetcapacity. Queryattestation được kiểm bằng pinnedtokenizer/metadata thật và vectoronehot tổnghợp, không mock validator; đây là protocol fixture, không model output.

**35/35 regression PASS**, [regression_tests.log](regression_tests.log), gồm DualSearch/dense/fusion/M6/v2compatibility. Một lệnh đầu gọi nhầm tên testmodule; lần khác2test gặpWinError5 khi atomicallyreplace trong WindowsAppContainertemp. Đã dùng tempdir trong workspace rồi chạy35test thành công, không sửa production để né lỗi. Không coi các lần fail này là model calls.

Tester độc lập viết/chạy7acceptance tests, phát hiện và báo lỗi partition khiến regroup gửi lại query; Main đã sửa và chạy bản cuối. Sau đó tester hếtquota; Main thêm/bổ sung kiểm và nghiệmthu cuối, khôngclaimindependentfinalPASS. Implementer33focusedtests trước đó trùng một phần35regression và3adaptertests trong14; **không cộng dồn để tăng số test**.

## Namespace và budget

Actual **`cache/gw2`** đã prepare20eligible/1blocked,0freshadmission/provider/materialized. [validation.json](validation.json), [preflight_inspect.json](preflight_inspect.json), [preparation.json](preparation.json). `gw1` là plan chưa submit, đã retired trước khi chốt code thêm fullhybriddiagnostics; file/seal cũ giữ, grant có lineage, không release unknown hoặc reset chi phí. `gw-dry` là artifact phát triển cũ, không chạy.

Benchmark chỉ chọn bốn query58/59/65/229tokens (shortest/longest và thứtựtoken;khônggold), tổng**411input**. Grantgiới hạn**4embeddingphysicalRPC/4logicalqueries/411input**, **4rerankphysicalRPC/4logicalqueries/9.830.400reservedpairtokens**, **0controller**. Parentallowance còn27embed/28rank được dùng làm trầnnguồn, nhưng grant hiện hành chỉ4/4, không cấp riêng một allowance mới hoặc chạy lặp baseline. Count/batch lớn bị CLI chặn trước GPU.

Optionalexclusive-services dùng SDK1.5.3 `update_autoscaler` đặt **min0/max1/window2** cho helperpool để pending backlog được xử lý liên tiếp và không để tailidle dài. Đây là floor-zero policy hint, không giữấm vĩnh viễn và không bảo đảm mộtcontainer duy nhất/coldstartduynhất. Không có min1lease cần giữ khiprocesscrash, không kill/cancelcall. ChỉAG dùng sau khi xác nhận hai pool không phục vụ job khác; không đổi source/deploy/model.

## Giới hạn và bước kế tiếp

Chưa có actualschedulerGPUbenchmark, bills/containerlifetime hoặc walltimespeedup. Needunknown vẫnblocked; không chạy lại c3full hoặc tự coi activeaction đã xong. Nativepublishhook và externalcost/reconciliation API đã có và kiểm local, **chưa nối vào một worker whole-case đã cấp quyền mới**; phải giải quyết checkpointunknown và nhận kết quả4query trước khi bật rolloutnative. Không tuyên bố toàn pipeline nhanh hơn chỉ từ cachefixtures.

Sau AGbenchmark: kiểm raw/policy/source/hash/orderedleads/rank và peak/instance/phasewall/allocatedseconds; nếu đạt mới chuẩn bị đợt lớn/cleanworker và hạchtoánprefetch đúng một lần. Query mới/revision mấtcache cần barrier mới, không fallbackâmthầmchạyon-demandGPU. Materialized-not-yet-consumed chưa được gọi là wasted, chưa cógold/F1/semanticacceptance. Model/phases/P2reasoningriskaccepted giữ.

[Kế hoạch nguồn](../../docs/plan/CM4_GPU_PHASE_SCHEDULING_20261129.md), [thảo luận](../cm4_gpu_scheduling_plan_20261129/DISCUSSION.md), [audit trạng thái bị ngắt](../cm4_citation_completion_interrupted_20261129/REPORT.md).
