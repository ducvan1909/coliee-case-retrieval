# CM4 — một lệnh bàn giao AG

## Phân công hiện hành — 23/12/2026

**AG chạy audit, Codex làm code.** Với audit offline, AG dùng công cụ sẵn có, ghi commit, đầu vào, lệnh, số đo, bằng chứng và giới hạn vào báo cáo riêng. Nếu cần script mới, sửa code hoặc thêm instrumentation, AG chuyển yêu cầu kèm cách tái hiện cho Codex và tiếp tục phần độc lập. Codex kiểm local và bàn giao CLI để AG chạy trên đúng commit. Xem [quy tắc điều phối](../../AGENTS.md#điều-phối).

Audit offline không yêu cầu chuẩn bị campaign và không cấp quyền chạy thật. Phần vận hành dưới đây chỉ áp dụng khi được giao riêng.

Codex bàn giao code nền/phần cơ bản đã kiểm local, commit, cách dùng CLI và hạn chế. **AG tự chuẩn bị gói vận hành và chạy**: đọc [CM4 hiện hành](CM4_CURRENT.md), chọn tập query case theo mục tiêu được giao, xác định campaign/continuation, kiểm commit/tài sản/trạng thái và request còn in-flight, chốt cấu hình, khóa pins, prepare/preflight/verify/seal bằng CLI hiện có. Codex không làm các bước này trên run thật, kể cả offline. Các chỉ dẫn cũ bên dưới yêu cầu Codex chuẩn bị/khóa run thật được thay bằng phân công này; snapshot và lệnh lịch sử không phải quyền chạy lại.

Trước execute, AG ghi lệnh cụ thể, query case, campaign/lineage, pins, kết quả gates, guard mode/ngưỡng, caps request/token/cost, đường log/trace/ledger/checkpoint và pause/stop; sau đó deploy/chạy/giám sát/đánh giá theo [quy trình AG](CM4_AG_MONITORING.md). Giữ phạm vi, model/chunk/reranker và ngân sách người dùng đã giao. Chưa có quyền thì hỏi người dùng; lỗi code/thiếu công cụ thì giữ evidence và trả Codex. Không vá pins/seal, reset state hoặc gửi lại outcome unknown để vượt gate.

## Hiện hành — continuation sau lỗi nested survey spans — 10/12/2026

Campaign fresh đã dừng sau 3 requests/3 actions của `024310.txt`; không chạy lại lệnh fresh ở mục dưới. Dùng [CM4_AG_SPAN_RECOVERY.md](CM4_AG_SPAN_RECOVERY.md): campaign con `cache/cm4-spanfix-10cases-20261210`, import nguyên lịch sử và raw responses giữ usage/cost, case đầu inherited, chín case chưa có inference fresh. Chỉ execute khi chuẩn bị/import offline đã hoàn tất và proof/gates PASS; lệnh `campaign resume` trong tài liệu đó. Giữ parent artifacts/pins/once fence, giám sát và báo cáo như quy trình AG hiện hành.

## Hiện hành — Local OpenRouter campaign 10 query case (`cm4_local_runtime`) — 10/12/2026

> **Runbook hiện hành tại `E:\Git\coliee-case-retrieval`.** Thay thế hoàn toàn các lệnh Modal CPU/controller cũ (03–05/12/2026) ở bên dưới. Xem bối cảnh đầy đủ ở [CODEX_HANDOFF.md](../../CODEX_HANDOFF.md) và [CM4_CURRENT.md](CM4_CURRENT.md).

### Hạ tầng bắt buộc trước khi chạy
- Docker Desktop đang chạy và container `coliee-pipeline-v2-qdrant` (`qdrant/qdrant:v1.20.0`, volume `coliee-pipeline-v2-qdrant-storage` trên ổ `C:`) đang listen tại `http://127.0.0.1:6333` (collection `coliee_m3_full_ef2f4d6950a5b9fd`, `415,693` điểm).
- `pipeline_v2/.env` có đủ `COLIEE_AUTH_MODE=sdk_profile`, `MODAL_PROFILE`, `MODAL_ENVIRONMENT`, `OPENROUTER_API_KEY`.
- `cache/HELPER_BINDINGS.json` pin đúng 2 Modal helper (`embedding`: `fu-dkUOzKaSt7R5DcfeEgV9Uz`, `reranker`: `fu-26OCERK87Az709kFkkOidW`).

### Lệnh vận hành (chạy tại `E:\Git\coliee-case-retrieval`)
**Bàn giao lịch sử 10 query case:** [prompt chạy 10 query case](CM4_AG_10CASES_PROMPT.md) chỉ áp dụng khi trạng thái hiện hành còn cho phép. Với việc mới, AG tự chọn query case, chuẩn bị/khóa campaign và chạy theo phân công đầu trang, cùng [quy trình monitoring](CM4_AG_MONITORING.md). Không chạy campaign mà bỏ phiên giám sát.

1. **Kiểm tra trạng thái campaign hiện hành (`cache/cm4-fresh-10cases`, đã `READY` 10/10 case)**:
   ```powershell
   .\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_local_runtime.campaign status --campaign-dir cache\cm4-fresh-10cases
   ```
2. **Chỉ khi cần chẩn đoán provider mới chạy smoke trả phí** (đã PASS 3/3 HTTP 200 ở `cache/smoke-chutes-20261210`, không cần chạy lại trước campaign):
   ```powershell
   .\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_local_runtime.smoke_chutes --out-dir cache\smoke-chutes-check --live
   ```
3. **Chạy tuần tự 10 query case (`full_case_v1`, entry `openrouter-local-full-case-recovery.json`)**:
   ```powershell
   .\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_local_runtime.campaign run --campaign-dir cache\cm4-fresh-10cases
   ```
4. **Tiếp tục sau khi `PAUSED`**, chỉ sau khi xác định nguyên nhân đã hết, không có outcome unknown cần đối soát và không cần đổi code; xóa đúng hai file `PAUSE` đã tạo theo prompt trước khi resume. Sau lỗi hoặc lặp vô nghĩa, báo Codex trước, không tự resume:
   ```powershell
   .\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_local_runtime.campaign resume --campaign-dir cache\cm4-fresh-10cases
   ```
5. **Tạm dừng an toàn**: tạo **cả hai** file trống `cache\cm4-fresh-10cases\PAUSE` và `<active-case-dir>\PAUSE`; lấy `active-case-dir` từ `STATUS.json` của campaign. File ở campaign chỉ chặn case tiếp theo; file ở case mới chặn request/action tiếp theo của case hiện tại. Lệnh cụ thể và giới hạn khi request đang in-flight nằm trong prompt.

### Quy tắc an toàn
- Không chỉnh sửa các file nằm trong `source_pins` của `cache/cm4-fresh-10cases/CAMPAIGN.json` khi đang dùng campaign này. Nếu cần sửa code, Codex xác định phương án campaign mới/continuation giữ provenance, chi phí và case đã chạy theo [prompt AG](CM4_AG_10CASES_PROMPT.md); không tự fresh lại case đã có inference. Lệnh chuẩn bị cho campaign mới chỉ dùng sau khi chốt phạm vi đó: `campaign prepare --campaign-dir <dir> --helper-bindings cache\HELPER_BINDINGS.json --check-qdrant`.
- Khi một case kết thúc ở `COMPLETE` hoặc `ACCEPTED_PARTIAL` (`partial_deferred_searches`), campaign tự động chuyển sang case tiếp theo và kết thúc ở `COMPLETE` hoặc `COMPLETE_WITH_PARTIAL`. `WorkflowPaused` giữ checkpoint nonterminal; schema/grammar/operator pause cần kiểm nguyên nhân trước resume. Cooldown provider thông thường là `WAITING_PROVIDER` và có thể tự retry; outcome unknown là `WAITING_RECONCILIATION`, không resend. Guard hiện hành là `stop`, cycle 3 / no-progress 6; local workflow hook chuyển stall đã xác nhận thành pause (`workflow_stall:*` hoặc survey diagnostic). Không tự resume để vượt guard; nếu đã có terminal incomplete thì campaign chặn trước case sau.

## Yêu cầu bắt buộc cho mọi bàn giao AG mới — 05/12/2026

Luôn kèm [quy trình theo dõi toàn bộ log và dừng vòng lặp vô ích](CM4_AG_MONITORING.md) vào prompt bàn giao mới. Ghi thresholds/mode thực của gói và saved call/đường stop; AG theo dõi CPU/controller/helpers/checkpoints từ đầu đến cuối, xác minh tiến triển theo canonical need–candidate và dừng đúng workload khi vòng lặp được xác nhận. Giữ mọi receipts/grants/unknown usage; không tự retry/reset. Đây là lớp giám sát AG, không phải runtime tự gác hoặc tự kết luận candidate case. Những lệnh và báo cáo lịch sử bên dưới không được sửa seal hoặc chạy lại để áp code mới.

## Lệnh G1 sau bootstrap deploy — 05/12/2026

AG đã deploy controller3.8/reranker/CPU trên ducvan122006/main; Codex đối chiếu4IDs bằng read-only RPC, binding snapshot mới vẫn không cấp quyền case inference. Owners missing do lazy Dict, G1 explicit-create-if-missing rồi once/per-effect fences, không reset. [REPORT](../reviews/cm4_qwen38_g1_20261205/REPORT.md) / [lệnh AG](../reviews/cm4_qwen38_g1_20261205/AG_RUN.md): G1 cap1runtimeinspect+12generate,35761input/12288output,0retry/0case/0E1E2;34localtests và12CPUdecodercompilePASS, dry-run0RPC. Chưa gọi GPU/model trong lượt Codex; chưaGPU_READY/qualityPASS. Không redeploy hoặc dùng lệnh bootstrap/replay cũ để áp gói G1.

## Cấu hình mới ducvan122006 / Qwen3.8 — 04/12/2026

Theo yêu cầu mới, `.env` local và `current.json` đã chuyển sang SDK profile/workspace `ducvan122006/main`, all-controller Qwen3.8-27B-FP8 cho configured run mới; exact commit/tokenizer/template pin riêng, model/helper receipt checks giữ nghiêm. Function IDs default để null, bắt buộc actual deployment receipts. Embedding/reranker semantics/corpus giữ; không retarget old grants/checkpoints trên vanmmm400. [REPORT](../reviews/cm4_qwen38_controller_20261204/REPORT.md), [bootstrap AG](../reviews/cm4_qwen38_controller_20261204/AG_DEPLOY.md). **81 test local PASS; hai actual worker prepares và SDK recipes0RPC PASS. Chưa deploy/inference/GPU smoke, chưa E1/E2/quality adoption.** Có immutable code/tokenizer overlay + snapshot và lệnh AG bootstrap deploy-only; chưa có inference execution/EXPERIMENT_READY. Các mục PLAN_ONLY/default3.6 bên dưới là lịch sử trước lượt này.

## Hiện hành — query replay checkpoint retry, 04/12/2026

Replay cũ thất bại trước provider do callback coordinator thiếu Delta changes/barrier. Đã sửa Registry, giữ lỗi poison gốc và cả hai terminal files; local nghiệm thu/gói mới ở [REPORT/READY/lệnh AG](../reviews/cm4_query_replay_checkpoint_20261204/REPORT.md). Stage `query-replay-retry`, RUN `cpu-query-replay-cpfix-053591-20261204-01`; giữ owner/grant/state cũ, proof terminal+graph+hash kiểm trước/sau claim. Không tăng allowance hoặc chạy lại survey. Codex chưa deploy/inference; dùng READY mới sau nghiệm thu, không resubmit lệnh replay cũ. Các mục bên dưới là lịch sử trước fix này.

## Hiện hành — replay query từ survey cũ

Userchốt bỏ chạy lại fullsurvey: giữ nguồn, sinh lại21query bằngdecoderđãsửa→retrieval/reviewP10. [REPORT/gates](../reviews/cm4_query_replay_20261204/REPORT.md). Chỉ chạy khi READYđạt, dùnglệnhnàythayfreshv6bêndưới:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_query_replay_20261204.run_ag
```

21generation córeceiptmới, nooldcache/oldfinaldecisions; controller29historical+21gen+1059reviewtrong1109, helpernew46/24. Khôngcleargrant/resetoldscope. Savedcallchỉcollect/unknownadmissionchặnresend. `--dry-run`chỉinargv; AG/userchạydeploy/inference, Codexchỉlocalprepare.

## Hiện hành — fresh v6, decoder sửa và P10 một chiều

[REPORT/gates](../reviews/cm4_decoder_p10_20261204/REPORT.md). Chỉ chạy khi READY mới là `PASS_LOCAL_READY_FOR_AG`; gói recoveryv5 đãterminalpartial, không chạy lại nó để áp sửa đổi. Lệnh mới dành cho fresh run độc lập, không reset oldgrant hoặc import query một ký tự.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_decoder_p10_20261204.run_ag
```

`--dry-run` chỉ in steps. Lệnh thật preflight/deployCPU/upload/submitonce/collect/terminalreview/offlinegold; không lặp diagnostic hoặc redeploy model servers. Query mới sinh trong survey; sauclosure không có resume_source_survey. Codexchỉlocalprepare/tests, AG/userchạydeploy/inference. Các lệnh bên dưới là lịch sử.

## Hiện hành — tiếp tục sau lỗi catalog fresh v5, 04/12/2026

Campaign query448 bên dưới đã chạy; không gửi lại nó. [REPORT recovery](../reviews/cm4_v5_catalog_recovery_20261204/REPORT.md) giữ29controller/21paidcache từcheckpoint358 và originalowner/grant, chỉdùng1080/15/3còn lại. READY/validation mới làgate; P10chưaápdụng.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_v5_catalog_recovery_20261204.run_ag
```

Mộtcontinuation: verify → inspect/preflight → deployCPU → uploadoverlay → submitonce/collect → terminalreview/offlinegold. Khônglặpdiagnostic/survey; savedcallchỉcollect, unknownadmissionchặnresend. Codexchỉlocal/readonlyremote, AG/userchạydeploy/inference. `--dry-run`chỉinargv.

## Hiện hành sau audit — query448/freshv5

[REPORT và giới hạn](../reviews/cm4_query_token_budget_20261204/REPORT.md), [READY/seals](../reviews/cm4_query_token_budget_20261204/READY.json). Querycap448renderedembeddingtokens nhưsource, controller1024 giữ. Context bổ sung được đo như diagnostic, không đối chứng tách tác động. Dùng entrypoint mới tại root:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_query_token_budget_20261204.run_ag
```

Thêm `--dry-run` chỉ in steps. Diagnostic4generationcalls cócost riêng → freshintegrated; một CPU deploy/cùngbundle, khôngredeploymodelservers. NewRUN/grantnamespace; khôngclear/resetoldstate/resendunknown. Codex chưadeploy/inference; chấtlượng chờAG. Các lệnhv4bên dưới là lịch sử.

## Hiện hành — 04/12/2026: attribution + retrieval_query, fresh v4

[REPORT và giới hạn](../reviews/cm4_attribution_query_20261204/REPORT.md), [READY/seals](../reviews/cm4_attribution_query_20261204/READY.json). Code/local177tests:176PASS/1skip. Codex chưa deploy/inference. User đã yêu cầu chuẩn bị chạy bản mới; AG thực hiện lệnh dưới tại root:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_attribution_query_20261204.run_ag
```

Thêm `--dry-run` để chỉ in argv. Campaign mới chạy đối chứng4arms (4query-generation calls tính riêng; embedding16/reranker8), đánh giá offline rồi fresh integrated (controller1109/embedding46/reranker24). Một CPU deploy, cùng bundle; Qwen/embedding/reranker không redeploy. Scope/RUN/grant mới; old owners/grants không clear. Saved call chỉ collect, unknown admission không resend. Semantic quality chờ kết quả.

## Lịch sử gói trước P8/v4

**04/12/2026 — runbook bên dưới thuộc gói seal cũ.** Working code nay có compact input P9/profile v3; không dùng lệnh này để áp code mới hoặc gửi lại run cũ. Chưa có package/authorization mới cho P9. Điểm vào: [CM4_CURRENT](CM4_CURRENT.md), [REPORT compact input](../reviews/cm4_input_compaction_20261204/REPORT.md). Collect gói đã seal vẫn dùng nguyên artifact cũ.

Cập nhật 03/12/2026. T1 retry trước đã qua relocation nhưng lỗi pin provider tài khoản cũ, trước spawn. Bản hiện hành sửa cả embedding/reranker và kiểm hai handle trước admission. [REPORT và bằng chứng](../reviews/cm4_provider_pins_20261203/REPORT.md).

Chạy tại `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/f8882edef50de77ef682867e.json
```

Campaign mới `f8882edef50de77ef682867e` dùng chung bundle `8379ee69a56742d336c30b26` cho T1 successor và T3 fresh. Thêm `--dry-run` chỉ in argv, không RPC/child process. Codex chuẩn bị code và kiểm local; AG/người dùng deploy/inference.

## Lệnh tự làm

1. Inspect package/seals, rồi read-only preflight tại `vanmmm400/main`: endpoint idle, exact old owner/grants, hai failed call/task chains terminal cùng app, target mới chưa tồn tại. Kiểm original source checkpoint và cả hai generations/blob inventory/admission của T1 lỗi pin, cùng provider source trong sealed overlay cũ. Bằng chứng khác thì dừng.
2. Deploy CPU bằng module `pipeline_v2.deployments.modal_cm4_runtime.app`; upload đúng inventory nhỏ, tái dùng base archive đã seal. Không force overwrite file remote khác hash.
3. Onesubmit T1 `retrieval-compare-pin-retry`; worker recheck proof trước/sau claim. Giữ owner/grants/checkpoints/admission cũ và once fence mới. Không reset allowance.
4. T1 giữ survey thật đã lưu của 053591, 0 controller. So source-only với reason+source, mỗi arm pool50/top10 passages, rerank bằng source. Chia sẻ pointwise scores và physical usage một lần. Đánh giá offline số gold qua channel → union → pool → scored → shortlist.
5. Chỉ khi T1 complete và nhả đúng retained owner mới chạy T3 fresh. Survey profile v2 priority/multi-span/sentence, group3/windows2, dual reason+source; model chốt citation. Fetch terminal review theo SHA, báo selected/TP/FP/FN/pending/cost/unknown.

## Allowance

| Stage | Controller | Embedding requests / input tokens | Reranker requests / reserved tokens |
|---|---:|---:|---:|
| T1 successor còn lại | 0 | 45 / 522.669 | 24 / 149.684.224 |
| T3 fresh | 1.109 | 46 / 522.720 | 24 / 149.684.224 |

T1 giữ riêng reservation cũ **1 embedding request / 51 input tokens**, dù exact failure proof xác nhận chưa tới spawn. Tổng authorization không tăng. Reseal plan để tăng caps hoặc xóa prior reservation bị chặn bằng grant binding bên ngoài plan. Runtime profile vẫn ghi original allowance; `effective_helper_allowance` trong package ghi phần còn lại.

Cap controller mỗi request 8.500 input / 1.024 output; channel100, dense raw4096, pool50 và review10 passages giữ. Đây là trần, không phải usage thực. Survey đã lưu có 15 nhu cầu/30 query riêng biệt, nằm trong capacity T1.

## Resume và failure

Chạy lại cùng lệnh campaign: có saved call/result thì chỉ collect. Có admission chưa có call ID thì dừng và giữ unknown. Không dùng package mới để vượt once fence hoặc submit lại cùng run. Không clear owner/grants, sửa checkpoint cũ, hay resend old admission.

Same-input restart cần authenticated task takeover. Sau terminal marker, chỉ trả saved result; không giành lại owner của T3. Nếu stage fail/partial/unknown, campaign dừng trước stage sau. Giữ receipts và gửi lỗi gate cụ thể về Codex.

Result/evaluation ở `<package>/execution/`. T1 không chốt legal prediction; shortlist coverage không bằng selected count. T3 có survey mới nên không phải matched ablation với T1. Quality và actual Linux/provider execution chỉ được xác nhận sau AG run. Zero provider calls không chứng minh zero CPU cost.

## Chuẩn bị local khi có bản sửa tiếp

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion prepare --pin-retry
```

Lệnh prepare không deploy/inference và không cấp lại quyền cho run đã admitted. Collect historical call bằng sealed package của chính call đó. Hai campaign `71f970…` và `85841b…` giữ làm bằng chứng lịch sử; không dùng chúng để áp code mới.
