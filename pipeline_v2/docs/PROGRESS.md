# Tiến độ pipeline_v2 ngày 12/11/2026

## Dừng AG vì nested survey spans; sửa và chuẩn bị continuation — 10/12/2026

`cache/cm4-fresh-10cases` dừng tại `024310.txt` sau 3 controller requests/3 actions đã hoàn tất (16442 input/829 output/0 reasoning, $0.001595278, 0 retries/unknown/helpers), chín case chưa inference. Lỗi diagnostic đọc sai list-of-spans đã được sửa; fetched coverage vẫn tách assessed coverage và lọc query case/source hash. Campaign con dùng header/code pins mới, import nguyên lịch sử/manifests/raw responses giữ provenance và chi phí, không sửa source snapshot/pins. Xem [bàn giao AG span recovery](CM4_AG_SPAN_RECOVERY.md); kiểm proof/readiness cuối trước chạy, không dùng lại lệnh fresh cha.

## Phục hồi sau sự cố ổ `G:`, gộp sạch vào core & campaign 10 query case `READY` — 10/12/2026

- **Tái thiết repo tại `E:\Git\coliee-case-retrieval`**: khôi phục toàn bộ thay đổi sau `aa23436` (06–10/12/2026) và gộp trực tiếp 8 lớp hardening vào `context_manager_v2`, `cm4_modal_runtime`, và `cm4_local_runtime` (commit `3a686c4`, đã push `origin/main`, cùng bản vá standalone trong `plan.py`), bỏ hoàn toàn chuỗi wrapper `*_continuation.py` / `*_successor.py`.
- **Khôi phục dữ liệu & hạ tầng local (0 embedding calls)**:
  - Docker Qdrant `v1.20.0` (`coliee-pipeline-v2-qdrant`, named volume `coliee-pipeline-v2-qdrant-storage` trên ổ `C:`, `http://127.0.0.1:6333`): khôi phục từ Modal snapshot, `verify_snapshot_database` PASS với `415,693` điểm.
  - Khôi phục đủ 7,708 query/candidate cases (`data/task1_train_files_2026/cases/`), `m0`/`m1`/`m2`/`m3_opt_v2*`/`m3_pilot*`, `m3_full_train_20261108_v1/lexical.sqlite3` (khớp bit-for-bit SHA-256 `6ad1f818...` với `seal.json`), build lại `m3_sparse_20261110_v1` (`31,961,166` postings, `SparseSession` PASS), tải & xác minh tokenizer Qwen 3.8.
  - Xác thực `.env` + 2 Modal helpers (`fu-dkUOzKaSt7R5DcfeEgV9Uz`, `fu-26OCERK87Az709kFkkOidW`) vào `cache/HELPER_BINDINGS.json`.
- **Kiểm thử & readiness**:
  - 12/12 bộ test offline PASS (105/105 tests, gồm `test_merged_hardening`, `test_merged_local_runtime`, `test_local_unlimited`, `test_paragraph_context_configured`).
  - `smoke_chutes --live` (`cache/smoke-chutes-20261210/SUMMARY.json`) PASS 3/3 HTTP 200 (`reasoning_tokens: 0`, tổng \$0.00029).
  - `campaign prepare --check-qdrant` PASS 10/10 query case tại `cache/cm4-fresh-10cases/` (`READY.json`, `full_case_v1`, `0` provider/Modal calls). Xem [CODEX_HANDOFF.md](../../CODEX_HANDOFF.md) và [CM4_AG_RUNBOOK.md](CM4_AG_RUNBOOK.md).

## Gói reranker8B đối chứng cùngretrieval — 06/12/2026

[REPORT](../reviews/cm4_reranker_compare_8b_20261206/REPORT.md)/[AG_RUN](../reviews/cm4_reranker_compare_8b_20261206/AG_RUN.md)/[AG_PROMPT](../reviews/cm4_reranker_compare_8b_20261206/AG_PROMPT.md): exact22requests/1643passages053591,top10giữ,reuse0.6B/4Bsavedreceipts/344labels;sourcepinsriêngkhôngsửaseal4B. New8Bmodule/app/campaign,revision77d193c...,BF16batch1L4,1inspect+22score,0retry. AGdeploymodulemode/chạy,OOMhoặcmismatchdừng;CodexchưagọiGPU/deploy,chưaquality8B. Threewayevaluatorvàpendingblindreview/reasons,khôngauto-promoteproductionhoặcsuyCOLIEEF1. XemREADY/VALIDATIONcuối.

## Gói replay reranker 4B — 06/12/2026

[REPORT](../reviews/cm4_reranker_compare_20261206/REPORT.md), [AG_RUN](../reviews/cm4_reranker_compare_20261206/AG_RUN.md) và [AG_PROMPT](../reviews/cm4_reranker_compare_20261206/AG_PROMPT.md): isolated comparison trên exact22request/1643passages của paired fresh053591. Giữ pool50/top10,provenance và baseline0.6Bsavedscores; hai parity trước22scoring4B,1tokenizerinspect riêng,tổng25calls/0retry. Codex chuẩn bị local,khôi phụcpreparedblobs read-only/0model; AG deploy app riêng và chạy. Canonicalcampaignfence local,collectonlysamecall,khôngclear/retry/migrateproduction. READY/VALIDATION ghi kiểmcuối; chưaremoteGPU hoặcquality4B. Evaluator tách goldcoverage và nhãnrelevanceblind,unknown giữmẫusố; khôngclaimCOLIEEF1 từshortlistpilot.

## Gói AG fresh từ survey, context policy mới — 05/12/2026

[REPORT](../reviews/cm4_paired_fresh_053591_20261205/REPORT.md) / [AG_RUN](../reviews/cm4_paired_fresh_053591_20261205/AG_RUN.md): một query case053591, run mới `cpu-qwen38-053591-paired-20261205-01`, configuredv3/paired_source_v1+writer_source_v1. Local44tests PASS, independent14tests+checkpoint/stop probes và frozen wrapper hashes PASS; actual runtime→isolated worker prepare5.462input/0provider; READY258pins, manifest7f705375360e7e5683b6ff7cba1748832bb260c4f0df9826281cef2349dcc8ae. CPU-only deploy bởi AG, upload~36MB +launch và reuse verified12.43GBarchive; fresh state, caps1109/46/24, pool50/top10passages giữ. Submit tách collect, quick trace và full call/app logs; stop exact authenticated call/children có proof, giữ owner/grants/unknowncost. Runtimewarn, không auto candidate transition/phần5. Codex chưa deploy/inference; remote owner/namespace được recheck trước execute, không suy historical release receipt là live owner idle.

## Giữ context nguồn và xử lý cảnh báo — 05/12/2026

Triển khai local phần **1, 2, 3, 4, 6**; phần **5 không triển khai**. Fresh configured spec v3 bật `paired_source_v1`, giữ context đã nhận của query case và candidate case cùng opening, cho đọc lại evidence lịch sử đang vắng mặt, thêm context survey cùng paragraph ở chế độ chỉ đọc, và dùng hướng dẫn riêng cho progress warning. Không thêm lượt model hay field bắt model giải thích; không đổi retrieval/caps và không tự chuyển hoặc kết luận candidate case. [REPORT/VALIDATION](../reviews/cm4_evidence_continuity_20261205/REPORT.md) ghi kiểm Engine/checkpoint, legacy compatibility, real-tokenizer replay và chi phí input tăng. [Quy trình AG](CM4_AG_MONITORING.md) bắt buộc theo dõi full log và dừng run lặp đã xác minh. Chưa deploy hoặc inference; run/gói đã seal giữ nguyên.

## Configured runtime gate lỗi cloud, sửa và chuẩn bị successor — 05/12/2026

Run053591current-01FAILEDtrướcsurvey/provider do runtime thiếuconfiguredbranch đòilegacypreflight. Lỗi host, khôngphảimodel. [REPORT/lệnh successor](../reviews/cm4_qwen38_case_recovery_20261205/REPORT.md): validatedconfiguredsourcegate trướcQdrant/trướcworker; snapshotverifiedcommit/discovery vàphaseprogress. Proofread-only xácnhận0provider/oldterminal/5statefiles; giữowner/grants/fences, newfixedoncegrantmangretainedowner; cap1109/46/24khôngreset. Sameaccountarchive-ref tránh12GBuploadlại, chỉ~36MBoverlay/spec. Actualproductionruntime→isolatedrealworkerprepare5462input/0providerPASS, helperlookupchặn; xemVALIDATION/READYcuối. Chưadeploy/inference successor; khôngrerunoldcommand, khôngclearowner. Oldbootstrap~41m36sgiữcostunknown; chưaQdrantsnapshotcũnênsuccessorcóthểrestorelạimộtlần.

## Gói AG một query case với thay đổi hiện hành — 05/12/2026

Theo yêu cầu mới, chuẩn bịfreshquerycase053591.txt trênducvan122006/main bằngQwen3.8all-controller/configuredv2/writer_source_v1. [REPORT](../reviews/cm4_qwen38_case_053591_20261205/REPORT.md)/[AG_RUN](../reviews/cm4_qwen38_case_053591_20261205/AG_RUN.md): CPUonlydeploy, actualtargetbind, immutablebase/overlayupload, submitonce/fence/samecallcollect/exportreview; giữquota1109/46/24 vàpool50/top10passages. Actualworkerprepare5462input/0provider trênfinalmanifestde64eae3..., khôngnhậpoldsurvey/state. Kiểmtests/dryrun/READY cuối tronggói trướcAG; Codexchưadeploy/inference, chưaqualityupgrade/E1paired/MIGRATION_ACCEPTED.

## Context nguồn chung hai bước reviewer — 05/12/2026

Đã triển khai local new configured v2/`writer_source_v1`, capture source context từ actual accepted writer payload; assessment và identity giữ nguyên văn cùng search query, context refs khả dụng nhưng không tự bind/mở rộng citation target. Legacy specs/sealed artifacts giữ; model/retrieval/caps không đổi. [REPORT](../reviews/cm4_shared_query_context_20261205/REPORT.md) và [kế hoạch](plan/CM4_SHARED_QUERY_SOURCE_CONTEXT_20261205.md) ghi kiểm local, limitations và activation; chưa deploy/provider inference hoặc quality/F1 evaluation, chưa AG execution READY.

## Thuật ngữ query case / candidate case — 05/12/2026

Thống nhất tên vai trò trong `AGENTS.md`, prompt, mô tả tool, thông báo và tài liệu thiết kế: **query case** là án đầu vào; **candidate case** là án ứng viên. Xem [quy ước và bảng khóa tương thích](CASE_TERMINOLOGY.md). Các mục lịch sử bên dưới và artifact đã seal giữ đúng contract gốc; thay thuật ngữ không xác nhận chất lượng hay cấp quyền deploy/inference.

## G1 Qwen3.8 hoàn thành GPU/protocol — 05/12/2026

SuccessorG1-02PASS5/5,0invalid/failed/unknown. [Nghiệm thu](../reviews/cm4_qwen38_g1_acceptance_20261205/REPORT.md): Codexkiểm40pins, prefixnguyênvẹn,6effectsmới và16distinctcallIDs/chi phí;7old+5new=12protocolprobes. Tổng2inspect+14generate gồm1historicalinvalid,40079input/1281output/162.7139sgeneration; startupmới158.537s,peakreserved38.69GiB. GPU_READYởđúngdeployment/pinsG1, chưaquality/migrationaccepted/E1E2. KhôngcầnrerunG1/deploy; bước sau làchuẩnbịfrozenE1mọinhómnhiệmvụ theo kếhoạch, chưa submit mới.

## G1 lỗi helper probe và successor đã chuẩn bị — 05/12/2026

G1-01 GPU/runtime pins PASS nhưng dừng generation9 do helperonly chỉ narrow sibling, XGrammar nhận cites_B khi ép cites_other.8success/1invalid/3notstarted;21960input/647output/79.6394s generation giữ nguyên. Production union đã replicate đủ constraints, kiểm thực chưa thấy cùng lỗi nên không sửa production. [REPORT/lệnh successor](../reviews/cm4_qwen38_g1_recovery_20261205/REPORT.md): helper mới narrow mọi leaf;99realXGrammarCPU accept/reject0mismatch, cap1runtime+5relation generations18119input/5120output;7probe cũ reuse, giữ oldjournal/grants/fences vàcộngcost. Codex chưa deploy/GPU/inference; chưa G1_ACCEPTED/E1E2. Dùng READY/lệnh successor, không reset/rerun G1-01.

## G1 Qwen3.8 sau deploy — 05/12/2026

AG đã deploy controller3.8/reranker/CPU trên ducvan122006/main; Codex đối chiếu4IDs bằng read-only RPC, binding snapshot mới vẫn không cấp quyền case inference. Owners missing do lazy Dict, G1 explicit-create-if-missing rồi once/per-effect fences, không reset. [REPORT](../reviews/cm4_qwen38_g1_20261205/REPORT.md) / [lệnh AG](../reviews/cm4_qwen38_g1_20261205/AG_RUN.md): G1 cap1runtimeinspect+12generate,35761input/12288output,0retry/0case/0E1E2;34localtests và12CPUdecodercompilePASS, dry-run0RPC. Chưa gọi GPU/model trong lượt Codex; chưaGPU_READY/qualityPASS. Không redeploy hoặc dùng lệnh bootstrap/replay cũ để áp gói G1.

## Cấu hình mới ducvan122006 / Qwen3.8 — 04/12/2026

Theo yêu cầu mới, `.env` local và `current.json` đã chuyển sang SDK profile/workspace `ducvan122006/main`, all-controller Qwen3.8-27B-FP8 cho configured run mới; exact commit/tokenizer/template pin riêng, model/helper receipt checks giữ nghiêm. Function IDs default để null, bắt buộc actual deployment receipts. Embedding/reranker semantics/corpus giữ; không retarget old grants/checkpoints trên vanmmm400. [REPORT](../reviews/cm4_qwen38_controller_20261204/REPORT.md), [bootstrap AG](../reviews/cm4_qwen38_controller_20261204/AG_DEPLOY.md). **81 test local PASS; hai actual worker prepares và SDK recipes0RPC PASS. Chưa deploy/inference/GPU smoke, chưa E1/E2/quality adoption.** Có immutable code/tokenizer overlay + snapshot và lệnh AG bootstrap deploy-only; chưa có inference execution/EXPERIMENT_READY. Các mục PLAN_ONLY/default3.6 bên dưới là lịch sử trước lượt này.

## Tập trung cấu hình — local hoàn tất 04/12/2026

[REPORT](../reviews/config_env_implementation_20261204/REPORT.md): configured fresh spec dùng snapshot của target/model/policy/resources, shared loader/auth, Engine caps và generic deployment recipes; legacy M3/probe/retry giữ frozen contracts.47 config/M4 tests,435 CM4 tests(2skip),21 worker tests(2skip), actual worker hai profile0provider và SDK recipe0RPC. Chưa AG/package/deploy/inference; `.env` thật/default model không đổi. Hướng dẫn [configuration](../configuration/README.md).


## Kế hoạch Qwen3.8 cho toàn controller — 04/12/2026

Theo quyết định mới của user, [migration plan](plan/CM4_QWEN38_IDENTITY_ROLE_MIGRATION_20261204.md) chuyển toàn bộ controller3.6 sang3.8-27B-FP8, kể cả survey/query/candidate/review/identity/repair và helper query mới. Bỏ split-role; giữ embedding/reranker, baseline3.6 riêng cho đối chứng/rollback. Codex implementation/local/package; AG deploy/smoke/E1mọinhóm/E2từtrướcsurvey/collect. **PLAN_ONLY, chưa code/packageREADY/deploy/inference**; run query-replay hiện hành không đổi.

## Query replay checkpoint retry — 04/12/2026

Replay cũ thất bại trước provider do callback coordinator thiếu Delta changes/barrier. Đã sửa Registry, giữ lỗi poison gốc và cả hai terminal files; local nghiệm thu/gói mới ở [REPORT](../reviews/cm4_query_replay_checkpoint_20261204/REPORT.md). Stage `query-replay-retry`, RUN `cpu-query-replay-cpfix-053591-20261204-01`; giữ owner/grant/state cũ, proof terminal+graph+hash kiểm trước/sau claim. Không tăng allowance hoặc chạy lại survey. Codex chưa deploy/inference; dùng READY mới sau nghiệm thu, không resubmit lệnh replay cũ. Các mục bên dưới là lịch sử trước fix này.

## Frozen survey query replay — 04/12/2026

Đã nối đường replay được usergiao: giữ54sourcechoices/117events, sinh21querymới córeceipt/provenance riêng; explicitvalidatedimportevent118 vàochildledger, khôngrewriteoldrequested_args hoặc nhậpoldretrieval/finaldecisions. P10phaseretrieval/closuremới, quota/cache/samecall vàcostoldtrial+newdelta kiểmriêng. [REPORT](../reviews/cm4_query_replay_20261204/REPORT.md) cólocaltests/actualworker/READY/lệnhAG; Codexchưadeploy/inference. Lệnhreplaythayfreshv6đãchuẩnbịtrướctrongphạmviđợtchạynày.

## Decoder và P10 đã triển khai — 04/12/2026

Theo yêu cầu “sửa schema decoder và p10”: freshv6/source-bound-v5/policyv3. Query schema bỏ pattern vàlengthdecoder để XGrammar0.1.33 khôngép1ký tự/chặnescapedquotes; hostgiữnonblank/448tokens. P10chặnresume/mutations/secondclosure sauđóngsurvey, giữbeforeclosuregroup/revise vàevidenceA/B/restart. Oldsealedv5khônghotpatch, oldfreshversionsbịchặnởnative/worker. [REPORT](../reviews/cm4_decoder_p10_20261204/REPORT.md), validation/READYghi gatelocalvàgiới hạn. Codexchưadeploy/inference; các mục “P10chỉkếhoạch” phía dưới thuộc trạngtháicũ.

## Fresh v5 catalog failure/recovery — 04/12/2026

AGrunstage1complete/freshstage2hostfailure do decoder/tooldescriptor sharedproperties và popreasonhai lần. Deepcopy sửa đúngtầng; sealedsource358/117events/29controller/21cacheđược giữ đểcontinuation, không rerunsurvey. [REPORT](../reviews/cm4_v5_catalog_recovery_20261204/REPORT.md) có nguồn/cost và lệnhAG; actualsource21canonicalcachelookupsPASS, allowancecòn1080controller/15embedding/3reranker, noreset. Finalsemantic chưađo; F1=0abortedrun khôngphảibằngchứng modelchọnsai. P10không triểnkhaitrongfixnày.

## Kế hoạch pipeline một chiều — 04/12/2026

