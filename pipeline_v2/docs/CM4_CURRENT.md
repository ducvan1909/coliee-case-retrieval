> **Hiện hành sau run AG — 10/12/2026:** campaign fresh dừng sau 3 requests/3 actions của `024310.txt` do lỗi nested fetched spans trong `survey_progress.diagnostic`. Giữ parent/pins/receipts; không fresh lại. Bản sửa và campaign con giữ lịch sử ở [bàn giao span recovery](CM4_AG_SPAN_RECOVERY.md). Kiểm readiness/import proof cuối trước execute; các lệnh fresh và trạng thái READY bên dưới là trước lần dừng này.

> **Cập nhật nền tảng — 10/12/2026 (Local OpenRouter + gộp sạch vào core):**
> Sau sự cố phần cứng ổ `G:`, repo đã được dựng lại tại `E:\Git\coliee-case-retrieval` (commit `3a686c4` + bản vá standalone `plan.py`) theo kiến trúc **local runner (`cm4_local_runtime`) + OpenRouter/Chutes (`qwen/qwen3.8-27b`) + Qdrant `v1.20.0` local trên ổ `C:` + Modal helpers (`embedding`/`reranker`)**. Toàn bộ 8 lớp hardening (`paragraph_context_v1`, `query_grounding`, `survey_completion`/`survey_progress`, `generation_recovery` gồm survey + review + `RepeatedContextRequest`, `action_contract`, `grammar_compat`, atomic `cm_context` + sticky `read_source_context`, và `windows_io` + Qdrant `Connection: close`) đã được gộp thẳng vào core, loại bỏ chuỗi wrapper chồng lớp `*_continuation.py` / `*_successor.py`.
> - **Trạng thái kiểm chứng**: 12/12 bộ test offline PASS (105/105 tests); `smoke_chutes --live` PASS 3/3 HTTP 200 (`reasoning_tokens: 0`, \$0.00029); Qdrant `coliee_m3_full_ef2f4d6950a5b9fd` đủ `415,693` điểm; `m3_full` (`lexical.sqlite3` khớp SHA-256 `6ad1f818...`) + `m3_sparse` (`31,961,166` postings) + 7,708 vụ án + tokenizer Qwen 3.8 đã khôi phục đủ (0 embedding calls).
> - **Campaign hiện hành**: `cache/cm4-fresh-10cases` (`full_case_v1`, entry `openrouter-local-full-case-recovery.json`, 10/10 query case `READY` với `0` provider/Modal calls). Xem chi tiết đầy đủ ở [CODEX_HANDOFF.md](../../CODEX_HANDOFF.md) và lệnh vận hành ở [CM4_AG_RUNBOOK.md](CM4_AG_RUNBOOK.md). Các mục từ 05/12/2026 trở về trước bên dưới là lịch sử cloud-only trước khi chuyển sang local runtime.

