> Superseded as an execution entrypoint by [CM4 completion report](../cm4_completion_20261203/REPORT.md). This file records the earlier local checkpoint; do not use its old package to submit the final consolidated runtime.

# CM4 hợp nhất — kết quả triển khai 03/12/2026

Đã nối dual `decision.reason` + locked source vào fresh runtime/cloud wave/cache; không sinh query bằng model mới. Fresh dùng duy nhất profile `cm4-consolidated-runtime-v1`. Không deploy, upload, submit hoặc gọi inference Modal.

## Hành vi đã triển khai

- Shared `retrieval_policy.py` được native/GPU-schedule/no-review adapter dùng chung. Reason giữ nguyên văn và phải đối chiếu accepted assessment trong durable ledger; chỉ khớp `requested_args` chưa đủ. Không fallback source-only khi reason thiếu hoặc bị sửa.
- Hai query distinct chạy retrieval hiện có, RRF theo case rồi pool50; equal-text chỉ một physical query/vote. Channel caps100, dense raw4096 và pool50 giữ nguyên. Rerank luôn bằng locked source; top10 **passages**, sau đó gom theo case; không lấy thêm passage ngoài cutoff.
- Mỗi branch có stage/cache identity và content seal; stage hybrid còn kiểm query hash/case. Unknown/reservation/cost giữ, complete cache reuse không spawn lại. Kiểm capacity cả embedding burst và downstream reranker trước paid admission.
- Fresh builder v2, service launch v2, validator, worker và operator pin cùng profile. Survey: mechanical_need_observe_v1 / multi_span_v1 / sentence_v1, group3/windows2, model_controlled_v1. Controller contract/fields, citation_v2, caps8500/1024 và model/corpus/chunk/reranker pins giữ.
- Legacy CLI prepare/preset flags đã gỡ; `live prepare` chỉ báo retired. Fresh service từ chối old launch/A-B/missing profile trước claim. Old sealed spec được reconstruct bằng `historical_fresh_case.py`; low-level Engine defaults chỉ còn phục vụ reconstruction/fixtures, active worker truyền đủ profile đã validate.
- Một lệnh `handoff prepare --fresh` sinh sealed package/commands với fresh namespace và grant riêng. Không sửa paid checkpoint hoặc dùng new profile để tiếp tục old execution.

## Kiểm local

- Main: 53 tests operator/runtime/CLI, 0 failure/error, 2 historical skips,11.181s.
- Main: profile/fresh/independent integration group23 tests PASS47.280s; fresh worker2 tests PASS31.536s.
- Implementer final: focused dual/cloud/cache/native22 tests,0failure/error,1historicalWindows skip; GPU schedule26PASS; no_review25 tests,0failure/error,5historical snapshot skips.
- Reviewer độc lập bản cuối:16/16PASS,0skip,41.277s;19production source hashes giữ tại receipt. [Báo cáo](verification/REPORT.md), [receipt](verification/receipt.json).
- Ba lỗi tìm và sửa trong review: reranker quota phải chặn trước embedding; hybrid cache sai branch khi resume; parent runtime từ chối receipt fresh-v2 hợp lệ.
- Đây là acceptance protocol/state/accounting offline, chưa là semantic/F1 hoặc cloud acceptance. Test fixture transport không phải provider output thật. Không replay toàn bộ paid checkpoint dưới new source tree.

- Historical compatibility group39tests initially had9fixture setup errors: oldB fixture used retired active builder. Migrated fixture to explicit historical adapter, affected10tests rerunPASS67.187s; remaining30tests in original group passed. Không mở lại active A/B guard.

- Exact sealed package actual-worker preflight: PASS_CLOUD_FRESH_CASE_PREFLIGHT,4526/8500inputtokens,69.491s,0provider/network. Dùng real Engine/tokenizer/index và current package manifest; không patch sparse load_plan. [Receipt](actual-fresh-preflight.json).

## File ID / authority: kiểm nhẹ ngoại tuyến

Kiểm đúng5cặp đã phát hiện, raw source hashes đối chiếu sealed manifest. [Script](duplicate_check.py), [kết quả](duplicate-check.json). Đây là reviewer assertions, không thay gold mapping.

| Cặp file | Kết quả |
|---|---|
|005464 / 080686|Toàn văn trùng sau chuẩn hóa; identity khớp.|
|011383 / 094500|Toàn văn trùng sau chuẩn hóa; identity khớp.|
|013935 / 090357|Toàn văn trùng sau chuẩn hóa; identity khớp.|
|034926 / 071884|Toàn văn trùng sau chuẩn hóa; identity khớp.|
|030760 / 050745|Gần trùng, token ratio0.998749826; judge/date/counsel và nội dung liên quan khớp.|

Có cặp chiếm nhiều review slots trong run đã kiểm. Không file nào trong5cặp được chọn cuối, nên chưa có bằng chứng selected-alternate-ID làm mất điểm gold trong run này. Không gộp ID, không dedup runtime, không sửa prediction/gold.

## Cleanup và giới hạn cần giữ rõ

Đã xoá227file/4.262.729byte theo exact allowlist;46.461protected paths và537source/config hashes giữ **tại hậu kiểm cleanup trước triển khai**. Không dùng proof đó để nói production source sau triển khai không đổi. [Cleanup report](cleanup/REPORT.md).

P6 chỉ hoàn tất phần hợp nhất branch builder và gỡ active legacy presets. Các storage/journal/runner/cache primitives trong cm4_gpu_schedule/cm4_citation_p3 vẫn là runtime dependencies, có cả exact hash pins trong paid contracts. Không xoá chúng hoặc thay bằng shim vì sẽ phá historical continuation. Full source-package extraction/deletion còn cần archived-source resolver + paid restore gate; chưa hoàn tất. Historical reports/receipts/bundles được giữ.

Reranker preflight dùng upper bound bảo thủ (pool50 × tối đa3leads/branch ×8192); có thể từ chối trường hợp actual documents vẫn vừa cap. Embedding allowance giữ23request, reranker24; dual có thể hết quota trước khi xử lý đủ needs. Không tự cấp thêm allowance. Cần báo exact gate nếu AG gặp block.

## Phần AG chạy sau local

Local package `6b201c6f64961cd029c90e49-c4a1c56e0ce8`, bundle `7b96723f06bcc6a6256a9af9`:5uploadfiles/20790411byte, overlay1464320byte; reuse base12428840960byte, không copy/upload lại archive. Tất cả231productioncodepins khớp checkout tại hậu kiểm. [Validation](implementation-validation.json).

Dùng [runbook cố định](../../docs/CM4_AG_RUNBOOK.md) và package ở `prepared.json`: inspect → read-only preflight → CPU deploy bằng module → upload → one submit → same-call collect. Chưa có remote preflight hoặc refresh owner/call state trong lượt này.

Sau đó đo source-only baseline và dual trên cùng saved survey: số gold ở từng channel, branch union, fused pool, rerank, top10passages, unique cases và model final; báo cost/latency cả retry/failure/unknown. Fresh survey mới khác baseline không được gọi là matched retrieval ablation. 053591/021095 là discovery cases; chưa claim chất lượng tổng quát.