User chốt bỏ `resume_source_survey`, chỉ survey → đóng survey → retrieval/review → kết thúc. [P10 trong kế hoạch hợp nhất](plan/CM4_CONSOLIDATION_20261203.md#p10--pipeline-một-chiều-bỏ-resume_source_survey-chốt-04122026-chưa-triển-khai) ghi catalog/prompt/dispatch, khóa nguồn sau closure, compatibility/version và kiểm recovery. Sửa/group nguồn vẫn được làm trước closure; đọc evidence A/B và worker restart vẫn giữ. **Chỉ cập nhật tài liệu, chưa sửa runtime hoặc chạy deploy/inference; fresh v5 hiện hành vẫn có resume.** Các hướng dẫn resume-before-revise/group phía dưới mô tả runtime trước P10.

## Token cap và prompt sau audit — 04/12/2026

User chốt query bằng capsource448token gồm instruction/special, bỏ240ký tự; output1024 giữ. Đã sửa permit resume-before-revise/group và partial scope, nested-quotation target guard, whole-JSON/fewer-items guidance. Giữ context bổ sung và chuyển cách báo kết quả sang diagnostic không controlled ablation. Contract source-bound-v4/policyv2/freshv5, gói/lệnh mới ở [REPORT](../reviews/cm4_query_token_budget_20261204/REPORT.md). Local token boundary448accepted/449rejected, khôngtruncate. Chưa deploy/inference hoặc đánh giá semantic mới.

Kiểm cuối trên codefreeze:183tests/182PASS/1Windows symlink skip,0failure/error. Campaign6aaa…/bundleea28… đã đóng mới; oldartifacts vàgrantsgiữ, không dùng olde89cđểápcode này.

## Attribution + retrieval_query đã triển khai — 04/12/2026

Contract source-bound-v3/policy retrieval_query_plus_attributed_source_v1 và fresh v4 đã nối qua schema/prompt, group/revise/resolve/repair, canonical source composer, durable origin, waves/cache/native/cloud, tokenizer fit và compact input P9. Không thêm production model call. [REPORT/gói AG](../reviews/cm4_attribution_query_20261204/REPORT.md).

Bộ cuối 177 tests: 176 PASS / 1 Windows symlink skip; gồm actual worker và relocated root. Experiment bốn arm dùng 4 generation calls riêng có provenance/cost, rồi fresh integrated có scope/grant mới; old artifacts/owners giữ. Codex chỉ local prepare; chưa deploy/inference hoặc xác nhận chất lượng mới. Các trạng thái kế hoạch/chưa triển khai bên dưới thuộc trước mốc này.

## Compact input CM4 — 04/12/2026

Đã triển khai P9: short refs/restore nested args, metadata theo phase, shared tool definitions, final preview retention, identity instruction dedup và summary nhãn đã khóa. Fresh profile v3/catalog v2 được nối qua worker/Engine/token fit/frozen request; v1 history giữ. Sửa double projection ở survey park-unfit. [REPORT](../reviews/cm4_input_compaction_20261204/REPORT.md).

Bộ chính 80 tests: 78 PASS, 2 skip; thêm 4 relocation tests PASS. 12 captured prompts/pinned tokenizer: 49.829 → 36.499 tokens (-26,8%). Chưa deploy/inference input mới, chưa quality/latency benchmark. P8 attribution chưa triển khai. Không dùng các lệnh READY cũ bên dưới để chạy code hiện tại; chưa có package/authorization mới. Saved audit của campaign f888… đã ghi T3 466 requests, các mục “T3 chưa chạy” bên dưới là lịch sử.

## Kế hoạch dual query mới — 04/12/2026

Đã ghi [kế hoạch chi tiết attribution + retrieval_query](plan/CM4_SOURCE_ATTRIBUTION_RETRIEVAL_QUERY_20261204.md): source query thêm support attribution hợp lệ; survey search_needed thay reason bằng retrieval_query cùng prompt chuyên phục vụ tìm nguồn, trong cùng action/call hiện có. Không thay reason của final identity/non-search decisions. Có contract/version/provenance/cache/token fit, local gates và ma trận tách hai tác động. Mục này cập nhật quyết định giữ reason branch ở mục P8 trước; **chỉ tài liệu, chưa triển khai runtime/deploy/inference**.

## Bổ sung kế hoạch attribution — 04/12/2026

User chốt đưa `a_supports.role='attribution'` vào query nguồn. Đã thêm D19/P8 trong [kế hoạch CM4](plan/CM4_CONSOLIDATION_20261203.md): sửa đồng bộ canonical query/validator, giữ provenance/cache binding/token fit, đo đối chứng từng tầng và cost; reason branch/model/top-k giữ. **Chỉ cập nhật kế hoạch; chưa sửa runtime, deploy hoặc chạy inference.**

## T1 provider pin incident và successor — 03/12/2026

Gói cuối `f8882edef50de77ef682867e` / bundle `8379ee69a56742d336c30b26` **READY_FOR_AG_PREFLIGHT**: 56 final local tests PASS; exact-package gate 8/8 PASS, 165 active / 252 code+compatibility pins khớp và 17 old execution receipts giữ nguyên. [READY](../reviews/cm4_provider_pins_20261203/READY.json), [lệnh AG](CM4_AG_RUNBOOK.md).

Campaign relocation retry `85841b…` đã chạy, T1 dừng trước spawn vì embedding/reranker ID từ tài khoản cũ; T3 chưa chạy. T1 đã sửa lấy target hiện hành `vanmmm400/main`, kiểm cả hai handle trước admission, kiểm exact effective allowance khi reload. [REPORT mới](../reviews/cm4_provider_pins_20261203/REPORT.md) là điểm vào hiện hành; các campaign trước bên dưới giữ làm lịch sử.

Successor giữ old owner/grants, hai sealed generations và reservation 1 embedding request / 51 input tokens; T1 còn 45 / 522.669. Proof hai failed call/task chains, exact checkpoint/blob inventory và old provider source được kiểm trước/sau once claim. 39 focused tests và 9 matched-engine protocol tests PASS; review độc lập không còn P1/P2 xác nhận. Codex chỉ kiểm local và đọc remote evidence, không deploy/inference. Actual Linux/provider và semantic T1/T3 còn chờ AG.

## T1 relocation incident và sửa —03/12/2026

Retrycampaign85841b920603b513edb7f58d/bundleacaddd3b2bd5a1c548d6b97a READYlocal:4/4actualrelocatedT1/T3+6retrygatesPASS;0provider. Oldowner/grantgiữ,AGdùnglệnhmớiởREPORTrelocation;khôngresubmitold71f970.

AGoldT1failearly ValueError(runtimePOSIXpath bịprojecttheoWindowsorigin), provider0theoAGsnapshot,cpuusageunknown,T3chưachạy. [Fix+retryreport](../reviews/cm4_relocation_20261203/REPORT.md): freshbindingsrepo-relativeversioned, legacyprojectorgiữnghiêm; actualT1/T3relocatedtestsPASS. Retryretainsoldowner/grant/failure, fixedoncefence+newnamespace, proofguardtrướcprovider. Codexkhôngremote/deploy/inference.


## Hoàn thiện CM4 và bàn giao —03/12/2026

Code/localgates P0–P7 đã hoàn thiện theo [statusplan](plan/CM4_CONSOLIDATION_20261203.md); [REPORT cuối](../reviews/cm4_completion_20261203/REPORT.md). P5oldfreshpaths đã khoá, P1durablemissingargs đã nối, P6canonicalclosure+41oldsourcefiles archive/xoá, T1matched+T3campaign vàofflineevaluation sẵn. T1/T3providerexecution/qualityresults doAGchạy, Codex chưa inference/deploy. Các status thiếuP5/P6 bên dưới là snapshot trước hoàn thiện. Exactfinalcampaign71f970457ee019a897087cb9/bundle3299d4a43edafd3712164507 đã READY; actualworker4526/8500tokens,0provider;250code/compatpins và163activemodules khớp. MộtlệnhAGởREPORTcompletion.


## Nâng allowance fresh —03/12/2026

User “nâng allowance lên”: embedding23→46requests và261.360→522.720inputtokens; reranker24requests giữ, reservedtokens74.842.112→149.684.224. Controller/model/caps/top-k không đổi. Same RUN+oncegrant; không sửa base/paid/sealed allowance. [Báo cáo và package mới](../reviews/cm4_allowance_20261203/REPORT.md). Codex chỉ local, chưa deploy/inference.


## Triển khai fresh CM4 —03/12/2026

Dual reason+source và survey profile mới đã tích hợp local; top10passages giữ. Independent16/16PASS; Main operator/runtime/CLI53tests0failure/error2skips. Duplicate5pairs audit xong, không sửa gold. [Kết quả, package và giới hạn](../reviews/cm4_consolidation_20261203/IMPLEMENTATION.md). P6 source-package extraction chưa xong vì paid pins; AG chưa remote preflight/deploy/inference.


## Baseline trước triển khai — đối chiếu03/12/2026

[CM4_CURRENT](CM4_CURRENT.md) là điểm vào hiện tại; [kế hoạch chi tiết](plan/CM4_CONSOLIDATION_20261203.md) phân loại quyết định đã tích hợp, experiment chưa nối fresh runtime, option chưa bật mặc định và thiết kế bị thay thế. Reason+source dual cần nối wave/cache/accounting; user đã chốt một profile survey mới duy nhất từ bộ B, thay active defaults và bỏ các preset/options cấu hình cũ khỏi đường tạo run mới; compatibility chỉ dành cho frozen checkpoint lịch sử. User đã chốt giữ native top 10 passages rồi gom theo án; không đưa top 5 án/all passages vào kế hoạch tích hợp. Chưa sửa solver hoặc chạy inference/deploy mới. Kết quả cleanup và protected checks ở [cleanup report](../reviews/cm4_consolidation_20261203/cleanup/REPORT.md).

Các mục cũ bên dưới là lịch sử theo ngày, không phải nhiều entrypoint cùng được khuyến nghị chạy.

## Vận hành gọn — 02/12/2026

Theo yêu cầu user, lệnh AG hiện hành được gom tại [AG_QUICK](../reviews/cm4_attempt_identity_20261202/AG_QUICK.md). Gói696b đã chạy terminal với lỗi lazy SDK, durablegen145; default launcher đã chuyển bản sửa để tự preflight/deploy/upload/submit/collect hoặc chỉ collect saved call. [REPORT_SDK_REPAIR](../reviews/cm4_attempt_identity_20261202/REPORT_SDK_REPAIR.md): CallProxy nhận persistedID, bootstrap bọc SDK cho oldworker, quarantine2oldterminal có xử lý restore/replace; actual145 realEngine+oldproxy+lazySDK PASS/34testsPASS, còn968/5/6. Codex chưa deploy/submit/inference mới.

## Hiện hành — 02/12/2026, đã sẵn chạy tiếp paid state gen142

Main đã xác minh export gen142:563events141requests139actions/baseline95/helpers18+18. Đã sửa input base theo grammar hẹp, giữ raw và guards call/config/tasks terminal/cùng app; nguyên nhân suffix vẫn là suy luận mạnh do thiếu raw replacement. [Actual paid Engine gate](../reviews/cm4_attempt_identity_20261202/actual_paid_recovery.json) recovery6778/116+action một lần =>141requests140actions, giữ old prefix/cost reserve/delta restore. Stage paid-run-adopt đã triển khai;63tests0failure/error1WindowsSkip, review độc lập không còn P1/P2 xác nhận. Control bundle696b5e6b7328ac4480567c2d/package8f4baea773dfe2c99997fba6-1033aadb6851 giữ nguyên execution692/spec/profile/baseline95. Exact-package remote preflight PASS/model0/remote writes0, remaining968controller5embed6rank. **[AG_RUN_ADOPT](../reviews/cm4_attempt_identity_20261202/AG_RUN_ADOPT.md) đã sẵn** deploy module/upload5files/onesubmit/collect; không dùng old retry runbook. Codex chưa deploy/upload/submit/inference. [REPORT](../reviews/cm4_attempt_identity_20261202/REPORT.md).

## Hiện hành — 02/12/2026, chuẩn bị stage retry hữu hạn cho AG

User “làm đi để chạy”; Main read-only RPC xác nhận old call terminal/old worker finished/CPU idle/target path absent/source5+old2 grants giữ. [REPORT_RETRY](../reviews/cm4_source_contract_order_20261202/REPORT_RETRY.md). New stage live-checkpoint-retry, same TARGET01/fixed once fence theo old call; giữ old fences/state/caps1014/5/6/95baseline/helpers18+18. Initial target absence trước-sau claim, authenticated same-input restart restore CP mới.53tests0failure-error1WindowsSkip+advanced7tests/secondbundleattemptreject;0model. Bundle6920525583f690949cdc44a9/package d70f011579431138b3a0f56b-887cc9818145/upload23.223.476byte/225pins. **Remote preflight và actual-worker đúng bundle PASS**: source379/bootstrap382/95req94act/charged465531+10872/helpers18+18giữ, realEngineadmit96/input1904,deltaRestorekhớp,campaignfloor826912+9848/newfloor0/0. Chưa Codex deploy/upload/submit/inference/owner write. **[AG_RUN_RETRY](../reviews/cm4_source_contract_order_20261202/AG_RUN_RETRY.md) đã sẵn cho AG chạy**; dùng savednewcall, không oldsubmit/fenceclear.

## Hiện hành — 02/12/2026, sửa source contract audit phụ thuộc thứ tự file

[REPORT](../reviews/cm4_source_contract_order_20261202/REPORT.md): v10importđãqua,theoAGcall9f37failexactcontracttrướcprovider vàhai successor fencesđãclaim. Đãtái hiệnunsortedRPCJournal.usage`+=`floatthayđổi1e-14trên18rerankreceipts; runtimesortadmissionsrelativepathgiữnguyênpinnedimplementation,sortedusageexactcontract. Strictcomparekhôngnới; thêm8diffJSONpaths/hashchẩnđoán.95/94/helper18+18/caps/unknownreservegiữ,khôngsửasealedsource. ChưaLinuxdirectdiff/deploy/inference, khôngclearfence/resubmit/cứuoldcall. Runtimefixcầnbundlenhậncode mới; old9f37khôngchứabảnsửa.

Main14tests0failure-error1Windowsskip +fullactualreversedglobinspectPASS_EXACT, tổng201,739s/networkcấm0provider/remote;3focusedfinaltestsPASS, reviewerfullcontractexactbyte+3testsPASS. [Validation](../reviews/cm4_source_contract_order_20261202/validation.json). Chưabundle/deploy/runtimecloudverificationmới.

## Hiện hành — 02/12/2026, chỉ nghiệm thu lỗi deploy, không cứu call cũ

Userchốt**“ko cần cứu, hết lỗi là đc”**. Bỏrescuecallpendingkhỏimụctiêu; giữreceiptcũ. Producer/runbookđãsửadeploymodule`-m`, realSDKtestđăngkýđúng`pipeline_v2.deployments.modal_cm4_runtime.app`,25tests0failure-error1WindowsSkip. ChưaAG/cloudstartupverificationmới; Codexkhôngdeploy/cancel/submit/inference. [REPORT](../reviews/cm4_deploy_module_incident_20261202/REPORT.md).

## Hiện hành — 02/12/2026, CPU startup lỗi module trong deploy command

[Hậu kiểm](../reviews/cm4_deploy_module_incident_20261202/REPORT.md): AGđãsubmit9f37/callfc-01M8TQHZE99JFWHC7FEZ6AZ0HD nhưngbáov9crash-loopimport`app`, chưaexecutetheoAGsnapshot. LệnhCodexproducerfile-pathsai vớiinclude_sourceFalse/packageimage; realSDKtestxácnhậnphảideploy`-m pipeline_v2.deployments.modal_cm4_runtime.app`. Đãsửafutureproducer/runbook vàgiữoldcollectsealscompatibility, khôngsửaoldsealedpackage/call/grants. ChưaMainRPC/deploy/cancel/submit/inference; chưaquyếtđịnhreplacement. Khôngchắcqueuedoldinputnhậndefinitionmớikhi redeploy; cầnbằngchứnglifecyclecallcũtrướcmọiresubmit.

## Hiện hành — 02/12/2026, continuation được duyệt generation mới

User**“Cho luot moi”**: chỉabandongeneration95, giữunknown/reserve1904/1024 vàcaps/paidstate; khôngactionreplay. [REPORT_APPROVED](../reviews/cm4_live_continuation_20261202/REPORT_APPROVED.md). Stage`live-checkpoint` đãtíchhợpledger/worker/cache/service/restart/handoff, newcaps1014/5/6, baseline95/helpers18+18,5sourcegrantsgiữ. P1equalpayloadrecoverymisbindingđãrepro/fix/requestID+rawcapturesealtrướcRPC; deepreviewkhôngcònP1/P2xácnhận. Core11tests1skip+abandon5pass; regression76tests2skips0failure-error/network0/hashstable. **ActualworkerđúnggóicuốiPASS**: newrequest96/input1904,95/94+charged465531/10872giữ, helpers18+18,deltaRestorekhớp,campaignfloor826912/9848/newfloor0/0,0provider. ChưaremotePreflight/deploy/upload/submit/inference.

Package`cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68`,bundle`9f37d217d486b4e9791a5a5a`,upload5files21.223.135byte/overlay1.351.680byte,reusebasekhônguploadlại; repeatprepare12artifactbytes/mtimegiữ,224sourcepins. Gói3563pre-P1fixgiữlịchsửkhôngdùng; gói5bdechỉCPUrehearsal. **[AG_RUN](../reviews/cm4_live_continuation_20261202/AG_RUN.md) sẵn cho AG** inspect/preflight/CPUdeploy/upload/onesubmit/samecallcollect; giữownerngaycảterminalvìunknowncost95.

## Hiện hành — 02/12/2026, chuẩn bị continuation từ source thật gen412

[REPORT](../reviews/cm4_live_continuation_20261202/REPORT.md): đã read-only export/check412generationseals+1.716blob/90.147.503byte, restore379events95requests94actions, context/counters/helpers khớp baseline, owner/grants không đổi. Còn1.014controller/5embedding/6reranker; knownfloor826.912in/9.848out, giữ unknown95/reservation1.904in+1.024out. Main kiểm source code/provenance/effect82 khớp frozen admission; actualgate `VERIFIED_SOURCE_LAUNCH_BLOCKED` đúng vì khôngpersistedcallID/raw.

Coreaudit/import/carry mới chưa nốiworker/service/stage. Không nhận attestation chỉ có hash. User đang được hỏi quyền bỏ nhận generation95 rồi dùng lượt mới trong allowance còn lại và giữunknowncost, hoặc đợiđúngoldcall; chưa kích hoạtpolicy. [AG_RUN](../reviews/cm4_live_continuation_20261202/AG_RUN.md) chỉaudit/testlocal, chưalaunchpackage/deploy/upload/submit/inference; khôngoldsubmitB-resume hoặc CPUrehearsal5bde. PositivefixtureIDgiả khôngphảiproviderevidence; integratedworker/cloudpreemptiongatechưađạt.

Tester10tests/9pass/1Windowssymlinkskip/0failure-error89,158s; Mainactualsourcegate0provider chạy2lần khớp, networkcấm. Implementer/reviewerchuyênsâu hếtusage; Mainreviewcore vàsiếtguards, khôngclaimnghiệmthutíchhợp.

## Hiện hành — 02/12/2026, one-command prepare đã triển khai

`.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff prepare` sinh/reusesealedoverlay+plan+commands; fixed[AGrunbook](CM4_AG_RUNBOOK.md) cóinspect/preflight/CPUdeploy/upload/onesubmit/samecallcollect. Code/requestgiốngkhôngghiđè, đổi code tạo gói mới; collectđượcoldpackagekhiworktreeđổi; guardsaccount/env/owner/grant/hash/admissionkhôngloosen.

[REPORT](../reviews/cm4_prepare_handoff_20261202/REPORT.md): Main40testsPASS1Windowssymlinkskip0errors/network; reviewer38tests1skip/noP1trongflowsđãkiểm; positivefresh/Btemplate realvalidatorsgiữcontracts/caps. Actualpackage`cache/cm4-prepared/5d6b68fa95567ee5ba8031f1-79cf4a6d9b2c` bundle5bde38935b7cc691d4b990f4,4files20.610.385byte/overlay1.290.240byte,reuse12.428.840.960bytebase; repeatedpreparegiữ11filehash/mtime và235sourcepinskhớp. DefaultCPUrehearsal0model, chưaRemotePreflight/deploy/upload/submit; khôngauto-resumegen412 hoặc resetoldgrants. Chỉthêmproducer/operator/CLI/tests/docs, khôngđổicorepacker/runtime/solver.

## Hiện hành — 02/12/2026, same-input restart đã triển khai và kiểm local

[REPORT](../reviews/cm4_worker_restart_20261202/REPORT.md): fresh/A-B/B-resume mới cótrustedinvocationclaim+terminalpredecessortakeover, restoresealedstate/originalbaseline/cache/helperquota, samecall/rawrecovery trướcprepare, savedterminalreplay/releaseidempotent, orphanquarantine+containment và parentchildshutdown/deltadiagnostics antoàn. Khôngđổisolver/model/prompt/phases/caps/resources;17solverhashesgiữ.

Main97testsPASS1historicalclassskip0errors/network; realEngine6casesPASS; realWorkercheckpointrestore giữfixture1request/1action+helperknown/reserve vàbaseline,0provider. Reviewer16newtests+6Enginecases+2parentlifecyclecasesPASS, Mainthêm2edgecases; khôngP1cònlạitrongphạmvi. Initial96tests1erroroldcachecompute-hashmismatch giữartifact/hashproof vàskipđúnghistoricalfixture, productionbindingguardkhôngloosen. ChưaCPUdeploy/bundle/submit/inference/cloudpreemptiontest. Old982e/gen412 khôngauto-adopt; missingID/ambiguousRPC/activeactionchưaverified giữunknown/reservation. Khôngchạyoldsubmitđểtestfix.

## Hiện hành — 02/12/2026, root cause gián đoạn đã xác minh: Modal preemption

Mainread-onlyTaskGetInfo/callgraph/containerlogs xác nhận workerđầu exception`Container terminated due to preemption`, finished21:05:38,861410+07ngày01/12; replacementstart21:05:40,941129→21:05:43target-existingguardRuntimeError. [REPORT+bằngchứng](../reviews/cm4_sbr2_incident_20261201/REPORT.md). Logđầu cóKeyboardInterrupt+failurecheckpointValueError, nguyênnhânValueError chưađủtraceback. Đây là preemptionthật, không cần quyRAM/timeout để giải thích ngắt.0model/deploy/submit/ownerwrites; chưa runtimefix/fullgen412restore/effect82resolve. Approvalreadmới đãthựcthi bìnhthường, oldusageblock giữlàlịch sử. Ưu tiên sửa nhánhrestartđúnginput; chưabundle/inferencemới.

## Hiện hành — 02/12/2026, B continuation lỗi restart; đang ở gate recovery

[Hậu kiểm](../reviews/cm4_sbr2_incident_20261201/REPORT.md)/[plan](plan/CM4_SURVEY_B_WORKER_RESTART_RECOVERY_20261202.md): AG chạy B-resume nhưng worker thay thế bị one-shot target guard chặn, callfc-01M8RVNCG3F04MPMPTXSYF0KNJ terminalfailure; không resubmit oldplan. Theo AG survey29requests/186213input/4665output/full12790byte, helpers18+18, gen412seq379/request95/effect82unknown, chưa retrieval/selection terminal, chưa F1. Survey requests−23,68%/input−12,33%, helpersinput+18,83%; chưa total-savings claim.

Main kiểm localfailure/submission+code, review độc lập read-only; cloud read không thực thi do approval review usage limit, chưa fullgen412verification. Giữ oldowner/fences/unknown/reservations/cache; cần source attestation→samecall reconciliation→fullstate/cache/quota restore→restart-safe service+checkpointchild→actualprefixgate trước newbundle/AGrun. Chưa triển khai nhánh mới hoặc bundle/submit recoverygen412; không inference/deploy/ownerwrites. Entries AG_RUN bên dưới là lịch sử đã chạy, không chỉ dẫn submit lại.

## Hiện hành — 01/12/2026, B resume đã triển khai và prepare cho AG

[AG_RUN hiện hành](../reviews/cm4_survey_b_resume_20261201/AG_RUN.md): bundle982e108606aa4f65c34ffdb7/216pins,plan`cache/sbr2`,upload5files20.582.393byte,targetcpu-survey-053591-B-resume-20261201-01/new1096requests. Dedicatedseed→repair→savedaction13→durableCP→cacheboundary→provider; cumulativecaps/costgiữ,parentownerBretained+onesuccessorfence/strictrelease,lineageevalriêng. KhôngoldsubmitA/B hoặc freshrestart.

Mainread-onlyexportactualBtip44/51events/203blobs5,065MB; realEngineactualgatev2PASS13requests12→13actions,token79473/2222unchanged,13manifestDeltaRestore,next7417inputtokens. PortableSQLitecontractv2 giải quyếtwriterheader3.42vs3.44.2 bằngschema+orderedrawrows, giữchain/blob/prefix; sbr1bkhôngchạy.177testsPASS2skiphistorical; reviewer16tests/statictrướcusage-limit, Mainbroad/actualgate. [REPORT](../reviews/cm4_survey_b_resume_20261201/REPORT.md). Codexchỉread-onlyRPC,0model/deploy/upload/submit/ownerwrites; AGdeployCPU/upload/chạymộtchildrồievaluate/comparetheolệnh.

## Hiện hành — 01/12/2026, plan cho AG khôi phục B đã được review

[AG_RUN](../reviews/cm4_survey_b_resume_plan_20261201/AG_RUN.md)/[plan](plan/CM4_SURVEY_B_RESUME_20261201.md): AG export/check B thật, triển khai dedicatedresume với eventrepairpending0cost, execute pending13 trước model, giữcampaignowner và remaining1096requests/helper23/24. Khôngrequest_reconciled/freshrestart/resend13/resetcost; bật cacheboundary/helperaccounting/export và lineageevaluation riêng. Adapter/CLI/bundle chưađược triểnkhai, actualsourcegate chưađạt; plan yêu cầuAG làm đủ trước provider.

Mainrecheck38testsPASS17,419s/sourcehashkhớp158tests; GPU/modelsourcepinsgiữ; reviewer tester_advanced review code vàplan độc lập read-only, cácP1đãđượcbao phủ. [Evidence](../reviews/cm4_survey_b_resume_plan_20261201/recheck.json). Lượt này chỉtạo docs/plan, không production/RPC/deploy/model/ownerchange. Khôngghi tiếp oldB failedresult hoặc comparison cũ.

## Hiện hành — 01/12/2026, hậu kiểm A/B và sửa host packet transition

[REPORT mới](../reviews/cm4_survey_packet_fix_20261201/REPORT.md): A terminalpartial/errornull,397requests/F1observed0,2857/124byteunassessed. B failure sau13successfulreceipts,12actions,4.783/12.790byteassessed; chưa retrieval nên chưa có so sánh hiệu quả A/B hợp lệ. Main kiểm savedresult/terminalreview hashes và35A/18B rawanchors,0RPC; không tựfullcloudreplay. AG báo idle nhưng giữ owner/grantsB.

Đã tái hiện đúng key `survey_packet_pending` lệch giữa on-diskmanifest và replay do ghi đè auto_query_view sau clearpacket; sửa Engine merge tất cả navigation deltas, không bỏ equalityguard. Thêm transition+restore+negativeguard tests; isolate test operator HOME.158tests/0failure-error/2skiphistorical, networkcấm0attempt; chưa deploy/model/ownertransfer. Sealed bundle/failedB/cost giữ, oldsubmit không dùng lại. Chưa có continuationplan: cần validate checkpoint và dùng reply13 đã lưu, không resend, giữ remainingB1096controller/23embed/24rank và toàn chi phí failure. `invalid_current_permit` khi survey chưa đóng không phải bằng chứng16needs hỏng.

## Hiện hành — 01/12/2026, đã chuẩn bị A/B survey cho AG

Theo yêu cầu “cho ag chạy”, **[AG_RUN mới](../reviews/cm4_survey_ab_20261201/AG_RUN.md)** cho đúng A rồi B trên 053591, không C/án khác. Shared bundle `adb4c2465cf4a340f922b0b2`/214 pins, plan `cache/sab01`, upload6files20.488.385byte, same model/corpus/snapshot/caps. A legacy source-order/single; B mechanical-observe/multi/sentence. Per-arm1109controller/23embed/24rank, tổng2218/46/48; không reset grant cũ, B cần terminal A sạch cùng bundle + offline evaluation. Chỉ deploy CPU; collect saved call không deadline host/resend.

[REPORT](../reviews/cm4_survey_ab_20261201/REPORT.md): 155tests/0failure-error/2skip lịch sử, network cấm0attempt; native specs/preflight thực cùngcommonfingerprint, chỉkhác3surveyoptions. Terminal audit có phase cost/retry/unknown/needs/coverage. Main kiểm cuối do reviewer hết usage. Chưa inference/deploy/upload/submit bởi Codex, chưa semantic/F1/tiết kiệm token A/B. Run 053591 cũ giữ nguyên.

## Hiện hành — 01/12/2026, phần tối ưu survey đã duyệt đã triển khai local

Scorer/hàng đợi cơ học, BM25 cục bộ observe/local trong nhóm cùng điểm cố định, multi-span ban đầu 2 windows với assessment cap 3, chung sentence/citation boundaries và bounded continuation/park cho câu dài đã tích hợp Engine/CLI/hai worker. Giữ phases A→B, provenance và caps; không thêm sampling/classifier/summary toàn án/early-stop policy. Chế độ mới phải bật rõ trong namespace mới; không rebind snapshot đã seal.

**[REPORT](../reviews/cm4_survey_priority_20261201/REPORT.md)** có cách bật, bảng so với cũ, [validation](../reviews/cm4_survey_priority_20261201/validation.json) và [microbenchmark nguồn 053591](../reviews/cm4_survey_priority_20261201/source_audit.json). Local tests cấm network: 139 tests, 0 failure/error, hai skip entries thiếu artifact cũ. Main nghiệm thu local vì implementer/tester hết usage trước independent final review. Chưa inference/deploy/model metrics hoặc kết luận tiết kiệm token/bỏ sót/F1. Run 053591 lịch sử phía dưới không thay đổi.

## Hiện hành — 01/12/2026, đã đánh giá run thật 053591

`cpu-fresh-053591-20261201-01` terminal partial, error null: 397 requests / 395 actions, 15 queries workflow complete, 145 cặp final, pending 0. Final unresolved 70 không còn block queue. Partial vì source survey chưa assessed 124 byte cuối `[13188,13312)` theo policy partial coverage hiện hành; không tự đánh dấu footer đã reviewed.

**[Báo cáo hậu kiểm](../reviews/cm4_053591_postrun_20261201/REPORT.md)** và audit local: 286 refs verified, metrics tính lại khớp AG; TP 1 / FP 2 / gold chưa thu hồi 3, P 33,33% / R 25% / F1 quan sát 0,2857, final_micro null. Shortlist 2/4 gold; còn lỗi nhận diện A→B khi B trích C. Compile p50 0,116 giây, worker 6228,264 giây; remote wait gồm checkpoints nên chưa quy overhead thành GPU idle. Known input 2.093.913 / output 35.028; helper 15+15, unknown mới 0. Chưa full delta replay/raw wire audit/billing USD. Codex không sửa production hoặc gọi Modal mới. Fresh submit cũ đã dùng; không tự resubmit/rerun để đổi partial thành complete. Original result/evaluation giữ nguyên hash.

## Hiện hành — 01/12/2026, completion đã sửa và chuẩn bị án mới053591

Finalunresolved làworkflowdecision hợp lệ nhưngsemanticcount giữ; querypending khôngđượcđóng/hide. Actualold41pending/188finalunresolved đượcgiữ trongprojection, source/survey chưa đủ vẫnblockcomplete. Main69completion/replaytests+21fresh/guard/protocoltestsPASS;actualfreshworker/newadmit/deltarestore13,991s vàhelpercost/unknown12,070sPASS/networkcấm. Model/prompt/phases/labels giữ, hostguardreadonce giữ.

**[AG_RUN mới](../reviews/cm4_fresh_053591_20261201/AG_RUN.md)** CPUupdate/upload5file20,33MB/1freshcase modelrun/collectsamecall/evaluateoffline terminalkểcảpartial. Source-onlycase05359113KB29paras7markers, không dùnggoldđápánđểchọn. Bundle48db6ff83182ea36c05b844b/208pins,plan `cache/f053591`,runcpu-fresh-053591-20261201-01. Cùngcorpus/index/snapshot, fresh0history/cache/unknown, quota1109controller/23embed/24rank finiteprofile mới độc lập khôngresetoldbudget. Legacycheckerstrict giữ, freshcomputebindings khôngnhậppaidcache. Modeldeployment5hashgiữ. Chưadeploy/inference/semanticoutcome; Codex0RPC/model. Reviewerusage-limited trướcfinalnhánhfresh, Mainhoàn tất kiểm. Old065831partial/source/grants giữ.

## Hiện hành — 01/12/2026, đã có kết quả partial và đánh giá quan sát

Solverclean từgen272 đã chạy thêm99calls rồipartial `external_unknown_work_remaining`, khôngcomplete;614req/608act,tokenmới419805/8198,5cachehết,helper0mới. Terminaltail2450/native/trace liênkếthashđãkiểm;chưafullchainrestore. **[REPORT](../reviews/cm4_clean_partial_20261201/REPORT.md)**: observedgoldTP0/FP1/P=R=F1=0 trên5gold,final_micro=null.3goldshortlistkhôngselect,2goldchưashortlist. Gold chỉoffline,khôngmodelpayload. Chẩnđoán nguồnthậtbộc lộ chọn004268cùngjudge/chủđề vàbác047054khớpShore22doBtríchC.

28queryđãđóngnhưngpartially_resolved/41pairpending;188finalunresolvedvẫnblockcompletion,olddee22unknownchưaresendproof. Chưađổistop/nhãn/reopen. Đãsửa localbudgetguardcopyrequestsO(N²)→readonce;actualgen272515requestsmedian15,018→0,083s,20tests+independentreviewparityPASS. ChưaModal/deploy/model/bundlemới;old5eplanđãsealgiữnguyênvàkhôngkhớpworkingtreepostfix. Trướcnewlivecầnchốtcompletionpolicy/unknown;khôngcầngateđểmởgoldevaluationnữa.

## Hiện hành — 30/11/2026, cloud CPU gate đạt; solver gen272 đã chuẩn bị

Gatecallfc-01M8PKZE7MFAWRYE7MCGDSXSKK PASS persist/restore2053events trênVolume,3normalbarriers SQLitebackup0,0model/solver. Đã triển khai clean-boundary continuation giữsource2053events/515req/509act/abort1697, không lặp89calls. **[AG_RUN chạy tiếp thật](../reviews/cm4_gen272_clean_20261130/AG_RUN.md)** CPUupdate/upload11file39,34MB/1successor/collectsamecall tới terminal, khônggate/smokemới. Plan `cache/g272c`,bundle5e2156f4de392ff75f5bec36/206pins;targetcpu-delta-gen272-20261130-01/stagecontinue-clean-boundary. Budget814controller/helper7/8/cache5,sourcegrants/unknownreserve giữ; globalhandoverđượcghi tronggrant mới. Main43quicktests+actualworker325,681sPASS;subagentsusage-limited nênchưaindependentfinalreview. Codex0remote/inference/deploy. Sau chạywhole_case_complete mới đánhgiágold/F1, chưa semanticPASS.

## Hiện hành — 30/11/2026, gen272 audit đạt; chuẩn bị CPU delta gate

Đủ7.046files/2,01GB/2.195seals; actualDB2053events/515requests/509actions,89calls/actions mới đềuverified; full/incremental511guardboundaries khớp, finalsealedtrace509 (AGsummary508). Không actiondở, oldabort/unknownreserve giữ; còn814controller/815actions/helper7/8/cache5. [Audit-final](../reviews/cm4_gen272_state_audit_20261130/audit-final.json) PASS, chưa semantic/F1. **[AG_RUN CPUgate gen272](../reviews/cm4_gen272_delta_gate_20261130/AG_RUN.md)**: CPUdeploy/upload4file/newstage `delta-gen272-rehearsal`/1CPUinput0model rồi dừng, plan `cache/cm4-g272-gate`. Giữ oldglobal/grants bằngdedicatedper-gen gateclaim; không oldgen88/c80resubmit hoặc backupupload. Main24testsPASS/revieweractualprojection40,340s/adversarialvalidationPASS; chưacloudgate/preemption/solver. Codex0RPC/deploy/model. Bundle cuối/pins trongreviewvalidation.

## Hiện hành — 30/11/2026, gen272 backup chuyển sang root ngắn

AG gặp Windows MAX_PATH khi prefill, chưa export/RPC/model. Main kiểm hash1.123file partial247MB khớp; giữ nguyên và tái dùng. Collector dùng `cache/g272`, kiểm7.046 target paths trước ghi/RPC (max247file/214directory) không đổi registry/key/seal. Main prefill thực tế PASS5.767files/1,39GB, còn1.279files/618MB. **[AG_RUN sửa MAX_PATH](../reviews/cm4_gen272_shortpath_20261130/AG_RUN.md)** thay lệnh prefix dài; bỏ qua prefill đã xong và export phần thiếu. Chỉ lấy backup rồi audit, chưa solver/deltafrom88; grants/unknown/reserves giữ.

## Hiện hành — 30/11/2026, lấy mốc dừng gen272 trước nối delta

AG chạy old c80a9a/pre-effect rồi hủy CPUcall TERMINATED, gen272 V1 full snapshot/7046files/2,01GB. Bản delta đã chuẩn bị local từ gen88 chưa cập nhật theo công việc mới. **[AG_RUN mới](../reviews/cm4_gen272_stopped_20261130/AG_RUN.md)** chỉ terminal proof/prefill/export read-only (~618MB thiếu sau reuse),19testsPASS; chưa remote seal/DBaudit. Giữgrants/unknown/reserves; không oldcollect/resubmit hoặc deltafrom88. Sau backup audit +89requests/+88actions/usage/cache rồi chuẩn bị delta successor từ272 và CPUgate. Codex0remote/model/deploy. Các lệnh gen88 bên dưới giữ làm lịch sử, không dùng để tiếp tục campaign hiện tại.

## Hiện hành — 30/11/2026, delta checkpoint local đạt; chờ CPU Volume gate

V2base+eventtails/registeredartifacts/immutableparentrefs/dirtyM3fallback/telemetryriêngđãnốivàtest;V1nguồngiữ,khôngmodel/prompt/phasechanges.62testsPASS2,328s+actual1696import/abort/newadmit/deltarestorePASS185,866s/no socket. Benchmarklocalmedianđầu0,057→0,015s,giữa1,290→0,039s,cuối4,130→0,045s,no-opcommit;cuốibarriertail1,72MBkhôngbackup347MB. Source/index/helperpinsbudgetscacheunknowns giữ. Chưaindependentfinalreviewdoagentlimit/ngắtkếtnối,chưaCloudVolume/modelPASS.

**[AG_RUN CPU-onlygate](../reviews/cm4_delta_checkpoint_20261130/AG_RUN.md)** CPUdeploy/upload29files44,6MB/rehearse/collectsamecallrồidừng,khôngsolver/model/GPU. Finalbundle4e15f7e2d0ef8ef173244632/203pins,plan `cache/cm4-delta-run-20261130-final`,0admission/upload. Rehearsalruncpu-delta-rehearsal-20261130-01;solvercpu-delta-20261130-01đãpreparecógatechưachạy. Oldc80/bfb922plansobsolete. [REPORT](../reviews/cm4_delta_checkpoint_20261130/REPORT.md),[benchmark](../reviews/cm4_delta_checkpoint_20261130/benchmark.json). Codex0RPC/deploy/inference;chưaautorunresume/F1claim.

## Hiện hành — 30/11/2026, gen88 successor đã triển khai/prepare local

SDK3 source attestation thực tế PASS197/197,cleanstreams/exit0/historyv2/min0/quiescence; source+checkpoint invariants xác minh generation28 bị chặn trước spawn. Event abort riêng giữ unknownreceipt/reserve/exposure/caps, newID/retry_ofNone; guard chỉ mở đúng verifiedabort. Carry32helpers/10cache,remaining903/7/8,campaignfloor2.840.156in/58.592out,oldgrants/unknowns giữ. Per-source grant/globalowner chặn rerun; model/prompt/phases không đổi, checkpointfix đã vào bundle.

**[AG_RUN chạy tiếp thật](../reviews/cm4_pre_effect_continuation_20261130/AG_RUN.md)**: CPUdeploy/upload29files44,5MB/onesubmit/collectsamecall. Bundlec80a9a091efc3d15d0c695c9/200pins;targetcpu-pre-effect-20261130-01,stagecontinue-pre-effect;plan `cache/cm4-pre-effect-run-20261130`,0admission. KhôngGPUdeploy/tar12GB/snapshot5GB/sourcebackupupload/reingest/reset. [REPORT](../reviews/cm4_pre_effect_continuation_20261130/REPORT.md). Main frozenworkerpreview+newadmitPASS135,095s/no socket,final39quicktestsPASS0,614s;revieweractualevent/proof/workerPASS. Chưa cloud/model/semanticPASS,Codex0remote. Lỗi giữgrants/reserve/receipts,khôngresubmit.

## Hiện hành — 30/11/2026, SDK PIPE capture sẵn sàng; cli2 chưa attestsource

Actualcli2missingmarkerfail/cleanupmin0quiescencePASS/0modelinputs,causeemptyoutputchưabiết. ĐãbỏCLIexecprinting,SDKPIPE+waitconcurrent/timeouttracking/rawreceipttrướcvalidate;nonzero/incomplete/partialđềubác. Main41testsPASS0,386s+realModalmanagedloopfakeRPCsmokeoutsideSandboxPASS,0remote. Subagentsusage-limited,chưaindependentfinalreview/cloudPASS;productionpipeline/unknownbudgetkhôngđổi.

**[AG_RUN hiện hành sdk3](../reviews/cm4_gen88_probe_sdk_capture_20261130/AG_RUN.md)** offline smoke→probeoutputmới `cache/cm4-gen88-cpu-source-probe-20261130-sdk3`,minCPU1→0/quiescence,cóCPUbillingtạm/0modelinputs. Khôngredeploycheckpointfix/tải/cutover/upload18GB/oldrecovery. [REPORT](../reviews/cm4_gen88_probe_sdk_capture_20261130/REPORT.md). Giữ2failednamespaces/gen88unknownreserve2325/1024/903controller7embed8rank/cache10/grants. Chưaattestation/reconcile/resendPASS,Codex0RPC.

## Hiện hành — 30/11/2026, probe cũ failparser; đã sửa review tool

ActualCPUprobe fail trước hash vì thiếu `--` trước Pythonflags, không phải lỗi model. Cleanupmin0/quiescence đạt;0functioninput/modelcall, cóCPUwarm/billingunknown, chưaattestsource. Đã sửaargv và2realClickparserregressions; Main27PASS0,235s/independent27PASS0,233s, khônginvoke/RPC. Không production/receipt/budgetchanges. **[AG_RUN hiện hành](../reviews/cm4_gen88_probe_cli_fix_20261130/AG_RUN.md)** dùng output mới `cache/cm4-gen88-cpu-source-probe-20261130-cli2`,giữfailedreceiptscũ. [REPORT](../reviews/cm4_gen88_probe_cli_fix_20261130/REPORT.md). Chưaredeploy/recovery/model; gen88audit/remaining903/7/8/cache10/grants/unknowns giữ. ProbePASS vẫn chưachoresend;Codex0remote.

## Hiện hành — 30/11/2026, gen 88 full audit/replay PASS

Đủ5.140files/1.149GB/1.621seals; Mainactualaudit100,111sPASS, DB1696events/hash3715a374...,full/incrementalusage/final/prediction/prefixparity.27newresponses/actions raw/schema/aliasesverified;28attemptedpayloads exacttokenizer/prompt/cap verified. State426requests/420actions,153decisions/132unresolved,prediction004268; lastunknown1695 không action/exposure mới. Cache10còn/helper32khôngtínhtiềnlại; remaining903controller/7embed/8rank. Giữreserve2325/1024/cjson1/dee22/grants; chưasemantic/gold/resumePASS.

**[AG_RUN hiện hành](../reviews/cm4_gen88_state_audit_20261130/AG_RUN.md)** chỉ probe197codefiles trên CPUdeployment cũ: tạmminCPU1→0/quiescence, history/function/taskpins,0functioninputs/model/GPU. CóCPUbilling/autoscalermutation,khônglabelreadonlytoànbộ. Khôngredeploycheckpointfixtrướcprobe hoặc tải/cutover lại. [REPORT](../reviews/cm4_gen88_state_audit_20261130/REPORT.md),[audit](../reviews/cm4_gen88_state_audit_20261130/audit.json). Chưa contract pre-effect-aborted/successor; currentunknown vẫnguardblock, khôngoldrecovery/fakesuccess/usage0/resend. Codex0RPC/productionchanges tronglượt này; offline tests/review ghi validation.

## Hiện hành — 30/11/2026, checkpoint race/diagnostic đã sửa local

Quickcollect thực tế PASS hash 10files/13MB, gen84–88/prompt/schema/source pins; evidence hỗ trợ mạnh pre-SDK checkpoint failure có điều kiện deployment invariants. Underlying exception cũ chưa có, không đổi oldunknown/reserve hoặc resend. Đã tái tạo và sửa telemetry-append race cho đúng3path; state/DB/evidence giữ strict. Giữ phase/source/errorcode của checkpoint trước ACK lỗi, không log payload/credential hoặc thay policy transport/budget/model. Main57testsPASS1,205s; independent acceptance trong validation mới. Chưa cloud deploy/test.

**[AG_RUN hiện hành](../reviews/cm4_checkpoint_failure_diagnostics_20261130/AG_RUN.md)** chỉ exporter gen88 `--resume`: đã prefill local4.755files/757,6MB theo hash, còn385files/391,7MB. Không inference/deploy/upload18GB/cutover lại. [REPORT](../reviews/cm4_checkpoint_failure_diagnostics_20261130/REPORT.md),[audit](../reviews/cm4_checkpoint_failure_diagnostics_20261130/audit.json). Chờ fullgen88 để audit DB1696/replay/cache/lineage trước successor; allowance903/7/8,10readycache/1blocked/unknowns/grants giữ. Codex0RPC/inference.

## Hiện hành — 30/11/2026, actual account migration đạt; request28 unknown

Mục này thay lệnh cutover/recovery cũ. Receiptlocal xácnhận actualmigration1.583events/pendinglocalaction98,baseline398requests/393actions.11files18,081GBđãupload;27newactions/28requests,113.348in/2.217outknown,1unknown,0newhelper/1cacheread. Cumulative426req/420act,prediction004268.txt,safe_to_resume=false;remaining903controller/7embed/8rank,10cacheready/1blocked. Gen88SHA44a54765.../5.140files/1,149GBtheoAG,chưalocal.

**[AG_RUN chỉ đọc](../reviews/cm4_account_submission_unknown_20261130/AG_RUN.md)** lấy effect28/currentraw/manifest nếu có,recentgenmetadata vàCPUgraph,rồidừng;khôngdeploy/upload18GB/resend/freegrant. Productionunchanged,27localtestsPASS+actuallocalreceipt/caps/cacheauditPASS;reviewerđộclậpusage-limited,chưareviewPASS. [REPORT](../reviews/cm4_account_submission_unknown_20261130/REPORT.md),[audit](../reviews/cm4_account_submission_unknown_20261130/audit.json). Tái tạo cho thấy modal_submission_uncertain/call_idnull cóthể là checkpointtrướcSDK,SDKhoặccheckpointsauhandle;chưachốtrootcauseactual. Giữreserve2325/1024,cjson1/dee22,campaignfloor2.840.156in/58.592out;Codex0RPC/inference.

## Hiện hành — 30/11/2026, runner chuyển tài khoản đã triển khai local

Workspace `vanmmm400/main` đã deploy4 apps và có4 IDs mới. Đã triển khai import1.583 events và pending action98, normal dispatch trước model mới, current/historical pin separation, helper carry và cumulative budgets.5 actual tests PASS379,004s;3 regressions PASS82,383s;10 acceptance tests độc lập PASS và Main10PASS1,016s;12 scoped regressions PASS1,237s. Worker không mạng xác nhận398 requests/393 actions/142 decisions/125 unresolved, prediction004268.txt.

**[AG_CUTOVER](../reviews/cm4_modal_account_migration_20261130/AG_CUTOVER.md)**: CPU redeploy → upload18,081GB → source terminal proof → bind/submit một lần/collect. [REPORT](../reviews/cm4_modal_account_migration_20261130/CUTOVER_REPORT.md), [validation](../reviews/cm4_modal_account_migration_20261130/CUTOVER_VALIDATION.json). Bundlef1288b99...,197 code pins/512KB overlay; plan `cache/cm4-account-cutover-20261130`, target `cpu-account-vanmmm400-20261130-01`. Chưa admission/transfer/inference bởi Codex, terminal proof chưa bind, actual cloud migration chưa chạy. Remaining931/7/8 không reset khi đổi account. Pending/empty/expired terminal graph nguồn thì dừng trước submit.

## Hiện hành — 30/11/2026, actual gen300 audit đạt; chuyển account đang chuẩn bị

Backup2.870file/533MB/907seals và5GBsnapshot hash PASS. DB1583 xác nhận request398 success receipt/pending local cites_other043919, không unknownreceipt hoặc activeaction. Remaining931req/932actions trước pendingdispatch, helper7/8;cachelegacy2/4new7/16 đãconsume. Campaignfloor2.726.808in/56.375out.0 Codexremote/dispatch/productionpinchanges.

**[AG_NEXT](../reviews/cm4_modal_account_migration_20261130/AG_NEXT.md)** thay export cũ: exactoldinput fence → userlogin → targetidentity → deploy/capture4IDs rồi dừng, chưa upload/submitmigration. [Audit/report](../reviews/cm4_gen300_migration_audit_20261130/REPORT.md), [post-backup](../reviews/cm4_modal_account_migration_20261130/POST_BACKUP.md).6prep+4audit testsPASS; independenttoolreviewPASS. Chưa có targetworkspace/IDs, chưa tích hợp runnerpending1583/current-historicalpin separation. Old cancellationACK không phải terminalreceipt; giữoldowner/grants.

## Hiện hành — 30/11/2026, chuẩn bị đổi tài khoản Modal sau quota interruption

AG báo recovery thành công source377/call300 và98 provider outputs mới, rồi oldaccount hết usage; gen300 seal b7db2c39.../2.870 files/533MB giữ. DB/action98/cache counts chưa có local, old CPU backendpending không phải terminal. User muốn tài khoản mới hoàn toàn, chưa tạo/đăng nhập và sẽ làm sau.

Đã chuẩn bị review-only checkpoint/snapshot backup tools,15 offline tests PASS và review độc lập đạt.0 Codex remote/deploy/inference/profile changes. **[AG_RUN hiện hành](../reviews/cm4_modal_account_migration_20261130/AG_RUN.md)** chỉ backup oldprofileaitestvip1 rồi dừng. [PLAN](../reviews/cm4_modal_account_migration_20261130/PLAN.md), [REPORT](../reviews/cm4_modal_account_migration_20261130/REPORT.md). Cutover chờ actualsource DB audit, old fencing vànewworkspace/runtime IDs; giữ historical seals/cache/grants/campaign/caps, không dùng runner377 nguyên trạng hoặc fresh budget trên account mới.

## Hiện hành — 30/11/2026, recovery377 đã triển khai và kiểm local

Đã nối receipt đối soát append-only, replay/exposure/guard/query projections, worker normal conclude trước model mới, source proof, historical cache/helper carry và service/grant/CLI riêng. Không sửa source1190, không gửi lại call300 hoặc tính lại16 cache. Request300 giữ, action294→295, decisions100→101/unresolved89→90, prediction004268.txt trong worker test không mạng/model.

36 test riêng biệt PASS, review độc lập đạt trong phạm vi đã kiểm. Allowance reporting cuối đã kiểm nguồn thật: còn1029 controller/7 embedding/8 reranker, cumulative enforcement giữ nguyên. [REPORT](../reviews/cm4_cloud_recovery_20261130/REPORT.md), **[AG_RUN chạy tiếp thật](../reviews/cm4_cloud_recovery_20261130/AG_RUN.md)**. Bundle cuối `cache/cm4-modal-overlay-20261130-recovery-final` SHA9f6f8052..., plan `cache/cm4-cloud-recovery-20261130-final`, target `cpu-recovery-20261130-01`. Các namespace trung gian0 admission, giữ làm lịch sử.

Chưa deploy/remote/inference bởi Codex. AG deploy CPU/upload~20MB/release đúng terminal owner/submit một recovery/collect cùng call. Lỗi giữ owner/grant và dừng, không tự retry hoặc reset budget. Chưa chứng minh actual cloud recovery hoặc chất lượng COLIEE từ local tests.

## Hiện hành — 30/11/2026, audit gen377 và raw call300 đạt offline

Đã kiểm đủ1.492 file/302.576.874 byte và514 seals; replay1.190 events, DB/final/unknown giữ nguyên. Raw call300 đã bind đúng prompt/schema/token/aliases/refs nguồn, qua native host validators trong projection bộ nhớ, chưa dispatch. Model unresolved cho023642.txt; chưa semantic/gold/F1. Code sourcebundle193 hashes khớp checkout.

Đính chính cache theo durable receipts và review độc lập: legacy1/4 consume/còn3; wave mới3/16/còn13. Giữ16 cache/32helper records; helper caps23/24 đã dùng16/16, còn7/8. [REPORT](../reviews/cm4_gen377_reconciliation_20261130/REPORT.md), [audit cuối](../reviews/cm4_gen377_reconciliation_20261130/audit-reviewed.json), [RECOVERY_PLAN](../reviews/cm4_gen377_reconciliation_20261130/RECOVERY_PLAN.md). Lượt này không sửa production,0 remote/inference. Việc tiếp theo là triển khai recovery event/lineage/journal carry trước remote resume, không chạy lại download hoặc call300. [AG_RUN hiện hành chỉ offline](../reviews/cm4_gen377_reconciliation_20261130/AG_RUN.md).

## Hiện hành — 30/11/2026, tải tiếp checkpoint sau khi lấy raw call cũ

Đã lấy raw call cuối: stop, 6.401 input / 151 output token; chưa kiểm đủ binding hoặc dispatch. Gen377 có 1.049 file đúng hash/size, thiếu 443 do race resolve/mkdir Windows. Review downloader đã sửa và thêm `--resume` tải thiếu; 7 test PASS, reviewer độc lập kiểm đạt. Không đổi production hoặc gọi remote trong lượt Codex này.

**[AG_RUN hiện hành](../reviews/cm4_checkpoint_download_resume_20261130/AG_RUN.md)** chỉ tải tiếp đúng partial export. [REPORT](../reviews/cm4_checkpoint_download_resume_20261130/REPORT.md), [audit](../reviews/cm4_checkpoint_download_resume_20261130/audit.json). Giữ owner/grants, 16 cache và unknown history. Chờ đủ checkpoint để reconcile call cuối và triển khai recovery; chưa chạy tiếp CPU.

## Hiện hành — 30/11/2026, full run bị Modal CPUpreemption sau75controller/16wave

AGrun cpu-full-20261130-02 materialize16embedding+16rerank/75controller thànhcông;lastcontroller76/tổng300 bịCPUinterrupt,callIDđãcó. Modalautorestartbịownerchặnkhônggửitrùng. Gen377sealce6b295f.../seq1190/1492file theoAG;0/16cachemớitiêuthụ,legacy4/4done. Decisions100/89unresolved/prediction004268,chưagold/F1. [Report](../reviews/cm4_cloud_preemption_20261130/REPORT.md),[audit](../reviews/cm4_cloud_preemption_20261130/audit.json).

Codexgen20rawproofthật887PASS/savedreceipt audit,gen377rawchưaởlocal. Next **[AG_RUN read-only](../reviews/cm4_cloud_preemption_20261130/AG_RUN.md)**:getexistingGPUfc-01M8MB3VT4B96TA1X6JNY0T9SQ/exportsealed3770newprovider/CPUspawn;khôngreleaseowner/grant/resubmit/tínhtới16wave.4evidencetooltestsPASS. RemainingAG-derived1029controllerrequest/7embed/8rankđãtrừunknownreserve,floor2.295.543in47.802out+unknowns3. GPUcapacitywaitvẫnchi phối,dense16query32,112s;preemptionlivenessrecoverychưatriểnkhai,billingunknown.

## Hiện hành — 30/11/2026, manifestfix full resume sẵn sàng

Lượt full target01 dừng trước provider do đọc request manifest từ `native` thay vì `native/session`; fixture cũ mô phỏng cùng lỗi nên bỏ sót. Metadata gen20 thật SHA480407.../74file xác nhận đúng 4 session manifests. Đã sửa một production file, fixture và decoy test; **25 scoped tests PASS**, reviewer kiểm 8 actual receipts và real inventory. Raw887 thật vẫn cần kiểm đầy đủ.

[AG_RUN mới](../reviews/cm4_cloud_manifestfix_20261130/AG_RUN.md), [REPORT](../reviews/cm4_cloud_manifestfix_20261130/REPORT.md), [validation](../reviews/cm4_cloud_manifestfix_20261130/validation.json). Bundle **da6553107619334162a05817**, plan `cache/cm4-cloud-manifestfix-20261130`, target `cpu-full-20261130-02`. AG exact owner release → bind-source tải ~129MB/genuine source proof local trước deploy CPU → small upload/full successor/collect cùng call. 0 Codex remote/provider; remaining1105/23/24, source/floor/unknown/grant nguyên. Không thêm smoke, không bypass proof, không reset ngân sách. Lần lỗi170,410s clientwall/billingunknown vẫn được báo.

## Hiện hành — 30/11/2026, resume887/full bounded local gate đạt

Triển khai auditedsourceCP20/hash/blob/raw887proof→successornewrun/exact2–887/unknown871giữ/costsmokecharge1lần/oldgrantretained/successorgrantmộtlần. Inlinepreparetrướchelper/model;initialcache3ready16missing1blocked,materialize16 +nativeđếnterminal trongremaining1105controller/23embed/24rank. Khônglặpsmoke/freshrestart/resetbudget. Helperwholeburstcapacity tránhspawnprefixmớichạmcaps.

**88PASS/2SKIP/0fail**;independentreview/testPASS. Testmigration dùngactualparent870+synthetic4,sourcecloud887chưalocal;AGbind-source thật vàjobfullproofbeforeproviderbắtbuộc,khôngclaimLinuxmigrationđãđạt. [Report](../reviews/cm4_cloud_full_resume_20261129/REPORT.md),[AG_RUN](../reviews/cm4_cloud_full_resume_20261129/AG_RUN.md),[validation](../reviews/cm4_cloud_full_resume_20261129/validation.json). Bundle6fbbc6ddbbfff9e3bd23a2ff,overlay204.800B/~19,51MBsmallupload,tái dùngtar/snapshot. Preparedplan cache/cm4-cloud-full-resume-20261130/0admission/0Codexremote. AGread-onlybindsource→deployCPU/smallupload→onefulljob/collectsamecall;khôngGPUscaler/gold. Wholecase/semantics/throughput/billingvẫnchưađo.

## Hiện hành — 29/11/2026, actual native smoke4 integration đạt

Callfc-01M8KTP75ZAS3FPHCG8SQH2TGE:cleanpartial/errornull/4request4action,14.993in269out,1cachehit/0embedrank. Counters224/219,campaignfloor1.637.426in41.605out+unknowncũ,3ready16missing1blocked,prediction004268. [ActualREPORT](../reviews/cm4_cloud_native_smoke4_actual_20261129/REPORT.md),[savedreceiptaudit](../reviews/cm4_cloud_native_smoke4_actual_20261129/audit.json). AGbáo887events/gen20/4effectsclosed/70decisions;rawDB/tracechưaCodexdownloadvàolocalcache.0productionchange/provider tạiCodex.

558,318sclientwall,setupextract/modelstartupchi phối;provider47,510slàPython generatewallkhôngGPUkernel;remotewaitcócheckpointcommit,khôngquyresiduallàqueue. Smoke4đãdùngxong,khônglặp. Fullrun còn cần auditedmigration/resume887 vàmaterialize16,tránhfreshrestart/resetgrant/mất4calls. Safe_to_resumefalse làguardhiệnhành;chưacode/openfullscope/qualitygate.

## Hiện hành — 29/11/2026, native smoke4 prepared; chưa AGsubmit

User yêu cầu lệnhsmoke: localplan/config cache/cm4-cloud-native-smoke4-20261129/0admission/provider. Samebundle188d41bd41447fa4647d689a/samecloudruncheckpoint cpu-mount-20261129-201223,noredeploy/bundleupload. Scope4controllermax/0embedding0rank/cache-only/materializationfalse;campaignallowancekhôngtăng/unknowncũgiữ. [AG_RUN](../reviews/cm4_cloud_native_smoke4_20261129/AG_RUN.md). Review-localdispatch5testsPASS(fakeSDK),mới chuẩn bịlệnh;AGsubmit/collectsamecall rồi báo/dừng,chưafull16/auto-resumelive/qualitygate.

## Hiện hành — 29/11/2026, cloud continuation CPU gate PASS

Savedresultcallfc-01M8KQ0TN1CTK5MVTTN0FBSBQ7/run cpu-mount-20261129-201223 đạtPASS_CLOUD_CONTINUATION_PREFLIGHT. Auditlocaldescriptor/pins/baseline220/215/ceilings1329/1324/seed870+unknown871/cache4/16/1/token4169/prediction004268/campaignPASS;parent69pairs=1B7other61unresolved,sourcehash/historynguyên. Snapshotlegacy_data_matchtái dùng5,05GB,datalogicalkeykhớp;0newmodelcalls/tokens. ActualREPORT/[audit-final](../reviews/cm4_cloud_continuation_actual_20261129/audit-final.json) phânbiệtsavedreceiptsvớirawcloudproofAGbáo.

CPUclientwall362,483s (~6phút),lookup17,536sbao gồmhash15,068s,preflight78,004ssubstage;khôngphảiperquery/GPU/throughputbenchmark,billingunknown. ĐãxongmountfixAG_RUN,khônglặpCPUgate. Đềxuấtbướctiếpnative4controller/cache-only/0helpers,chưapreparegrant/submittrongaudit;khôngfull16/freshcase/budgetreset. Auto-resumeproviderxuyêncontainer/wholecase/semanticqualityvẫnchưađạt.

## Hiện hành — 29/11/2026, cloud preflight mount lỗi; local mountfix đạt

AGdeploy/uploadreferencePASS (~19,47MB/0tarupload);CPUcallfc-01M8KMGJTV3V0HEYNP7Y3R2JN1failSnapshotReuseError sau~128s/extract do trustedmountroot symlink. ChưaQdrant/continuation/model. Ownergiữ/Statetrống/tasks0 doAGbáo;Codexchỉsavedreceiptaudit0remote. Đãsửariêngsnapshots.pyso với continuation2,canonicalroot+descendantguardsgiữ;51PASS/2real-symlinkSKIPdoWindowsprivilege. Newbundle188d41bd41447fa4647d689a/cache/cm4-modal-overlay-20261129-mountfix;tar12GB/snapshot/data_key/budgets/unknown/historynguyên.

[Report](../reviews/cm4_cloud_mountfix_20261129/REPORT.md), [AG_RUN mới](../reviews/cm4_cloud_mountfix_20261129/AG_RUN.md):quiescentcheck/exactterminalownerexplicitrelease→CPUdeploy/smallupload→mộtcontinuationpreflight0model→samecallcollect→báo/dừng. Khôngnative/materialize16/scaler/auto-resend;actualmountfixLinuxchưachạy,tốcđộ/billing/qualitychưanghiệmthu. LượtCPUfailvẫntính130,985sclientwait,billingunknown.

## Hiện hành — 29/11/2026, local continuation/cache gate đạt; chuẩn bị CPU cloud preflight

64 tests PASS, real Engine prepare 4.169 token/100,776s, chặn toàn network/provider0attempt. Snapshot key theo data thay vì bundle code, reference upload giữ tar12GB ở diskfix; cache bridge4ready/16missing/1blocked; helperwaves dùng chung budget/checkpoint/raw/samecall và mới có offline fullwave/resume evidence. Child giữ prefix870, thêm operationalunknown871, giữ69decisions/evidence/controller220/215; ceilings1329/1324, unknown cũ/reserved69 nguyên. Không freshrestart/budgetreset/resend.

[Report](../reviews/cm4_cloud_continuation_20261129/REPORT.md), [AG_RUN](../reviews/cm4_cloud_continuation_20261129/AG_RUN.md). Overlayfinal `cm4-modal-overlay-20261129-continuation2`, bundle `61edec936aeced3ff9aad1c9`, 163.840Bcode/~19,47MBuploadsmall, reuse diskfixtar/snapshot. AG chỉ CPUdeploy/uploadreference/continuationpreflight0model/collectsamecallrồibáo; Codex0remote. Chưa Linuxnewruntime/speed/billing/modelquality/auto-resumelive xuyêncontainer. Nativeinference/materialize16querychưabật. Finalrealprepare phát hiện/sửa propositionNone; failed child vàoverlay1 giữ, khôngsửaoldreports.

## Hiện hành — 29/11/2026, di chuyển dữ liệu/retrieval lên Modal đã qua rehearsal thật

`PASS_CLOUD_RECORDED` 4/4 query, 0 model call/token mới. Audit local saved receipts và 230 passage/194 án PASS; hash/spans/ordered documents khớp. AG báo cloud Qdrant 415.693 point full-verified và snapshot 5,05GB đã lưu; deploy/upload/rehearsal đạt. [Actual report](../reviews/cm4_all_modal_actual_20261129/REPORT.md), [audit](../reviews/cm4_all_modal_actual_20261129/audit.json).

Replay 21,513 giây gồm setup; query timers 7,549 giây. Toàn CPU rehearsal quan sát ~29 phút, gồm dựng/verify DB/snapshot; BM25 reused từ prepared gw3. Chưa native/model/full-case/speedup/billing acceptance. Giữ snapshot/volumes, không upload hay replay lại chỉ để thêm PASS. Live cache consumer false, c3full/M3/cjson1 unknown giữ. Bước tiếp đề xuất: snapshot reuse theo data pins, cache integration và explicit unknown continuation; chưa mở request hoặc sửa production trong audit này.

## Hiện hành — 29/11/2026, diskfix sẵn sàng; chưa deploy lại

Image env fix đã build PASS tại AG, nhưng đăng ký Function bị bác vì explicit disk 100 GiB. Đã bỏ request disk, dùng default quota, giữ CPU 4 core/RAM 16 GiB; SDK thực gửi disk None → 0. Free-space guard kiểm trước extraction với floor bảo thủ 64 GiB. **44 test local PASS**; overlay mới 51.200 byte, metadata khoảng 19,36 MB, tái dùng tar 12,4 GB. [Báo cáo](../reviews/cm4_all_modal_diskfix_20261129/REPORT.md), [AG_RUN hiện hành](../reviews/cm4_all_modal_diskfix_20261129/AG_RUN.md).

Chưa deploy/upload/provider call tại Codex; actual registration/replay chờ AG. Quota khác dung lượng SSD giữ riêng, guard chưa phải peak đã đo. Campaign/unknown cũ giữ, không resume c3full hoặc đổi GPU model/scaler. AG_RUN imagefix đã được đánh dấu lịch sử.

## Hiện hành — 29/11/2026, image build-order fix + overlay ready

AG pack11,5GiB thành công nhưng deploy lỗi env sau localmount. Đã sửa và thêm negative/positive test bằng guard thật SDK;40testPASS. Reuse tar12,4GB, overlay51.200B/3codefiles và19,36MBmetadata, khôngcopy/repack/xóabase. [Report](../reviews/cm4_all_modal_imagefix_20261129/REPORT.md), [AG_RUN hiện hành](../reviews/cm4_all_modal_imagefix_20261129/AG_RUN.md).

Actualoverlay/codehash/base-manifestcopy/campaignunknown độc lậpPASS; basearchive chỉchecksize/mtime, cloudphảiverifyfull. Chưanewdeploy/upload/CPUruntime hoặcmodelcalls trongCodex. AGdeployCPU/uploadlầnđầu/replay4query0GPUrồibáo; vẫnkhôngresumec3full/unknown hoặcđổimodel/scaler.

## Hiện hành — 29/11/2026, code chuyển host/retrieval/Qdrant lên Modal đã chuẩn bị

User chọn đưa toàn runtime lên Modal. Thêm CPU app/coordinator, portable bundle, loopbackQdrant cache-only restore/fullverify/snapshot, replay4query, checkpoint/effectjournal và freshnativeentrypoint. 26 local tests PASS; dependency46.419files/~11,50GiB;13syntaxfiles/SDKimportPASS. Chưa upload/deploy/actualLinux hoặcGPUcalls. [Báo cáo](../reviews/cm4_all_modal_20261129/REPORT.md), [lệnhAG](../reviews/cm4_all_modal_20261129/AG_RUN.md), [kế hoạch](plan/CM4_ALL_MODAL_RUNTIME_20261129.md).

ĐợtAGđầu chỉCPUrehearsal0modelcalls. Oldunknown giữ; khôngresumec3full/freshrestartngầm;112gw3files/5sourcesgiữ. LiveHiddenCacheimport vàschedulerpublishconsumerchưaenabledcloud; khôngclaim toànán/speed/billingđạt trướcactualreceipts. Theo phâncôngCodexcode/local,AGdeploy/run.

## Hiện hành — 29/11/2026, tối ưu local thử nghiệm đạt parity

Adapter opt-in `full_search/local_fast.py` đã kiểm local trên cùng 4 query và embedding gw3, 0 provider. Warm comparison **10,892 → 9,556 giây (~12,3%)**; bản cuối optimized 9,101 giây. Khởi tạo riêng 33–50 giây; không coi 100 → 9 giây lịch sử là code speedup vì cache ấm ảnh hưởng lớn. 12 test PASS, final 8 lượt query giữ kết quả/nguồn/offsets/passage; 112 file gw3 và 5 source gốc không đổi. [Báo cáo và evidence](../reviews/cm4_local_retrieval_20261129/REPORT.md).

Chưa bật adapter trong native/scheduler đã seal, chưa chạy Modal hoặc xử lý unknown c3full. Live rollout cần bind hash adapter trong namespace mới; giữ cache đã trả tiền. Số đo hiện chưa cho thấy cần chuyển retrieval lên Modal; chưa có benchmark toàn án hoặc query mới chưa ấm.

## Hiện hành — 29/11/2026, gw3 đạt reuse/cache; tốc độ còn nghẽn

4 embedding + 4 rerank thành công, 4 cache item, không có unknown mới. Audit local khớp 32 RPC JSON seal, 20 item JSON seal, vector attestation, score mapping và source hash/offsets. Tổng 1.264,369 giây; rerank chiếm 896,275 giây trong khi inference tổng 5,080 giây. AG ghi log chờ GPU_L4; chưa có billing hoặc phép so sánh cùng query để chốt tăng tốc. [Báo cáo và audit](../reviews/cm4_gpu_wave_actual_20261129/REPORT.md).

Đợt mới 71.341 input / 0 output. Campaign đã biết 1.622.433 input / 41.336 output, giữ hai unknown cũ. Bốn cache item chưa được model xét; còn 16 query chưa tính và 1 need bị chặn. C3full nguyên trạng, chưa bật native worker hoặc chạy thêm provider. Không chạy lại gw3; cần xử lý chờ GPU đầu đợt và unknown trước bước tiếp.

## Hiện hành — 29/11/2026, gw2 scaler lỗi trước RPC; gw3 sẵn chạy lại benchmark

Gw2preflightPASS nhưngsetupscalergọiSDKmethodthayvìClsinstance→InvalidError/0RPC/0usage,khôngcóđotốcđộ. Codexđãsửaproviders same-instancepin→instance.update_autoscaler,giữmethod.spawn/cap/exclusiveflag/model. 17scheduler+35regressionPASS,3newSDKcontractregressions;0Codexremote.

Freshcache/gw3ready0admission,20eligible/1unknownblocked,same4sample411input,max4embed4rank0controller. Gw2artifacthashgiữ,appendretirement/grantlineage0submission;khôngunknownrelease. [AG_RUN hiện hành](../reviews/cm4_gpu_wave_scalerfix_20261129/AG_RUN.md),[report](../reviews/cm4_gpu_wave_scalerfix_20261129/REPORT.md),[validation](../reviews/cm4_gpu_wave_scalerfix_20261129/validation.json). Khôngrunoldgw2/c3full/full20 hoặcdeploy;actualspeed/scaler/GPUbenchmark/wholecasechưađạt.

## Hiện hành — 29/11/2026, GPU wave local đạt, gw2 sẵn benchmark

Đã triển khai hiddenmaterialization scheduler/durableRPC/queryvectorattest/DualSearchpreparefinish/cachepublishhook và workflowcachecapacity, giữmodel/prompt/P2/nguồn/retrievalranking. 14scheduler+35regressionPASS;4searchactual/frozenoracleexact,constructorrealindex/source/CPUlexicalPASS7708/415693 vớiQdrantstub. Giữruntime.py/hybrid.pybyteexactacceptedproof,adapterriêngkhôngbypass. FinalMainvìtesterhếtquota;Codex0provider/deploy/scaler/gold.

**cache/gw2 ready0admission**,20eligible/1unknownblocked;grantchỉ4embed4rank/0controller,411embeddingtokens,singletonburst. [Report](../reviews/cm4_gpu_wave_20261129/REPORT.md),[AG_RUN hiện hành](../reviews/cm4_gpu_wave_20261129/AG_RUN.md),[validation](../reviews/cm4_gpu_wave_20261129/validation.json). Khôngpreparelại/gw1/c3fullresume/full20/tensorbatchlớn;unknownc3fullgiữ,nativepublishhookchưabậtwholecaseworker. BướctiếpAGbenchmark4đoactualwall/instances/peak/allocatedseconds vàreceipts, rồi mớigateđợtlớn/cleanworker;chưaclaimspeedup/billing/semantic/F1.

## Đề xuất — 29/11/2026, tối ưu lịch GPU sau khi user ngắt vì chậm

Main+hai subagent phản biện/chốt [gom compute theo đợt cho một án](plan/CM4_GPU_PHASE_SCHEDULING_20261129.md): hidden materialization closure-approved queries, embedding→CPUfullsearch→rerank→controllerreview, model chỉ nhận ToolResult khi search action hợp lệ.21approved/validboundpermits/1977tokens,20eligible1908tokens và1unknownblocked; không chỉ giữ3GPU nóng hoặccohost. [Thảo luận](../reviews/cm4_gpu_scheduling_plan_20261129/DISCUSSION.md),[feasibility](../reviews/cm4_gpu_scheduling_plan_20261129/feasibility.json). **Chỉ lập phương án,0productionedits/deploy/provider**, chưabenchmarkspeedup. Bướcđượcđềxuất: journal/recovery+offlineparity→4querybenchmark→đợtremaining. Trạngtháic3fullactiveunknown giữ nguyên.

## Hiện hành — 29/11/2026, c3full bị ngắt; giữ unknown embedding

AuditlocalPASS870events/507prefixgiữ;91controllernewsuccess,90actioncompleted,activesearchseq870. Embed4completed304input+1started/reserve69chưareceipt/callID;rank4completed62813input. Còn1109controller27embed28rank,nênđâykhôngphảibudgetstop. Outeradmitted,chưafinal/result,safe_to_resumefalse;khôngrun/recover/xóaadmission hoặcđánhgiágold.

Canonical69decisions(1select/7other/61unresolved),prediction004268;AG62decisionskhôngkhớpheadcuối. Campaignknown1551092input41336output11060740.613223ms+2unknown;charged291ctrl10embed8rank. [Audit/report](../reviews/cm4_citation_completion_interrupted_20261129/REPORT.md). 0Codexprovider/productionfix/deploy;oldAG_RUNđãđánhdấukhôngdùnglại. Cầnđốisoátreceipt/activeactionvàchuẩnbịprotocoltiếp,ưu tiênlifecyclechờGPUcóđo/idlecost;khôngmởP2semanticrepair hoặcgompha/cohosttựđộng.

## Hiện hành — 28/11/2026, c3full sẵn sàng chạy nốt án065831

Theo user “làm đi/tiếp tục”, đã triển khai one-off budget continuation từ exact c3c2, giữ507prefix/129requests124actions/31decisions/full21403survey/4query39pairs, identical solver/baseline/model/evidence/host. Fresh **cache/c3full ready/0admission/provider/cost**, first2254tokens. Grant mới1200controller/32embed/32rank, không resetold200charged hoặcunknowncjson1; không cộng helperallowance cũ chưa dùng lầnhai.

97P3localtestsPASS, Main hoàn thiện do subagents hếtquota; không independentfinalreview hoặc modelgenerationPASS. [Report](../reviews/cm4_citation_completion_20261128/REPORT.md), [validation](../reviews/cm4_citation_completion_20261128/validation.json), [AG_RUN hiện hành](../reviews/cm4_citation_completion_20261128/AG_RUN.md), [plan](plan/CM4_CITATION_SINGLE_CASE_COMPLETION_20261128.md). AG chạy1job rồi terminal-onlyofflineevalgold/funnel/P/R/F1/cost. Khôngpreparenewagain/deploy/canary/oldrun/retry/autofork/capextension; absoluteonecase chưaquality/wholecase/G5. Codex0remoteoperations.

## Hiện hành — 28/11/2026, actual c3c2 chạy ổn định và dừng đúng cap

**60/60 controller mới stop/schema/compact-policy PASS**, output 30–216, 0 length/retry/unknown mới; 3 embedding/M3+Qdrant + 3 rerank L4 thật thành công. Audit local PASS 244 raw seals, request binding/schema, decision refs/source hash/offsets, seed prefix và delta accounting; kiểm read-only độc lập khớp. Không sửa production hoặc gọi provider từ Codex.

Run terminal `partial/budget/controller_request_cap`, không error; safe_to_resume false/whole_case_complete false. Survey full giữ; 31 quyết định = 1 cites_B + 4 cites_other + 26 unresolved, prediction kế thừa `004268.txt` pending. Còn 25 approved needs chưa tìm và 8/39 cặp chưa kết luận; 3 query partially_resolved + 1 chưa closure, cả 4 chưa resolved. P2 risk accepted giữ; runtime PASS không phải semantic/gold/F1 hoặc hoàn tất P3.

Delta 313.219 input/5.345 output/3.430.399,187343 ms. Campaign known 1.092.647 input/34.120 output/7.351.790,802041 ms + cjson1 usage unknown riêng. Controller **200/200 charged (199 known + 1 unknown), còn 0**; embed 5/16, rank 4/8. [Report](../reviews/cm4_citation_compact_pipeline_actual_20261128/REPORT.md), [audit](../reviews/cm4_citation_compact_pipeline_actual_20261128/audit.json), [remaining work](../reviews/cm4_citation_compact_pipeline_actual_20261128/remaining_work.json). AG_RUN đã dùng; không run/recover/fork/tăng cap tự động. Các checkpoint phía dưới chỉ là lịch sử.

## Hiện hành — 28/11/2026, compact policy đạt actual; chuẩn bị pipeline tiếp

cjson2actualPASS166output/stop/schema/effectivepolicyxgrammarTrue0.1.33appf75/rawcompact/noaction. cjson1cancelAPIack nhưngusageunknown/reservation1retained,không0. [Actualaudit](../reviews/cm4_citation_compact_actual_20261128/REPORT.md). Knownfloor779428input/28775output +unknown riêng,chargedcontroller140/còn60.

Fresh **cache/c3c2**ready/0newadmission/provider/cost,firstB047054/input6717,69inheritedrequests/64actions/5decisions/full21403survey/1query9candidatesgiữ. Newcaps60ctrl14embed7rank;workerpinexactcompactpolicy/raw-beforevalidate,outercostfreshdelta.89unitPASS+constructor/loop/fakeRPC1action/reopenPASS(70/65),khôngactualchildgeneration/semantic/wholecasePASS. [AG_RUN hiện hành](../reviews/cm4_citation_compact_pipeline_20261128/AG_RUN.md),[validation](../reviews/cm4_citation_compact_pipeline_20261128/validation.json),[report](../reviews/cm4_citation_compact_pipeline_20261128/REPORT.md). Mainreviewvàimplementerlocal,reviewerđộc lậphếtquota. Khôngrun/recoverparent/probe/deploymới,AGchạy1joblimit1,max60requests,cóthểbudgetpartial.

## Hiện hành — 28/11/2026, sửa deploy mode compact canary

AGcompactv2startupcrash-loopModuleNotFoundError'app',cjson1pending/noraw/result;chưatestđượcdecoderflag. Rootlệnhdeployfile-pathdoCodexđưa khônghợpimagepackage-only,đãsửamodulemode`modal deploy -m pipeline_v2.deployments.modal_qwen36_27b.app`;offlinepackagingrepro2PASS. Giữapp/probeoldhash/plans,khôngđổimodel/cap/P2/waitGPUdeadline. [Recoveryreport](../reviews/cm4_citation_compact_recovery_20261128/REPORT.md),[AG_RUN hiện hành](../reviews/cm4_citation_compact_recovery_20261128/AG_RUN.md).

AGđượcgiaoexactcallcancel/APIack→stopoldtaskclient→moduledeploy→hydratepin→freshcjson2/1call;cancelerrorchặntiếp,unknownusagekhông0. Newrecoverhelper/fake5testsPASS,namespaceoldreadonly;remaining61reservationstrướcreplacement/60sau. Codex0remoteoperations,chưacancel/get/deploy/prepareactualcjson2. P3vẫnstucktạipredecodecanary,chưawholecasecomplete;knownhist772711input/28609output+cjson1unknown riêng.

## Hiện hành — 28/11/2026, whitespace truncation và compact JSON config

Actualc3c1firstnewrequest69length1024/0actions,raw463prefixthiếurootbrace+2559spacesLF. Fork/costdelta/checkpointgiữ;total138controller+2embed+1rank/772711input/28609output,còn62controller. [Actualaudit](../reviews/cm4_citation_continuation_actual_20261128/REPORT.md). Khôngrun/recoverterminalc3c1.

Đãchuẩnbịengineconfigdisable_any_whitespaceTrue/xgrammar theoexactvLLM0.19.1,verifyeffectivepolicy+sourcehash/versionmetadata,newpinboundonecallcanary.14localfake/ASTtests+9transporttestsPASS,Mainfocused2subsetPASS,reviewerđộc lậphếtquota(chưafinalindependentPASS). [Report](../reviews/cm4_citation_compact_json_20261128/REPORT.md),[AG_RUN hiện hành](../reviews/cm4_citation_compact_json_20261128/AG_RUN.md):AGdeploy→hydrateactualpin→preparecache/cjson1→1call. Chưadeploy/provider/actualnamespaceprepare;model/cap/phases/P2giữ,historicalmaps361+425+434+17+449giữ. Canarychưachứngminhdecoderfix,khôngautoextraquery/pipeline/fork.

## Hiện hành — 28/11/2026, chuẩn bị continuation cho AG

Runtime rawcapture +forkcheckpoint đãtriểnkhai,83/83testsPASS/độclậpnghiệmthu. Fresh **cache/c3c1** execution-ready/0newadmission/provider/cost,firstcandidate047054/input6717; giữ imported68requests/64actions/5decisions/full21403survey/1query9candidates. Newallowance63controller/14embedding/7reranker trongcapgốc,guardnativegồminherited131/15/8;reportcost/componentsfreshdelta riêng, khôngđếmtrùng. [Report](../reviews/cm4_citation_continuation_20261128/REPORT.md),[validation](../reviews/cm4_citation_continuation_20261128/validation.json),[AG_RUN hiện hành](../reviews/cm4_citation_continuation_20261128/AG_RUN.md).

Realconstructor+native-loop/socketblockedfakeRPC1request/actionPASS→69/65,reopenkhôngcall/eventmới. Parent/probe/baseline giữhash;childtreatmentchỉengine.pyopt-ininfra seam,defaultguardkhôngđổi/khôngsemanticP2repair. Rawlength vẫnfailclosed vàcódiagnostic/cost; chưaactualchildprovider/wholecase/semantic/F1. Codexprepare/localonly,AGrungeneration;khôngrerunparentterminal. Markersealbrokenstopsmanual,khôngclaimallcrashautoresume.

## Hiện hành — 28/11/2026, actual turn68 probe hoàn tất

cache/t68p1 đúng1controllercall:input6717/output230/finishstop/rawcaptured/schemaPASS/noactiondispatch. Khôngtáihiện1024length,khôngclaimđãfix hoặcbiếtrootcause. Reason240charsđạtfieldlimitnhưngJSONhoànchỉnh. [Report/audit](../reviews/cm4_citation_t68_probe_actual_20261128/REPORT.md). Actualraw/bindings/seals/cost/historical434hashesđộc lậpPASS. Cộngdồn137controller+2embedding+1reranker/765994input/27585output/componentlatency3806626.010490ms;63controllerleft. Codex0calls/productionedits,khôngrerunprobe/native. P3wholecasestillpending;rawcapturefutureproductionchỉđềxuất,chưatriểnkhai.

## Hiện hành — 28/11/2026, AG one-turn probe đã chuẩn bị

Freshcache/t68p1 ready/0admission/provider:literalrequest68payload/renderprompt6717/cap1024/schema canonicalhash giữ;rawgeneratedtext lưu trướcBasevalidation,khôngdispatch hoặcchạysurvey.9/9fake-provider testsPASSđộc lập61,974s;locks/durablecallID/samecallpoll/noresend/knowncostonrawIOerror/tamper đãkiểm. Chỉ1newrequest trong64remaining,khôngtăngcap/retry/modelpromptchange. [Report](../reviews/cm4_citation_t68_probe_20261128/REPORT.md),[AG_RUN hiện hành](../reviews/cm4_citation_t68_probe_20261128/AG_RUN.md),[preflight](../reviews/cm4_citation_t68_probe_20261128/preflight_inspect.json). Codex0calls/productionedits,434historicalhashesgiữ;chưaactualprobe generation/decoder replay/nativee2eacceptance.

## Hiện hành — 28/11/2026, offline truncation request68

[Kiểm riêng](../reviews/cm4_citation_p3_truncation_offline_20261128/REPORT.md):8/8transport/parse/schemaPASS,độc lậpchốt;exactinput6717/cap1024/hash/tokenizer. HostchặnlengthkểcảJSONhợpschema,giữusage;control26tokens/contextheadroom4547. Schema có thểchooutputvượtcap nhưngrawmodelkhônglưu,nênchưakếtluậnnguyênnhânmodel. Khôngmodelgeneration/nativeintegrationPASS;optionalbootstrapfixturechưahoànthành. 0provider/productionedits,khôngresume/tăngcap;P3actualvẫnfailure/partialnhưcheckpointdưới.

## Hiện hành — 28/11/2026, P3 actual vượt retrieval/reranker, chưa complete

`cache/p3c3`:68controller+1embedding+1rerankerGPU thật;MAX_PATH/tokenizer/encodingđãvượt,diagnostic208units/reservation214units/hashlinkđúng.64actions success,67schemas/68parityPASS. Surveyfull21403bytes nhưng chỉsearch1/29needs,5decisions/9candidates,partialprediction004268;28needs/4candidates còn lại. Request68candidate_review047054 output1024/finishlength/modal_incomplete_generation,raw/actionnull,khôngdispatch;terminalfailure/safe_to_resumefalse,khôngresume/retry.

[Auditactual](../reviews/cm4_citation_p3_actual_20261128/REPORT.md),[auditreceipt](../reviews/cm4_citation_p3_actual_20261128/audit.json),[nghiệmthuđộclập](../reviews/cm4_citation_p3_actual_20261128/independent_review.md). Tổng3attempts136controller/2embedding/1reranker,759277input/27355output/componentlatency3769881.443040ms;haioldnamespaces361+425hashesvàsnapshotmapsgiữ.0newCodexcalls/productionedits/namespace;khôngclaimsemantic/F1/fullP3. Khôngrestartsurveyngay hoặcautotăngcap:rawtruncatedchưalưu,nênchưađủbằngchứngvềnguyênnhân;remainingallowance64ctrl/14embed/7rank,continuationimportchưahỗtrợ. P2riskacceptedgiữnguyên.

## Hiện hành — 28/11/2026, sửa MAX_PATH sau retrieval thật

Runtimefix đã qua tokenizer/encoding: 55 controller requests, survey closure partial, 1 embedding + Qdrant/BM25 success; dừng trước reranker vì đường dẫn reservation266 UTF-16 units, native terminal failure. Tổng hai attempts: **68 controller +1 embedding, 376.718 input/13.809 output**, latency controller-provider + embedding-client-RPC 1.971.926,445710 ms. Không sửa history; 361+425 file hashes giữ nguyên.

Đã thêm guard classic-Windows trước stage/worker/admission và dùng namespace ngắn **`cache/p3c3`**: current binding/execution-ready, 1 citation065831, 0admissions/provider, longest214 units. **71unit +15scriptednativeactions PASS**, reviewer độc lập chốt; diagnostic216 và rerankerreservation222 units ghi thật trên Windows quanh RPC giả/network forbidden. Frozen snapshots/host/evidence giữ nguyên, chưa actualGPU reranker/finalcitation/quality.

Trần còn lại132controller/15embedding/8reranker; actual+newbounds không vượt cap gốc. Survey phải chạy lại; exportcheckpoint không import, không resume terminal. Có thể budgetpartial; không autoextend hoặc mở P2 repair. [Report](../reviews/cm4_citation_p3_pathfix_20261128/REPORT.md), [validation](../reviews/cm4_citation_p3_pathfix_20261128/validation.json), [AG_RUN hiện hành](../reviews/cm4_citation_p3_pathfix_20261128/AG_RUN.md). Codex0newcalls/deploy, AG/user chạy provider.

## Hiện hành — 27/11/2026, sửa hai lỗi host sau13controllercalls thật

AG065831/citation:13success/schema/stop/inputparity,71825in/2516out/provider275223.519111ms,0embed/rerank; action13search_needed thiếu embeddingtokenizer trongsnapshot vàCP1252stdout→UTF8parseerror khiếnouterunknown/cost0. Derivedauditkhôiphụcknownusage,giữnguyên361parentfiles/activeactionunknown,khôngresume. Đãpin/copy6tokenizerassets và-Xutf8+strictASCIIfooterparser;Pythonfrozen145/150khôngđổi.

**66unit +15native-scriptedsearchactions PASS**, networkdenied,reviewerđộclậpnghiệmthu. Fulltestedpath search_needed→surveyclose→realDualSearch+rankreservation quanhfakeRPC, khôngactualembedding/GPU/semantic. [Report/validation](../reviews/cm4_citation_p3_live_failurefix_20261127/REPORT.md). Freshnamespace`cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127`ready1job/0newprovider,187controllerrequests/actions còn lại; parent13+newrequest/tokenupperbounds khôngvượtcapcũ,2physicalattempts/logical1,surveyrestart. [AG_RUN mới](../reviews/cm4_citation_p3_live_failurefix_20261127/AG_RUN.md). Khôngautoextend/resend/P2repair,Codex0newprovidercalls.

## Hiện hành — 27/11/2026, citation-only actual-run command đã sẵn sàng

`cache/cm4-citation-p3-live-citation-065831-20261127`:065831/1citationjob/executionreadytrue/pairedfalse,first4289,0admission/provider. Optionalarmroute giữdefaultpaired,60/60tests+reviewđộclậppass. Snapshotmaps145/150Pythongiữnguyên; oldbindingsarchival. Capcontroller200/embedding16/rerank8batches/global1job; boundedrun cóthểpartial, khôngautoextend/retry, khôngbaseline. [AG_RUN](../reviews/cm4_citation_p3_live_single_20261127/AG_RUN.md), [receipt/config](../reviews/cm4_citation_p3_live_single_20261127/REPORT.md). P2semanticriskđãchấpnhận, khônggate; Codexchỉprepare, AG/người dùnggọiModal, chưaactualprovider/F1.

## Hiện hành — 27/11/2026, chấp nhận rủi ro semantic P2 để tiến tới chạy thật

Người dùng đã chấp nhận giới hạn suy luận. P2NOT_PASSED_CLOSED giữ như kết quả lịch sử, không chặn P3provider và không hỏi lại known_p2_limitations. Code/localP3 đã chốt57tests+12scenarios/AGrecheck; không remainingconfirmedtechnicalblocker. Còn finite execution config/budget và freshnamespace (local cũ1request/job/allowproviderfalse), rồi AG/người dùng chạy Modal theo phân công. Actualprovider chưa test là mục tiêu smoke, không gate trước smoke. [Acceptance](../reviews/cm4_citation_p3_budgetfix_20261127/MODEL_RISK_ACCEPTED.md).

## Hiện hành — 27/11/2026, AG nghiệm thu lại code/local P3

AG57/57unit+12/12realnativeworker-scriptedscenarios PASS. Codex kiểmtrực tiếp haiAGscratchreceipts byte-identical vớistoredreports vàcurrent10-fileP3bindingkhớp. Localv2vẫn2prepared/0submitted/executionreadyfalse,snapshotskhôngđổi. [Acceptance record](../reviews/cm4_citation_p3_budgetfix_20261127/ag_acceptance.json). Chốtcode/localpreparation; khôngactualprovider/retrieval/semantic/F1/G5. P2NOT_PASSED_CLOSED/paid20jobs giữ. Bướcprovider nếu được giao riêng làbounded1query/haiarms với budget vàfreshnamespace; chưainference. Lượtđối chiếu0codeedits/0newtests/0provider.

## Hiện hành — 27/11/2026, AG budget blocker đã sửa và nghiệm thu local độc lập

Native Engine bypass Harness._turn nên Budget được ghi chưa enforce; rút lại claim hard-cap từ49tests/20preflight trước. Đã thêm actualrequest/action write guards trong packageP3, durablecaps/resume+nextoutputreservation và receipt overage/unknown stop. Recover terminalpartial/failure đượcseal khôngrerun, chặn liveworker race; partialpredictionlegacy/citation giữcanonicalparity. Frozen solver/sharedhost/evidence không đổi.

**57/57unit +12/12actualnativeworker scripted scenarios PASS**, networkforbidden/0actualproviders; reviewerđộclậpchốt. Fresh `cache/cm4-citation-p3-budgetfix-local-v2-20261127`:065831/2preparedjobs,0admissions,executionreadyfalse/allconfirmationsfalse,first4239/4289tokens; solvermaps145/150Python khớpoldnamespace,700historicalfileshashesgiữ. [Report](../reviews/cm4_citation_p3_budgetfix_20261127/REPORT.md), [validation](../reviews/cm4_citation_p3_budgetfix_20261127/validation.json), [AG run](../reviews/cm4_citation_p3_budgetfix_20261127/AG_RUN.md).

P3paid/full20jobs vẫn giữ; rerankpool50case không phải50pairs, upper150–300leads theo code cần budget riêng. Chưaactualprovider/retrieval/semantic/F1/G5; P2vẫnNOT_PASSED_CLOSED, khôngrepairloop/modelchange. 12ca chỉsurveytool vớifakecontroller, khôngqualityevidence. Codex0inference/deploy.

## Hiện hành — 27/11/2026, runtime P3 hoàn tất code/local preparation

Đã nối whole-pipeline native hai arm qua frozen snapshots, finite caps+global envelope reservation, durable jobs/attempts/logs và recovery không resend. Baseline Python145files giữbytes; treatment150files, optional native evidence, không replay last6packet. P2 vẫn NOT_PASSED_CLOSED, không prompt/judge/context repair tiếp. Shared host/evidence files giữ hashes.

**49/49 local PASS,20/20 actual-tokenizer first native preflight PASS**, input3.523–4.289,20source/hash/offsetrows, đúng snapshot/import/schema/finitebudget/gate,700historicalfiles hashes giữ. Namespace `cache/cm4-citation-p3-runtime-preflight-20261127`:10proposedqueries/20preparedjobs/7708candidates,0admissions/0provider; execution-readyfalse/allconfirmationfalse. Budget1request/job là fit-only, không dùng fullrun; cần config đã chốt và freshnamespace trước AG inference. [Report](../reviews/cm4_citation_p3_runtime_20261127/REPORT.md), [validation](../reviews/cm4_citation_p3_runtime_20261127/preflight_validation.json), [AG run](../reviews/cm4_citation_p3_runtime_20261127/AG_RUN.md).

Reviewer kiểm43tests ở checkpoint trước, hếtquota trước chốt; Main kiểm49+20preflight bản cuối, không claim independentfinalPASS. Chưa modelP3/F1/semantic/G5/full290; gold chỉ evaluatoroffline, diagnostic khôngsuperiority/P2promotion. Codex0inference/deploy/commit/push.

## Hiện hành — 27/11/2026, last trial hoàn tất; dừng vòng sửa P2

AG18/18success/stop,49.170input/1.729output,provider170.734,693193ms;6scope/reviewcomplete ở safe boundary, fullcasefalse. Prediction diagnostic=[],0positive/4other/2unresolved; không accuracy/F1 claim. [Audit actual và stop disposition](../reviews/cm4_citation_last_results_20261127/REPORT.md):18schemas/87events/63rawsource rows/5oldnamespaces PASS,canonical host summary đúng6/6;0positive/frozenfinal paths thực chạy.

Stop rule xảy ra ở Q38 bridge bị loại trừ thiếu căn cứ và Q49 lặp source-attribution error dù đã nhận/chọn context. Q39 factual count đã đúng; Q56 unresolved thận trọng hơn. Q52 còn tranh luận, không gọi fact B là appeal là sai vì B mở đầu đúng như vậy. Đóng vòng P2, không prompt/judge/context iteration hoặc retry; P3 vẫn20planned/noadmissions/adapter+gatespending, không full290. Codex audit0newcalls/0productionedits; mọi binary chưa adjudicate giữ null.

## Hiện hành — 27/11/2026, last controlled-packet trial đã chuẩn bị

Đã tạo `cm4_citation_last`: auto literal source context ở review/frozen final, original refs giữ riêng, gaps/omissions có provenance; host summary từ accepted labels, raw model reason giữ riêng. Giữ phases/model/final5fields, không judge mới. Sau khi đo full catalog unfit, chốt fixed packet với no optional reads trong riêng trial này.

**97 local checks PASS**,24actual-tokenizer scripted payloads1.105–6.820,6finals/outputmẫu99. Independent final tester hết quota; Main chạy và báo giới hạn. Namespace `cache/cm4-citation-last-auto-20261127`:6pairs/0calls/first1134,budget60;full58closure và ngoài scope52/284 giữ.5historicalnamespaces giữhashes/P3vẫn20planned. [Report](../reviews/cm4_citation_last_20261127/REPORT.md), [AG run](../reviews/cm4_citation_last_20261127/AG_RUN.md), [plan/stop rule](plan/CM4_CITATION_LAST_TRIAL_20261127.md). Actual model/semantic chưa chạy; nếu lỗi fact/attribution vẫn lặp thì dừng vòng P2, không auto-promote P3/full290.

## Hiện hành — 27/11/2026, P2 follow-up actual protocol đạt, semantic chưa chốt

AG 22/22 success/stop/parity, 65.846 input/2.091 output token, provider 247.425,654426 ms, không retry/error/unknown/reads. Prediction 020605 giữ nguyên, labels 1 positive/4 other/2 unresolved; 7 scope/review complete, full case chưa complete. [Audit actual](../reviews/cm4_citation_p2_followup_results_20261127/REPORT.md) kiểm seal/105 events/27 raw source rows và hashes 4 historical namespaces. Input tăng 4.163 token so run trước; không speedup/F1 claim.

Lỗi No excerpts đã hết, nhưng Q52 summary đổi unresolved thành mismatch dù host partial đúng. Q39 reason trái B index đã nhận (1–4 so với 1–6); Q49 quote-chain fusion/Q56 context-only other còn thiếu căn cứ. Endpoint chấp nhận new read schema ở 7 requests nhưng có 0 read outputs: chưa kiểm read path thật, không tự là failure. P3 vẫn 20 planned/no admissions/gates và adapter pending; không paid run/full290. Codex audit 0 calls/0 production edits; chưa patch hay run mới.

## Hiện hành — 27/11/2026, P3 infrastructure offline đã chuẩn bị

Package P3 riêng có cohort/manifest/hash/source/code snapshot, baseline reuse, local lifecycle/no-resend và offline evaluator full denominator. **31/31 local PASS**, tester độc lập chốt. [Report](../reviews/cm4_citation_p3_20261127/REPORT.md), [kế hoạch](plan/CM4_CITATION_P3_INFRASTRUCTURE_20261127.md), [inspect/reuse](../reviews/cm4_citation_p3_20261127/PREPARE.md).

Draft-v2 `cache/cm4-citation-p3-infrastructure-draft-v2-20261127`:10queriesproposal/20plannedjobs/7708candidates/145solverfiles,0admissions/calls. Baseline currentlegacy candidate chưa duyệt; source exposure từ M0 và recentP1/P2, khôngcleanholdout. P2 sharedcode/binding/plan không đổi; chờ user gửi actual P2 follow-up result. P3 liveadapter/gates/budget chưa kích hoạt; default run fail-closed trướcadmission, chưa G5/semantic/F1/full290. Codex chỉ local/prepare.

## Hiện hành — 27/11/2026, P2 phase/context follow-up local hoàn tất

Đã triển khai [phase/context navigation](plan/CM4_CITATION_PHASE_CONTEXT_20261127.md): candidate-list summary từ accepted decisions, exact B paragraph/occurrence hoặc focus trong tool hiện có, A-context ưu tiên quanh originalscope, helpercodebinding. Giữ phases/final5fields/reducer/v1legacy, không judge/autodecision/mandatoryreads.

**128/128 suite +1 exact-read restart PASS**, độc lập36checks không có blocker. Real-tokenizer60payload1.105–7.333/14finalsamples/outputmẫu96; [report và final acceptance](../reviews/cm4_citation_p2_followup_20261127/REPORT.md). Namespace mới `cache/cm4-citation-p2-phase-context-20261127`:7pairs/0calls/firstinput1140/full58closuregiữ/283outside, old4namespaces hashes giữ. [AG lệnh mới](../reviews/cm4_citation_p2_followup_20261127/AG_RUN.md). Actual model/decoder follow-up, semantic/F1/full290 chưa; Codex chỉ local/prepare, không inference/deploy/commit/push.

## Hiện hành — 27/11/2026, P2 thực chạy xong; chốt protocol, chưa semantic

AG hoàn tất 7 cặp/22 requests, tất cả success/stop/parity, không retry/unknown. Usage 61.683 input/2.089 output, provider 249.896,58 ms; prediction `[020605.txt]`, labels 1/5/1. Experiment scope/review complete, safe boundary; native full case chưa complete, 51 permit/283 cặp ngoài scope giữ nguyên. [Audit và bước tiếp](../reviews/cm4_citation_p2_results_20261127/REPORT.md), [validation](../reviews/cm4_citation_p2_results_20261127/validation.json).

Codex audit read-only: 22 raw responses/schema, 27 source rows/hash/offset, seal và ledger 105 events PASS; namespace không đổi, 0 new calls/production edits. Q38 có bridge, Q21 local target có căn cứ, Q58 unresolved hợp lý; Q39/Q49/Q52/Q56 chưa đủ căn cứ assertive khác án. Bảy closure reasons đánh giá citation lại vì xung đột task candidate_list; host vẫn giữ conclusions/prediction. P1/P2 khác payload, optional reads không tự là failure. Chưa G4/semantic/F1/full290; bước tiếp đề nghị sửa phase/summary và giải quyết evidence gaps có mục tiêu, chưa triển khai hay phát lệnh inference.

## Hiện hành — 26/11/2026, P2 schema/native nhỏ local PASS

Đã align nativeargs5fields bằngnestedanyOf vàpinpromptv2; assertive labels cầnBidentityrefs, unresolvedchoempty/noB/unbound. P0/P1schemahistoricalgiữnguyên. P2newpackage7pairs giữfull58closure, safeboundarycompletionkhôngfakefullcase, predictioncitationedges, pending/resume/unknownđúngscope. [Kế hoạch](plan/CM4_CITATION_P2_NATIVE_SMALL_20261126.md), [report/validation](../reviews/cm4_citation_p2_20261126/REPORT.md), [AG lệnh](../reviews/cm4_citation_p2_20261126/AG_RUN.md).

**96/96 local PASS**, independentreviewkhôngblocker. Namespace `cache/cm4-citation-p2-native-small-20261126`:7pairs/7B/10hits,firstinput1.323token,0requests/rawdelivery/edges;localtokenizer28phasepayloads1.213–6.461,7finalsfit. AGcầndecoderthật/modelP2;chưasemantic/G4/F1/full290. Giữevidence/hostimprovementsvàoldP0/P1bytes;oldnamespacebindingkhôngresume. Codexkhônginference/deploy/commit/push.

## Hiện hành — 26/11/2026, P1 complete37, chưa native

Continuation27success, parent9success+1invalid giữnguyên: **36strict+1offlineformatrecovery**,37physicalcalls,179.480input/9.594output/1.051.006,81ms providerlatency. Labels19/16/2;Q58fivebinarynegativesgiữ,32caseotherlabelsnull. [Audit final37 và quyết định bước tiếp](../reviews/cm4_citation_p1_results_20261126/REPORT.md).

Evidencegiúpmột sốbridge/counteridentitynhưngmodelvẫnbỏphảnchứngđãnhận(Q56/Q39/Q52),scope-shiftQ21,4otheremptyidentityrefs dùopeningoffered. Chưa G4positiveacceptance/F1. Đề xuấtprotocolalignmentgiữ5fields vàsource-scopecontrols, khôngthêmpromptv3/themcontextvôtận. Native290pairs vẫnheld, audit0newcalls/0productionedits; chưa lệnhinference mới.

## Hiện hành — 26/11/2026, P1 continuation sau duplicate refs

Parent10calls=9success+1invalid Q19_059569 duplicate-only; cost49.951input/2.402output/259.782,79ms giữ đủ cả invalid. Đã thêm policy host khử trùng exact refs có audit sau schema validation, không sửa label/reason/raw/history hoặc retry. [Report](../reviews/cm4_citation_p1_recovery_20261126/REPORT.md), [lệnh AG mới](../reviews/cm4_citation_p1_recovery_20261126/AG_RUN.md).

**38/38 local PASS**, independent review không còn blocker; namespace `cache/cm4-citation-p1-continue-dedup-20261126` chỉ27ca chưa gửi/0newcalls,108requestfiles copyđúngbytes,181parentfilespin. Phân biệt9strict+1offlineformatrecovered+27new; không báo37originalprotocolPASS. Prompt/evidence/schema/model/cap/native không đổi; native290pairs held. Chưa semantic/F1; không inference/deploy/commit/push bởi Codex.

## Cập nhật — 26/11/2026, P1 smoke 4/37 PASS

AG smoke4success,20.215input/1.054output/98.353,15ms providerlatency. [Audit](../reviews/cm4_citation_p1_20261126/SMOKE4.md). Tiếp tục33calls theo plan đã khóa, không đổiprompt/cap/evidence hoặcxinlạiconfirm cùngscope. Native290pairs vẫnheld, Codex0newcalls. Q01cònunsupportedbridge; Q04 cócontextreporter/para39 mới nên khôngbác chỉvìBquoteLemieux. Chưasemantic/F1acceptance.

## Hiện hành — 26/11/2026, P1 evidence local PASS, chưa inference

Package mới `cm4_citation_p1` bổ sung context theo [policy đã khóa](plan/CM4_CITATION_P1_EVIDENCE_20261126.md), giữ prompt v2/model/caps/schema shape và các cải tiến evidence/host native. **29/29 local PASS**, review độc lập không còn blocker. [Report/validation](../reviews/cm4_citation_p1_20261126/REPORT.md), [lệnh AG](../reviews/cm4_citation_p1_20261126/AG_RUN.md).

Namespace `cache/cm4-citation-p1-context-20261126`: 37 jobs, 0 provider call; 222 new excerpts, exact input3.342–6.680/tổng179.480, output mẫu tối đa371/cap1.024, không context_unfit. Giữ originals và old namespace hashes, pin781referencefiles/24sources; Q39 thiếu marker B[7] được log. Chưa native290pairs, chưa model P1/semantic/F1; không inference/deploy/commit/push bởi Codex. P1 chỉ đo evidence gap offline, không chứng minh native tự đọc/bind source.

## Hiện hành — 26/11/2026, P0 v2 complete, chưa native

37/37 v2success, 16cites_B/8cites_other/13unresolved; cost94.357input/6.348output/494.541,39ms providerlatency. Tổng111calls/252.583input/20.989output. [Audit/report](../reviews/cm4_citation_v2_results_20261126/REPORT.md). Q58vẫn5/5binarynot_select; other→unresolved không tựlàprecision/recall regression. Vẫn unsupportedidentitybridges/quotechaininference và2otheremptyidentityrefs khácnativeprecondition; positiveacceptancechưađủ.

Giữ native290pairs chưa chạy, không promptv3/runtimefix trong audit này. Đề xuất P1context/evidence cơ học dưới cùng v2prompt, chưa triển khai/prepare/gọi model;0newCodexcalls. Giữ source/hash/offsets/results, labelsdisputednull; chưasemantic/F1win. LệnhP0v2đượcđánhdấucomplete, chưa cólệnhinference tiếp.

## Hiện hành — 26/11/2026, P0 v1 complete và arm prompt citation_v2

AG hoàn tất 74/74 v1 protocol PASS (158.226 input/14.641 output; 1.464.312,23 ms provider latency), nhưng factual/attribution errors khiến native vẫn chưa chạy. 5 Q58 binary negatives PASS; 32 ca khác null, chưa positive acceptance. Không coi 24 vs 10 selects là FP metric. [Audit/report](../reviews/cm4_citation_v2_20261126/REPORT.md).

Đã thêm P0 prompt-only `citation_v2`, giữ schema/evidence/host/native runtime; **15/15 local PASS**, independent review không còn confirmed blocker. Namespace `cache/cm4-citation-p0-v2-20261126`: 37 calls mới đã prepare, 0 provider calls; reuse 74 results cũ và pin 557 reference files. [Preflight](../reviews/cm4_citation_v2_20261126/preflight_validation.json), [lệnh AG](../reviews/cm4_citation_v2_20261126/AG_RUN.md). Chưa thử model v2, chưa promote native/semantic/F1; không commit/push/deploy.

## Cập nhật — 26/11/2026, sửa blocker loader P0

AG phát hiện nhánh `transport=None` dùng sai API/kiểu remote. Đã sửa sang `Cls.from_name` lấy instance Qwen và kiểm ID method theo plan; **9/9 test P0 PASS** gồm 3 ca mới chạy real transport với SDK stub. [Report](../reviews/cm4_citation_probe_loader_20261126/REPORT.md), [AG lệnh mới](../reviews/cm4_citation_contract_20261126/AG_RUN.md). Namespace P0 mới `cache/cm4-citation-p0-loaderfix-20261126`: 74 requests giữ bytes payload/schema/spec, 0 admission/result/provider calls. Giữ nguyên namespace cũ; native binding vẫn PASS. Không đổi CM4/evidence/host hoặc chạy inference/deploy. Chưa semantic/F1; checkpoint 145 tests trước đó đã bỏ sót default loader.

## Hiện hành — 26/11/2026, final theo quan hệ viện dẫn citation_v1

Đã triển khai [kế hoạch citation reconstruction](plan/CM4_CITATION_RECONSTRUCTION_TASK1_20261126.md): giữ phases/lượt khóa packet hiện có, final `cites_B / cites_other / unresolved` + refs + một reason. Prediction chỉ hợp unique B có cạnh `cites_B`, không relevance assessment/selector cũ hoặc host auto-select. Host kiểm refs/nguồn/scope, model quyết định semantic; pending và unresolved giữ riêng. Không thêm judge/call bắt buộc.

**145/145 local PASS**, gồm 4 native integration citation; replay 3.451 event/832 guard outcomes giữ kết quả lịch sử. [Report](../reviews/cm4_citation_contract_20261126/REPORT.md), [validation](../reviews/cm4_citation_contract_20261126/validation.json), [lệnh AG](../reviews/cm4_citation_contract_20261126/AG_RUN.md). Independent final review chưa hoàn tất do usage limit của subagent; Main chốt local checks. P0 37 quyết định × hai arm và native 58 permit/290 pairs đã prepare, đều 0 provider calls. Chưa inference/deploy/semantic/F1/commit/push; AG kiểm pin và chạy smoke trước. Code binding mới, không resume seal cũ.

## Hiện hành — 26/11/2026, giữ evidence và fit packet CM4

Đã triển khai đúng ba phần: bounded role refs thay last3 support refs, receipt-based readiness trước khóa/direct negative, interval dedup giữ original lineage và fit đúng rendered request. Frozen context không raw rows; actual unfit quay draft bằng admission transition replay được, không âm thầm bỏ selected evidence. **82/82 local PASS** trên code binding cuối; integration native select/not_select/union/permit/resume/unknown-no-resend giữ đúng. [Report](../reviews/cm4_evidence_packet_20261126/REPORT.md), [validation](../reviews/cm4_evidence_packet_20261126/validation.json), [kế hoạch](plan/CM4_EVIDENCE_PACKET_RETENTION_READINESS_FIT_20261126.md).

Pinned tokenizer benchmark cùng raw evidence tăng33–44 input tokens, gate<=128 và median/p95 overhead đạt trên samples; early p95 first-pass fail và confirmation40 mẫu có đủ trong report. Final prepare một exact count, không sáu frozen probes. Receipt coverage833/833 khớp independent union. Không inference/deploy/semantic/F1/commit/push. Không đổi model/retrieval/top-k/prefix900/attribution±1200. Code binding đổi: prepare namespace mới cho run model tiếp; không resume namespace seal cũ.

## Hiện hành — 26/11/2026, sửa tốc độ progress_guard

Đã đo riêng collection/state copy, tính progress, dựng query/conclusion và trace serialize/write. Guard run thật cộng **2 giờ 58 phút 39 giây / 832 lượt**; bottleneck là getter `state.catalog` deepcopy toàn catalog trong loop (giữa 1.423 lần, cuối 2.589 lần). Host mới bind collection một lần, tích lũy coverage từ durable events/received receipts, trace delta query + counters và snapshot ở startup/resume/mỗi 64 guard/cuối run. Giữ seq/prefix hash/request/action/source refs để truy ngược.

Replay read-only **3.451 event**: cache parity mọi event, **832/832 outcome** khớp trace thật, final state/usage/prediction 14 B và search_queries giữ nguyên. Chính `_prime_guard` khớp 832 native + 2 bootstrap boundary, không đếm thêm imports của prepare kế tiếp; đã sửa legacy resume bỏ auto-view. Benchmark cùng snapshot đầu/giữa/cuối (seq345/1725/3447) median **252,87 → 29,62 ms; 10.218,85 → 46,36 ms; 27.425,48 → 59,31 ms**. Đây là guard offline, không hứa tốc độ end-to-end; cache maintenance/rebuild/checkpoint đo riêng.

**54/54 PASS** (50 unit/regression + 4 integration scripted local trên code cuối). [Report và evidence](../reviews/cm4_progress_guard_20261126/REPORT.md). Không inference/deploy/commit/push. Code binding đổi: prepare namespace mới trước lần chạy model tiếp, không sửa/resume namespace lịch sử đã seal. Worker API không đổi.


## Hiện hành — 25/11/2026, nối dual vào native model review

Local acceptance **28/28 ca đạt** (24 native regression + 4 integration, evidence tách riêng trong [validation](../reviews/cm4_dual_review_replay_20261125/validation.json)); đã kiểm select/not_select→nativeunion, permitadvance, crashresume và unknownnoresend. Finalnamespace0providerrequests, code/source/frozenpreview PASS. Hai kỳ vọng fixture terminal state được sửa theo native contract rồi rerun PASS, không đổi production.

Adapter `experiments/cm4_review_replay/` import đúng dual58permits/290pairs/166B/472passages, dùng nguyên nativeCM4 reader/identity/conclude_candidate/selector. **Final hợp modelselect**, không dùng rerank làm final. Không survey/search/embedding/reranker lại; AG chạy controller. [Report/validation](../reviews/cm4_dual_review_replay_20261125/REPORT.md), [lệnh AG](../reviews/cm4_dual_review_replay_20261125/AG_RUN.md). Namespace `cache/cm4-dual-review-replay-021095-final-20261125` prepare1.752tokens,0provider,0rawdelivery/assessment, code/source/plan/frozenpreview PASS. Giữ nativepartial/pending, importhost không fake receipt. Chưa inference/deploy/reviewsemantic/F1.

## Kết quả mới — 25/11/2026, offline MAX và hợp thứ hạng need-RRF

Sau AG v3 complete58/58 hai modes, Codex đối chiếu freeze/score và thử 2 global aggregators trên toàn scoredcases ở K5/10/20: single MAX0/0/0 gold, single RRF1/1/1, dual MAX1/1/1, dual RRF1/1/1. Need-RRF dùng fixed60/57nhóm cơ học, không thêm model/gold tuning; `011064.txt` lên đầu dual nhưng các gold khác vẫn ngoài20. Dual MAXtop5 có tie0–1gold. [Report/metrics/audit](../reviews/cm4_no_review_aggregation_20261125/REPORT.md):11/11offline testsPASS, gồm tính lại độc lập mọi rank/score;3B nguồn thật cho4FPentries,0newprovider calls, original freeze verified. Không đổi production. Một discovery case đã lộ gold, không phải holdout/quality claim tổng quát.

## Hiện hành — 25/11/2026, no-review reason + nguyên văn v3

Nghiệm thu cuối **33/33 local PASS** (25 package + 8 regression), reviewer read-only độc lập không thấy blocker. [Logs/preflight](../reviews/cm4_no_review_20261125/validation_reason_dual.json). Chưa inference/deploy hoặc new gold metrics.

Single dùng nguyên `decision.reason` đã lưu từ survey, dual thêm raw query/citation đã khóa; không model generation. 58/58 reason khớp reply gốc và khác raw. Cả hai dùng cùng raw rerank query; giữ pool50/top5 unique/max passage/union, source/hash/span và chi phí survey. [Report](../reviews/cm4_no_review_20261125/REASON_DUAL_REPORT.md), [AG lệnh chạy mới58](../reviews/cm4_no_review_20261125/AG_RUN.md). Chuẩn bị namespace `cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125`:58permit, load/code/source/embeddingbudget verified, controller-constructor forbidden guard PASS,0provider calls. Namespace v1/v2 giữ nguyên và không resume. Inference vẫn do AG/người dùng, chỉ embedding/reranker; chưa prediction/F1 mới.

## Đính chính — 25/11/2026, no-review binding aitestvip1

AG phát hiện reranker ID của tài khoản cũ trong namespace `cm4-no-review-021095-final-20261125`, chưa inference. Codex prepare mới `cache/cm4-no-review-021095-aitestvip1-20261125` với `fu-iyM7JdEhLXeZ7H2d7LqDN9` từ metadata AG xác minh: 58 permit, cùng survey bytes, load_prepared PASS, 0 provider calls, không sửa ba file namespace cũ hoặc production code. [Evidence](../reviews/cm4_no_review_20261125/rebind_aitestvip1.json), [lệnh AG cập nhật](../reviews/cm4_no_review_20261125/AG_RUN.md). Namespace `*-final-*` cũ không dùng để run trên profile này; kiểm local trước đó không phải kiểm deployment. Chạy một permit rồi đủ 58 khi thành công, inference vẫn do AG/người dùng thực hiện.

## Thử nghiệm riêng — 25/11/2026, single/dual lấy top 5 án không review B

Đã triển khai package `experiments/cm4_no_review/` từ lựa chọn người dùng: dùng lại survey đầu tiên của `021095.txt`, 58 permit; single query nguyên văn, dual thêm diễn giải model, cùng query nguồn để rerank, max passage reranker score → tối đa 5 án/permit → hợp ID. Không đổi CM4 production, không model review/identity B. [Thiết kế](plan/CM4_NO_REVIEW_AB_20261125.md), [báo cáo/validation](../reviews/cm4_no_review_20261125/REPORT.md), [lệnh AG](../reviews/cm4_no_review_20261125/AG_RUN.md).

Main nghiệm thu cuối **30/30 local PASS** (22 mới + 8 regression), reviewer độc lập không thấy blocker. Namespace final `cache/cm4-no-review-021095-final-20261125`: 58 permit, code/plan/source/tokenizer/frozen rewrite verified, **0 provider calls**. Giữ survey lịch sử/chi phí cả lỗi và tách chi phí incremental/reuse; admission chưa có result không tự resend. Chưa inference/deploy hoặc prediction/P/R/F1 mới. Survey đã có lỗi semantic được audit và giữ nguyên, không phải 58 authority đã xác minh. AG/người dùng chạy, chưa commit/push.

## CM4 — 25/11/2026, metadata survey có giới hạn và fit nguyên văn

Đã thực hiện [kế hoạch runtime mục 20](plan/CM4_INCREMENTAL_RUNTIME_SNAPSHOT.md#20-giới-hạn-metadata-survey-và-giữ-ngân-sách-cho-nguyên-văn--25112026) sau AG pilot dừng context_unfit trước T130. Model-controlled + compact có projection settled theo vùng hiện tại, browser preview ngắn/detail theo yêu cầu, group members phân trang, catalog dùng exact enum lookup; giữ host canonical validation/history và quyền model. Fitter thử metadata gọn trước rồi các prefix cú pháp, không chia đôi đến từng codepoint. [Báo cáo/lệnh/binding](../reviews/cm4_survey_budget_20261125/REPORT.md).

**412/412 PASS** (320 CM4 + 92 shared/evaluator). Context seed trước T130 cấp 307 byte/6.188 token, assessed không đổi; không phải full ledger replay hay inference. Preflight thật `cm4-survey-budget-final-20261125` **4.635 token**, source/code/frozen count verified, 0 provider calls. Baseline differential 10 stage đạt normalization đã khai báo. Chưa inference/deploy/commit/push hoặc xác minh semantic/F1/live speedup; không resume namespace cũ.

## CM4 — 25/11/2026, H1–H5 audit host đã sửa và kiểm local

Đã triển khai [mục 5.7](plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#57-kế-hoạch-sửa-năm-lỗi-host-phát-hiện-qua-audit--24112026): H1 parent placeholder superseded theo union primary decisions và lineage/ref/revision/request generation; H2 repair v2 không bị warn mở lại vô hạn, có single fallback và terminal validated selection; H3 direct B attribution reread/cursor; H4 valid quote không khóa target độc lập, failed quote lặp bounded; H5 pin no-op bị loại và host chặn. Nguồn/hash/offsets/provenance, receipt exposure, closure/consumed history giữ nguyên. [Báo cáo mới](../reviews/cm4_host_stall_fixes_20261124/REPORT.md).

Code cuối **304 CM4 + 92 shared/evaluator = 396/396 PASS**, 23 ca H1–H5 rerun sau lineage fix. Preflight `cm4-host-stall-fixes-final-20261125` **4.930 token**, source/binding/frozen-count verified, 0 provider calls. Differential 10 stage kiểm các khác biệt metadata đã khai báo, giữ accounting của +9 fixture token; không gọi strict byte parity. Năm acceptance cũ đã được kiểm trước–sau; thêm bytes án B gốc `070847.txt` cho provenance/read route, không semantic A→B. 225 file lịch sử giữ nguyên hash. Chưa live/quality/F1 sau sửa; code chưa commit/push, AG prepare namespace mới, không deploy lại worker cho sửa host này. Các checkpoint dưới giữ theo lịch sử.

## CM4 — 24/11/2026, sửa context request sau pilot 150 lượt

Pilot `cm4-rendered-fit-pilot-20261124-191750` không còn raw rỗng nhưng lặp `need_more_context` trên mảnh 54 byte `[1899,1953)` 147 lượt (848.652 input token), chưa retrieval. Đã sửa logical paragraph scope/refill, request context không cần quote nhưng giữ unresolved, đọc thêm trước/sau, target/evidence-scoped repeat guard, batch/neighbor/selector và closure/resume. Skip không bị tự đọc lại; hết work có browser-only/hidden read/complete theo quyết định model. Fingerprint guard giữ ở canonical dispatch. [Báo cáo và receipts](../reviews/cm4_context_request_20261124/REPORT.md).

Bản cuối **281 CM4 + 92 shared/evaluator = 373/373 PASS**, review độc lập 14 ca PASS và differential baseline 10 stage đạt. Replay ba quyết định đã ghi trên nguồn/tokenizer thật → T04 cung cấp `[1899,2551)` **652 byte**, 6.585 frozen token; request từ fragment cũ → 6.720 token, giữ 1.897 assessed bytes. Preflight cuối **4.931 token**, source/binding/frozen-count verified, 0 provider calls. Đây là scripted offline replay, không inference/gold/full ledger replay. Chưa có chất lượng/live sau sửa; AG prepare namespace mới, không deploy lại worker. Giữ nguyên run STOP và các checkpoint lịch sử bên dưới.

## CM4 — 24/11/2026, sửa vòng lặp raw rỗng sau pilot

Pilot AG `cm4-model-survey-pilot-20261124-165720` dừng ở T25, chưa retrieval: 23 request từ T03 nhận raw rỗng, 85.776 input token. Root cause là fallback legacy không tương thích survey catalog mới và explicit/current read không có nhánh subdivision khi state tăng; full-before-compact counter là baseline contract, không tự thân là lỗi. Đã sửa source-bound fitter cho auto/current/explicit/skip target, giữ UTF-8 và requested/offered/pending; minimum unfit không admission/model request. Bỏ continuation subset sai, giữ exposure khác assessment. Xem [báo cáo/audit và receipt](../reviews/cm4_survey_read_fit_20261124/REPORT.md).

Bản conservative đầu cấp 256 byte rồi chỉ 6 byte ở tail nên chưa nghiệm thu. Riêng model-controlled đã chuyển sang `model_survey_rendered_fit_v1` dùng exact frozen renderer; baseline full-coverage/fingerprint giữ nguyên và differential 10 stage PASS. Bản cuối **267 CM4 + 92 shared/evaluator = 359/359 PASS**. Trigger scripted sau T02 trên nguồn/tokenizer thật cấp đủ **1.024 byte `[1302,2326)`**, frozen **6.455/8.500 token**, giữ gate/assessment; không là full ledger replay. Preflight cuối `cm4-survey-rendered-fit-final-20261124` **4.919 token**, source/binding/frozen-count verified, 0 provider calls. Chưa có pilot sau sửa hay recall/F1. Các receipt 349 test/4.879 token phía dưới thuộc bản trước pilot, không ghi đè. Namespace mới cần thiết; người dùng/AG chạy inference, không cần deploy lại worker cho thay đổi host này.

## CM4 — 24/11/2026, kế hoạch hoàn thành khảo sát do model quyết định

Đã bổ sung năm sửa đổi sau review và triển khai [mục 5.6](plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#56-model-quyết-định-hoàn-thành-khảo-sát-và-map-thu-hẹp): opt-in `--survey-completion-policy model_controlled_v1`, explicit survey/retrieval phase, map/hidden/needs theo source intervals, skip/read/reopen riêng và ghim root để gom qua trang. Host normalize/fit embedding cap trước immutable closure, khóa permit với revisions, fork riêng thành viên đã consumed. Full/phase prompt đồng bộ; final/evaluator giữ source scope và prediction partial. Mặc định vẫn `full_coverage`.

Bản cuối **257 CM4 + 92 shared/evaluator = 349 test PASS**, differential baseline 10 stage đạt. Preflight án gốc cùng `[0,927)` có full/full **7.982** và compact/phase **4.879 token** (−38,9%); baseline compact/phase `[0,929)` là **3.443 token**. Policy mới có overhead catalog/browser, chưa kết luận giảm tổng input hoặc bảo toàn recall. Payload không lặp 101 unassessed intervals; full spans giữ ở closure/final/inspect. Ba preflight exact-count/source/binding verified, **0 inference/deploy**. Xem [receipt/báo cáo](../reviews/cm4_model_controlled_survey_20261124/REPORT.md); dùng namespace mới, pilot do người dùng/AG chạy. Các checkpoint lịch sử bên dưới được giữ nguyên.

## CM4 — 24/11/2026, incremental runtime và profile giảm input

Đã triển khai runtime đọc suffix theo seq, state/context/index/hash tăng dần và public views detached; common compile frame/exact memo giữ source integrity và packet baseline. Query/passage/read/repair/M6/map dùng index đường nóng. Có catalog batch gọn, frozen instructions theo pha và auto candidate paging có điều kiện. Các profile prompt/navigation mới vẫn opt-in `full/full/manual` là mặc định; decoder, output cap và model không đổi. Xem [kế hoạch mục 19](plan/CM4_INCREMENTAL_RUNTIME_SNAPSHOT.md#19-checkpoint-triển-khai-local--24112026) và [báo cáo](../reviews/cm4_incremental_runtime_20261124/REPORT.md).

Bản cuối đạt **228 CM4 + 85 shared = 313 test PASS**, differential baseline 10 stage giữ payload/schema/refs/state. Preflight `cache/cm4-incremental-compact-final-20261124` trên `021095.txt [0,929)` có **3.443 input token**, frozen spec/binding khớp, **0 controller/embedding/reranker calls**. Cùng hai packet A audit, compact catalog giảm khoảng 32% input; ghép instructions theo pha giảm khoảng 45–47%. Projection state/context/prefix-hash trên ledger 716 event: p50 1.434,376 → 12,407 ms sau bootstrap; đây không phải tốc độ toàn pipeline. RAM còn tăng theo history; báo cáo giữ samples/RSS và giới hạn. Chưa có inference/deploy, quality/F1 hay noninferiority mới; không resume run cũ với binding mới.

## CM4 — 23/11/2026, phân biệt kết thúc partial với complete

Final còn unresolved search query hoặc deferred pair trả `stop_reason=partial` và `review_status=partial_with_unresolved_queries` / `partial_with_deferred_pairs`. Giữ prediction đã có, selection status và provenance; không kích baseline fallback khi đổi nhãn. Host citation matches vẫn được ghép vào prediction của run partial. Run xét xong giữ `complete`; lỗi/budget giữ trạng thái riêng. Chỉ áp dụng run mới, không sửa ledger/báo cáo lịch sử. Prepare namespace mới do code binding thay đổi.

Kiểm local bản production cuối: smoke engine/offline terminal/citation 36/36 đạt. Suite liên quan 67 ca có 66 đạt, một kỳ vọng cũ về prediction khi thiếu selector đã sửa; chạy lại ba regression sau sửa đều đạt (unresolved và mở lại, deferred, host citation partial). Kiểm diff với CRLF đạt. Không gọi inference/deploy; chưa có kết quả COLIEE mới.

## CM4 — 23/11/2026, ngân sách permit và evaluator CM4

Host kiểm toàn bộ query sau render instruction/special tokens/EOS bằng tokenizer embedding pin trước khi ghi permit. Nhóm vượt cap được chia lại, giữ nguyên text, hash, offsets và citation provenance; span đơn quá cap trở về unresolved để sửa. Regression nhóm 454 token tách 2+1 và thực thi, biên 448/449, citation provenance và fit lặp đều đạt. Live dùng embedding profile từ manifest; không cắt nguồn âm thầm.

Evaluator v2 nhận cả run root và session, freeze ledger cùng journal/diagnostics/reranker receipts, nối action cha–nhánh theo fingerprint của truy vấn durable và kiểm kết quả branch. Báo riêng hybrid pool 50, scored passages, top 10 passage, B duy nhất, kết luận định danh do model suy luận, pending và prediction precision/recall/F1. Prediction chưa có giữ unavailable/null; thiếu diagnostics giữ recall chưa xác định. Có thống kê reranker cùng controller/embedding usage.

Kiểm local bằng `.venv/Scripts/python.exe`: **87/87 PASS** cho cap, source gate, survey, passage, live, tool repair, evaluator và retrieval diagnostics; regression evaluator riêng sau review **6/6 PASS**. Bản sửa cap/evaluator còn được kiểm với implementation dual_search ở HEAD trước thay đổi đồng thời về reranker. Artifact thật `cache/cm4-query-review-v30-ag-20261120-105534942` freeze/score qua cả root/session đồng nhất: 3 diagnostics verified, 3 embedding requests lịch sử, 0 unknown attempt, prediction unavailable. Không gọi inference/deploy mới; chưa có artifact source-bound/reranker live local, chưa kết luận cải thiện COLIEE. Prepare namespace mới trước pilot vì code binding thay đổi.

## CM4 — 23/11/2026, đồng nhất truy vấn source-bound cho reranker

`DualSearch` truyền nguyên `source_query_text` đã kiểm nguồn/hash cho reranker trong nhánh `source_bound`, cùng chuỗi retrieval nhận: anchor và các citation/group members scoped được ghép thêm. Nhánh dual-query cũ giữ truy vấn rerank nguyên văn anchor. Giữ nguyên passage pool, top-k và kiểm provenance.

Kiểm local bằng `.venv/Scripts/python.exe -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_dual_search pipeline_v2.experiments.context_manager_v2.tests.test_passage_review`: **32/32 PASS trong 52,248 giây**. Regression kiểm truy vấn hai bước trùng nhau khi có/không có supports và từ chối support lệch nguồn trước retrieval/rerank. Không gọi inference/deploy; chưa có số đo recall/F1 mới. Prepare namespace mới trước pilot vì code binding thay đổi.

## CM4 — 23/11/2026, tự cấp vùng A kế tiếp

Profile `--survey-first` cấp thẳng nguyên văn khi bắt đầu và khi vùng hiện tại đã xét xong. Host dùng cây nguồn và giới hạn context để chọn vùng còn việc, lưu lựa chọn ở admission và dùng lại khi replay. Model vẫn được chọn cách xử lý mục chưa đủ ngữ cảnh. Preflight `cache/cm4-auto-survey-nav-local-20261123-151440587` mở trực tiếp `[0, 929)` của `021095.txt` với 6.546 input token và 0 request inference. Replay local ghi quyết định cho [1] rồi nhận thẳng vùng `[929, 2551)`; ledger chỉ có action đánh giá A, coverage giữ nguyên khi vùng mới vừa được cấp. Pilot cũ đã dừng với `operator_stop_file`; namespace mới cần để kiểm hiệu quả live. Xem [mục 5.5 của kế hoạch](plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#55-cấp-thẳng-nguyên-văn-a-ở-bước-điều-hướng-xác-định-được).

## CM4 — 23/11/2026, profile khảo sát A trước

Triển khai mục 5–9 của [kế hoạch](plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md). Profile `--survey-first` chờ hoàn tất khảo sát A rồi cấp quyền tìm. Batch nhận tối đa ba quyết định theo ref. Receipt Modal `finish_reason=length` đã xác thực và chưa có action cho phép giảm nhóm 3 → 2 → 1, giữ coverage và hàng chờ. Lượt chốt B ánh xạ nhãn do model trả và tự hiện trang ứng viên sau commit. Đường chốt citation duy nhất ghi trực tiếp vào kết quả, kiểm bằng fixture. Corpus thật có 7.708 file, chưa thấy header đạt quy tắc tự định danh hẹp. `--profile-timing` thêm thời gian các khâu và thống kê. Trần hiện dùng 1.024 token. Kết quả local/preflight là mốc kỹ thuật trước pilot AG.

Preflight `cache/cm4-survey-first-local-20261123-115942490` dùng đúng code binding, bắt đầu ở pha khảo sát với 3.270 input token và 0 request controller, embedding hay reranker. Dựng payload đầu mất 4,08 giây, trong đó 7 lần mở vùng A thử chiếm 2,66 giây. Ba phép đo local cho mỗi chế độ trên cùng payload đầu cho trung vị 4,42 giây khi tắt timing và 4,56 giây khi bật. Mẫu nhỏ chỉ kiểm chi phí ở preflight. Chưa quy được nguyên nhân của các đỉnh T181–T182 và T214–T215 trong run live.

Kiểm local bản cuối đạt 194/194 test CM4 và 35/35 test timing, transport và hybrid. Ca [5]/[18] trên byte gốc xác nhận host gom các span Hargrave đã được xác nhận cùng nguồn và giữ hai khối trích riêng với citation scoped. Các test dùng quyết định được script. Cần pilot AG để xác nhận model tự tạo đúng nhóm, mức giảm request và độ chính xác định danh.

## CM4 — chọn phạm vi A và hiển thị đủ shortlist B

Pilot `cache/cm4-identity-commit-fix-ag-20261122-181709912` ghi thành công `070847.txt = select` ở T035. Sau đó run dừng vì model qua lại giữa hai bản đồ A. Payload T045 gợi ý mở vùng chưa xét nhưng ref trỏ lên bản đồ toàn án. Bản sửa lọc lối lên khỏi catalog và schema khi bản đồ hiện tại có vùng con chứa byte chưa xét. Khi không còn lối xuống cho phần chưa xét, host cấp lại lối lên để model tiếp tục vùng khác. Chưa chạy live bản sửa điều hướng.

Pilot `cache/cm4-identity-first-ag-20261122-165805297` cho thấy model nhận mở đầu Hargrave của `070847.txt` ở T033, yêu cầu kiểm định danh ngay và trả `select` ở T034. Host từ chối ghi vì cùng ref [0, 900) xuất hiện hai lần với nhãn provenance khác nhau. AG đặt STOP sau 38 request, run chưa có prediction. Đã đồng nhất kiểu span khi kiểm trùng và mở rộng regression local tới lúc ghi quyết định. Pilot đã dừng giữ nguyên kết quả lịch sử.

CM4 bật reranker đưa tối đa 900 byte đầu của B vào lượt mở án và nhắc model đối chiếu định danh trước. Dòng metadata nhận diện được là gợi ý bổ sung. Model có thể đọc thêm hoặc để pending, và chỉ yêu cầu lượt kiểm định danh cuối khi định chọn B. Kiểm local trên nguyên văn `070847.txt` và `011064.txt` xác nhận phần mở đầu được cấp đúng vai trò, còn đoạn B trích Aqua-Gem chỉ được cấp làm bằng chứng về quy tắc. Thay đổi này đang ở mức kiểm local, chưa có kết quả inference live.

Pilot `cache/cm4-source-span-page-check-20261122-111459932` xác nhận live quay về A hai lần, dừng theo yêu cầu sau 59 request và 58 action. [2] được xét theo mục nhưng model vẫn phân loại hai căn cứ (a)/(b) thành facts. Model nhận đủ thẻ trước khi đóng cả hai lượt tìm. Ở lượt thứ hai, `070847.txt` lên đầu sau rerank và được mở nhưng model chốt không chọn. Host thiếu nhận diện chức danh Prothonotary ở phần mở đầu nên chưa cấp lượt kiểm định danh. Đã bổ sung mẫu mở đầu này và kiểm trên nguyên văn `070847.txt`: 20/20 test passage review đạt. Pilot cũ chưa có kết luận định danh hay prediction cuối.

Sau pilot dừng ở T028, regression local xác nhận `search → conclude_search_query → prepare` quay lại A với đúng ref và byte span. Nhánh khóa nguyên văn không cấp ref `remaining_visible` khi phần paragraph hiển thị có mục dạng `(a)`, `(b)` đứng đầu dòng. [1] của `021095.txt` vẫn có ref gộp. [2] vẫn có ref từng mục.

Trong luồng passage review, model được mở passage B từ trang đang có. Trước khi kết thúc lượt tìm, model phải nhận các trang thẻ còn lại. Payload chỉ rõ số thẻ chưa hiện, số B còn pending và ref mở thẳng trang chưa hiện tiếp theo. Các án chưa mở nguyên văn có thể giữ pending khi kết luận partial. Regression kiểm cả giao thẻ trang sau, lưu pending và quay về A.

Kiểm local 28/28 test passage review và span recovery, 33/33 test query review và live orchestration. Preflight `cache/cm4-source-span-page-check-20261122-111459932` dựng payload đầu 3.258 token và phát 0 request inference. AG dùng namespace này để xác nhận đường quay về A trên pilot.

## CM4 — phục hồi chọn span, 22/11/2026

Pilot `cache/cm4-source-span-recovery-ready-20261122-094355232` qua được [1] → [2] và search đầu tiên, với 27 reply hợp lệ. Sau khi chốt 4 án không chọn và kết thúc search ở T027, host crash khi dựng T028 vì source need thiếu `a_paragraph`. Đã tái hiện bằng regression search → conclude → prepare, rồi bổ sung metadata paragraph từ permit. Pilot cũ chưa có prediction. `070847.txt` đã vào shortlist nhưng chưa được mở, nên chưa có lượt kiểm định danh B.

Toàn suite đạt **171/171 PASS** trên bản trước chỉnh cuối bộ lọc catalog. Sau chỉnh bộ lọc, kiểm lại 58 test liên quan và replay T008/T020.

Đã sửa vòng lặp `no_search_needed` thiếu span ở đoạn [1] của `021095.txt`. Schema bắt buộc ref hoặc quote cho hai quyết định kết thúc. Ref `remaining_visible` ghi đúng từng khoảng chưa xét. Quote lệch đưa ref nguyên văn để xác nhận. LoopGuard đếm hợp byte mới đã xét và giữ tiến triển qua replay ledger. Reply thiếu span được ghi là schema reject; host cấp một lần sửa cùng phạm vi rồi dừng nếu lỗi lặp lại.

Kiểm liên quan trên bản cuối **58/58 PASS**. Replay reply thiếu selector cấp đường phục hồi, rồi xét [0,239), [239,285) và phần còn lại [285,927) để đóng đúng [1]. Replay nguyên văn T008/T020 xác nhận ref gợi ý hiện cả trong catalog và schema, chỉ ghi phạm vi sau khi chọn. Test LoopGuard xác nhận 239 → 285 byte và đổi lời hoặc lặp byte không tăng độ phủ. Preflight `cache/cm4-source-span-recovery-ready-20261122-094355232` khớp binding, cap 1.024, input 3.258 token, 0 request inference ở cả ba dịch vụ. Mốc live tiếp theo là tự qua [1] sang [2], rồi kiểm permit/search và định danh B. Xem [kế hoạch](plan/CM4_SOURCE_SPAN_LOOP_RECOVERY.md).

## CM4 — khóa nguyên văn A và kiểm định danh B, 22/11/2026

Đã nối hai bước mới vào profile live bật reranker. A ghi quyết định theo span, đính lời dẫn/citation theo vai trò, cấp permit chỉ chạy nguyên văn đã khóa và giữ đường đọc lại phần chưa xét. Thử nghiệm đầu dùng một nhánh nguồn, không nhân đôi RRF. B có lượt kiểm định danh riêng trước select, với ref A, tự định danh B và passage quy tắc trong B. Kết luận vẫn khóa một lần theo lượt tìm và B.

Toàn suite CM4 trên bản cuối đạt **163/163 PASS trong 135,673 giây** bằng `.venv/Scripts/python.exe -m unittest discover -s pipeline_v2/experiments/context_manager_v2/tests`. Local preflight `cache/cm4-source-bound-local-check-20261122-010201972` dựng payload đầu 3.233 token, 0 request đến cả ba dịch vụ. Kiểm trực tiếp nguyên văn pilot xác nhận heading `[9151,9170)` và phân biệt phần mở đầu `011064.txt` với thân [37] khi cấp vai trò tự định danh. Kế hoạch, ca kiểm và giới hạn nhận diện header/closing ở [CM4 source-bound](plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md). Recall và độ chính xác ngữ nghĩa cần đối chứng live.

## Sửa schema xgrammar — 21/11/2026

Pilot `cache/cm4-final-once-20261121-160727278` dừng ở T030 khi schema `conclude_candidate` chứa `uniqueItems`, bị backend xgrammar từ chối trước sinh token. Đã bỏ keyword này khỏi ba mảng ref gửi model; giữ nguyên kiểm trùng `a_refs`, `b_refs`, `identity_refs` ở host và khóa kết luận một lần. Regression kiểm schema không có keyword, cả ba ca ref trùng qua được schema nhưng bị host từ chối, không ghi kết luận lỗi, và ref hợp lệ vẫn chọn được B. Nhóm passage/live/dual đạt **36/36 PASS, 14,826 giây**. Local chưa cài xgrammar, nên chưa biên dịch schema trực tiếp bằng backend; cần AG chạy namespace mới để xác minh live. Không inference/deploy trong đợt sửa.

## CM4 passage review v3 — 21/11/2026, một kết luận cho B trong lượt tìm

Đã thay chấm/sửa phiếu từng hit bằng `conclude_candidate` đúng một lần cho mỗi `(search_query_id, case_id B)`. Trước khi chốt, mặc định không chọn nhưng pending; rời tạm không tạo nhận định phủ định. Chốt select cần evidence A/B và định danh B theo ref được giao; chốt không chọn không bắt đọc hết nhóm. Schema bỏ tool kết luận sau chốt và host từ chối nộp lại/đổi nhãn, kể cả mở lại hoặc dựng lại Engine từ ledger. Vẫn cho đọc tiếp, rời và mở lại, chỉ tự gom hit trong top 10. Kết luận âm ở query khác không xóa phiếu dương đã khóa; tiến độ từng query giữ riêng.

`read_case_passages` kiểm tối đa 3 kết quả bằng hash/span/receipt, phân biệt `new_content`, `already_read`, `no_hits`; kết quả có phần mới mở từ gap chưa giao đầu tiên, không đọc lại prefix cũ vì reset cursor. `revisit_case_passage` mở lại kết quả cũ có chủ đích. Cảnh báo tiến độ không tính đổi focus/lý do là nội dung mới. `read_passage_attribution` giữ tool nhưng mô tả/nhãn đúng là ngữ cảnh ±1.200 byte để model kiểm tra, không khẳng định host nhận diện attribution.

Kiểm local: toàn suite CM4 **158/158 PASS, 127,940 giây**; sau bổ sung kiểm metadata để không gán relation giả cho kết luận âm thiếu evidence, nhóm passage/live/dual đạt **35/35 PASS, 14,372 giây** trên bản cuối. Test phủ khóa một lần cả hai nhãn, nhiều hit chung một kết luận, rời pending, resume, ref sai, top 10, tìm hit đầu cũ/hit sau mới, overlap, đuôi mới sau prefix dài, no-hit, nguồn sai và kết luận qua nhiều query cùng need. AST/prompt được kiểm local.

Review độc lập phát hiện hai lỗi (tiến độ liên query và cursor prefix cũ), đã sửa và có regression. Replay chỉ đọc đúng raw reply T045 của `cache/cm4-grouped-reading-20261121-113512216` xác nhận schema v3 từ chối `assess_passages`; sau chốt không còn tool kết luận. Đây là kiểm wiring, không chứng minh model live tự phục hồi hoặc F1. Agent implementer/reviewer chạm usage limit trước báo cáo cuối; Main nghiệm thu trực tiếp bằng code và test. Không inference/deploy mới; AG cần prepare namespace mới. Contract/tài liệu: [kế hoạch](plan/CM4_DUAL_QUERY_RRF_RERANK.md), [CM4](../experiments/context_manager_v2/CM4.md).

## CM4 passage review — 21/11/2026, đọc theo án do model điều khiển

Theo chỉ đạo mới, nhánh dual-query/rerank gom passage theo án **chỉ từ top 10 hit đã giữ**, không bổ sung passage từ pool rerank. Model mở trực tiếp một án từ thẻ kết quả, không phải survey hết hoặc gán ưu tiên trước. Gói đọc giữ span A, định danh/giới thiệu B và các vùng passage cùng B theo thứ tự nguồn; vùng chồng lấn được hợp, vùng dài có continuation.

Model quyết định đọc tới đâu, đánh giá, đọc thêm ngữ cảnh hoặc dùng `return_to_candidates` để rời án đang mở và mở lại sau. Phiếu `select` không tự đóng án; phần chưa đọc/chưa đánh giá vẫn được ghi riêng. Có thể kết luận query khi còn ứng viên dang dở và host phải lưu trạng thái partial tương ứng. Trạng thái/cảnh báo tiến độ được giao trong payload passage review. Nhánh CM4 không bật reranker giữ contract survey cũ.

Phạm vi đợt này là code và kiểm offline, không inference/deploy Modal. Chi tiết: [kế hoạch dual-query/rerank](plan/CM4_DUAL_QUERY_RRF_RERANK.md). Các checkpoint dưới đây giữ bằng chứng lịch sử; kiểm local không chứng minh chất lượng liên kết A→B hoặc F1.

Kiểm bản cuối ngày 21/11: `.venv/Scripts/python.exe -m unittest discover -s pipeline_v2/experiments/context_manager_v2/tests` đạt **152/152 PASS trong 129,995 giây**, không gọi provider. Nhóm passage review có 9 test, bao gồm chỉ gom top 10 và loại hit thứ 11 trong pool, hợp vùng/thứ tự nguồn, continuation, rời/mở lại đúng vị trí, giữ án sau `select`, thu hồi phiếu dương qua nhiều trang, partial conclusion và cảnh báo/lỗi trong payload. Kiểm prompt và whitespace/conflict trên các file thay đổi đạt; `git diff --check` không chạy được trong môi trường này (`must be run in a work tree`), không ghi nhận là PASS. Agent tester bổ sung test nhưng bị usage limit trước khi báo cáo; Main đã sửa fixture dang dở và chạy toàn suite trên bản cuối.

## Cập nhật pipeline hiện hành — 20/11/2026, CM4 v28

Đối chiếu code hiện tại: engine `cm4-query-review-v28`, live CLI `cm4-live-v2`, source gate v4. Đây là phần thay đổi kể từ commit `7c230e5`; các checkpoint v24–v27 và tiến độ M0–M7 bên dưới giữ làm lịch sử. Hướng dẫn chạy hiện hành: [CM4](../experiments/context_manager_v2/CM4.md), [luồng model/context](../experiments/context_manager_v2/MODEL_CONTEXT_FLOW.md), [AG_CHECK](../reviews/cm4_query_review_v24/AG_CHECK.md).

| Thành phần | Thay đổi so với pipeline trước đợt này |
|---|---|
| Query lifecycle (`engine.py`, `query_review.py`, `cli.py`) | Khóa từng search query tới khi có conclusion; phải survey toàn bộ hits trước đọc raw B. Ledger giữ riêng survey/raw exposure, ưu tiên, assessment và unresolved. Query trùng sau conclusion trả lại kết quả cũ, không tự retrieval lại. |
| Source gate (`source_gate.py`, `query_options.py`) | Dùng `search_needed` / `no_search_needed` / `need_more_context`, không còn aliases gate cũ trong API CM4. Cho xét mệnh đề chưa có tên án/citation và span partial đủ ngữ cảnh; `signal_ref` tùy chọn. Positive một mệnh đề không phủ cả paragraph. |
| Đọc A và context | Ghép lại vùng A liên tục đã được giao qua `read_query_span`, kiểm provenance và cap; không lấp khoảng chưa đọc. V26 chỉ dựng map khi ở query mode và đếm theo projection CM4 thực, sửa crash sau search. |
| Focus và survey | V27 khóa gate mutations ở schema và host khi query đang mở nhưng vẫn cho đọc A; thêm first-unseen/progress, bỏ assignment priority không đổi. V28 thêm preview tối đa 320 ký tự có span/hash, đường quay lại ứng viên `read_next` chưa đọc và chặn conclusion khi còn ưu tiên chưa xử lý. Query có hits nhưng chưa đọc raw B chỉ được kết luận partial. |
| Nhu cầu đã xử lý | V28 loại span mệnh đề đã tìm khỏi lựa chọn tìm mới; chỉ tìm lại có chủ đích qua `revisit_source_need` sau conclusion. Những mệnh đề khác trong cùng paragraph vẫn được xét. |
| Live và STOP (`live.py`, `engine.py`) | Loop guard mặc định `warn`, mode `stop` chọn rõ; log kèm query progress/usage/context. STOP sau admission nhưng trước gửi ghi `submission_attempted=false` và `operator_stop_file`; tách ngân sách giữ chỗ khỏi usage provider. |
| Prompt | Giữ điều kiện/ngoại lệ pháp lý trong query; phân biệt lời đương sự với nhận định tòa; kiểm chiều A viện dẫn B và ngày quyết định đã xác minh, không suy ngày từ case ID. |
| Modal controller | Pin chuyển sang `fu-TfWPSIRNQIkZWM1W5O7HEv` theo đợt AG đổi profile/deploy đã ghi trong [bàn giao Modal](../reviews/cm4_survey_focus_fix_v1/MODAL_ACCOUNT_20261120.md). Chỉ đạo mới: giữ request gốc và chờ GPU vô hạn khi pending, không tự probe/retry/cancel vì chờ lâu. |
| Tests và tài liệu | Bổ sung query-review acceptance/current catalog và regression survey, gate, nguồn, STOP; fixture M6 nạp `explicit_leads` theo config. Tách hướng dẫn hiện hành khỏi `*_HISTORY.md` và offline replay; thêm plan Q1–Q4, báo cáo local/pilot và scripts kiểm prefix chỉ đọc. |

Giữ model/embedding/index/RRF, top 50 mặc định CM4, map cap 2.400 và input/output 8.500/512, cumulative uncapped. Chưa mở mốc mới hoặc có prediction/gold evaluation mới.

Evidence gần nhất: [pilot v27 và sửa v28](../reviews/cm4_survey_focus_fix_v1/PILOT_20261120.md). V27 có 153 admissions, 152 lượt controller thực gửi, 5 query survey đủ 250 cặp kết quả/220 án duy nhất nhưng chỉ 3 án nhận raw; AG STOP khi lặp screening. Provider: 685.243 input / 15.376 output controller tokens và 192 embedding tokens qua 5 request. Usage unknown của request embedding gián đoạn trước được giữ riêng, không coi là tiết kiệm. Chi tiết latency và run v26 ở [REPORT](../reviews/cm4_survey_focus_fix_v1/REPORT.md).

Kiểm lại trước push ngày 20/11: suite CM4 đạt **135 tests PASS trong 94,638 giây**, không gọi provider; `git diff --check` PASS. Regression M6 v15 bị skip vì thiếu fixture local (0 tests chạy), nên chưa xác minh lại regression đó trong đợt push này.

V28 đã có kiểm local 135 tests PASS và fresh prepare 3.129 tokens, 0 controller/embedding requests theo báo cáo pilot. Chưa có live/semantic acceptance v28 hoặc metric COLIEE mới. Khi code/root/settings đổi phải prepare namespace mới; không sửa plan/receipts cũ để resume. Codex chỉ kiểm local và chuẩn bị lệnh; người dùng/AG chạy inference/deploy.

CM4 v27 hiện tại: sau run v26 49 admissions, STOP sạch khi survey 10/50/0 raw B, sửa focus/cấp tool gate và route survey. Xem [REPORT v27](../reviews/cm4_survey_focus_fix_v1/REPORT.md) cho evidence, kiểm local và lệnh AG; chưa inference/deploy mới.

CM4 v26 sửa host crash sau query đầu của pilot `021095.txt`: bỏ map không dùng ở results mode, đếm map theo model projection, giữ cap 2400/8500/512. Kết quả và lệnh AG chạy lại ở [REPORT v26](../reviews/cm4_map_projection_fix_v1/REPORT.md). Chưa chạy inference/deploy mới hoặc đánh giá semantic toàn run mới.

Cleanup CM4 hiện hành ngày 19/11: engine `cm4-query-review-v25`, gate v4 bỏ aliases cũ, giới hạn catalog và recovery theo tools hiện hành, tách tài liệu lịch sử. Xem [kết quả cleanup](../reviews/cm4_query_review_v24/CLEANUP.md). Checkpoint v24 bên dưới giữ kết quả đợt triển khai trước cleanup.

## CM4 Q1–Q4 — 19/11/2026

Người dùng đã yêu cầu triển khai toàn bộ [kế hoạch query review](plan/CM4_QUERY_REVIEW_PLAN_20261119.md). Engine `cm4-query-review-v24` / live `cm4-live-v2` bổ sung khóa từng search query, survey toàn bộ tập hits trước đọc sâu, nguồn theo mệnh đề/partial span và loop warn mặc định cho AG điều khiển STOP. Kết quả local cùng hạn chế cập nhật tại [REPORT](../reviews/cm4_query_review_v24/REPORT.md); [AG_CHECK](../reviews/cm4_query_review_v24/AG_CHECK.md) có lệnh giao người dùng/AG chạy thật. Chưa có inference/deploy/live semantic acceptance mới. Trạng thái và receipts lịch sử bên dưới không thay thế kết quả đợt này.

Đã nghiệm thu kỹ thuật M3 và lượt tích hợp live M4 trên một query. Nền nguồn và passage đã qua kiểm tra toàn corpus. Full embedding, DB integrity, BM25 sparse, source tools và hybrid đã qua các bước kiểm tra ghi bên dưới.

AG review sparse đã hoàn tất ngày 10/11/2026, đạt correctness, index integrity và corpus parity, với 0 lỗi production chặn nghiệm thu. Hybrid local dùng vector cache đạt. Bốn ghi nhận còn lại liên quan startup/RAM, chi phí guard, revalidate và phạm vi M3. Khi nối harness, dùng session xuyên nhiều truy vấn; cân nhắc gom guard ở biên request sau khi giữ đủ kiểm tra invalidation. [Báo cáo AG](../reviews/m3_sparse_ag_review_v1/REPORT.md).

| Mốc | Tình trạng | Đầu ra đã có | Việc còn lại |
|---|---|---|---|
| M0 — Khóa nguồn/profile | Đã khóa nguồn, cohort và embedding profile | Manifest train, exposure/split ledger, Qwen revision và runtime L4 | Model/tokenizer/ngân sách cho agent được chốt khi sang M4 |
| M1 — Nguồn/cấu trúc | Đã nghiệm thu trong contract đã ghi | Raw registry, byte offsets, paragraph/quotation/unknown, vùng nguồn | Xử lý ngữ nghĩa tiếng Pháp được hoãn theo yêu cầu |
| M2 — Passage/context mapping | Đã nghiệm thu toàn train | 415.693 passages, 382.343 parents, 7.708 án, tokenizer và context refs | Tầng giao payload cho agent thuộc M4 |
| M3 — Chỉ mục hybrid | Đã nghiệm thu kỹ thuật | BM25 sparse, exact dense + RRF, Qdrant full verify, source tools có phân trang và lượt query embedding thật | Theo dõi latency provider và dense ở các run tiếp theo |
| M4 — Tools/harness | Đạt nghiệm thu kỹ thuật live trên một query | Probe schema phân nhánh và corpus một cặp qua policy v3. Ledger xác nhận một assessment có raw refs đúng A/B và 0 retry. [Báo cáo live](../reviews/m4_live_20261112T093650531Z/corpus/report.json) | Độ đúng ngữ nghĩa và chất lượng COLIEE được đánh giá theo mốc tương ứng |
| M5 — Baseline lịch cố định | Đường nối assessment M4 đạt nghiệm thu live trên một query | 31 ứng viên, 5 assessment đúng locator need và raw refs A/B, 30 context chờ bằng chứng, 0 retry. [Báo cáo live](../reviews/m5_live_20261112T100428470Z/assessment_report_1794478173138712200.json) | Bộ chọn số án biến thiên cần policy chốt trên discovery, rồi nghiệm thu M5 end-to-end |
| M6 — Agent thích ứng | Đã tích hợp hybrid và kiểm local; chưa nghiệm thu live/semantic | Controller purpose tools, dynamic schema, provenance, budget/resume, targeted review, hybrid M3 và ledger embedding; 97 test liên quan PASS | Nghiệm thu controller và query embedding live, nối selector/fallback M5 đã khóa, so fixed/adaptive theo cùng profile |
| M7 — Đánh giá khóa | Chưa chạy | Có split/exposure protocol | Freeze hệ thống, chạy evaluation, phân tích lỗi và cost theo protocol COLIEE đã kiểm |

Mốc M3 chỉ chốt khi đủ phạm vi trong kế hoạch tổng thể. Việc ingestion PASS hoặc hybrid trả top 20 là các gate kỹ thuật thành phần. Số top 20 của retrieval chưa phải số án noticed được chọn cuối cùng.

Ngày 11/11, full verify sau phục hồi Qdrant đạt đủ 415.693 points. Source tools đạt 54 kiểm thử liên quan và kiểm tra trên corpus thật. Mở nguồn của ba án từ kết quả cached hybrid lúc phục hồi cũng đạt. Hai lần chạy tích hợp mới với dense exact gặp timeout 120 giây, và lần chẩn đoán giới hạn 300 giây cũng hết thời gian. Gate query embedding thật đã có manifest một request và lệnh dành cho người dùng hoặc AG. [Công cụ M3](M3_SOURCE_TOOLS.md) · [Báo cáo triển khai](../reviews/m3_completion_v1/REPORT.md)

Ngày 12/11, AG chạy lại trên máy hiện tại sau khi khởi động Docker Desktop. Cả ba lượt cached hybrid đều đạt với timeout 120 giây và 0 request Modal. Dense exact mất 30,20, 12,40 và 42,11 giây. Kết quả xác nhận đường tích hợp trên máy này trong đợt kiểm tra và để ngỏ nguyên nhân của các timeout trước. [Kết quả chạy lại](../reviews/m3_completion_v1/REPORT.md)

Ngày 12/11, Main đối chiếu lượt query embedding thật với manifest, admission, ledger và stdout. Một request thành công với 184 input tokens, 0 retry. Kết quả gồm 20 án khác query, khớp RRF tính lại từ ba kênh. Main kiểm 200 passage leads với M2 đã seal và nguồn raw. Tổng thời gian 575,51 giây, trong đó RPC embedding 481,24 giây, xử lý remote 0,82 giây và dense query 13,09 giây. Đây là nghiệm thu đường chạy kỹ thuật. Chất lượng COLIEE được đánh giá ở M7. [Receipt nghiệm thu](../reviews/m3_completion_v1/real_query_execution/main_acceptance.json)

Ngày 12/11, bản M4 trước cập nhật contract đạt 11/11 test M4 và 61/61 test khi chạy chung với regression M3 liên quan. Lượt replay sáu bước trên corpus thật và kết quả hybrid đã lưu cũng đã đạt ở vòng triển khai, với 0 request live.

Contract assessment v2 áp dụng mục 2.1 của kế hoạch. Transport nhận JSON Schema theo nhánh. Host kiểm lại JSON, raw refs và provenance, ghi riêng hồ sơ thiếu bằng chứng và lỗi output, đồng thời giữ usage của lượt bị từ chối. Đạt 22/22 test M4 và 79/79 khi chạy chung với hồi quy M3/M5 liên quan. Các test xác nhận truyền đúng schema, từ chối JSON có khóa trùng, fallback và 0 request sửa output. Adapter giữ được quan hệ dẫn lời và offsets trên nguồn thật. Schema phân nhánh chưa được kiểm trên engine live. [Hướng dẫn M4](M4_HARNESS.md)

Adapter Modal đếm đúng 30 token của prompt canary đã lưu bằng tokenizer và chat template đã khóa. Replay local trên `017984.txt` dùng corpus thật và năm phản hồi giả lập, chấp nhận một assessment có raw refs A/B và dừng theo contract. Nghiệm thu live theo [lệnh dành cho AG](M4_HARNESS.md#nghiệm-thu-live-trên-modal).

Probe live đầu tiên dừng với `NotFoundError`, không có Modal call ID và không có phản hồi model. AG xác định workspace từ chối tra cứu pin bằng `version=1`. Adapter đã chuyển sang tra cứu theo tên, kiểm ID function trước khi gửi và xác minh tra cứu thành công bằng metadata Modal. [Receipt lần đầu](../reviews/m4_live_20261112T074944211Z/probe/report.json)

Probe tiếp theo đạt schema phân nhánh trên L40S, ghi một assessment chờ bằng chứng B với 601 token vào, 124 token ra và 0 retry. Lượt corpus trên `017984.txt` đạt 6/6 response theo schema và hết cap sau sáu action tìm kiếm, với 7.428 token vào, 344 token ra và 0 retry. Ledger cho thấy hit đầu đã có `open_ref` hợp lệ trong payload kế tiếp. Controller tiếp tục tìm và chưa mở B. Prompt corpus đã được sửa để ưu tiên mở hit, giao lại raw refs A/B và assess. Cần chạy lại riêng corpus để kiểm thay đổi này. [Probe đạt](../reviews/m4_live_20261112T081741491Z/probe/report.json) · [Lượt corpus](../reviews/m4_live_20261112T081741491Z/corpus/report.json)

Runner corpus hiện lọc nhánh action theo payload trước mỗi request. Khi đã có hit mở được, schema chỉ cho phép mở nguồn. Lượt assessment chỉ khả dụng khi đã giao raw refs A/B. Host kiểm lại schema của lượt trước khi chuyển action cho harness. [Quy tắc nghiệm thu corpus](M4_HARNESS.md#nghiệm-thu-live-trên-modal)

Giao diện model của runner corpus dùng tên theo mục đích và mô tả tool của lượt hiện tại. Model chọn cụm tìm và đánh giá bằng chứng. Host điền kênh, giới hạn, `open_ref` và tham số nạp lại từ state. Báo cáo lưu tên tool model nhận cùng action nội bộ tương ứng. Cần kiểm giao diện này trong lượt corpus live kế tiếp.

Lượt corpus kế tiếp trên `017984.txt` đã tìm một hit, mở đoạn B và nạp lại raw refs của cả A/B. Request assessment dừng ở cap 512 output token với `finish_reason=length`. Tổng 4 request, 9.294 token vào, 592 token ra và 0 retry. Runner corpus đã thu gọn assessment thành hai nhãn và một lý do tối đa 120 ký tự, đồng thời điền refs từ payload. Cần kiểm lại riêng corpus trên Modal. [Receipt lượt corpus](../reviews/m4_live_20261112T091854117Z/corpus/report.json)

Policy `m4-corpus-actions-v3` đạt cả sáu tiêu chí trong lượt live trên `017984.txt`. Năm request kết thúc với `finish_reason=stop`, 0 retry, 10.230 token vào, 175 token ra và tổng thời gian 249,241 giây. Lượt assessment dùng 75 token đầu ra. Ledger xác nhận assessment của `017984.txt` → `082632.txt` dùng đúng raw refs của hai phía trong payload hiện tại. Nhãn `contradicted` là suy luận của model. Đây là kết quả nghiệm thu giao thức, schema và giao bằng chứng của M4 trên một cặp. [Báo cáo](../reviews/m4_live_20261112T093650531Z/corpus/report.json) · [Ledger](../reviews/m4_live_20261112T093650531Z/corpus/events.sqlite3)

Đường nối M5 → M4 đạt 55 test local. Kiểm runner trên corpus thật `017984.txt` với phản hồi Modal giả lập nhận 31 hồ sơ ứng viên, chấp nhận 5 assessment theo locator need và giữ 30 context khác chờ bằng chứng. Đếm prompt bằng tokenizer thật được 15.238 input token qua 5 request giả lập. Gọi tiếp tục cùng run giữ tổng 5 request và usage, không gửi thêm. Đầu ra giữ `selection_status=pending_selection`. [Hướng dẫn nghiệm thu M5](M5_FIXED_BASELINE.md#nối-hồ-sơ-cố-định-vào-assessment-m4)

AG đã chạy live đường nối M5 → M4 trên `017984.txt`. Main đối chiếu basket với ledger từng context và usage tổng. Cả 5 request kết thúc `finish_reason=stop`, dùng 15.238 token vào, 266 token ra, 0 retry và không có receipt chưa rõ. Năm assessment được validator chấp nhận với đúng refs A/B và locator need, đều có quan hệ `unknown`. Ba mươi context còn lại tiếp tục chờ bằng chứng. Mỗi target dừng ở `budget:request_cap` sau một assessment theo profile đã khóa. Basket giữ `selection_status=pending_selection`. [Basket](../reviews/m5_live_20261112T100428470Z/evidence.json) · [Báo cáo live](../reviews/m5_live_20261112T100428470Z/assessment_report_1794478173138712200.json)

M5–M7 lần lượt xây baseline, agent thích ứng và đánh giá khóa.

Ngày 12/11, triển khai M6 theo giao diện tool theo mục đích tại mục 1.1 của kế hoạch. Host giữ tham số kỹ thuật, source/candidate refs và cursor; model chọn vấn đề, citation, ứng viên/trọng tâm đọc, assessment và dừng. Catalog/schema từng lượt nằm trong admission ledger; citation có tiếp tục scan; review đếm cả attempt chờ bằng chứng; counterevidence không bị chuyển thành identity support. Bản cuối đạt 80 test M3 source/M4/M5/M6 liên quan; review độc lập đạt 20/20 test M6 và không còn lỗi chặn trong phạm vi local đã kiểm.

Replay trên `017984.txt` dùng BM25 cả hai kênh, nguồn thật và tokenizer đã khóa: 6 ứng viên, 5 lượt giả lập, một assessment nhãn giả lập `unknown`, 0 request model/Modal, 0 retry; resume không gửi thêm. Bản replay cuối khớp implementation fingerprint hiện hành. Đầu ra `prediction=null`, `selection_status=pending_selection`. Tổng input được tokenizer đếm là 52.385 token, payload lớn nhất 14.426 token; đây là chi phí prompt giả lập theo cấu hình kiểm tích hợp, không phải provider usage hoặc budget đã hiệu chỉnh. Chưa chứng minh chất lượng pháp lý hoặc lợi ích so M5. [M6](M6_ADAPTIVE.md) · [Báo cáo local](../reviews/m6_local_v1/REPORT.md).

M6 có profile `channel=hybrid` dùng ba kênh và RRF của M3, với cap và ledger embedding riêng. Kiểm local `095448.txt` qua Qdrant exact và vector cache đạt ở lượt thứ hai, sau một HTTPError ở lượt đầu. M6 mở nguồn và ghi một assessment giả lập qua 5 lượt controller giả lập. Cả hai lượt có 0 request Modal. Runner `prepare` đã lưu plan live với cap một embedding và preview payload. [Báo cáo hybrid](../reviews/m6_hybrid_local_v1/REPORT.md).

Ngày 13/11, AG hoàn tất pilot M6 hybrid trên ba query discovery. Candidate recall là 0/12. Hai query không thực hiện search, query còn lại chỉ tìm với issue một ký tự. Controller v2 giới hạn complete sau search, từ chối issue thoái hóa và thu hồi navigation binding đã dùng. Bản sửa kiểm local, chờ chạy lại live theo cùng cap. [Phân tích pilot và hướng dẫn chạy lại](../reviews/m6_discovery_pilot/PILOT_V5_FINDINGS.md)

Ngày 14/11, người dùng cho phép tối ưu retrieval theo mốc nghiệm thu. RT1 chỉ thêm capture raw kết quả các kênh ngoài payload model, link/hash và verifier, không đổi prompt/schema/caps hoặc policy retrieval. Bản local đạt 56 test M6 (1 skip do thiếu saved pilot ledger), review độc lập kiểm save/link failure và không đổi payload/call count. Có 0 request inference thật. Chưa có cached integration corpus mới vì Qdrant local chưa kết nối được và thiếu tokenizer controller pin; chờ AG kiểm, chưa mở RT2. Xem [kế hoạch RT1–RT5](plan/M6_RETRIEVAL_OPTIMIZATION.md#10-các-mốc-triển-khai-và-gate-nghiệm-thu), [báo cáo RT1](../reviews/m6_retrieval_rt1_v1/REPORT.md) và [lệnh giao AG](../reviews/m6_retrieval_rt1_v1/AG_CHECK.md).

Sau checkpoint RT1 ngày 14/11, đã tải tokenizer controller pin vào `cache/tokenizers/qwen36_27b_fp8`, kiểm SHA-256 cả tokenizer/chat template và đếm canary local đúng 30 token, 0 inference. Blocker thiếu tokenizer đã được gỡ; chưa kiểm lại Qdrant hoặc chạy corpus integration trong bước này. [Receipt tokenizer](../reviews/m6_retrieval_rt1_v1/tokenizer_setup_20261114.json).

Ngày 14/11, Main đối chiếu evidence run AG `cache/m6-retrieval-rt1-ag-20261114-103842345` và nghiệm thu RT1 engineering cached corpus: 100 án/kênh, 3 hits giao khớp pool, 91,534 giây, 0 inference thật; [receipt RT1](../reviews/m6_retrieval_rt1_v1/main_acceptance.json). RT2 đã triển khai ref tìm từ raw A bị cắt với policy v7, giữ full/partial metadata và exact spans/hashes, không gộp excerpt/gaps. Local đạt 62 test M6 (1 skip) và 9/9 cửa sổ scripted trên raw corpus thật/tokenizer pin, 0 inference/retrieval; giữ cả report lỗi script ban đầu và lượt sửa đạt. Chờ AG kiểm độc lập theo [hướng dẫn RT2](../reviews/m6_retrieval_rt2_v1/AG_CHECK.md), chưa mở RT3. [Báo cáo RT2](../reviews/m6_retrieval_rt2_v1/REPORT.md). Chưa có kết luận model chọn đoạn/query tốt hơn hoặc recall tăng.

Sau evidence AG, Main nghiệm thu RT2 bằng report/fingerprint/hashes của run `cache/m6-retrieval-rt2-ag-20261114-110349524` (9/9, 44,758 giây, 0 inference/retrieval); [receipt RT2](../reviews/m6_retrieval_rt2_v1/main_acceptance.json). RT3 đã triển khai opt-in bản đồ cấu trúc phân cấp với policy v8, ref nguồn/config, mở rộng/đọc mọi cấp, bounded page và coverage từ receipts. Bản cuối local đạt 73 test M6 (1 skip), 159 trang corpus literal/coverage và luồng navigation scripted; prepare 5.727 token, peak khi đọc raw 7.398/7.400. Allocation map 2.400 là phần của cap payload 7.400. Giữ các run lỗi/interrupted; 0 inference/retrieval thật, chưa đo semantic/recall. Reviewer subagent bị giới hạn sử dụng trước review đầy đủ các sửa cuối; chờ AG final review theo [AG_CHECK RT3](../reviews/m6_retrieval_rt3_v1/AG_CHECK.md), dừng trước RT4. [Báo cáo RT3](../reviews/m6_retrieval_rt3_v1/REPORT.md).

Theo yêu cầu bổ sung ngày 14/11, đã chuẩn bị input cap 10.000 trong profile mới và tăng context source engine lên 12.288, bind context/output vào prompt fingerprint. Local 25 tests liên quan đạt; canary prepare đúng 10.000 input token, 0 inference. **Chưa deploy hoặc nghiệm thu context live**; AG cần phối hợp app đang dùng ở máy kia, deploy và kiểm một long-context canary theo [hướng dẫn context 10.000](../reviews/m6_retrieval_rt3_ctx10000_v1/AG_CHECK.md). Evidence RT3 cap 7.400 giữ nguyên lịch sử; chưa mở RT4.

Người dùng điều chỉnh tiếp input cap còn **8.500 token**, thay profile 10.000. Profile mới giữ context engine 12.288, output 384, 8 request/actions; tổng input 68.000, total 71.072. Khi output 512 ở RT4 thì total 72.096. Dùng [hướng dẫn AG 8.500](../reviews/m6_retrieval_rt3_ctx8500_v1/AG_CHECK.md); giữ receipts 10.000 lịch sử, chưa deploy/inference thật.

Kết quả AG sau đó: local 25 tests/prepare ctx8500 đạt; AG báo deploy app v2 exit 0 (5,515 giây). Canary 8.500 đã admission một request, call `fc-01M7CBMZWGZDPFSPB4BBT9WB94` timeout ở client và cancel_requested, receipt unknown; actual input/output tokens, provider execution count/latency và cancel completion chưa rõ, embedding 0. Main kiểm local artifact/hash/tokenizer, không gửi thêm request. **Context live chưa nghiệm thu, RT3 final review vẫn chờ, chưa mở RT4.** Xem [checkpoint AG](../reviews/m6_retrieval_rt3_ctx8500_v1/ag_execution_checkpoint_20261114.json) và [bàn giao máy đích](RETRIEVAL_HANDOFF_20261114.md); không resend canary đã admission.

Nguồn đối chiếu gồm [kế hoạch M0–M7](plan/README.md), [M2 passages](M2_PASSAGES.md), [full ingestion](M3_FULL.md), [BM25 sparse và benchmark](M3_SPARSE.md), [hybrid thật](M3_HYBRID.md), [draft full search](plan/M3_FULL_SEARCH.md).

