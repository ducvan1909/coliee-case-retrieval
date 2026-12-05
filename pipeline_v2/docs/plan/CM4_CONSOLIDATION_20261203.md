# CM4 — kế hoạch hợp nhất và trạng thái nghiệm thu

> **Kế hoạch model04/12/2026 — user chốt toàn controller:** [Qwen3.6 → Qwen3.8-27B-FP8](CM4_QWEN38_IDENTITY_ROLE_MIGRATION_20261204.md) áp tất cả nhiệm vụ controller mới, không split-role. Giữ embedding/reranker và sealedpins của oldruns;3.6 chỉ baseline/rollback riêng. Codex code/local/package, AG deploy/smoke/E1/E2fullagent. PLAN_ONLY chưa triển khai, không thay lệnh query-replay hiện hành.

> Sau decoder/P10, user giao replay riêng thay freshfullsurvey: giữ nguồn đã chọn ởcheckpoint358, sinh lại21query córawreceiptsrồiretrieval/reviewP10. [REPORT hiện hành](../../reviews/cm4_query_replay_20261204/REPORT.md) có quota/provenance/cost/localgates/lệnhAG. Đây là fixed-source replay, không đo chất lượng chọn nguồn mới; không nhậpoldcache/labels hoặc hotpatch paidrun.

> **Trạng thái hiện hành 04/12/2026:** P0–P9 đã triển khai theo các báo cáo mốc; P10 và sửa decoder nay cũng đã triển khai trong freshv6/source-bound-v5/policyv3. [REPORT và local gates](../../reviews/cm4_decoder_p10_20261204/REPORT.md). CPU XGrammar0.1.33 đã kiểm schema action thực; chưa live inference/quality cho bản mới. Các cập nhật v4/v5 và “chỉ kế hoạch” phía dưới được giữ như lịch sử trước triển khai P10. Semantic quality không được đánh dấu hoàn tất từ local PASS.

> Quyết định mới 04/12/2026: **pipeline một chiều, bỏ `resume_source_survey`**. Luồng mới chỉ survey → đóng survey → retrieval/review → kết thúc; chi tiết và tiêu chí tại P10 bên dưới. **Chỉ cập nhật kế hoạch, chưa sửa runtime/deploy/inference**. Quyết định này thay yêu cầu cho phép quay lại survey và sửa nguồn sau retrieval trong các mục cũ.

> Sau audit prompt 04/12/2026: query cap bằngsource448renderedtokens, bỏ240ký tự; sửa permit/nested-quotation; context bổ sung là diagnostic, không controlled ablation. Freshv5/source-bound-v4/policyv2 và gói mới ở [REPORT](../../reviews/cm4_query_token_budget_20261204/REPORT.md). Chưa deploy/inference bản mới.

> Mốc mới 04/12/2026: attribution + retrieval_query đã triển khai cùng compact input, fresh v4. [REPORT và lệnh AG](../../reviews/cm4_attribution_query_20261204/REPORT.md). Local 177 tests: 176 PASS / 1 skip; inference/semantic còn chờ AG. Trạng thái P8 chỉ-kế-hoạch và fresh v3 bên dưới là lịch sử trước triển khai nốt.

> Quyết định mới 04/12/2026: [kế hoạch attribution + retrieval_query](CM4_SOURCE_ATTRIBUTION_RETRIEVAL_QUERY_20261204.md) mở rộng P8 và thay yêu cầu giữ reason branch bên dưới cho luồng mới: model sinh retrieval_query thay reason ngay trong cùng action survey, không thêm model call. Chỉ lập kế hoạch; runtime và các trạng thái nghiệm thu cũ chưa đổi.

Cập nhật03/12/2026 sau lệnh “hoàn tất toàn bộ rồi đưa lệnh bàn giao”. Đây là trạng thái **triển khai và kiểm local**. T1/T3 inference và kết quả chất lượng do AG/user chạy theo phân công; chưa có kết quả mới thì không đánh dấu nghiệm thu COLIEE/F1.

Điểm vào: [CM4_CURRENT](../CM4_CURRENT.md). Bàn giao: [CM4_AG_RUNBOOK](../CM4_AG_RUNBOOK.md). [Kết quả thực thi cuối](../../reviews/cm4_completion_20261203/REPORT.md). [Audit phát hiện thiếu trước khi hoàn thiện](../../reviews/cm4_plan_status_20261203/REPORT.md) giữ lịch sử, không còn là trạng thái hiện tại.

