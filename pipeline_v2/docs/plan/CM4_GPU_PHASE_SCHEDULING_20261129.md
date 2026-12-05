# CM4 một án — gom tính toán theo đợt để giảm GPU chờ và cold start

Ngày29/11/2026. **Đề xuất sau thảo luận Main + implementer + tester; chưa triển khai, deploy hoặc gọi provider.** Người dùng đã cho dừng vì quá chậm và yêu cầu đánh giá lại cách chạy để giảm cả idle có tính phí lẫn thời gian cold start. Mục tiêu thay đổi so với việc chỉ cố chạy hết pilot bằng cấu hình hiện hành.

## Quyết định

Chọn **tính trước retrieval của các need đã được model duyệt trong cùng survey closure, theo từng đợt GPU; giữ kết quả trong cache riêng; model vẫn chọn và review tuần tự như hiện tại**.

Không chọn giữ ba dịch vụ GPU nóng suốt job làm phương án chính. Tăng window đơn thuần có thể giảm cold start nhưng trả tiền chờ xuyên những giai đoạn model khác hoạt động. Cũng chưa chọn gộp hai model trên một L4 hoặc song song hóa nhiều lượt controller phụ thuộc nhau.

Logical phases survey → retrieval → review → final giữ nguyên. Đổi lịch tính toán và cache ở host; không đổi câu hỏi viện dẫn query case → candidate case, model/revision, prompt/schema, nguồn/query text, retrieval K/RRF/tie-break, reranker hoặc quyết định select/not_select. Việc gọi helper sớm hơn là thay đổi execution policy cần version/snapshot mới, không được âm thầm gọi là run cũ hoàn toàn giống nhau.

## Số đo làm căn cứ

[Audit c3full bị ngắt](../../reviews/cm4_citation_completion_interrupted_20261129/REPORT.md) ghi:

| Thành phần | Thời gian client/transport | Thời gian remote đã ghi |
|---|---:|---:|
| Controller91lượt |2.136,501s|provider845,579s|
| Embedding4query |2.343,256s|remote2,522s;GPU model/pool2,214s|
| Rerank4query |520,115s|inference7,572s|
| Compile context91lượt |320,539s|host local|

Bốn embedding dùng bốn instance khác nhau; load14,62–15,01s. Khoảng RPC embedding trước hoàn tất đến RPC tiếp bắt đầu601–689s. Giữ embedder nóng xuyên ba khoảng đó giữ tài nguyên thêm khoảng32,8phút, trong khi GPU model/pool của cả bốn query chỉ2,214s. Đây là khoảng thời gian có nguy cơ idle, **không phải billing thực đã đo**. Controller có năm đoạn metadata startup136,62–155,17s.

Đã kiểm local trạng thái hiện tại: **21/21 approved permits còn hợp lệ trong closure**, source_bound, token fit;21query khác hash,58–229tokens/query, tổng**1.977input tokens** gồm instruction. Một query có69tokens thuộc embedding unknown đang active; **20 query còn lại tổng1.908tokens** có thể lập kế hoạch tính mà không gửi lại unknown. [feasibility.json](../../reviews/cm4_gpu_scheduling_plan_20261129/feasibility.json) pin ledger/source/query/revision và số đo; không đưa gold vào.

Embedding hiện có maxbatch128/querycap448, nhưng actual receipts mới đo singleton64–111tokens. Peak embedding allocated≈7,56GiB/reserved≈7,57GiB trên L4 device≈22,08GiB. **Reranker chưa ghi peak VRAM hoặc instanceID**, vì vậy chưa thể kết luận cohost vừa L4. Rerank hiện internalbatch8/context8192; controller max_num_seqs1. Không suy batch128 đã được nghiệm thu chỉ từ config.

## Lịch chạy đề xuất

