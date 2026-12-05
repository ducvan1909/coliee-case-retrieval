# CM4 — kế hoạch chuyển toàn bộ controller từ Qwen3.6 sang Qwen3.8

Ngày: 04/12/2026, Asia/Saigon. Trạng thái: **LOCAL_IMPLEMENTED; AG bootstrap deploy đã xong; G1 package local ready, chưa GPU smoke/E1/E2/adoption**.


## Cập nhật G1 sau deploy — 05/12/2026

AG đã deploycontroller3.8/reranker/CPU, embeddinggiữsẵn. Codexđãreadonlyđốichiếu4functionIDs, tạoTARGET_BINDING mớiallow_provider_execution=false và [gói G1 hữu hạn](../../reviews/cm4_qwen38_g1_20261205/REPORT.md). G1cấp1inspect_runtime+12generate,35761input/12288output,0retry; cóUnicode/quotes/newlineoutputprobe.34testslocal+12XGrammarCPUcompilePASS; reviewđộclậpbắt/sửalỗiclonedjournalvượtcap bằngpereffectremotefence. OwnersDictmissing đượctạoởG1explicitAGrun,khôngresetoldstate. Chưa chạyG1GPUhayE1/E2/adoption; G1khôngthayC4full-experimentdataset/caps/handoff.

## Cập nhật triển khai theo yêu cầu mới

User đã giao kiểm cấu hình hardcode và chuyển Modal sang `ducvan122006`, toàn controller sang3.8. [REPORT triển khai](../../reviews/cm4_qwen38_controller_20261204/REPORT.md) và [READY](../../reviews/cm4_qwen38_controller_20261204/READY.json) ghi81tests localPASS, hai actual-worker prepares0provider, exactHFcommit/tokenizer/template, configured helpers và bundleassets. Accountpreflight chỉ đọc xác nhận workspace/profile thực. Dùng generic configured deployment recipe thay app.py hardcode riêng cho3.8 để giữ một nguồn cấu hình theo kế hoạch centralization đã triển khai.

`current.json`/`.env` local chọn treatment3.8 cho run mới;3.6 baseline/rollback ở entry riêng, legacy receipts/grants giữ nguyên. Bootstrap deploy-only đã có frozen code/tokenizer overlay và snapshot; IDs defaultnull, chưa có runtime GPU evidence, sealed inference execution hoặc E1/E2 dataset/caps. C0 matched INPUT_MANIFEST và C4 full-experiment handoff còn chờ hoàn thiện theo actual targets và scope thí nghiệm; không gọi trạng thái này MIGRATION_ACCEPTED. Những câu PLAN_ONLY/lượt chỉ sửa kế hoạch ở phần nội dung gốc bên dưới mô tả thời điểm lập kế hoạch trước authorization mới.

## 1. Quyết định mới và phạm vi

Người dùng chốt: chuyển toàn bộ nhiệm vụ đang dùng Qwen3.6-27B-FP8 sang Qwen3.8-27B-FP8 vì giữ cùng hạng GPU host. Quyết định này thay đề xuất trước chỉ chuyển candidate_review + identity_only. Giữ nguyên tên file để các liên kết đã có không hỏng; nội dung hiện hành là full-controller migration, không còn kế hoạch chia model theo pha.

Model đích: **Qwen/Qwen3.8-27B-FP8**. Baseline/rollback: **Qwen/Qwen3.6-27B-FP8**. Mỗi run mới chỉ dùng một controller model cố định từ đầu đến cuối. Không có router 3.6/3.8 theo vai trò, không judge thứ hai, vote hay lượt xác nhận bổ sung. Giữ embedding/reranker riêng hiện hành; “toàn bộ” ở đây là toàn bộ nhiệm vụ của controller3.6, không thay model embedding hoặc reranker.

Lượt này sửa kế hoạch, chưa giao triển khai hoặc cloud execution. Codex chuẩn bị production code, kiểm local, bundle và lệnh thật ở bước triển khai sau; AG/user deploy và chạy theo gói đã freeze. Không áp thay model vào run đã admitted hoặc checkpoint cũ.