Bổ sung 04/12/2026: user chốt **đưa support `attribution` vào query**. Phạm vi và phép đo ở P8 bên dưới; **mới cập nhật kế hoạch, chưa triển khai hoặc chạy inference**. Trạng thái P0–P7 bên dưới giữ theo mốc nghiệm thu đã ghi.

Bổ sung tiếp 04/12/2026: **P9 compact input đã triển khai và kiểm local**, xem [REPORT](../../reviews/cm4_input_compaction_20261204/REPORT.md). Fresh factory dùng profile v3/catalog v2; gói seal cũ không đổi. Không triển khai P8 trong P9 và chưa deploy/inference input mới. Các lệnh AG của campaign cũ không áp code mới.

## Quyết định đã chốt

- D01/D02/D16: reuse accepted survey `decision.reason` + nguyên văn nguồn có hash/offset; không gọi model viết query mới. Hai nhánh distinct chạy lexical+dense, fusion RRF/pool50; rerank chỉ bằng locked source. Reason không là bằng chứng pháp lý.
- D03/D04: **top10passages rồi gom theo án**, giữ đúng passages qua cutoff; không top5cases/allpassages. Channel100, dense raw4096, pool50 giữ.
- D05–D09/D11–D13: model chốt citation_v2; prediction hợp unique cites_B. Survey trước retrieval; model quyết định completion/skip trong survey. Theo D21/P10, luồng mới không quay lại survey sau khi đóng; runtime cũ còn resume cho tới khi triển khai P10. Received khác assessed. Không thêm authority fields, classifier, judge, autoselect hoặc auto-merge theo topic. Host giữ provenance/readiness/fit, không quyết identity pháp lý.
- D10: fresh duy nhất mechanical_need_observe_v1 + multi_span_v1 + sentence_v1, group3/windows2, model_controlled_v1. Không ArmA/B hoặc legacy defaults trong factory/worker fresh. Historical private reconstruction không cấp quyền execute.
- D14: một operator/runbook; local prepare và AG execute tách rõ. Same saved call/no resend unknown, strict quotas và cost kể cả failures/retries/reuse.
- D15/D17: không hồi sinh host exact-citation autoselect, không thêm structured authority fields/citation graph/duplicate canonicalization.
- D18/P4a: kiểm nhẹ5cặp file trùng, không đổi gold/ID/runtime.
- D19/P8 (chốt 04/12/2026, chưa triển khai): query nguồn ghép thêm nguyên văn các `a_supports` có `role='attribution'` đã được model chọn và host xác minh, cùng proposition/citation/group_member hiện có. Đây là loại support, không phải ghép các nhãn `court`/`party`/`quoted_source` vào query. Reason branch vẫn reuse accepted `decision.reason`; không thêm field giải thích hoặc model viết query mới.
- D20/P9: compact input bằng host: short refs có map khôi phục, metadata theo phase, schema tool lặp dùng bảng chung, chỉ bỏ preview của candidate đã final và giữ accepted conclusion. Identity instructions chỉ gửi một bản đầy đủ; summary query dùng các nhãn final đã khóa, giữ reason gốc trong lịch sử. Không thêm bước model/output field; giữ nguyên nguồn và quyền quyết định pháp lý.
- D21/P10 (chốt 04/12/2026, chỉ kế hoạch): bỏ `resume_source_survey` khỏi luồng mới và chặn chuyển retrieval → survey. Hoàn thiện proposition/supports/retrieval_query và group/revise trước khi đóng survey; sau đó chỉ xử lý permits và review. Giữ đọc evidence query case / candidate case trong review, recovery worker/same-call và dữ liệu lịch sử. Không triển khai supersede/retract để phục vụ nhánh quay lại survey đã bỏ.
- Yêu cầu allowance mới: embedding46requests/522.720inputtokens; reranker24requests/149.684.224reservedtokens. Controller1.109, caps8500/1024, model/index/chunk/reranker giữ. Same fresh RUN+oncegrant, không reset hoặc tăng allowance paid run.

## P0–P7: trạng thái hiện hành