```mermaid
flowchart LR
  S[Survey đã chốt permit] --> F[Host đóng băng query hợp lệ]
  F --> E[L4 embedding chạy một đợt]
  E --> C[CPU: BM25 và Qdrant full search]
  C --> R[L4 rerank chạy một đợt]
  R --> K[Cache theo từng need đã seal]
  K --> V[L40S: model review liên tục]
  V --> Z[Final theo contract hiện có]
```

1. **Host chụp manifest công việc.** Từ closure hiện hành lấy need approved, chưa consumed, permit/fingerprint/query/nguồn/supports/revision/token fit đúng. Không thêm một model call để approve-all. Giữ menu, thứ tự model chọn need và quyền defer/revise.
2. **Embedding thành một đợt.** Tất cả query input đã sẵn trước khi lấy GPU. Bản đầu có thể gửi liên tiếp singleton vào một container để giữ nguyên tensor shape; không bắt buộc tensor batching để đạt cải thiện lifecycle. Khi benchmark cho phép, gộp batch nhỏ theo tổng token/padded tokens, tăng4→8 sau đo peak; không đặt batch21/128 ngay.
3. **Cho embedder scale về0; chạy full search trên CPU/Qdrant.** Reuse session/index đã nạp; ban đầu giữ concurrency1 để không tạo tranh chấp exact vector search. Dùng vector query có attest, cùng BM25/dense/filter/self-exclusion/RRF/tie-break và universe. Không giữ L40S hoặc L4 chỉ để đợi phần CPU này.
4. **Reranker thành một đợt.** Chuẩn bị query + ordered passages xong rồi mới lấy GPU. Gửi các request liên tiếp vào một container L4. Bản đầu giữ **một query/request và internal batch8** như hiện tại, không trộn/sắp xếp lại tensor theo query để tránh đổi padding/near-tie ranking. Kết quả và receipt riêng từng query; một item lỗi không làm mất các item đã xong.
5. **Cho reranker scale về0; bắt đầu đợt controller.** Kết quả retrieval đã nằm trong cache. Model chọn search nào thì revalidate permit rồi publish đúng một ToolResult cho action đó. Search không phải chờ helper GPU nữa; L40S xử lý liên tiếp survey/review transitions, đọc candidate case, kết luận, chọn need tiếp theo từ menu hiện hành. Không mở đồng thời các lượt controller có quan hệ nhân quả.
6. **Need mới hoặc revision mới:** cache binding cũ không được publish. Nếu cần retrieval mới, tạo thêm một barrier hữu hạn cho các query hợp lệ mới; không giữ nóng cả ba dịch vụ chờ vô hạn. Mọi kết quả tính thừa vẫn ghi paid-unused.

Trong mỗi đợt có backlog thực, giữ tối đa một container cho model đó; hết đợt trả floor về0 và window ngắn. Prewarm chỉ bắt đầu gần lúc dữ liệu sẵn. Coordinator ở host/CPU, không giữ một GPU orchestration job ngồi chờ model khác. Đây là cách giảm số lần đổi dịch vụ theo need thành số đợt; **không bảo đảm chỉ cold start đúng một lần** vì provider có thể preempt/restart.

Không dùng keepalive giả hoặc request rỗng để ngăn scale-down. Điều phối scaler có lease/owner, lưu cấu hình trước khi đổi, giải phóng ở phase boundary và finally; nếu crash có cơ chế thu hồi lease hữu hạn, không để min_containers=1 vô thời hạn. Chỉ release tài nguyên của run này, không kill request/job khác. Không đặt fixed host timeout cho một Modal call đang pending.

SDK local pin**modal1.5.3** có `Function.update_autoscaler(...)`; đã introspect read-only. SDK này **chưa có** namespace `.autoscaler` như tài liệu Modal mới. Khi triển khai dùng API đúng pin, không copy ví dụ latest rồi deploy mù. Thao tác scaler/deploy/live test vẫn do AG/người dùng thực hiện theo phân công.

## Cache không phải evidence model đã nhận

Prefetch chỉ tạo artifact tính toán. **Không** consume permit, đánh dấu searched, tạo query review/candidate conclusion/citation edge, thêm delivered refs/raw_exposed hoặc tính đã assessed. Chỉ action_result/payload receipt hiện hành được làm các việc đó.