> Điểm vào bàn giao Git 05/12/2026: [checkpoint mới](RETRIEVAL_HANDOFF_20261114.md#checkpoint-ban-giao-git-05122026). Successor recovery đã có saved call; kiểm/collect theo checkpoint trước, không submit lại theo ghi chú chuẩn bị bên dưới. Lượt push không kiểm live.

> Cập nhật 03/12/2026: T1 retry đã qua relocation, dừng vì giữ pin provider tài khoản cũ. [REPORT hiện hành](../reviews/cm4_provider_pins_20261203/REPORT.md) chứa bản sửa, bằng chứng hai checkpoint thực và lệnh successor mới. Giữ nguyên owner/grants/admission cũ; T1 còn 45 embedding requests / 522.669 input tokens sau reservation 1 / 51. Không dùng lại campaign `71f970…` hoặc `85841b…` để áp code mới. Codex chưa deploy/inference; T3 chưa chạy.

## Thuật ngữ vai trò — 05/12/2026

Từ nay dùng **query case** và **candidate case** trong toàn pipeline và mọi trao đổi. [Quy ước](CASE_TERMINOLOGY.md) phân biệt tên vai trò, chuỗi tìm kiếm và các khóa protocol giữ cho tương thích lịch sử. Prompt/hướng dẫn tool và tài liệu thiết kế hiện hành dùng tên mới; nguồn án và artifact đã seal giữ nguyên.

## G1 Qwen3.8 sau deploy — 05/12/2026

AG đã deploy controller3.8/reranker/CPU trên ducvan122006/main; Codex đối chiếu4IDs bằng read-only RPC, binding snapshot mới vẫn không cấp quyền case inference. Owners missing do lazy Dict, G1 explicit-create-if-missing rồi once/per-effect fences, không reset. [REPORT](../reviews/cm4_qwen38_g1_20261205/REPORT.md) / [lệnh AG](../reviews/cm4_qwen38_g1_20261205/AG_RUN.md): G1 cap1runtimeinspect+12generate,35761input/12288output,0retry/0case/0E1E2;34localtests và12CPUdecodercompilePASS, dry-run0RPC. Chưa gọi GPU/model trong lượt Codex; chưaGPU_READY/qualityPASS. Không redeploy hoặc dùng lệnh bootstrap/replay cũ để áp gói G1.

## Cấu hình mới ducvan122006 / Qwen3.8 — 04/12/2026

Theo yêu cầu mới, `.env` local và `current.json` đã chuyển sang SDK profile/workspace `ducvan122006/main`, all-controller Qwen3.8-27B-FP8 cho configured run mới; exact commit/tokenizer/template pin riêng, model/helper receipt checks giữ nghiêm. Function IDs default để null, bắt buộc actual deployment receipts. Embedding/reranker semantics/corpus giữ; không retarget old grants/checkpoints trên vanmmm400. [REPORT](../reviews/cm4_qwen38_controller_20261204/REPORT.md), [bootstrap AG](../reviews/cm4_qwen38_controller_20261204/AG_DEPLOY.md). **81 test local PASS; hai actual worker prepares và SDK recipes0RPC PASS. Chưa deploy/inference/GPU smoke, chưa E1/E2/quality adoption.** Có immutable code/tokenizer overlay + snapshot và lệnh AG bootstrap deploy-only; chưa có inference execution/EXPERIMENT_READY. Các mục PLAN_ONLY/default3.6 bên dưới là lịch sử trước lượt này.

## Cấu hình fresh tập trung — 04/12/2026, local only

[REPORT triển khai](../reviews/config_env_implementation_20261204/REPORT.md), [configuration guide](../configuration/README.md). Luồng `cm4-configured-fresh-v1` có target/model/policy/resources seal riêng, worker/Engine kiểm local với baseline và target giả thứ hai,0provider. Đây chưa là gói vận hành mới; user yêu cầu chưa bàn giao AG. Historical paid/retry packages và model3.8 plan bên dưới giữ trạng thái riêng.


# CM4 — điểm vào hiện hành

**Kế hoạch model mới 04/12/2026 — user chốt full migration:** [chuyển toàn bộ controller sang Qwen3.8-27B-FP8](plan/CM4_QWEN38_IDENTITY_ROLE_MIGRATION_20261204.md). Bỏ split-role3.6/3.8; mọi nhiệm vụ controller mới dùng3.8, embedding/reranker giữ. Codex code/local/package, AG deploy/smoke/đối chứng fullagent. PLAN_ONLY; chưa đổi runtime/lệnh query-replay hiện hành.

**Replay hiện hành theo user04/12/2026:** giữ21sourcechoices từ originalsurveycheckpoint358, chỉregeneratequeryrồiretrieval/reviewP10. [REPORT/lệnh](../reviews/cm4_query_replay_20261204/REPORT.md), source receipts nguyênbản+explicitreplayimportevent, nooldcache/reviewdecisionimport. Scope29historical+21generation+1059review trongcontroller1109; helpersnew46/24. Thaylệnhfreshv6trướcbằngreplaynày; xem READY trước AGchạy. ChưaCodexdeploy/inference/qualitymới.

**04/12/2026 — decoder + P10 đã triển khai:** freshv6/source-bound-v5/policyv3, một chiều survey→closure→retrieval/review. Bỏ schema pattern khiến21query thành1ký tự; CPU XGrammar0.1.33 kiểm actualaction nhiều từ/quotes/Unicode/newline. Query nonblank/448tokens vẫn dohost kiểm. Không mở lại survey hoặc sửa source sauclosure; giữ evidence/recovery/partial. [REPORT và gói mới](../reviews/cm4_decoder_p10_20261204/REPORT.md) có finalgates/READY trước AGchạy. Runrecoveryv5 đãterminalpartial513requests/F1fileID0.20, không dùng lại để ápruntime mới. Các đoạn P10chỉkếhoạch phía dưới là lịch sử.

**Incident04/12/2026:** token448campaign đã chạy: stage1 complete, freshstage2 host-failed `KeyError('reason')`, chưa đánh giá finalsemantic. Sharedschema ownership đã sửa; [paid recovery](../reviews/cm4_v5_catalog_recovery_20261204/REPORT.md) dùng exactcheckpoint358/117events/29controller/21approved/21cache, còn1080/15/3 và giữowner/grant. Không khởi chạy lại campaign cũ. P10 bên dưới vẫn chỉkếhoạch. READY/validation ghi gate cuối trước AGdeploy/inference.

**Quyết định mới 04/12/2026 — chỉ kế hoạch:** user chốt pipeline một chiều và bỏ `resume_source_survey`. [P10](plan/CM4_CONSOLIDATION_20261203.md#p10--pipeline-một-chiều-bỏ-resume_source_survey-chốt-04122026-chưa-triển-khai) giữ sửa/group nguồn trước closure, sau đó chỉ retrieval/review → kết thúc; giữ đọc evidence, recovery và compatibility run cũ. Chưa sửa runtime/package hoặc deploy/inference cho P10; fresh v5 vẫn còn tool cho tới khi triển khai. Quyết định này thay yêu cầu quay lại survey cho luồng mới, không sửa contract gói đã seal.

**Mốc mới sau audit prompt — 04/12/2026:** query cap bằng source448 rendered tokens, bỏ240ký tự; permit resume/partial và nested quotation đã sửa. Contract source-bound-v4, policyv2, freshv5. Context bổ sung giữ; diagnostic các biến thể không phải đối chứng tách tác động. [REPORT/gói AG mới](../reviews/cm4_query_token_budget_20261204/REPORT.md). Codex chưa deploy/inference. Các gói v4/đối chứng bên dưới là trạng thái trước chỉnh này.

**Hiện hành sau triển khai P8 — 04/12/2026:** attribution + retrieval_query và compact input đã nối thành fresh v4. [REPORT và lệnh AG](../reviews/cm4_attribution_query_20261204/REPORT.md), [gói/seals](../reviews/cm4_attribution_query_20261204/READY.json). Bộ cuối 177 tests: 176 PASS, 1 skip. Chưa deploy/inference bản mới hoặc xác nhận tăng chất lượng.

Campaign mới chạy bốn-arm fixed-input comparison (4 query-generation calls có tính phí riêng) → đánh giá từng tầng → fresh survey/retrieval/review toàn luồng → final evaluation. Model/corpus/limits50/10 giữ. Dùng RUN/grant namespace mới, không gửi lại hay reset campaign f888… cũ. Các mục P9/chưa triển khai attribution bên dưới là trạng thái trước yêu cầu triển khai nốt.

**04/12/2026: compact input P9 đã triển khai và kiểm local; chưa deploy/inference.** [REPORT](../reviews/cm4_input_compaction_20261204/REPORT.md). Fresh factory dùng runtime v3/catalog v2: short refs, metadata theo phase, shared tool definitions, final preview retention và identity instruction dedup. Giữ raw evidence, pending/coverage/uncertainty và schema quyết định; không thêm lượt model/output field. Dual reason+source và top10 passages giữ.

Bộ chính 80 tests: 78 PASS, 2 skip; thêm 4 relocation tests PASS. 12 captured prompts: 49.829 → 36.499 tokens (-26,8%) với pinned tokenizer; chưa quality/latency/cost benchmark một run mới. Chưa có package hay authorization mới. Không dùng campaign cũ để áp code mới/reset grants; hai old sealed packages vẫn inspect để collect được. Saved audit T3 của campaign f888… đã ghi 466 controller requests; thông tin READY/chưa T3 dưới đây là lịch sử trước run. Các kế hoạch query/attribution bên dưới chưa triển khai trong P9.

## Lịch sử và kế hoạch riêng trước P9

Kế hoạch mới 04/12/2026: [attribution trong source query + retrieval_query thay reason](plan/CM4_SOURCE_ATTRIBUTION_RETRIEVAL_QUERY_20261204.md). Đổi cả field và prompt của survey search_needed trong cùng action/call; chưa triển khai. Profile/campaign bên dưới vẫn là contract reason+source đã chuẩn bị, không tự áp query mới vào sealed run.

Gói pin-retry mới **READY_FOR_AG_PREFLIGHT**: [56 final local tests PASS và exact package proof](../reviews/cm4_provider_pins_20261203/REPORT.md). Lệnh hiện hành ở [runbook](CM4_AG_RUNBOOK.md); T1/T3 cùng bundle `8379ee69a56742d336c30b26`.

Cập nhật03/12/2026. Fresh hợp nhất đã hoàn tất phần code/localgates; xem [kế hoạch/status](plan/CM4_CONSOLIDATION_20261203.md), [kết quả cuối và lệnh bàn giao](../reviews/cm4_completion_20261203/REPORT.md).

Một campaign chạy **T1matchedretrieval → đánh giá từng tầng → T3freshnative → đánh giá final**. [Runbook AG](CM4_AG_RUNBOOK.md) có một lệnh cho gói đãseal. Codex chưa chạy inference/deploy; quality metrics mới chỉ có sau AG.

Fresh profile `cm4-consolidated-runtime-v2`: acceptedreason+lockedsource, rerank bằngsource, top10passages→gomcase. Survey mechanical_need_observe/multi_span/sentence, group3/windows2, model_controlled. Embedding46/522.720inputtokens; reranker24/149.684.224reservedtokens; controller1109/caps8500/1024 giữ.

Oldfresh factories, nativevalidator và directworker chặn legacyv1. Canonicalruntime đã tách primitives;41oldsourcefiles archiveexact rồi xoá. Historical reports/paidbundles còn nguyên; old execution dùng exactsealedruntime, explicitrestore không tự cấp quyềnrun.

T1 giữ survey gốc053591; T3 survey mới nên không dùng so sánh trực tiếp để quy chất lượng riêng cho dual. Five-pairduplicateaudit đã xong, không đổi gold/ID/runtime. Các bản status trước là lịch sử audit tại thời điểm đó.

Paid continuation/SDKrepair trước đây: [AG_QUICK](../reviews/cm4_attempt_identity_20261202/AG_QUICK.md) chỉ cho sealedexecution/spec/baselinecũ; không dùng làm fresh command, không hotpatch profilemới. Remote owner/callstate chưa refresh trong lượt localcompletion; lệnh AG phải qua read-onlypreflight vàoncefences.