| Phần | Triển khai / kiểm local | Gate AG hoặc giới hạn còn phải đo |
|---|---|---|
|P0 — baseline|Đã pin053591source-only,021095historical dual, loss/ranks/cost và source offsets. T1 mới dùng cùng first closed survey của original053591.|053591/021095 là discovery cases. Historical021095top5cases không là matched baseline top10 mới.|
|P1 — shared branches/provenance|Runtime retrieval_policy dùng chung canonical compute; reason đối chiếu durable successful original assessment. Thiếu requested_args chỉ khôi phục host copy từ raw projection gốc; có mà sai bị chặn; không sửa ledger.|Chưa suy quality từ provenance PASS.|
|P2 — waves/cache/accounting|Per-branch stages/seals; union/fusion; whole-burst capacity trước admission; unknown không resend; complete reuse0charge. Canonical compute modules và registry tracking đã nối.|Offline fault matrix bao phủ các boundary đã nêu dưới; không tuyên bố physicalcloudpreemption đã chạy.|
|P3 — native runtime|Freshworker/manager/cache/native cùng profile; actual Engine/tokenizer/index localpreflight. Model fields/prompt/input/output caps giữ.|T3 mới tạo legal final decisions và full run usage.|
|P4 — shortlist|Kiểm pool50/source rerank/top10passages/order/case dedup; không lấy passage ngoài cutoff.|T1 đo gold qua từng tầng trên same frozen survey; T3 báo final selected.|
|P4a — file/authority trùng|Xong5cặp; sourcehashes/metadata/fulltext đã kiểm; không sửa gold/ID/prediction.|Chưa thấy selected-alternate-ID penalty trong run đã audit.|
|P5 — một fresh profile|Canonicalfactory/service/worker exactprofile. native.prepare_native_spec/historical.make_spec retired, current native validator và directworker chặn v1. Private old spec reconstruction chỉ phục vụ source-contract checks; old execution dùng exactsealed runtime.|Không biến bản mới thành hotpatch old paid checkpoint.|
|P6 — dependency và cleanup|Shared compute +capture/budgets/workerprimitives chuyển về canonicalruntime; explicit4entryroots +recursiveASTclosure thay broad Python glob.41oldproductionmodules/312.735byte đã archiveexact và xoá cóallowlist; oldsealedbundles/reports/receipts giữ.|Baseoverlay giữ explicit historical_compatibility_files từ immutablebase; không execute bằng implicitimport. Old source restore phải explicit mới, không có execution authorization.|
|P7 — handoff|Một campaign T1→evaluate→T3→evaluate, package/seal/argv, profile/allowanceinspect, oncefences và same-callcollect. Localdryrun/providerblockedtests.|AG thực hiện remote preflight/deployCPU/upload/onesubmit/collect. Chưa có remote execution mới trong local implementation receipts.|

## Tiêu chí kiểm local và bằng chứng

- Exact reason/source, durable origin, stale/revised/group binding; empty/missing/tamper reject. Missing requested_args recovered projection bằng raw action gốc, không lấy current reason tự chứng minh.
- Reason-only candidate tới cache/native registration; exactequaltext một branch/vote; channel/union/pool/top10 deterministic; source/hash/offset giữ.
- Crash/recovery fixtures: embedding/rank spawned/raw/receipt; beforeprepared và afteridentity; cachepublish/wavecomplete; unknown admission khôngcallID; stage transplant reject. Resumed physical calls/cost giữ, registry có JSON/binding/SHA deltas.
- Retired factories và direct oldfresh specs/workers reject trước provider. Archive revision matches original9gw3pins; explicitmissing active source không được fallback; old sealed collect bytes/plan giữ.
- ASTclosure +isolatedimports +actualworkerprepare; archive exact deletion receipts. Không dùng cleanupproof cũ để bảo source sau sửa không đổi.
- T1 same frozen survey, source-only/dual cùng source rerank; pointwise reranker score uniondocuments một lần/need rồi mỗi arm chỉ lấy pool50/top10 của nó. Không tăng top-k arm nào. Cost shared physical báo một lần; không gán thành hai run riêng trả phí.
- T1 zero controller; provider payload không gold. Offline evaluator đọc gold sau saved result và ghi per-channel→branchunion→pool→scored→shortlist. T3 fetch terminal review theo sealed SHA và tính selected/TP/FP/FN/pending/cost; unknown không quy về0.

[Independent completion gates](../../reviews/cm4_completion_20261203/INDEPENDENT_REPORT.md), [fault matrix](../../reviews/cm4_completion_20261203/fault-matrix.json), [cleanup receipts](../../reviews/cm4_completion_20261203/p6/), [allowance checks](../../reviews/cm4_allowance_20261203/REPORT.md).

## Thực thi T0–T3