Cache có hai tầng:

- Query embedding: exact rendered input hash +model/revision/tokenizer/instruction/profile, vector dimensions/dtype/normalization/input parity/receipt. Có thể dedup phép tính query giống hệt; không gộp hai citation scopes.
- Retrieval/rerank theo need: source query case hash,closure ID,decision/group revision+fingerprint,anchor/support roles+hash+offsets,canonicalquery hash,corpus/index/collection/implementation pins,filters/limits/fusion/tie-break,reranker model/revision/protocol và ordered document hashes. Giữ lead dedup và origins hiện hành.

Khi model chọn search, kiểm lại key và permit. Defer/revise/group/superseded hoặc đổi closure làm mất quyền publish; không được tái gán cache cũ cho need mới. Cache hoàn tất có thể dùng ngay theo từng item, không cần một transaction all-or-nothing cho cả21. Model cũng không được nhìn trước danh sách kết quả để thay đổi thứ tự chọn.

Budget gate phải phân biệt **đọc cache không phát sinh GPU call** với admission mới. Prefetch đã dùng ngân sách không được khiến menu search của các cache hit hợp lệ biến mất hoặc bị reserve lại. Code hiện dựng `hybrid_budget_remaining=backend.remaining()` trong dispatch; đây là seam cần kiểm cache-aware capacity. Tổng usage thực luôn ghi đúng; nếu các field accounting được đưa vào model payload thay đổi thì phải báo diff riêng, không tuyên bố toàn payload bit-identical. Replay phải kiểm menu/query semantics và exposure không bị thay đổi bởi việc hạch toán sớm.

`full_search/hybrid.py::search_cached()` hiện dùng **document vector cho diagnostic**, không phù hợp. Cần thêm đường query vector thật có attest, không thay query embedding bằng vector đoạn án. Tách compute khỏi publish, không bỏ `_verify_search_permit` hoặc cho host tự thực thi hàng loạt semantic search actions.

## Reliability và ngân sách

Đây là yêu cầu của scheduler, không phải một vòng sửa suy luận model:

- Mỗi helper submission dùng request ID ổn định; reserve trước, `.spawn()` rồi lưu call ID bền vững ngay trước khi poll. Lưu raw response trước validation và receipt/cache per item. Resume poll cùng call ID; kết quả đã có không gọi lại.
- Crash giữa spawn và lưu call ID vẫn có thể tạo unknown; không hứa exactly-once. Không tự resend khi thiếu ID/receipt. Nếu cần idempotency phía server phải có protocol và durable store riêng, không suy từ local lock.
- Batch partial success phải giữ mapping từng input/vector/score; failed/unknown item cô lập, chi phí và reservations vẫn tính. Phân biệt logical query/need,pair,tensorbatch,physicalRPC và provider attempt; không coi21need là một đơn vị công việc miễn phí vì gói trong một RPC.
- Budget prefetch không được lấy ngoài allowance. Debit lúc thực sự submit, gồm kiểm thử và paid-unused; unknown cũ không xóa. Grants hiện còn1109controller/27embed/28rank theo cơ chế cũ; cần tính lại reservation mapping của batch trước khi chạy, không tự tăngcap hoặc reset counters.
- `c3full` đang có active unknown embedding, không phải checkpoint sạch. Item đó bị chặn khỏi batch mới; phải đối soát receipt hoặc có protocol replacement được giao riêng. Không dùng phương án tối ưu để hợp thức hóa resend.
- Dừng có kiểm soát: ngừng submit mới, lưu submission IDs, hoàn tất/drain đang biết call đến checkpoint; nếu buộc ngắt giữ unknown. Khôi phục không mất hoặc đếm lặp công việc.

## Các phương án đã phản biện