Lập luận chi phí cần chính xác: cùng một L40S thì đơn giá GPU giống nhau; chi phí mỗi run còn phụ thuộc thời gian inference, output tokens, số lượt, cold start, allocated idle, CPU/RAM/storage. Chưa benchmark3.8 nên chưa khẳng định tổng tiền bằng3.6. Full migration đơn giản hơn split-role: không cần hai tokenizer/provider xen kẽ trong một run hoặc hai model containers cho các pha khác nhau.

## 2. Căn cứ đã đọc và giới hạn bằng chứng

Các đầu vào: CODEX_HANDOFF.md, CM4_CURRENT.md, PROGRESS.md, CM4_CONSOLIDATION_20261203.md và code thật. Điểm vào vận hành tại lúc lập kế hoạch là query-replay checkpoint retry04/12/2026; kế hoạch này không thay lệnh retry hoặc trạng thái đó.

| Module | Điều đã xác minh | Việc cần làm |
|---|---|---|
| pipeline_v2/deployments/modal_qwen36_27b/app.py | Pin3.6/revision/vLLM0.19.1; một L40S; text-only; context12.288; output1.024; temperature0/thinkingFalse; max_num_seqs1; min_containers0/max_containers1/scaledown60s | Deployment3.8 mới, pin riêng, giữ cấu hình thử tương đương |
| pipeline_v2/agent_harness/modal_qwen.py | Import MODEL/revision/runtime3.6; _model_reply kiểm exact model/runtime/GPU/token count | Profile theo run, validator exact pin; không chỉ đổi endpoint |
| pipeline_v2/experiments/context_manager_v2/prompt_profiles.py | Freeze/render/token count theo transport; có source_survey/candidate_review/identity_only và các phase khác | Mọi phase dùng transport3.8 trong treatment |
| pipeline_v2/experiments/context_manager_v2/passage_review.py | Direct cites_other/unresolved có thể chốt ở candidate_review | Full migration tự bao phủ mọi đường kết luận; vẫn cần test |
| pipeline_v2/experiments/cm4_modal_runtime/worker.py | Function ID/controller transport nối raw capture, EffectJournal, InputPolicy, callback count_tokens | Bind profile3.8 xuyên suốt worker, không giữ callback3.6 sót lại |
| pipeline_v2/experiments/cm4_modal_runtime/query_replay_generation.py | Helper sinh query frozen import transport/tokenizer3.6 | Helper controller này cũng dùng profile3.8 khi thuộc experiment mới; receipt lịch sử vẫn3.6 |

Nguồn chính thức đối chiếu ngày04/12/2026:

- [Model card3.8-FP8](https://huggingface.co/Qwen/Qwen3.8-27B-FP8), [model card3.6-FP8](https://huggingface.co/Qwen/Qwen3.6-27B-FP8).
- [Config3.8](https://huggingface.co/Qwen/Qwen3.8-27B-FP8/raw/main/config.json), [config3.6](https://huggingface.co/Qwen/Qwen3.6-27B-FP8/raw/main/config.json): các kích thước text architecture chính cùng quy mô; dự kiến VRAM gần nhau khi cùng caps, chưa đo3.8 thực trên L40S.
- [Giá Modal](https://modal.com/pricing): cùng GPU có cùng đơn giá tài nguyên, không chứng minh mỗi run tốn bằng nhau.

Hãng có benchmark tổng quát tốt hơn cho3.8, chưa chứng minh COLIEE/non-thinking/JSON1.024 tốt hơn. Audit reviews/cm4_053591_semantic_20261201/CAUSE_ANALYSIS.md có lỗi identity candidate case/C để làm regression; không chứng minh phiên bản model là nguyên nhân duy nhất. Không sửa kết quả lịch sử.

## 3. Bảng chuyển toàn bộ nhiệm vụ

| Nhiệm vụ | Baseline A | Treatment B |
|---|---|---|
| Survey query case, chọn proposition/supports, grouping/revise, attribution, đóng survey | 3.6 | 3.8 |
| Viết retrieval_query trong action survey | 3.6 | 3.8 |
| Sinh lại query từ frozen source khi chạy experiment replay mới | 3.6 | 3.8 |
| source_resolution, permit_selection, defer | 3.6 | 3.8 |
| candidate_list, mở candidate case/chuyển trang/chốt search | 3.6 | 3.8 |
| candidate_review, đọc bổ sung query case / candidate case, request_identity_check, direct negative/unresolved | 3.6 | 3.8 |
| identity_only, cites_B/cites_other/unresolved | 3.6 | 3.8 |
| Tool repair/batch recovery/full-profile hiện được contract cho phép | 3.6 | 3.8 |
| Embedding/reranker | Model hiện hành | Giữ nguyên |
| Hash/offset/ref, fit, quota, prediction union và evaluator | Host | Giữ host |

Invariant: **mọi controller call mới trong treatment, kể cả helper generation và retry hợp lệ, đều có profile3.8; không có phase hoặc fallback gửi3.6**. Baseline all3.6 và rollback là run/spec riêng, không phải nhánh fallback trong treatment. Host giữ kiểm schema/state, không chuyển quyền model hoặc tự chọn nhãn pháp lý.

## 4. Những gì giữ cố định

Giữ citation_v2 và ba nhãn, prompt pháp lý, action schema, tool permissions, compact input, P10 survey→closure→retrieval/review một chiều. Không đổi corpus/chunks/index/embedding/reranker/query policy/pool50/top10passages nhằm làm3.8 trông tốt hơn.

Thử đầu giữ temperature0, thinkingFalse, rendered input cap8.500/output1.024, engine context12.288, batch/max_num_seqs1, một L40S. Model3.8 mặc định có thinking, nên phải explicit tắt trong template và xác minh output/runtime. Không áp default sampling mới của hãng vào đối chứng. Không tự tăng output cap khi length; ghi failure rồi lập experiment riêng nếu cần.

Giữ prompt semantics/schema, nhưng tokenizer/chat template model3.8 có thể khác; không đòi prompt token IDs hay rendered model input bytes giống3.6. Lưu hash/token counts riêng. Runtime version mới nếu bắt buộc phải được ghi rõ, không giả vLLM0.19.1 chắc chắn hỗ trợ3.8.

## 5. Phân công Codex và AG

| Hạng mục | Codex | AG/user |
|---|---|---|
| Production code/profile/schema compatibility | Thiết kế, triển khai, sửa local | Review/báo lỗi, không hotfix trên cloud |
| Tests và source/model/tokenizer/runtime pins | Kiểm local với provider bị chặn, chuẩn bị bundle | Xác minh runtime/GPU thực |
| Modal deployGPU/deployCPU/upload weights/artifacts | Viết code và lệnh thật, không thực thi cloud | Thực hiện theo package đã freeze |
| Smoke/benchmark/E1/E2/fresh pilot | Chuẩn bị inputs/evaluator/caps/operator | Submit once, collect same call, xuất evidence |
| Lỗi/unknown/restart | Phân tích artifact, sửa local, tạo successor | Giữ state/call IDs/grants, không resend unknown |
| Nghiệm thu | Kiểm metrics/cost và viết kết luận | Gửi raw receipts/logs/billed lifecycle/output |

Không suy từ plan ra allowance vô hạn. Exact stage/request/token/cost caps, datasets và commands phải nằm trong package sau implementation. Chỉ AG/user gọi cloud; Codex không tự inference/deploy theo phân công hiện hành.

## 6. Codex C0 — inventory và đóng baseline

Đọc lại status/handoff/git trước triển khai; checkout có nhiều thay đổi từ trước, không revert hoặc stage cả repo. Đầu ra:

1. BASELINE.json: source hashes; current model/revision/runtime image/function ID; tokenizer assets; prompt/schema/catalog; caps/sampling; P10/sourcequerycontract; corpus/embedding/reranker pins.
2. CONTROLLER_CALL_INVENTORY.json: mọi entrypoint gọi3.6, kể cả worker, local CLI, query_attribution_compare, query_replay_generation, fit/count callback, fixture/provider wrappers, native spec và evaluator metadata. Phân active new execution và legacy inspect/collect.
3. Thống kê exact imports/constants single-model, cache keys, admission validators và runtime checks cần parameterize theo run. Không thêm general router đa agent khi một profile/run đủ dùng.
4. INPUT_MANIFEST.json cho experiment: source/case/candidate hashes, refs/offsets và provenance; split discovery/holdout và loại nhãn. Không đưa gold vào prompt.

Gate: không còn active treatment path import3.6 implicit; explicit legacy compatibility giữ model lịch sử. Không thay lệnh query replay cũ.

## 7. Codex C1 — deployment và transport3.8

| File/scope dự kiến | Thay đổi |
|---|---|
| pipeline_v2/deployments/modal_qwen38_27b/app.py — mới | App/volume namespace riêng, một L40S, text-only, pins thật, same caps/sampling ban đầu |
| pipeline_v2/agent_harness/modal_qwen.py + profile module nếu cần | Select một profile trước prepare/freeze/count; _model_reply kiểm đúng admitted profile, không accept mọi model |
| pipeline_v2/experiments/cm4_modal_runtime/native.py/worker.py/validators/launch/package | Controller profile3.8 cho toàn run, actual function ID và tokenizer assets xuyên spec→worker |
| query_replay_generation.py/query_attribution_compare.py và entrypoints liên quan | Profile mới cho execution mới; old sealed receipts dùng legacy pin |
| context_manager_v2/prompt_profiles.py/live.py/cli.py và callbacks liên quan | Count/render/fit/send cùng profile, mọi phase3.8 |
| effects.py/raw_capture.py/cache_bridge.py/worker_restart.py và modules liên quan | Durable model identity/admission/cache/checkpoint/collect/accounting |

Exact file ownership chốt trước implementation. Legacy3.6 không đổi model global sang3.8 khiến receipt cũ mismatch. Không rename/replace app3.6 đang phục vụ run khác.

Pin Hugging Face commit SHA, tokenizer/template hashes và runtime image digest thật cho3.8. Chưa chọn revision3.8 trong kế hoạch. Không dùng main/latest làm pin production. Nếu runtime cũ không phù hợp, baseline3.6 đối chứng nên chạy cùng runtime mới khi khả thi; nếu không, báo experiment so model+runtime và không quy mọi thay đổi tốc độ cho model.

Import modules không tự download/lookup Modal/inference. Không có credential trong manifest/report/commit.

## 8. Codex C2 — token fit, cache, receipts, restart và quota

### 8.1 Tokenizer

Không dùng cache/tokenizers/qwen36_27b_fp8 cho3.8 theo suy đoán vocab size. Bundle pin tokenizer/template3.8; mọi fit/count callback chọn từ profile run trước freeze. Engine context12.288 không có nghĩa được gửi input vượt8.500.

Matched packet phải fit cả hai profile. Nếu không fit, ghi excluded/oversized trước inference, không cắt riêng một arm hoặc bỏ attribution. Integrated run được re-fit theo tokenizer của run với cùng tool policy và evidence obligations; ghi read/packing khác nhau vì tokenizer.

### 8.2 Durable identity

Admission/request/cache identity bao gồm model repo+revision, tokenizer/template hash, runtime/image, deployment/function ID, sampling/thinking/decoder policy, prompt/schema hash/caps, run/case/need/candidate và call ID khi có. Role/phase vẫn lưu để phân tích chi phí, không dùng chọn model. Model khác không được cross-cache dù cùng prompt.

Raw capture giữ identity trước submission. Reply3.6 trong treatment3.8 bị reject; exact runtime/GPU/input token/finish_reason checks giữ nghiêm. Invalid/truncated JSON không dispatch hoặc commit. Final semantic correctness vẫn do đánh giá evidence, không suy từ protocol PASS.

### 8.3 Recovery và allowance

Checkpoint pin một controller profile duy nhất. Pendingcall3.8 được collect bằng đúng call ID và pin3.8; không đổi endpoint/model do timeout/provider unavailable. Poll same call, không thêm fixed host deadline. Returned-before-checkpoint và preemption phải restore không double-charge/double-commit.

Run mới có allowance hữu hạn riêng; không copy full quota cũ thành allowance mới cho checkpoint paid. Không reset grants, paid prefix/helper/cache usage hoặc unknown reservations. Tổng controller budget gồm mọi phase và helper controller generation trong stage đó; baseline/treatment/canary có quotas tách và có tổng experiment cap.

## 9. Codex C3 — kiểm local và review

Dùng .venv/Scripts/python.exe. Với implementation đáng kể, giao implementer phạm vi code và tester/tester_advanced kiểm độc lập theo AGENTS; không trùng file ownership. Local tests chặn provider/network cần thiết, fixture không phải GPU evidence.

| Nhóm | Tình huống | Kết quả |
|---|---|---|
| All phases | Survey, query, permits, candidates, review, identity, full/repair hợp lệ | Treatment luôn3.8; baseline luôn3.6 |
| Query helper | Regeneration/attribution comparison mới và legacy inspect | New profile đúng; không rewrite origin cũ |
| Config mismatch | Sai repo/revision/runtime/GPU/tokenizer/function ID | Reject, không fallback3.6 |
| Token boundaries | 8.500/8.501 input; length/invalid/multiline/quotes/Unicode | Count tokenizer đúng; không commit incomplete |
| Cache | Same prompt different model/template | Không cross-hit; compatible reuse0charge |
| Recovery | Pending/unknown/returnedraw/preemption | Same-call restore và đúng model, không resend/doublecharge |
| Quota | Calls mọi phase/helper, failed/unknown/reservations | Không vượt tổng quota hoặc reset prefix |
| Legacy | Sealed3.6 collect/replay inspect | Giữ pins và không cấp quyền execute3.8 trên oldrun |
| Integration | Actual Engine source→closure→review→identity→finish | P10/source/ref/finalize-once và toàn bộ profile3.8 đúng |

Gate: focused tests/negative tests PASS, actual Engine path local PASS, review không còn lỗi nghiêm trọng xác nhận; skips/Linux-only ghi rõ chờ AG. Không gọi local PASS là quality hoặc GPUready.

## 10. Codex C4 — package và lệnh bàn giao thật

Tạo review namespace riêng sau implementation, đề xuất pipeline_v2/reviews/cm4_qwen38_controller_<date>/. Gói cần:

- REPORT.md, VALIDATION.json, BASELINE.json, MODEL_PROFILES.json, CONTROLLER_CALL_INVENTORY.json, EXPERIMENT.json, INPUT_MANIFEST.json, COST_BUDGET.json.
- Bundle immutable/SHA/source closure/tokenizer asset inventory/upload-reuse allowlist; model/runtime pins, một controller target/run.
- AG_RUN.md có lệnh thật từ repo root: inspect→remote preflight→deployGPU→smoke→freeze actual targets→deployCPU/upload→submit once→samecall collect→evaluate/export.
- READY.json phân LOCAL_READY, REMOTE_PREFLIGHT_REQUIRED, GPU_SMOKE_REQUIRED, EXPERIMENT_READY; không có READY giả trước triển khai.
- Account/profile/environment thật, app names/functions/CPUworker IDs sau deploy, new RUN IDs, exact allowance/request/token/coststop và stage dependency.
- Dry-run kiểm argv/manifest không claim/provider. Collect giữ hoạt động theo sealed artifact rules ngay khi worktree drift.

Chưa có CLI/bundle mới thì chưa đưa lệnh chạy giả. Nếu cần IDs sau deploy: AG export actual IDs, Codex/operator đã kiểm seal execution successor trước submit; không sửa bundle seal inplace. Không giao AG tự thay JSON/pins hoặc chọn dataset/caps tùy ý.

## 11. AG G0/G1 — preflight, deploy và smoke

G0: kiểm package hash/account/environment/allowance, active run3.6 không bị replace, GPU/storage/weights/runtime pins. Mismatch thì BLOCKED kèm evidence, không tự nới guard.

G1:

1. Deploy app3.8 riêng, cache namespace/model revision rõ; giữ app3.6 để collect baseline/oldrun. Sau rollout không duy trì hai app warm nếu không có workload, nhưng không tắt app đang dùng.
2. Load pinned weights trên một L40S; verify actual runtime/image/tokenizer/caps/thinkingFalse và structured decoder thực.
3. Smoke actual schema của survey/query nhiều từ/group/closure, candidate actions, ba nhãn identity và direct negative/unresolved. Test Unicode/quotes/newline theo action thật; canary số lượng hữu hạn từ manifest, không rerun tới khi đủ nhãn mong muốn.
4. Thu peak allocated/reserved/free VRAM, startup/download/compile, prompt/decode latency, input/output tokens, finish_reason, JSON validity và task/call/function IDs. Smoke protocol PASS không chứng minh nhãn đúng.
5. OOM/incompatibility/quota: giữ receipts, dừng stage; không tự đổi GPU/INT4/BF16/context/runtime/thinking. Codex sửa local và chuẩn bị successor nếu cần.
6. Export actual targets; seal execution mới trước deployCPU/upload/submit. Recheck pins trước-sau claim theo operator.

AG là actor deploy/inference; không tự sửa production. Chưa có approval/runtime allowance cụ thể thì dừng ở gate tương ứng, không suy từ plan ra quyền trả phí không giới hạn.

## 12. AG E1 — matched packets cho toàn bộ nhiệm vụ

Mục tiêu: đo tác động thay model trên cùng input trước khi so full agent trajectories. Codex freeze paired packets cho survey/source selection+query/grouping, permit/candidate actions, candidate_review và identity_only. Không chỉ test identity như đề xuất cũ.

Nhánh A dùng3.6, nhánh B dùng3.8, cùng evidence/instructions/schema/sampling/caps. Tokenizer/template riêng theo model; lưu rendered hashes/counts. Source gốc có hash/offset, query case attribution trước/sau quote và candidate case self-identity/matching passage/surrounding attribution khi phù hợp. Không tự nghĩ ra án hoặc tái tạo packet rồi gọi byte-exact original.

Mỗi arm một generation/packet lần đầu; không best-of/cherry-pick. Terminal retry chỉ theo cap đã seal; unknown collect same call. Packet không fit cả hai bị loại trước execution và báo lý do, không loại vì đáp án sai.

Đánh giá theo nhiệm vụ: survey có bỏ sót/nhầm source target không, grouping có gộp sai authority không, query giữ conditions/exceptions/nested target không; identity confusion/FP/FN/unresolved. Nếu survey packet có nhiều đáp án hợp lệ, dùng rubric/source-grounded adjudication thay so exact JSON với3.6.

Golden case IDs không tự là nhãn chuẩn từng source need. Phân semantic labels kiểm độc lập, model_silver và goldCOLIEE; discovery030760/094029/038147/034951/076206 không là holdout. Không đưa nhãn reference vào model input.

Báo all frozen paired inputs làm denominator: valid-correct, semantic-wrong, unresolved, invalid/truncated/failed/unknown. Non-success không được loại để làm accuracy đẹp. Unknown có thể đảo kết luận thì INCONCLUSIVE, trừ khi worst-case bounds chứng minh gate vẫn thỏa. Không coi80correct/20wrong→80correct/20invalid là cải thiện.

## 13. AG E2 — full-controller integrated pilot

Hai arms cùng code/config đã freeze, chỉ đổi controller profile3.6→3.8 (và runtime nếu thật sự bắt buộc, phải khai rõ confound). Cùng danh sách query case/corpus/index/querypolicy/caps/toolpolicy và tổng budget mỗi arm.

**E2 phải bắt đầu trước survey**, không nhập frozen survey3.6 để tuyên bố đã kiểm full migration. All3.8 được survey/viết query/group/select candidates/review/finalize từ đầu; trajectories/sourcechoices/shortlists có thể khác, đó là tác động migration cần đo. Không nhập old final decisions. Shared cache helpers chỉ reuse khi exact compatible; controller cache phân model.

Có thể thêm một stage frozen-survey review replay để chẩn đoán riêng identity; stage này optional có quota riêng và không thay E2 end-to-end. Không tự mở batchscale hoặc đổi limits vì pilot khó.

E2 báo case-level microP/R/F1 với tất cả unique gold pairs của query set, không chỉ các candidate case đã mở; loss boundaries survey→retrieval channels/fusion/pool→rerank/top10→opened→final. Báo query/source coverage, pending/unread/partial, final decisions theo phase và controller model inventory. Khác sourcechoices nghĩa là không dùng matched shortlist claim để quy lỗi riêng identity.

Codex freeze dataset/số case/allowance trước chạy; cần case độc lập ngoài discovery nếu muốn tuyên bố tổng quát. Thiếu dữ liệu/budget thì ghi pilot engineering-only, không bù bằng nhãn model rồi gọi gold.

## 14. AG thu chi phí, Codex kiểm

Mỗi stage/arm báo calls attempted/admitted/submitted/success/failed/unknown/cachehit theo controller/helpers, input/output/reasoning tokens nếu có, reservations/retries và paid-prefix/reused history tách khỏi delta mới.

Đo cold/warm, startup/download/compile, prompt/decode, mean/p50/p95 khi đủ mẫu, host compile/wait, GPU billed seconds/allocated idle và CPU/RAM/storage/egress. Không cộng startup_seconds lặp từ replies của cùng container nhiều lần. Đơn giá ghi theo ngày/invoice/telemetry, unknown costs để unknown.

Cùng L40S chỉ đảm bảo cùng đơn giá GPU, không đảm bảo cùng tốc độ/output/requestcount/costrun. Hai nhánh A/B và smoke cộng cả hai models là phí experiment; deployment full3.8 sau adoption chỉ dùng một model cho controller. Không duy trì hai model warm luân phiên trong production, không có role-switch overhead như thiết kế split cũ. Baseline đối chứng có thể chạy tuần tự; active paidruns khác giữ nguyên.

Giữ scaledown/resources cố định ở phép so model đầu. Scheduler/scaledown/concurrency optimization là experiment khác; không thay nhiều biến rồi quy saving cho3.8.

## 15. Nghiệm thu và adoption

| Gate | Evidence | Hành động |
|---|---|---|
| PLAN_ONLY | Kế hoạch này | Chưa có runtime hoặc execution mới |
| LOCAL_READY | C0–C4/tests/review/package/commands | Giao AG theo scope/allowance thật |
| GPU_READY | G0/G1 load/caps/schema/VRAM/receipts | Chạy E1 |
| E1_REPORTED | Có unknown/non-success explicit | Báo chưa đầy đủ, không qualityPASS |
| E1_COMPLETE | Terminal hoặc worst-case bounds đủ, metrics mỗi nhiệm vụ | Tiếp E2 theo frozen stage gate |
| E2_COMPLETE | Full-controller paired runs, final/partial, loss+cost | Main ACCEPT/REJECT/INCONCLUSIVE |
| MIGRATION_ACCEPTED | Evidence đạt tiêu chí, production profile3.8 mới | Áp all3.8 cho run mới |

Ngưỡng đề xuất để freeze trước execution:

1. Không controller3.6 call mới trong treatment; không provenance mismatch/silent fallback/double-charge/commit. Legacy reads không bị tính thành calls mới.
2. E1: valid-correct/total không giảm theo từng nhóm nhiệm vụ có nhãn hợp lệ; invalid/truncation/failed không tăng; báo errors/unresolved riêng. Semantic wrong→execution failure không được nhận là gain. Thiếu reference semantic thì không đánh dấu qualityPASS nhóm đó.
3. E2: microF1/precision/recall không giảm trên pilot được chọn trước; protocol failure không tăng và partial/unread không được dùng giảm denominator. Cần ít nhất một cải thiện chất lượng đo được để gọi qualityupgrade; hòa chỉ cho thấy parity trên mẫu, chưa chứng minh tốt hơn.
4. Full-run cost và warm end-to-end latency mục tiêu không quá1,20 lần baseline. Báo thêm per-phase costs và GPU billed total để thấy tăng ở survey/query. Đây là ngưỡng đề xuất, không claim thực đo.
5. Unknown/partial có thể đảo so sánh hoặc thiếu gold/case độc lập: INCONCLUSIVE. Nhóm case nhỏ không chứng minh non-inferiority tổng quát; báo paired results theo case và uncertainty.
6. Nếu quality tăng nhưng vượt ngưỡng cost, Codex trình tradeoff có số liệu để user quyết định adoption. AG không tự đổi caps hoặc mở budget.

Không thêm gate xin lại xác nhận cho các bước đã được authorized khi triển khai sau; gates trên là evidence/allowance gates, không phải vòng xác nhận mặc định.

## 16. Rollback và prompt giao AG

Rollback: tạo run/spec mới all3.6; giữ ledger/receipts3.8 đã có. Không đổi model giữa run hoặc pendingcall; không reset cache/grants/quota, không resubmit unknown. Run cũ3.6 tiếp tục exactpins cũ, không restore checkpoint đó bằng model3.8 rồi coi là same-run recovery.

Mẫu giao AG sau khi Codex implementation/package hoàn tất:

> Đọc REPORT/READY/AG_RUN và hashes/allowances của gói full-controller3.8. Kiểm preflight đúng account/environment; giữ active3.6runs và oldpins. Deploy app3.8 riêng, chạy canary hữu hạn, export GPU/runtime/model/tokenizer/schema/VRAM/callIDs và actual targets. Seal execution theo operator trước CPUdeploy/upload. Chạy E1 mọi nhóm nhiệm vụ rồi E2 fullagent từ trước survey; A all3.6, B all3.8, không split-role/judge/fallback. Submitonce, collectsamecall, báo mọi failure/retry/unknown và cost của smoke/cả hai arms. Không sửa production/model/runtime/prompt/caps/corpus/retrieval hoặc tự tăng quota. Blocker thì giữ checkpoint và trả evidence để Codex sửa local. Trả terminal/partial state, raw outputs/receipts/manifests, loss boundaries, lifecycle/billedtime và checklist phần chưa chạy; không gọi schemaPASS là migration qualityPASS.

Codex phải thay mẫu bằng exact commands/bundle/IDs/allowances thật trước AG execution; tài liệu không có lệnh deploy giả khi code chưa tồn tại.

## 17. Checklist trạng thái

- [x] User chốt full-controller3.8, thay đề xuất split-role trước.
- [x] Kế hoạch bao phủ toàn bộ vai trò3.6, helper query mới, tokenizer/receipt/recovery/quota.
- [x] Phân Codex code/local/package và AG deploy/execute/collect.
- [x] E1 mọi nhóm nhiệm vụ; E2 từ trước survey, cost và rollback ghi rõ.
- [ ] Codex C0 inventory/frozen baseline.
- [x] Codex C1–C2 code/profile/tokenizer/local compatibility đã triển khai qua configured path; actual GPU/runtime compatibility chờ G1.
- [x] Codex C3 tests local81PASS và Main kiểm source cuối; independent final review chưa hoàn tất vì subagent usage limit, không tuyên bố full independent signoff.
- [ ] Codex C4 immutable bundle/commands/allowances/LOCAL_READY.
- [ ] AG G0/G1 actual deploy/smoke/targets.
- [ ] AG E1, E2 và Codex metrics/cost acceptance.
- [ ] Adoption production3.8 cho run mới hoặc rollback/inconclusive.

Lượt cập nhật này chỉ sửa kế hoạch và liên kết điều hướng; không sửa code/runtime, tạo execution package, deploy/inference hoặc mutate old owner/grant/cache.