- T0: reuse historicalsource-only053591, không rerun trả phí chỉ để tạo lại baseline.
- T1: AG đọc sealedoriginalcheckpoint và verify completedterminalreviewSHA; lấy firstactualclosed survey +accepted ledgerprefix. Samecorpus/limits/source rerank/top10, retrievalonlysource-only vsdual; original source không đổi. Nếu không đủprovenance/allowance thì block trướcprovider.
- T2: top10 parity đã localtest; thực tế scoredrefs/ranks ghi trong pairedresult, không mở thửtop5.
- T3: AG fresh profilev2+fullmodelreview; final labels chỉ từmodel, evaluator goldoffline. New survey khác T1 frozen, không gọi T3 là matched retrievalablation.
- Cần query chưa dùng điều chỉnh trước claim generalquality. Không xem localprotocol/package/offsetPASS là semantic acceptance.

## P8 — đưa support attribution vào query (chốt 04/12/2026, chưa triển khai)

**Yêu cầu đã chốt:** ghép thêm nguyên văn `a_supports` có `role='attribution'` đã được chọn hợp lệ vào query nguồn, bên cạnh proposition, `citation` và `group_member`. Model vẫn chọn mảnh nguồn cần giữ; host không tự lấy cả đoạn hoặc tự suy authority. Không thêm field giải thích, classifier hoặc call viết query mới.

**Hiện trạng:** `source_gate.query_text()` và kiểm tra canonical query trong `dual_search.prepare()` chỉ nhận `citation`/`group_member`; review đã nhận mọi loại support. Vì vậy cần sửa đồng bộ producer và validator, không chỉ một chỗ nối chuỗi.

### Phạm vi triển khai sau khi được giao

1. Dùng một quy tắc ghép canonical thống nhất cho native và cloud: bổ sung `attribution`, giữ nguyên văn, thứ tự ghép và khử trùng literal hiện có; bảo toàn source/hash/offset/ref. Không ghép các nhãn người nói `court`/`party` vào text.
2. Nối xuyên source query → frozen branch inputs/token fit → hybrid retrieval → source rerank → cache/native publication. Reason branch giữ accepted `decision.reason`. Do reranker hiện dùng cùng source query, attribution có thể đổi cả candidate coverage lẫn scores; báo riêng hai tác động.
3. Rà policy/version, query fingerprints và cache binding để query mới không reuse nhầm kết quả cũ. Gói/run mới phải tự mô tả chính sách; giữ nguyên sealed packages, checkpoint, receipt và cost cũ.
4. Giữ model/corpus/chunk/reranker, channel100/dense4096/pool50/top10 và allowance hiện hành. Kiểm token trên query đã ghép; không cắt mất source, tự tăng cap hoặc thêm query hàng loạt để vượt fit. Nhóm bị tách do token cap phải được kiểm lại việc giữ neo nguồn.

### Kiểm và đo

- Local parity: query không có attribution support phải giữ nguyên; query có support phải chứa đúng nguyên văn, không lặp text đã có; producer/validator/native/cloud/cache cùng một canonical query. Support sai nguồn/hash/offset hoặc cache cũ sai binding phải bị chặn.
- Đối chứng trước/sau trên cùng nhu cầu, cùng supports, chỉ thay việc đưa `attribution` vào query. Ưu tiên query case[18]/query case[21]/query case[25] với mảnh lấy từ án gốc. Nếu phải bổ sung support thủ công cho experiment, lưu provenance riêng và ghi rõ đó không phải lựa chọn model trong run cũ.
- Run đã audit có 18/19 nhu cầu không support, nhu cầu còn lại có support trùng proposition. Không dùng replay nguyên input này để khẳng định hiệu quả attribution: trước hết cần input thực sự có attribution support hợp lệ; nhóm không có support là control.
- Đo target-specific coverage ở lexical/dense → fusion/pool → passages được chấm → shortlist; khi có model review thì đo selected/TP/FP/FN/unresolved. Báo input/output tokens, requests, latency và failures/retries; không mặc định thêm context làm tăng chất lượng hoặc tiết kiệm token.
- Codex chuẩn bị code/local checks/lệnh; AG/user chạy inference/deploy theo phân công hiện hành. Mục này chỉ ghi kế hoạch, không tự cấp quyền chạy một run mới.

**Gate hoàn tất:** code/local parity đạt và có báo cáo đối chứng nêu rõ tác động từng tầng, chi phí và giới hạn; semantic improvement chưa được xác nhận thì ghi chưa xác nhận, không đánh dấu từ protocol PASS.