| Phương án | Quyết định | Lý do |
|---|---|---|
| Chỉ tăng window600–900s hoặc giữ3model nóng | Không chọn làm chính | Helper có gap10–11phút; dễ giảm wall bằng cách tăng idle paid |
| Lookahead2need | Phương án dự phòng | Ít tính thừa nhưng host có thể đoán sai need model chọn; vẫn nhiều đợt helper |
| Gom phần tính của các permit đã khóa, publish on demand | **Chọn** | Giảm vòng lifecycle, không cần giữ helper khi review và không thay model judgment |
| Cohost embedding+rerank trên1L4 | Để nhánh sau | Thiếu peak combined/compatibility; không tự xử lý L40S idle hoặc missing receipt |
| Parallel/controller batching nhiều decision liên tiếp | Không đưa vào bước này | Các prompt/action phụ thuộc reply trước; tăng concurrency không tạo độc lập |

Implementer ban đầu chọn bulk; tester ưu tiên lookahead2 vì nguy cơ revise/paid-unused. Sau đối chiếu workload fullremaining và thiết kế hidden cache/publish on demand, **tester đồng ý bulk làm chính**, với hai điều kiện: chặn unknown hiện hành và cache/receipt per item, thử nhỏ trước chứ không all-or-nothing21. [Biên bản thảo luận](../../reviews/cm4_gpu_scheduling_plan_20261129/DISCUSSION.md).

## Trình tự triển khai và nghiệm thu đề xuất

1. **Journal/recovery boundary trước.** Fake-provider crash tests trước/sau admission, spawn, callID, rawresponse, cache seal và publish. Không gửi lại unknown, không nhập đôi action_result. Giữ mọi artifact cũ, namespace/snapshot mới cho policy mới.
2. **Tách retrieval compute và hidden cache.** Offline action tape từ run thật, same sources/hashes/offsets/profile; dùng recorded helper responses để kiểm cache-vs-on-demand. Giữ candidate/rank/refs/payload exposure/query progress/prediction trong cùng action tape. Khác execution metadata phải liệt kê rõ, không bỏ qua khác biệt semantic.
3. **Thử4query cố định, không chọn theo gold.** Có query ngắn và dài nhất của sample. So baseline singleton hiện hành với gửi liên tiếp singleton trên cùng container; sau đó mới thử tensorbatch4 nếu cần. Đo peak/paddedtokens, score/vector tolerance và topK/leadrefs; không coi vector gần nhau đủ nếu ranking đổi. Rerank giữ orderedpairs/batch8. Test provider phải có budget cụ thể trong allowance trước khi AG chạy, gồm cả baseline lặp.
4. **Triển khai đợt cho các permit còn hợp lệ.** Cache per item;20eligible hiện tại, một blockedunknown. Nếu time-to-first-ready hoặc lỗi/bộ nhớ không đạt, dùng đợt4–8 và tiêu thụ cache hoàn tất, không quay về mặc định ba GPU nóng.
5. **Đo host khi controller đã được cấp việc liên tục.** Compile hiện320,539s/91≈3,52s/lượt. Tách state/view/catalog/tokenizer/serialize rồi cache theo source/revision, giữ exact final token count/provenance. Không viết thêm cache trước khi biết phần nào lặp. Tối ưu này sau khi bỏ được chờ helper giữa review; không đổi prompt/model để giảm call.

Tiêu chí chính là **wall time toàn công việc và allocated/billable GPU seconds giảm**, cùng lượng công việc và quality/coverage giữ. Báo thêm cold starts/instance IDs,submit→start/startup/load/forward/client timings,stage idle tails,cachehit,paid-unused,OOM/failure/unknown,request/token/paddedtoken và time-to-first-ready. Chưa có billing/container lifetime đầy đủ nên chưa đưa con số tiết kiệm tiền hoặc lời hứa tốc độ.

Mục tiêu structural là thôi bật lại helper theo từngneed; không bắt buộc100%GPUutilization. Một án có controller nhân quả nên vẫn có khoảng host chuẩn bị giữa calls. GPU không có việc thì trả tài nguyên về0 tốt hơn giữ cấp phát để đẹp biểu đồ. Các GPU metrics hỗ trợ chẩn đoán, không thay wall time,billing và prediction/coverage.

## Phạm vi file khi được giao triển khai

- `optimization_v2/runtime.py`,embedding adapter/wrapper: durable submission IDs/receipts,bounded query batching và per-input attest; không đổi model/vector semantics.
- `full_search/hybrid.py`,`m6_hybrid.py`: đường attested query vector, tách lexical+dense và giữ full validation/fusion/cost.
- `context_manager_v2/dual_search.py`: tách prepare/scoring/finalize,hỗ trợ hidden resultcache; giữ rerank order/topK/dedup.
- Module scheduler/cache/journal riêng và P3worker/providerbudget: phase lifecycle,lease,batch/item accounting,copy/pin/cache provenance.
- `context_manager_v2/engine.py`: lookup/revalidate/publish tại search action; không bỏ permit gates hoặc thay semantic tools. `source_gate/query_review` giữ invariants, chỉ bổ sung kiểm invalidation nếu cần.
- Tests độc lập action-tape parity,phase/crash/resume,budget,unknown/prefetch exposure; mới sau đó AG livebenchmark.

Không sửa snapshot/run đã seal hoặc báo cáo cũ; không triển khai nhiều query/cross-case scheduling trong nhiệm vụ một án này. P2 reasoning risk đã accepted giữ. Tối ưu runtime không chứng minh P/R/F1 tốt hơn.

## Tài liệu chính đã kiểm