## P9 — compact input: code/local hoàn tất, chưa inference

- Fresh runtime `cm4-consolidated-runtime-v3`, spec `cm4-independent-fresh-case-v3`, catalog `compact_catalog_v2`. Policy fingerprint gồm version projection; worker, fit, frozen rendering và restore action cùng profile. Không đổi base descriptor v2 phục vụ kiểm lịch sử.
- Alias ngắn tránh collision với literal và schema property; refs trong batch/support/read controls được khôi phục về canonical trước host dispatch. Không sửa text/hash/offset/provenance/decoder constraints.
- Giữ pending/coverage/repair/uncertainty. Pending không hiển thị nhãn âm tính mặc định. Final unresolved giữ là thiếu bằng chứng, không thành negative. Không cắt preview của candidate chưa xong.
- Sửa nhánh survey park-unfit để không project payload đã project lần hai; alias map/structure và frozen token count giữ đúng.
- Bộ chính 80 tests: 78 PASS, 2 skip do thiếu artifact lịch sử và Windows không tạo được symlink. Thêm 4 relocation tests PASS; actual fresh worker kiểm profile và frozen count, provider bị chặn. Chi tiết và lệnh ở REPORT.
- 12 saved input, pinned tokenizer: 49.829 → 36.499 tokens (-26,8%). Đây là phép đo prompt; chưa đo F1, latency hay tổng cost một run với input mới. Shared tool definitions chưa kiểm decoder/provider deployed.
- Không reset RUN/once grant hoặc tạo quyền execution mới. Muốn chạy input mới cần package mới và phạm vi do user/AG chốt; không gửi lại campaign đã seal/đã chạy.

<a id="p10--pipeline-một-chiều-bỏ-resume_source_survey-chốt-04122026-chưa-triển-khai"></a>

## P10 — pipeline một chiều, bỏ resume_source_survey (đã triển khai 04/12/2026)

**Implementation:** freshv6/source-bound-v5/policyv3, schema query tương thích XGrammar; catalog/prompt/dispatch khóa một chiều, đọc evidence và recovery giữ. Local acceptance/package theo [REPORT mới](../../reviews/cm4_decoder_p10_20261204/REPORT.md). Phạm vi và tiêu chí thiết kế dưới đây vẫn áp dụng. Chưa deploy/inference bản mới; không đổi sealedv5.

### Quyết định và căn cứ

User chốt: “bước này làm phức tạp thêm, t muốn 1 chiều th là đủ r, đưa vào kế hoạch để loại bỏ tool này đi”. Luồng mục tiêu:

`survey query case (đọc/assess/group/revise) → complete_source_survey → retrieval/review candidate case → finish`

Không có cạnh quay retrieval/review → survey. Model vẫn quyết định lúc đóng survey; không bổ sung yêu cầu đọc hết query case hoặc giải quyết mọi unresolved trước khi đóng. Trước khi đóng, model cần hoàn thiện các nhu cầu nguồn đủ căn cứ để tìm; unread/skipped/unresolved vẫn được ghi trung thực.

Kiểm tra local trong chat 04/12/2026 chưa thấy model quay lại survey ở năm run/chuỗi run: 065831 đến 614 requests; 053591 fresh 397; survey A 397; chuỗi survey B đến 445; consolidated 466. Các bản continuation của cùng chuỗi không được tính thành run độc lập. Bốn kết quả 053591 đều có phase retrieval và một closure; 065831 có một closure và resume history rỗng ở terminal tail. Đây là mẫu lịch sử, không chứng minh bỏ tool sẽ tăng chất lượng hoặc tiết kiệm bao nhiêu.

### Phạm vi triển khai sau khi được giao

1. **Catalog/schema/prompt:** bỏ `resume_source_survey` khỏi tool menu và schema của policy mới, cả compact/full và native/cloud. Gỡ hướng dẫn resume-before-revise/group, next_options, repair/fallback hoặc navigation có thể gợi ý action này. Hướng dẫn permit selection dùng các query đã khóa; nếu chưa xử lý được thì dùng defer/unresolved hiện có.
2. **State và dispatch:** policy mới chỉ cho survey → retrieval một lần. Chặn `resume_source_survey` do caller gửi trực tiếp và mọi đường vòng sửa source/group/consumed revision sau closure. Giữ assess/resolve/repair/group/revise hợp lệ trong survey trước closure; không xóa chức năng sửa draft trước khi tìm kiếm.
3. **Review vẫn được đọc nguồn:** giữ các tool đọc citation context query case, header/passage/attribution candidate case đang phục vụ query hiện tại. Đọc evidence không mở lại survey, không sửa query/permit đã khóa và không tạo closure mới. Không đưa thêm giới hạn top-k, model, chunk, reranker hoặc output field vào P10.
4. **Completion:** sau closure, tiếp tục search/defer permits rồi chốt query/case theo policy hiện có. Pending chưa xử lý vẫn chặn completion; final unresolved vẫn là thiếu evidence. Nếu phát hiện vấn đề nguồn muộn, ghi lý do/uncertainty theo action hiện có; không tự sửa nguồn, tạo query thay thế hoặc lén mở một vòng survey mới.
5. **Version và lịch sử:** tạo policy/profile/version và package mới cho hành vi một chiều; cập nhật factory, worker/native validators, fingerprints và prompt/schema pins cùng nhau. Không hotpatch campaign đang chạy hoặc gói đã seal. Giữ compatibility để đọc/replay/collect run cũ theo đúng contract cũ; nếu old sealed execution được cho tiếp tục thì giữ runtime/policy cũ và phạm vi đã cấp. Compatibility không mở lại action trong policy mới.
6. **Recovery:** khôi phục worker/checkpoint, collect same call và tiếp tục cùng phase vẫn hoạt động. Đây là recovery vận hành, không phải quyền model chuyển về survey. Giữ permits, cache, provenance, quota, unknown reservations và receipts; không reset trạng thái hay resend unknown khi đổi policy.
7. **Dọn nhánh không còn dùng:** runtime mới không cần fork nguồn đã consumed để tìm lại hoặc supersede/retract kết quả cho nhánh resume. Chỉ bỏ code sau khi truy dependency thực; phần còn cần cho history/compatibility phải được tách rõ, không xóa evidence hoặc viết lại kết quả cũ.

Điểm vào dự kiến: `context_manager_v2/{survey_policy,engine,prompt_profiles,live,catalog_descriptor,tool_repair}.py`, guards source/group/revise và tests liên quan; `cm4_modal_runtime/{runtime_profile,fresh_case,native,worker,cache_bridge}.py`, factory/service và package validation. Đây là scope cần truy callers, không yêu cầu sửa mọi file nếu không có phụ thuộc. Với triển khai đáng kể, giao implementer và tester/tester_advanced theo AGENTS.md.

### Tiêu chí nghiệm thu

- Actual Engine/catalog của policy mới không emit action hoặc lời hướng dẫn `resume_source_survey`; frozen schema/prompt và alias/repair paths nhất quán. Gửi action trực tiếp bị reject trước provider và không đổi phase.
- Một luồng survey → closure → nhiều query/review → finish chạy được; closure không mở lại. Group/revise trước closure vẫn hợp lệ, cùng thao tác sau closure bị chặn; không fork consumed source trong policy mới.
- Đọc bổ sung evidence query case / candidate case trong review vẫn được cấp đúng refs/hash/offsets, không thay source query hay revision đã khóa. Final unresolved và partial source coverage vẫn báo đúng; không biến pending thành đã xử lý.
- Worker restart/restore sau closure tiếp tục retrieval/review, không quay survey, không tăng lại helper allowance hoặc gửi lại call chưa rõ trạng thái. Legacy saved artifacts vẫn đọc/replay theo pin gốc; test compatibility không cấp quyền fresh legacy execution.
- Model/corpus/chunk/reranker/channel100/dense4096/pool50/top10, query cap448 và controller8500/1024 giữ. Không dùng protocol PASS để kết luận chất lượng hay tiết kiệm token; không chạy inference/deploy trong bước lập kế hoạch này.

**Trạng thái hiện hành:** code/local P10 đã triển khai bằng contract mới. Bản freshv5 lịch sử vẫn giữ quyền resume theo seal của nó; currentfreshv6 không có quyền đó. Localchecks/package/READY xem REPORT mới; live quality vẫn chờ AG/user, không tự chạy lại năm run lịch sử.

## Phạm vi bảo toàn (áp dụng P0–P10)

Không sửa gold/corpus/sealed snapshots/historical reports/receipts; không clear owner/grants/unknown; không resubmit uncertaincall; không GPU/modeldeploy. Codex chuẩn bị code/lệnh, AG/user chạy inference/deploy. Localbranch là checkout triển khai, worktree có thay đổi có sẵn nên không reset/clean/revert.