- [Modal cold starts](https://modal.com/docs/guide/cold-start): warm window giảm xác suất cold start, có idle cost, không bảo đảm sống hết window.
- [Modal scaling](https://modal.com/docs/guide/scale): warm floor và dynamic scaler; ví dụ latest API khác SDK1.5.3 local, dùng introspection pin khi triển khai.
- [Modal dynamic batching](https://modal.com/docs/guide/dynamic-batching): batching/concurrency khác nhau. Workload hữu hạn đã biết không cần thêm cơ chế đợi gom request web trước tiên.
- [Modal GPU metrics](https://modal.com/docs/guide/gpu-metrics): utilization không đo trực tiếp toàn bộ năng lực FLOPS; cần profiling và resource lifetime/billing.

Đọc ngày29/11/2026. Kết luận hiện tại là **phương án đã chọn để triển khai tiếp**, không phải benchmark phương án mới đã thành công.

## Cập nhật triển khai — 29/11/2026

Theo user “thực hiện kế hoạch đi/tiếp”, scheduler/journal/cache/attestedqueryvector và nativepublish APIs đã triển khai local, 14scheduler+35regressionPASS. Giữ proof/index cũ bằng adapter riêng `full_search/query_attestation.py`, khôi phục runtime.py/hybrid.pybyteexact;khôngbypass/reingest. Kiểmrealguard/index/source/CPUlexical7708cases415693passagesPASS vớiQdrantconnectionstub;actualGPUchưachạy. [Report triển khai](../../reviews/cm4_gpu_wave_20261129/REPORT.md).

Fresh **cache/gw2**ready/0admission/provider;20eligible/1unknownblocked. Firstwavechỉ4singletonquery58/59/65/229tokens=411input,4embed/4rank/0controller,ngoàiapprovedsample/partitionCLIblock. Grantuniqueowner lấytrongallowancecòn27/28,khôngresetusage;gw1retired0submissiondo codefreeze,giữlineage. [AG_RUN hiện hành](../../reviews/cm4_gpu_wave_20261129/AG_RUN.md) benchmark4 trướcđợtlớn,khôngnativec3fullresume/chưagiảiquyếtunknown.

Bản đầu dùng pendingrequestburst +optionalexclusivefloor0/max1/window2, **khôngmin1lease** nênkhôngcầncơchếgiữfloorấmkhicrash;đâylàđiềuchỉnhsođềxuấtleasebanđầu. Khôngđổiscaler/deploytrongCodex. Nativepublisher/API externalcost và reconcile có kiểm local nhưng chưa bật một whole-caseworker mới; cầnreceipts/performance4query và checkpointclean/protocolunknowntrướcrollout. Khôngclaimgiảmtgian/billing/F1 từofflinePASS.

## Actual setup failure và sửa SDK contract — 29/11/2026

AGgw2preflightđạt nhưngPhaseLease.enter gọimethod.update_autoscaler bịSDK1.5.3bác;0inferenceadmission/usage/cache,chưacóbenchmark. CodexđãsửagiữsameClsinstanceđãhydratepin,scalergọiinstancecònspawntrênmethod. 3regressionmớibắtđúnglỗinày,cảsuite17scheduler+35regressionPASS. Chỉlocal,noscaler/deploy/provider.

Freshcache/gw3ready/0admission thaygw2do codebindingđổi,oldartifactbytesgiữ+appendretired/grantlineagekhichưaadmit. Sample/budget4embed4rank0controller/411inputgiữ;khôngtăngcap/bỏexclusiveflag/retryunknown. [Report](../../reviews/cm4_gpu_wave_scalerfix_20261129/REPORT.md),[AG_RUN hiện hành](../../reviews/cm4_gpu_wave_scalerfix_20261129/AG_RUN.md). Actualspeed/billing/scalerupdateđúnginstancechưaxácminh;AGchạybenchmarktheolệnhmớirồibáo.

## Actual GPU wave hoàn tất — 29/11/2026

Gw3 hoàn tất 4 embedding + 4 rerank, 4 cache item, không có controller call hoặc unknown mới. Audit local PASS với 32 RPC JSON seal, 20 item JSON seal, nguồn/hash/offsets, vector attestation và mapping score. Tổng 1.264,369 giây: embedding + lexical 267,994 giây, dense 100,058 giây, rerank 896,275 giây. Embedding dùng chung một instance; rerank inference chỉ 5,080 giây, nhưng receipt đầu tiên đến sau 887,157 giây. AG log ghi chờ GPU_L4.

**Reuse/cache hoạt động; chưa nghiệm thu tăng tốc hoặc giảm billing.** Chưa có phép so sánh cùng query hoặc thời gian GPU tính phí. [Báo cáo thực tế](../../reviews/cm4_gpu_wave_actual_20261129/REPORT.md). Campaign đã biết 1.622.433 input / 41.336 output; charge 291 controller / 14 embedding / 12 rerank, giữ hai unknown cũ. Bốn cache item dùng lại được; còn 16 query đủ điều kiện chưa tính và 1 need bị chặn. C3full giữ active action; chưa bật native worker hoặc đọc gold. Không chạy lại gw3; cần xử lý chờ GPU đầu đợt và protocol unknown trước khi chạy thêm.

## Thử tối ưu retrieval local — 29/11/2026

User yêu cầu thử local trước khi xét chuyển Modal. Đã thêm adapter opt-in đọc/hash vector shard song song (2 worker, SQLite trên main thread, managed cache 128 MiB), giữ exact/ranking/model/source/hash/offsets. Warm baseline 10,892 → optimized 9,556 giây cho cùng 4 query (~12,3%); final optimized 9,101 giây. Không gán 100 → 9 giây lịch sử cho code do ảnh hưởng cache; init vẫn 33–50 giây ngoài pha retrieval. 12 test và final 8 query parity PASS; 0 provider, không thay 112 file gw3 hoặc 5 source gốc. [Báo cáo](../../reviews/cm4_local_retrieval_20261129/REPORT.md).

Chưa bật adapter mặc định/native; live phải bind hash `full_search/local_fast.py` trong namespace mới. Không tự reseal/rerun gw3, gửi lại unknown, đổi backend hoặc chuẩn bị thêm GPU wave. Theo số đo bốn query đã ấm, chưa cần chuyển retrieval lên Modal; full-case/cold query và startup vẫn chưa nghiệm thu. GPU queue đầu đợt là nút thắt riêng.
