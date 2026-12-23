# Bàn giao Pipeline V2 cho Codex trên máy khác

## Phân công hiện hành — 23/12/2026

Theo [quy tắc điều phối](AGENTS.md#điều-phối), AG chạy audit và đối soát độc lập, kể cả offline. Codex phụ trách mọi thay đổi code, gồm script audit, công cụ đo và test. Khi thiếu công cụ, AG chuyển yêu cầu cho Codex. Codex kiểm local rồi bàn giao commit và lệnh để AG chạy.

Theo yêu cầu mới của người dùng, Codex chỉ chuẩn bị code nền/phần chức năng cơ bản, kiểm local bằng fixture/mock và bàn giao commit, cách dùng CLI, giới hạn cùng lỗi còn lại. AG chọn tập query case trong phạm vi được giao, chuẩn bị campaign/continuation, khóa cấu hình/pins, prepare/preflight/verify/seal rồi deploy, chạy, giám sát và báo cáo. Codex không chuẩn bị hay khóa run thật kể cả offline; không cần đợi AG chọn query case để hoàn tất code.

Quy định chi tiết ở [AGENTS.md](AGENTS.md), [điểm vào hiện hành](pipeline_v2/docs/CM4_CURRENT.md), [runbook](pipeline_v2/docs/CM4_AG_RUNBOOK.md) và [giám sát AG](pipeline_v2/docs/CM4_AG_MONITORING.md). AG giữ mọi gate, provenance, usage/cost và scope/allowance đã được giao; không tự sửa code hoặc đổi pins của run đã seal. Thiếu công cụ/lỗi code thì chuyển evidence cho Codex; thiếu quyền chạy hoặc ngân sách thì hỏi người dùng. Phân công này thay các chỉ dẫn cũ yêu cầu Codex chọn query case, tạo/khóa campaign hoặc nghiệm thu prepare của run thật trước bàn giao. Các checkpoint bên dưới giữ nguyên làm lịch sử, không cấp quyền chạy lại.

## Continuation sau event 27 ngày 13/12/2026

Tra [CM4 hiện hành](pipeline_v2/docs/CM4_CURRENT.md) và [bàn giao evidence continuation](pipeline_v2/docs/CM4_AG_EVIDENCE_CONTINUATION.md) trước vận hành. Target mới là `selected10-evidencefix-20261213`, kế thừa hai query case COMPLETE và 8 requests/5 actions của `016438.txt`. Chỉ dùng lệnh khi mục nghiệm thu bàn giao ghi PASS. Các mốc request 74 và phục hồi bên dưới thuộc lịch sử.

## Điểm dừng hiện hành của selected10

Sau continuation đầu, `selected10-schemafix-20261211` đã tới request 74 và dừng tại receipt 293 vì host từ chối khoảng trắng cuối reason. Dùng [bàn giao continuation sau request 74](pipeline_v2/docs/CM4_AG_RELEASE_CONTINUATION.md) sau khi Codex xác nhận run con `selected10-releasefix-20261212` có rehearsal PASS. Các lệnh phục hồi shard và receipt 171 bên dưới thuộc các điểm dừng trước.

## Khôi phục vector shard và resume run selected10 — 11/12/2026

Run mới dừng sau 8 embedding calls success do thiếu vector shard local. Đã khôi phục 9.022 file thiếu cùng một NPZ hỏng, rehash 12.992 files PASS, loader 6.496 batches / 415.693 passages PASS và 8 nhánh dense status ok / 0 model requests. Docker/Qdrant đã chạy lại. Run drift trống, giữ native 13 requests/actions và mọi helper receipts. Bằng chứng ở cache/cm4-runs/selected10-fresh-20261211/VECTOR_RESTORE_VALIDATION.json. AG dùng [hướng dẫn resume](pipeline_v2/docs/CM4_VECTOR_SHARD_RECOVERY.md), tiếp tục cùng run, giữ chi phí cũ. Runtime preflight vẫn cần hardening kiểm vector shards trước inference ở đợt code tiếp theo.


## AG chạy mới tập 10 query case đã chọn

Người dùng cho phép chạy mới cả 10 query case sau khi được báo quy mô lịch sử nhỏ, controller known cost $0.005740430 cùng 8 embedding calls có billing chưa xác định. Authorization mới cho phép chạy lại 024310, giữ các campaign cũ và chi phí riêng. Hướng dẫn hiện hành cho run mới `selected10-fresh-20261211` tại [prompt AG chạy mới](pipeline_v2/docs/CM4_AG_SELECTED10_FRESH.md). Dry-run 10/10 PASS, chưa inference.


## CLI query case train tùy chọn — 10/12/2026

Đã tích hợp CLI `python -m pipeline_v2.run train` nhận `--query`, `--queries`, `--query-file` hoặc `--all`, tên run tự động hoặc `--name`. Tập train có 2.001 query case từ cohort M0 đã seal. Dùng `status/resume/pause/evaluate --run <name>` để vận hành run mới ở `cache/cm4-runs/`. Xem [hướng dẫn chạy tùy chọn](pipeline_v2/docs/CM4_TRAIN_RUN.md). AG hoặc người dùng chạy inference theo phân công.

Kiểm trên checkout E sau merge: dry-run 024310 PASS, 41 test CLI/evaluator/helper PASS. 35 test runtime đã PASS trước merge. Chưa chạy inference bằng CLI mới. Resume chặn code/config/source drift. Generic migration đổi runtime chưa triển khai, các campaign lịch sử cần continuation đã kiểm provenance/usage; đọc trạng thái và báo cáo thật trước khi tiếp tục.


## Hiện hành — sửa lỗi survey span và continuation giữ lịch sử — 10/12/2026

AG đã chạy `cache/cm4-fresh-10cases`, dừng tại `024310.txt` sau 3 requests/3 actions vì `survey_progress.diagnostic` coi nested fetched intervals là một khoảng đơn (`int(list)`). Chín query case còn lại chưa inference. Parent baseline: 16442 input / 829 output / 0 reasoning, known controller cost $0.001595278, 0 retries/unknown/in-flight/helpers. Giữ nguyên artifacts/report/ledger/pins cha; không chạy lại fresh hoặc sửa pins cũ.

Bản sửa đọc đúng mọi số lượng fetched spans, lọc query case/source hash và offsets hợp lệ. Continuation dùng campaign con `cache/cm4-spanfix-10cases-20261210`, header/code pins mới và import nguyên source events sau header cùng manifests/raw responses để giữ decisions/usage/cost. PLAN case đầu đánh dấu inherited; 9 case chưa chạy được chuẩn bị fresh. Parent once fence chặn khởi chạy lại, import gate chặn child inference trước khi nhập/xác minh xong. Lệnh AG hiện hành ở [CM4_AG_SPAN_RECOVERY.md](pipeline_v2/docs/CM4_AG_SPAN_RECOVERY.md); các lệnh fresh trong mục dưới là lịch sử trước sự cố runtime này. Kiểm readiness/import proof cuối trước execute.

Code đã push `e898683`. Target thật đã prepare/import **exit 0**, đủ 10 PLAN/PREFLIGHT + READY/HISTORY_IMPORTED, status `CAMPAIGN_VALID`/`PREPARED`, 158 source pins khớp. Review độc lập `inspect_campaign`/`validate_import`/`_ready` PASS: parent CAMPAIGN/READY/event hashes không đổi, 13 events child giữ nguyên suffix nguồn và usage3/3; chín case còn lại fresh/0requests, không in-flight/pending/final. Rehearsal runtime thật mở lại/preview ordinal4 PASS (6087 input, 0newadmission/provider/helper); kết quả kiểm trên target thật được ghi cùng [báo cáo validation](pipeline_v2/docs/CM4_SPAN_RECOVERY_VALIDATION.md) khi hoàn tất. Không chạy lại parent hoặc dùng lệnh fresh cũ.

**Final target reopen đã PASS** (`cache/cm4-spanfix-10cases-20261210/OFFLINE_REOPEN_VALIDATION.json`): ordinal4 ID `9c823667a33c3a37efaedc03c693b7024086ce0976f56f3384a1265a2dd97861`, input6087, usage3/3/ledger13/context/source hashes và known cost$0.001595278 giữ nguyên; 0newadmission/provider/helper. **Sẵn sàng bàn giao AG resume campaign con**, chưa chạy inference continuation. 52 tests chọn lọc PASS, không full-repo regression; xem [validation](pipeline_v2/docs/CM4_SPAN_RECOVERY_VALIDATION.md) cho lệnh/giới hạn và log các lượt kiểm bị ngắt.

## Phân công vận hành đã xác nhận — 10/12/2026

Người dùng giao Codex đọc định hướng, chuẩn bị/sửa code và lệnh; AG (Antigravity) chạy tập 10 query case, giám sát log/evidence/cost, dừng khi lỗi hoặc lặp vô nghĩa và báo cáo khi dừng. Codex không tự chạy inference/deploy. Commit/push thay đổi phù hợp sau kiểm local; không đưa credentials/cache/checkpoint vào Git. Bàn giao hiện hành: [prompt AG 10 query case](pipeline_v2/docs/CM4_AG_10CASES_PROMPT.md), [runbook](pipeline_v2/docs/CM4_AG_RUNBOOK.md). Giữ code/pins của campaign đã prepare; sửa runtime tiếp theo cần phương án riêng giữ provenance và chi phí cũ.

Kiểm lại trong lượt bàn giao: 13/13 tests local runtime/unlimited PASS (TEMP/TMP trong repo cache do sandbox temp); AST `plan.py` PASS. Campaign status `CAMPAIGN_VALID`/`PREPARED`, 157 source pins + READY/10 PLAN hashes/PREFLIGHT bindings khớp; standalone template fields/navigation đúng. Review độc lập prompt/runbook không có blocker. Chưa rehash xong toàn bộ inventory corpus từng plan và chưa refresh Qdrant ở lượt này; run vẫn kiểm các gate trước inference. Không có provider/helper inference hoặc deploy trong lượt Codex này.

## Hiện hành — Phục hồi sau sự cố ổ `G:`, gộp sạch vào core & sẵn sàng chạy campaign 10 query case — 10/12/2026

> **ĐỌC MỤC NÀY TRƯỚC.** Các mục từ 06/12/2026 trở về trước ở bên dưới là lịch sử trước khi hỏng ổ `G:` và trước khi chuyển sang kiến trúc local OpenRouter gộp sạch. Không dùng lệnh Modal CPU/controller cũ hoặc cố tìm/resume bất kỳ thư mục `cache/` cũ nào từ ổ `G:`.

### 1. Bối cảnh sự cố & quyết định kiến trúc
- Ngày 10/12/2026, ổ `G:` (`PNY 250GB SATA SSD`) hỏng phần cứng (`Ntfs 140` / `disk 51`), mất toàn bộ `cache/` cục bộ và các thay đổi chưa commit sau `aa23436`.
- Repo đã được clone mới tại `E:\Git\coliee-case-retrieval` và dựng lại toàn bộ tính năng + 8 lớp hardening (06–10/12/2026) theo **hướng gộp trực tiếp vào core + `pipeline_v2/experiments/cm4_local_runtime/`** (commit `3a686c4`, đã push `origin/main`, cộng thêm bản vá nhỏ trong `plan.py` cho chế độ standalone fresh).
- **Đã loại bỏ hoàn toàn** chuỗi wrapper chồng lớp `*_continuation.py` / `*_successor.py` và không dùng `unittest.mock.patch` trong runtime sản xuất. Toàn bộ campaign 10 query case sẽ chạy lại từ đầu (`fresh`).

### 2. Kiến trúc hiện hành (Local Runner + OpenRouter/Chutes + Qdrant `C:` + Modal Helpers)
- **Controller**: OpenRouter → Chutes (`qwen/qwen3.8-27b`, FP8, `reasoning_tokens: 0`), entry mặc định [openrouter-local-full-case-recovery.json](pipeline_v2/configs/runtime/openrouter-local-full-case-recovery.json) (`cm4-local-runtime-entry-v4`, `full_case_v1`, `operational_limits: unlimited`, per-request caps hữu hạn `8500` input / `1024` output).
- **8 lớp hardening đã gộp trực tiếp vào `context_manager_v2` / `cm4_modal_runtime` / `cm4_local_runtime`**:
  1. `paragraph_context_v1` (`evidence_continuity.py`, `configured.py` v4, `native.py`, `configured_service.py` v2).
  2. Structured query grounding (`query_grounding.py`, `retrieval_policy.py`: `retrieval_query_grounded_source_v1`, fallback về source-only khi `retrieval_query` chứa citation không có trong evidence đã cấp).
  3. Strict survey integrity & closure-attested deferred searches (`survey_completion.py`, `survey_progress.py`, `survey_policy.py`, `source_gate.py` giữ tổ tiên `replacement_context_parents` từ `source_gate_history`; `partial_deferred_searches` được campaign chấp nhận là `ACCEPTED_PARTIAL` → `COMPLETE_WITH_PARTIAL`).
  4. Unified generation + review + repeated-context recovery (`generation_recovery.py`, `engine.py`, `live.py`: 640-char `retrieval_query` guard, batch shrink `3 -> 2 -> 1`, dùng chung hạn mức 3 lần lỗi trên mỗi paragraph cho cả `RepeatedContextRequest`, và recovery cắt ngắn ở pha review).
  5. Action contract (`action_contract.py`, `passage_review.py`, `engine.py`: lọc pending read theo byte còn thiếu cùng nguồn, khử alias trùng, ẩn `conclude_candidate`/`request_identity_check` khi còn pending, thêm `release_requested_evidence` giữ nguyên candidate case đang mở, pause nonterminal `WorkflowPaused` khi schema model bị reject).
  6. Chutes/XGrammar grammar compatibility (`grammar_compat.py`, `openrouter_qwen.py`, `controller_budget.py`, `engine.py`: bỏ `pattern` xung đột `minLength`/`maxLength`, kiểm `check_reason` trên host, phân loại HTTP 200 + `{"error":{"code":400}}` thành `openrouter_upstream_invalid_request` trước identity check và pause nonterminal).
  7. Atomic `cm_context` ghi thẳng trong `request_admitted` (tránh lỗi `Context changed since admission` khi restart) + sticky `read_source_context` neighbor spans ở chế độ read-only và tự dọn khi paragraph settle (`engine.py`).
  8. Local runtime hardening (`cm4_local_runtime/windows_io.py` hỗ trợ đường dẫn Windows `>260` ký tự qua `\\?\` ở leaf I/O; `disable_qdrant_keepalive` gửi `Connection: close`; `cache_bridge.standalone_fresh_bindings` không phụ thuộc `cache/gw3/plan.json`; `provider_wait.py` xử lý cooldown và file `PAUSE`).

### 3. Môi trường & dữ liệu đã khôi phục trên máy (`E:\Git\coliee-case-retrieval`)
- **Python**: `.venv\Scripts\python.exe` (Python 3.12, đã cài đủ `pipeline_v2/requirements-m4-local.txt`).
- **Docker Qdrant `v1.20.0` (chạy trên ổ `C:`)**: container `coliee-pipeline-v2-qdrant` (`--restart unless-stopped`), dữ liệu nằm trong Docker named volume `coliee-pipeline-v2-qdrant-storage` trên ổ `C:` (`http://127.0.0.1:6333`, gRPC `6334`). Collection `coliee_m3_full_ef2f4d6950a5b9fd` đã khôi phục từ Modal snapshot (0 embedding calls), xác minh qua `verify_snapshot_database` đủ **415,693 điểm**.
- **Corpus & M3 artifacts (khôi phục không cần embed lại)**:
  - `data/task1_train_files_2026/cases/`: đủ **7,708** file vụ án.
  - `pipeline_v2/artifacts/m0_20261105_v2`, `m1_20261105_v2`, `m2_navigation_20261106_v3`, `m2_passages_20261106_v1`, `m3_opt_v2*`, `m3_pilot*`.
  - `pipeline_v2/artifacts/m3_full_train_20261108_v1/`: `lexical.sqlite3` (4.06 GiB) đã build lại khớp từng bit SHA-256 (`6ad1f818...`) với `seal.json`.
  - `pipeline_v2/artifacts/m3_sparse_20261110_v1/`: đã build xong (`31,961,166` postings), `SparseSession.search` PASS.
- **Tokenizer Qwen 3.8**: `cache/tokenizers/qwen38_27b_fp8/` (`tokenizer.json` và `chat_template.jinja` đã khớp SHA-256 pin).
- **Credentials & Modal helpers (`ducvan122006/main`)**:
  - `pipeline_v2/.env` đã có đủ biến local (`COLIEE_AUTH_MODE=sdk_profile`, `MODAL_PROFILE`, `MODAL_ENVIRONMENT`, `OPENROUTER_API_KEY`); `configuration check` PASS.
  - `cache/HELPER_BINDINGS.json` đã pin 2 Modal helper live (không chạy controller/CPU trên Modal): `embedding` = `coliee-pipeline-v2-embed-m3-opt-v2.Embedder.encode` (`fu-dkUOzKaSt7R5DcfeEgV9Uz`), `reranker` = `coliee-cm4-qwen3-reranker-l4.Reranker.score` (`fu-26OCERK87Az709kFkkOidW`).

### 4. Trạng thái kiểm thử & việc đang làm ngay lúc này
- **Offline tests**: 12/12 bộ test PASS (**105/105 test cases**, gồm `test_merged_hardening` 14/14, `test_merged_local_runtime` 8/8, `test_local_unlimited` 5/5, `test_paragraph_context_configured` 17/17, và toàn bộ hồi quy cốt lõi).
- **Live smoke test OpenRouter/Chutes**: `smoke_chutes --live` (`cache/smoke-chutes-20261210/SUMMARY.json`) **PASS 3/3 HTTP 200**, gồm `release_grammar_compat`, `reasoning_tokens: 0`, độ trễ 3.2–3.6s, tổng chi phí \$0.00029 (`unknown_cost_requests: 0`).
- **Campaign 10 query case đã `READY`**: `cache/cm4-fresh-10cases/` (`CAMPAIGN.json`, `READY.json`, 10/10 `PLAN.json` + `PREFLIGHT.json` PASS với `--check-qdrant`, `0` provider/Modal calls). Danh sách 10 query case khóa cứng (`LOCKED_TEN`): `024310.txt`, `053591.txt`, `016438.txt`, `038947.txt`, `028250.txt`, `006926.txt`, `069739.txt`, `004800.txt`, `014383.txt`, `028159.txt`.
- **Bước tiếp theo**: chạy tuần tự 10 query case tại `cache/cm4-fresh-10cases` (xem lệnh trong [CM4_AG_RUNBOOK.md](pipeline_v2/docs/CM4_AG_RUNBOOK.md)), theo dõi log/chi phí/pause theo từng case và nghiệm thu sau khi hoàn tất.
- **Lưu ý quan trọng cho Codex**:
  - `cache/cm4-fresh-10cases/CAMPAIGN.json` đã pin `source_pins` của toàn bộ code trong `cm4_local_runtime` / `context_manager_v2`. **Không tự sửa code đã pin** khi campaign đang chạy hoặc chuẩn bị chạy nếu chưa quyết định rõ có tạo thư mục campaign mới hay không.
  - Luôn dùng `.venv\Scripts\python.exe` tại `E:\Git\coliee-case-retrieval`.

## Git checkpoint — 06/12/2026

Đợt push tiếp từ `998a2fe`: evidence continuity/configured v3, monitoring/runbook, source-need decision opt-in và semantic probes, replay reranker4B/8B, cùng reports/acceptance và kế hoạch mới ở các mục bên dưới. Không suy ra thay đổi production mặc định từ các bài thử opt-in hoặc gói8B chưa chạy.

Kiểm trong lượt commit: 28 tests evidence continuity/configured/shared context + 51 tests reranker4B/8B/source-need, tất cả PASS; AST parse các Python chuẩn bị commit không lỗi, rà mẫu token/private key không có hit. Đây là kiểm local chọn lọc, không full-repo regression, không deploy/inference hoặc kiểm live trạng thái run. Giữ nguyên credential/cache/bundle/checkpoint và artifacts lớn ngoài Git như checkpoint05/12; report và scripts có thể cần artifact local đã seal để chạy trên máy khác.

## Gói replay Qwen reranker8B — 06/12/2026

User yêu cầu test8B tương tự4B. [REPORT](pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/REPORT.md), [AG_RUN](pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/AG_RUN.md), [AG_PROMPT](pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/AG_PROMPT.md); module mới `pipeline_v2/experiments/cm4_reranker_compare_8b/`. Giữexact22request/1643passages vàtop10,inputbinding96efbe26...,reusehistorical0.6B/4Bscoresvà344labelsAG,khôngrerunbaseline.8Brev77d193c791ed757ca307ee72715aa132723da912,BF16batch1L4,chưaGPUfit. AGđượcdeploymodulemodeappriêngvà1inspect+22score8B=23calls,0retry;OOMdừngkhôngtựđổiGPU/quantize. BASELINE.jsonpininput/oldworker/receipts/labels,sourcewirekhônggửibaselinescores/gold/labels. Newcanonicalcampaign8Briêng,collectonlysamecall;khôngreset/rerunproduction4B. Evaluator3way/pendingblindlabels/reasonsmới,táchgoldcoverage/identity vàsemanticutility,khôngclaimCOLIEEF1. XemREADY/VALIDATIONcuốitrướcAG. Codexchưadeploy/inference8B;productiongiữnguyên.

## Semantic-error probes021095 đã chạy — 06/12/2026

AG chạy `source-need-semantic-errors-qwen38-20261206-01`:24gen+1inspectsuccess,0retry/embed/rerank/stage2. [Nghiệm thu](pipeline_v2/reviews/cm4_source_need_semantic_errors_acceptance_20261206/REPORT.md)/verify.py/VALIDATION tínhlạiexactreportkhớp2AGreports/25callIDsvàREADYpins,0newRPC/inference. Baseline7search/3needcontext/2no; treatment7search/5needcontext/0no. HistoricalfalsefactsFN/FPlỗi cũ khôngtáihiệntrongfixture; FP-Hcảhai3/3lệchfocalsangLemieuxquote,khôngchấmfalse-searchcủaquoterulehợp lệ. FN1-H/FP1-F/FP2-Ftreatmentneedcontextlàconditionalalternativesđãcho phép,không3definiteregressions. Canonicalsource vẫnthiếutestparts dùwrittenquerycóđủ; hostcontextfalsephysicalnormalizationkhôngsemanticerror. GiữoptinKHÔNGpromotedefault,BM25densecontextvẫndeferred; chưafollowupreadingresolution. FN3-H vàFP3-Fcảhaiarmscóneedcontextlàứngviênsequenceđọcsourcehiệncónếusergiao. Tokensbaseline65338in/1839out,new71386in/1921out;gen431.4019803s,billingunknown. ReviewmớikhôngsửasealedAGartifacts/source/policy.

## Chuẩn bị thử decision errors ngữ nghĩa trên021095 — 06/12/2026

User yêu cầu thử ca khác từng sai search/no-search. [REPORT](pipeline_v2/reviews/cm4_source_need_semantic_errors_20261206/REPORT.md), [AG_PROMPT](pipeline_v2/reviews/cm4_source_need_semantic_errors_20261206/AG_PROMPT.md)/[AG_RUN](pipeline_v2/reviews/cm4_source_need_semantic_errors_20261206/AG_RUN.md). Chọn6focalspans từ audit021095T096Cotecriteria2/3,T101EliLillybcfalsefacts/no-search vàT135/136/137ownapplicationfalsesearch; sourcehash/offsets/requestedargs khớpaudit.2visibility/spans=12packets×2armsQwen3.8=24generations+1inspect,0retry/embed/rerank/deploy/stage2; run `source-need-semantic-errors-qwen38-20261206-01`. Reusecodepolicy/nativebench khôngđổiproduction.4packettestsPASS, reviewer24actualfrozenwindows/schema/nolabelleakPASS,max6721tokens; CPUXGrammar384cases8schemas0mismatch. Budget136724input/24576output. Đây làreconstructednativeprobes, khôngexacthistoricalpayloadreplay: oldsessioncachemất vàmetadataoldtokenizerqwen36 khôngproveruntimerevision; chưađượcclaimQwen3.8đãsai hoặcpolicyfix. Chấmfulltestretention/groupingkhôngbắtsearchmỗicriterion; FPscopeownapplicationkhácLemieuxrulelater, offscope phải riêng.6spanschỉ3semanticclusterscorrelated, không12independentsamples. CodexchưagọiModal/inference, AGbaselinecầnkiểmtáihiệnlỗitrước, khôngauto-promotedefault hoặc mởcontextretrieval. XemREADY/dry-run mới trướcexecute; khôngdùngrunIDcũ.

## Decision policy Stage1 đã chạy — chưa chứng minh lợi ích — 06/12/2026

AG run `source-need-qwen38-policy-20261206-01` hoàn tất1inspect+24generations success,0retry/embed/rerank/deploy/stage2. Codex [nghiệm thu](pipeline_v2/reviews/cm4_source_need_decision_acceptance_20261206/REPORT.md)/verify.py/VALIDATION tính lại report và actualnative host assessments từ journal khớp exact cảrun/evaluate-onlyreports,25distinctcallIDs, READYpinsPASS,0newRPC/provider. Haiarms cùng8search/4no trên12packets, baseline khôngtáihiện suppress-onlyrefusal/citation-presentno-search => chưa đođược incrementalbenefit, giữoptin KHÔNGpromotedefault. Contextcomplete7/8partialtrue→false làhostphysicalcoverage normalization, khôngtựlà7semanticerrors;0needcontextkhôngtựfail vìrubricchophépscopedsearch. C04quoted_source→court làpotentialattributionregression chưacausalgeneralization; C03both thiếuantecedentsupport dùqueryhiểurule; C04bothquerymấtvếH&C; N03tailunscreened chỉincompleteone-shotcoverage. Trướcđợttiếpcầntáihiệnlỗimụctiêu ởmatchedbaseline,chốt attributionrubric,táchdecision/query/coverage/resolution; khôngtựsửaprompttheo1outputhoặcmởBM25densecontext. Baseline59322in/1582out, treatment65370in/1631out; tổng366.6897235sgeneration,billingunknown. Stage2vẫnNOT_READY/0grant. Sourcefiles/sealspolicygiữnguyên; semanticreviewmới riêng, khôngsửaAGreviewlịchsử.

## Replay reranker 4B trên retrieval run mới — 06/12/2026

**Handoff đã sửa module mode:** AG preflight phát hiện lệnh file-path không import được bare `modal_app`; dừng0deploy/0model. `AG_RUN` hiện bắt buộc `modal deploy -m pipeline_v2.experiments.cm4_reranker_compare.modal_app`, Tee console logs trênPS5.1;22tests PASS gồm SDKmetadata và narrowimagelayout. READY cũ archive nguyênbyte `pre-module-fix/68d5c45c953b94e1/`, READY hiện hành đãsupersede localtrướcexecution; worker/input/allowancegiữ. AGrecheckpins/liveapps/campaign rồichạytheogói,khôngcầnallowancemới;Codexchưadeploy/inference.

User giao triển khai so sánh `Qwen3-Reranker-4B` với0.6B trên22requests/1.643passages của run `cpu-qwen38-053591-paired-20261205-01`. Gói riêng [REPORT](pipeline_v2/reviews/cm4_reranker_compare_20261206/REPORT.md), [AG_RUN](pipeline_v2/reviews/cm4_reranker_compare_20261206/AG_RUN.md), [AG_PROMPT](pipeline_v2/reviews/cm4_reranker_compare_20261206/AG_PROMPT.md); source `pipeline_v2/experiments/cm4_reranker_compare/`. Giữ exactpreparedquery/documents/order,sourcehash/offsets,pool50/top10; gold chỉevaluator. Đã phục hồi22preparedblobs qua read-onlystatevolume và kiểmSHA,size; khôngremote write/model. AG được deploy appcomparison riêng trênducvan122006/main,1tokenizerinspect+2parity0.6B+22score4B,0retry,khôngproduction/controller/retrievalnew. Batch4B1/BF16/L4, revision22e683669bc0f0bd69640a1354a6d0aebcfeede5. Canonicalcampaignmarker tại `cache/cm4-reranker-compare-20261206-campaign`; collectonlysamecall,khôngresume submit/clearlock. Xem READY/VALIDATION cuối trướcchạy. Codex chưa deploy/inference; chưaGPU/qualityPASS. Chỉsinglequerycasepilot,khôngsuygoldcoverage thànhfinalF1.

## Policy quyết định tìm nguồn — 06/12/2026

User yêu cầu ghi kế hoạch chi tiết, triển khai và prompt AG; không thêm ví dụ vào prompt. [Kế hoạch](pipeline_v2/docs/plan/CM4_SOURCE_NEED_DECISION_POLICY_20261206.md), [REPORT](pipeline_v2/reviews/cm4_source_need_decision_20261206/REPORT.md), [AG_PROMPT](pipeline_v2/reviews/cm4_source_need_decision_20261206/AG_PROMPT.md)/[AG_RUN](pipeline_v2/reviews/cm4_source_need_decision_20261206/AG_RUN.md). Opt-in `source_need_decision_v1` tách source need/search sufficiency/candidate confirmation, làm rõ suppress và needcontext; legacy defaults giữ nguyên, live/worker nhận explicit option. Không đổi sourcegate semantic/fallback, không hostregex. Newrun `source-need-qwen38-policy-20261206-01`:12sourcepackets/3querycases×2arms, Qwen3.8,24generation+1inspect,0retry/embedding/reranker/deploy. Native schema/allactions/compactv2, initial windows cố định exactspans, source-only singleaction fixture không fullagentreplay; proposed/effective hoststate và reviewtasks giữ riêng.20newtests+17regressionPASS, reviewer19checkpointtests+24actualfreezes+8historicallegacyparityPASS, CPUXGrammar384cases/0mismatch/7schemas. Inputtotal124692, treatment+504tokens/cell; max5735. READY83pins local, chưa deploy/inference. Đợt2followup16calls NOT_READY/0grant. **BM25/dense tìm context trong query case làm sau khi đánh giá policy**, chưa implement. AG phải full-logmonitoring/source-groundedmanualrubric, contextprobescho phép scopedsearch, negativecontrolsfalse-search và unknown/invalid giữdenominator. Owneractive không tựclear/retire; oldcancelled/retiredruns khôngresume. Không auto-promoteproduction hoặc claimCOLIEEF1 từ24cells.

## Fresh 053591 với context mới đã có gói AG — 05/12/2026

User yêu cầu chuẩn bị chạy mới từ survey sau thay đổi context. [AG_RUN](pipeline_v2/reviews/cm4_paired_fresh_053591_20261205/AG_RUN.md) / [REPORT](pipeline_v2/reviews/cm4_paired_fresh_053591_20261205/REPORT.md): run `cpu-qwen38-053591-paired-20261205-01`, configured v3, paired+writer context, giữ Qwen3.8/dual retrieval/pool50/top10passages/caps1109+46+24. Manifest `7f705375360e7e5683b6ff7cba1748832bb260c4f0df9826281cef2349dcc8ae`; upload36.130.487byte +launch, reuse verified same-account12.43GBarchive, không import state/survey cũ. Local44tests PASS + independent wrapper/source-pin review; actual coordinator→isolated real worker prepare5.462tokens/0provider PASS; READY258pins. AG dry-run→submit-only khi owner/namespace gates đạt→trace-only nhanh +full call/app logs→stop exact run nếu lặp đã xác nhận→collect saved call. Runtime vẫn warn, không làm phần5. Chưa deploy/inference trong lượt chuẩn bị này; không dùng lại recovery/run đã cancel hoặc tự clear owner. Retirement/diagnostic kết quả riêng bên dưới không chứng minh owner live vẫn idle.

## Retirement và diagnostic Qwen3.8 đã có kết quả — 05/12/2026

AG đã thực hiện retirement original/current+successor/gatefix: local archive/receipt `FULLCASE_INTERRUPTED_OWNER_RELEASED`, canonicalarchive b3f814ca49f6a57ba2866246100ed98f780e846ea8e7308e4257c3625be2e345, owner_after null, giữ2055checkpoint/grants, không resume. Diagnostic `needdiag-qwen38-053591-20261205-01` đã chạy32controller/18embedding/1inspect,30protocolsuccess+2N15-Ulength1024invalid,0retry,18retrieval files complete forvalidcells; overall INCOMPLETE_OR_INVALID giữ. [Nghiệm thu/chấm ngữ nghĩa](pipeline_v2/reviews/cm4_need_diagnostic_acceptance_20261205/REPORT.md), verify.py/VALIDATION tính lại controller report+18embedding validator+bindings+51distinctcallIDs+retirementreceipt,0newprovider/noLiveRPC. N10 searchsufficiency quáchặt dù U hiểu hardship; N13/N15 query gắn nhầm outer/inner attribution và thêm identifiers ngoài source ngay cả khi refs đủ. Chưa chứng minh yếu toàn bộ hiểu pháp lý; N15U truncation chưa chấm hoàn chỉnh.036378passageBM25rank84 với Squery/rank99literalshort,009880vắngmọitop100tested,densemissboth; khôngreranker/F1. Controller39972input/7222output/707.392sgeneration, embedding2786input; failedtokens giữ. Fullcaseknownfloor3472208input/24128output/3705.507s, helperunknowns/billing giữ. Khôngtựrerun/retry/tăngcap hoặc sửa sealedhistorical reports. Semantic review mới lưu riêng, original manual_reviewPENDING giữlịch sử.

## User cho phép đóng full-case interrupted để chạy đối chứng — 05/12/2026

Authorization mới: user chọn hướng2 và trả lời cho phép. Đóng original/current và successor/gatefix dang dở ở trạng thái interrupted; lưu final paid raw/usage, giữ checkpoint/grants, chặn resume rồi nhả exact retained global owner cho diagnostic. Codex chuẩn bị local, AG thao tác Modal. [Gói retirement](pipeline_v2/reviews/cm4_fullcase_retirement_20261205/AG_RUN.md)/[REPORT](pipeline_v2/reviews/cm4_fullcase_retirement_20261205/REPORT.md). Local đã kiểm chain1..2055,588effect descriptors/66helper descriptors; finalGPUcall fc-01M92EXYKD16B00NGCMYBW5EF9 SUCCESS/schema/model/usagePASS. Không gọi full-case resume/deploy hoặc sửa configured_version v2 sang v3. Original terminal marker có native gate; successor marker là administrative, native retained-owner proof chặn sau release. Không restore owner cũ. Diagnostic guard pins/dry-run hiện vẫn PASSQwen3.8; chỉ chạy sau retirement receipt OWNER_RELEASED, kèm CM4_AG_MONITORING. Chưa có remote retirement/inference bởi Codex trong lượt chuẩn bị; xem READY/VALIDATION cuối gói trước AG.

## Giữ context hai phía và tách cảnh báo lặp — 05/12/2026

Đã triển khai local các phần **1, 2, 3, 4, 6** theo yêu cầu; **không làm phần 5**. Configured spec mới `cm4-configured-fresh-v3` bật `paired_source_v1`: giữ context query case/candidate case đã nhận cùng opening của candidate case; phân biệt evidence đang hiện với evidence chỉ có trong lịch sử; thêm context cùng paragraph khi survey đọc câu sau; tách cảnh báo tiến triển khỏi sửa tool input. Runtime vẫn `warn`, không tự gác/chuyển/kết luận candidate case. Spec v1/v2 và gói đã seal giữ policy cũ. Xem [REPORT và kiểm chứng local](pipeline_v2/reviews/cm4_evidence_continuity_20261205/REPORT.md). Mọi prompt AG mới phải kèm [theo dõi toàn bộ log và dừng vòng lặp vô ích](pipeline_v2/docs/CM4_AG_MONITORING.md). Chưa deploy/inference, chưa tạo gói execution mới; không chạy lại gói cũ hoặc resume run đã cancel để áp code này.

## Diagnostic owner blocker và wrapper guard — 05/12/2026

AG báo global owner còn thuộc full-case cũ; successor CPU cancelled, checkpoint2055/provider_submitted effect588 chưa đối soát. Diagnostic0paidcalls/0admission. Không suy tasks0 thành owner stale/được phép clear. `cm4_qwen38_case_recovery_20261205.run_ag --collect-only` chỉ collect CPU call đã lưu, không tự settle GPU effect hay nhả owner. [AG_RUN mới](pipeline_v2/reviews/cm4_need_diagnostic_guard_20261205/AG_RUN.md)/[REPORT](pipeline_v2/reviews/cm4_need_diagnostic_guard_20261205/REPORT.md): yêu cầu export read-only checkpoint/effect cuối. Wrapper guard mới chặn owner trước corpus/journal và route lỗi trước admission ra namespace preflight riêng, khắc phục nguy cơ error-only journal gây foreign contents. Giữ nguyên sealed diagnostic PLAN/READY/modelQwen3.8/runID/caps; không sửa lịch sử, clear owner hoặc inference. Dùng wrapper guard sau slot được giải phóng hợp lệ; gói cũ giữ để kiểm pins.

## Bàn giao Git sang máy khác — 05/12/2026

Đọc trước [checkpoint bàn giao mới](pipeline_v2/docs/RETRIEVAL_HANDOFF_20261114.md#checkpoint-ban-giao-git-05122026). Đợt này đưa các thay đổi code/config/test/tài liệu đang có từ `9f75d5a` lên `main`; các mục bên dưới ghi lại từng lượt, không phải tất cả đều còn là lệnh hiện hành.

**Đã có submission recovery lưu local:** successor `cpu-qwen38-053591-gatefix-20261205-01`, call `fc-01M924KJ5GRQ15MT1PCS7PA9AX`, xem `pipeline_v2/reviews/cm4_qwen38_case_recovery_20261205/execution/submission.json`. Đây là bằng chứng đã submit, chưa xác minh trạng thái hoặc kết quả live trong lượt push. Máy khác phải kiểm/collect đúng call và owner/grants hiện hữu; không submit/deploy/reset dựa trên các đoạn “chưa chạy” cũ. Gói diagnostic riêng vẫn phải kiểm READY, pins và global owner trước khi chạy.

Git chứa source, cấu hình mẫu, báo cáo và metadata kiểm chứng nhỏ. `.env`, corpus, cache/tokenizer/vector, bundle tar/manifest lớn, DB/checkpoint/raw runtime và các cây nguồn phục hồi local không được chuyển qua Git. Pull code không đồng nghĩa phục hồi đủ execution package; giữ seals, paths và receipts gốc khi chuyển artifact riêng.

## Đối chứng chọn nguồn và search query Qwen3.8 — 05/12/2026

User giao triển khai bài diagnostic riêng để AG chạy. [REPORT](pipeline_v2/reviews/cm4_need_diagnostic_20261205/REPORT.md), [AG_RUN](pipeline_v2/reviews/cm4_need_diagnostic_20261205/AG_RUN.md), module `pipeline_v2/experiments/cm4_need_diagnostic/`. Run `needdiag-qwen38-053591-20261205-01`; exact current Qwen3.8/deployment snapshot, 4source packets N/C/S/U, 2repeats, cap32controller+1inspect+56embedding, 0retry/reranker. Offline dense batch dùng corpus vectors với inventory gốc, không cần dựng Qdrant; journal/fences riêng. Local19tests PASS, actual CPU XGrammar96checks/0mismatch bound final plan; historical dense top100 100/100, maxerror1.287e-7,0provider. READY39pins và wrapper dry-run PASS. Codex chưa deploy/inference; semantic review pending. N03/N10 null-context controls, S assistant-reviewed hypothesis không phải gold; selector/schema diagnostic không phải native replay. Không thay source/reference sau khi nhìn retrieval rank, không clear global owner để chạy chồng run hiện hành.

## Incident configured cloud gate và successor — 05/12/2026

Runquerycase053591current-01 failedtrướcworker/provider: runtime.run_native thiếuconfiguredv1/v2branch, rơilegacygate đòipreflight.json. Checklocalgóitrướcgọithẳngworker nênbỏsótcoordinatorboundary. [REPORT](pipeline_v2/reviews/cm4_qwen38_case_recovery_20261205/REPORT.md)/[AG_RUN](pipeline_v2/reviews/cm4_qwen38_case_recovery_20261205/AG_RUN.md): strictconfiguredgate trướcQdrant/vàtrướcworker, progresslogs vàsnapshotcommit/reuse. Mainread-onlyexportproofcall/task/checkpoint5files,0provider; CPUbootstrapcũ~41m36sbillingunknown, oldgrants/fencesglobalowner giữ. Successor `cpu-qwen38-053591-gatefix-20261205-01` cóguardfixedproof/terminal/once, mangretainedowner khôngclear/reset; budget1109/46/24giữ, sameaccountarchive-ref tránh12GBreupload, newoverlay~36MB. Manifest42006aca4b3e366032bcb405bfd25623dbaac027f2e93805457f48eab0852294. Actualruntime→isolatedrealworkerprepare5462tokens0providerPASS; xemtests/READYcuối. Khôngrerunlệnhgóicũ; chưadeploy/inference successor. OldQdrantscratchmất,nêncóthểcoldrestorethêmmộtlần,trước khi lưu snapshotmới.

## Lệnh AG chạy query case cũ với code hiện hành — 05/12/2026

User yêu cầu chạy lại query case053591.txt với thay đổi mới: [gói/lệnh AG](pipeline_v2/reviews/cm4_qwen38_case_053591_20261205/AG_RUN.md), [REPORT](pipeline_v2/reviews/cm4_qwen38_case_053591_20261205/REPORT.md). Fresh từ trước survey, all-controllerQwen3.8 trênducvan122006/main, configuredv2/writer_source_v1, prompt mới; dual source+retrieval_query/attribution/compact/priority-multispan-sentence/P10/pool50-top10passages giữ. Codex chỉlocal/package; AG kiểm owner→deployCPUonly→bindactualtargets→verify/uploadbase12.43GB+overlay→submitonce→collectsamecall/exportreview. RUNcpu-qwen38-053591-current-20261205-01; cap1109controller/46embedding/24reranker,0autoquota/reset/oldsurveyimport, khôngpairedE1 hoặcqualityupgradeclaim. Manifestde64eae3bb02e06dac9b6b58609162d25b268715d5f0ba063f6e18884750ab44; actualworker5462input/0provider, sourcepolicywriter_source_v1. Xem READY/VALIDATION cuối; không dùnglệnhhistoricalreplay/G1 đểáp code mới. Chưa deploy/inference trong lượtchuẩnbị.

## Context nguồn chung reviewer đã triển khai local — 05/12/2026

New configured spec v2 bật `query_source_context_policy=writer_source_v1`: capture nguyên văn query case thực có trong accepted writer request, bind need/target/search query/source, giữ ở assessment và identity cùng search query. Context display tách source hypothesis; final có refs context dùng được, giới hạn selected refs giữ8. Configured v1/freshv6 và artifacts đã seal giữ contract cũ; replay capture là API opt-in, không nâng run lịch sử. [REPORT](pipeline_v2/reviews/cm4_shared_query_context_20261205/REPORT.md) / [kế hoạch](pipeline_v2/docs/plan/CM4_SHARED_QUERY_SOURCE_CONTEXT_20261205.md). Codex chỉ local, chưa deploy/inference hoặc package AG READY; xem kết quả cuối trong REPORT trước khi chuẩn bị run mới.

## Thuật ngữ vai trò bắt buộc — 05/12/2026

Dùng **query case** cho án đầu vào và **candidate case** cho án ứng viên trong mọi trao đổi và phần triển khai mới. Quy ước đã ghi tại `AGENTS.md` và [CASE_TERMINOLOGY](pipeline_v2/docs/CASE_TERMINOLOGY.md); prompt/hướng dẫn tool, thông báo và tài liệu thiết kế đã đổi cách diễn đạt. Khóa protocol/checkpoint cũ chỉ giữ cho tương thích; không đổi nguồn, hash/offset, receipt hay snapshot đã seal. Nhãn nhánh thí nghiệm độc lập với vai trò án. Đây là sửa local, không deploy/inference hoặc thay pin của run đã seal.

## G1 Qwen3.8 đã nghiệm thu protocol/GPU — 05/12/2026

AG successorG1-02 PASS5/5; Codex đối chiếu40pins, revalidate prefix và6new effect raw/receipt/request/runtime/schema,16distinctcalls qua2runs vàcumulativecost. [Nghiệm thu](pipeline_v2/reviews/cm4_qwen38_g1_acceptance_20261205/REPORT.md): coverage7old+5new=12protocolprobes; historicalinvalid1giữ nguyên, tổng2inspect+14generate,40079input/1281output/162.7139sgeneration; startupmới158.537s. GPU_READY chỉchođúngpins/scopeG1; chưaquality/migrationaccepted/E1E2. AGbáoappsscaled0, CodexkhôngliveRPC lượtnghiệmthu. Không rerunG1; bước sau làfreezeE1matchedpacketsmọinhiệmvụ+targets/allowance trướcAG, chưa cólệnhE1 tronggóinày.

## G1 Qwen3.8: sửa helper probe, successor hữu hạn — 05/12/2026

AG G1-01 dừng ở generation9: helper thu hẹp nhãn chỉ sửa sibling properties, XGrammar vẫn cho cites_B khi ép cites_other. GPU load/runtime pins PASS;8generation success/1invalid/3notstarted,21960input/647output/79.6394s generation. Production union đã có đủ leaf constraints; chưa thấy lỗi tương tự, giữ nguyên. Helper mới và gói [REPORT](pipeline_v2/reviews/cm4_qwen38_g1_recovery_20261205/REPORT.md)/[AG_RUN](pipeline_v2/reviews/cm4_qwen38_g1_recovery_20261205/AG_RUN.md) giữ toàn bộ seal/journal/fences cũ,7probe reuse và5relation probes kiểm lại; cap1inspect+5generate,18119input/5120output,0deploy/0retry/0case/E1E2. Local kiểm99realCPUdecoder accept/reject, không chỉ compile; chưa chạy successor GPU. Chỉ dùng lệnh successor sau READY/dry-run; không rerun/reset G1-01.

## G1 Qwen3.8 đã chuẩn bị sau deploy — 05/12/2026

AG đã deploy controller3.8/reranker/CPU trên ducvan122006/main; Codex đối chiếu4IDs bằng read-only RPC, binding snapshot mới vẫn không cấp quyền case inference. Owners missing do lazy Dict, G1 explicit-create-if-missing rồi once/per-effect fences, không reset. [REPORT](pipeline_v2/reviews/cm4_qwen38_g1_20261205/REPORT.md) / [lệnh AG](pipeline_v2/reviews/cm4_qwen38_g1_20261205/AG_RUN.md): G1 cap1runtimeinspect+12generate,35761input/12288output,0retry/0case/0E1E2;34localtests và12CPUdecodercompilePASS, dry-run0RPC. Chưa gọi GPU/model trong lượt Codex; chưaGPU_READY/qualityPASS. Không redeploy hoặc dùng lệnh bootstrap/replay cũ để áp gói G1.

## Cấu hình mới ducvan122006 / Qwen3.8 — 04/12/2026

Theo yêu cầu mới, `.env` local và `current.json` đã chuyển sang SDK profile/workspace `ducvan122006/main`, all-controller Qwen3.8-27B-FP8 cho configured run mới; exact commit/tokenizer/template pin riêng, model/helper receipt checks giữ nghiêm. Function IDs default để null, bắt buộc actual deployment receipts. Embedding/reranker semantics/corpus giữ; không retarget old grants/checkpoints trên vanmmm400. [REPORT](pipeline_v2/reviews/cm4_qwen38_controller_20261204/REPORT.md), [bootstrap AG](pipeline_v2/reviews/cm4_qwen38_controller_20261204/AG_DEPLOY.md). **81 test local PASS; hai actual worker prepares và SDK recipes0RPC PASS. Chưa deploy/inference/GPU smoke, chưa E1/E2/quality adoption.** Có immutable code/tokenizer overlay + snapshot và lệnh AG bootstrap deploy-only; chưa có inference execution/EXPERIMENT_READY. Các mục PLAN_ONLY/default3.6 bên dưới là lịch sử trước lượt này.

## Tập trung cấu hình đã triển khai local — 04/12/2026, chưa bàn giao AG

[REPORT](pipeline_v2/reviews/config_env_implementation_20261204/REPORT.md), [cách cấu hình](pipeline_v2/configuration/README.md). User giao sửa toàn bộ/local và báo cáo, **chưa cần AG**. Shared loader/profile, configured spec/worker/target/model transport/Engine budgets, frozen CPU/controller/reranker recipes và resources đã nối; legacy contracts giữ exact pins. Local tests47+CM4 435(2skip)+worker21(2skip); actual worker baseline/alternate preflight0provider; local SDK recipes0RPC. Chưa sửa `.env` thật, đổi model mặc định, deploy/upload/inference hoặc tạo gói/lệnh AG. Kế hoạch3.8 bên dưới vẫn riêng; các lệnh retry lịch sử không dùng để chạy cấu hình mới.

## Kế hoạch tập trung cấu hình — 04/12/2026, chưa triển khai

[Kế hoạch account/model/runtime](pipeline_v2/docs/plan/CONFIGURATION_CENTRALIZATION_20261204.md) dựa trên [audit218source/20config](pipeline_v2/reviews/config_env_audit_20261204/REPORT.md): shared loader, một entry profile, bootstrap auth trước SDK, target/model/policy seal theo run; bỏ literal account/app và settings override ở đường mới, giữ historical bindings/receipts/grants. C0–C6 có scope/tests/ownership và phối hợp kế hoạch controller3.8. **PLAN_ONLY**; chưa sửa code/.env, deploy/inference hay thay lệnh query-replay retry hiện hành.

## Kế hoạch chuyển toàn bộ controller — 04/12/2026, chưa triển khai

[Kế hoạch Qwen3.6 → Qwen3.8 toàn controller](pipeline_v2/docs/plan/CM4_QWEN38_IDENTITY_ROLE_MIGRATION_20261204.md): user chốt thay toàn bộ nhiệm vụ controller3.6 bằng3.8-27B-FP8; bỏ thiết kế chia model theo pha. Giữ embedding/reranker; baseline3.6 chỉ cho đối chứng/rollback run riêng. Codex code/local/package/lệnh, AG deployGPU+CPU/smoke/E1mọinhóm/E2fullagent và collect/cost. PLAN_ONLY, chưa triển khai/deploy/inference; execution query-replay retry bên dưới giữ nguyên.

## Hiện hành — query replay checkpoint retry, 04/12/2026

Replay cũ thất bại trước provider do callback coordinator thiếu Delta changes/barrier. Đã sửa Registry, giữ lỗi poison gốc và cả hai terminal files; local nghiệm thu/gói mới ở [REPORT/lệnh retry](pipeline_v2/reviews/cm4_query_replay_checkpoint_20261204/REPORT.md). Stage `query-replay-retry`, RUN `cpu-query-replay-cpfix-053591-20261204-01`; giữ owner/grant/state cũ, proof terminal+graph+hash kiểm trước/sau claim. Không tăng allowance hoặc chạy lại survey. Codex chưa deploy/inference; dùng READY mới sau nghiệm thu, không resubmit lệnh replay cũ. Các mục bên dưới là lịch sử trước fix này.

## Hiện hành — replay query trên survey cũ, 04/12/2026

User yêu cầu giữ nguồn đã chọn, sinh lại query rồi retrieval/review; không chạy lại fullsurvey. [REPORT/gói replay](pipeline_v2/reviews/cm4_query_replay_20261204/REPORT.md) dùng sourcecheckpoint358/117events,21approved+33screened,29paidreceipts; query mới có origin/receipt riêng, không sửa requested_args cũ hoặc giả actionassessment. Stagequery-replay/RUN `cpu-query-replay-053591-20261204-01`; P10/source-bound-v5/policyv3. Không nhập oldcache/175olddecisions/3defer. Scopecontroller1109=29historical+21generation+1059newreview; helpersnewexperiment46/24, không reset oldgrant. Priorcompletedtrial2155721in/32913out báo riêng rồi cộngnewdelta once. READY/localproofs tạiREPORT; Codexkhôngdeploy/inference. Dùng lệnh replay thay lệnh freshv6 phía dưới.

## Hiện hành — decoder query và P10 một chiều, 04/12/2026

User giao sửa schema decoder và P10. Fresh mới là runtime/spec/launch v6, source-bound-v5, retrieval policyv3; RUN `cpu-fresh-053591-oneway-decoder-20261204-01`. Query bỏ pattern/length constraints ở decoder, host giữ nonblank và448token. Đã kiểm CPU XGrammar0.1.33 cả field và actual Engine action với query nhiều từ/quotes/Unicode/newline. Survey đóng một lần; không resume hoặc sửa/group nguồn sau closure, vẫn đọc evidence A/B và restore worker. Native/worker chặn oldfreshv1–v5; legacy artifacts giữ inspect/collect theo pin gốc. [REPORT/gates/lệnh mới](pipeline_v2/reviews/cm4_decoder_p10_20261204/REPORT.md). Codex chưa deploy/inference; chỉ dùng lệnh khi READY mới đạt. Các mục v5/P10-chỉ-kế-hoạch dưới đây là lịch sử trước triển khai.

## Incident fresh v5 — 04/12/2026: catalog shared dict và paid recovery

AG đã chạy campaign token448: diagnostic stage1 complete; freshstage2 failure host `KeyError('reason')` sau survey/materialization, chưa có final decisions. Đã sửa độc lập ownership schema bằng deepcopy. Exact checkpoint358 có117events/29controller/21approvedneeds/21paidcache; không phải5needs. Cả21canonicalcachelookupsPASS. [REPORT/gói tiếp tục](pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204/REPORT.md) giữ paidprefix615775in/4962out, owner/grant và cumulativecaps; chỉ còn1080controller/15embedding/3reranker. Không lặp stage1/survey, không đổi top-k/querypolicy hoặc áp P10. Codex chỉlocal+readonlyremote; xem READY/validation trước AGchạy lệnh trongREPORT.

## Quyết định mới — 04/12/2026: kế hoạch một chiều, bỏ resume survey

User chốt bỏ `resume_source_survey`, giữ survey → closure → retrieval/review → kết thúc. Chi tiết [P10 kế hoạch hợp nhất](pipeline_v2/docs/plan/CM4_CONSOLIDATION_20261203.md#p10--pipeline-một-chiều-bỏ-resume_source_survey-chốt-04122026-chưa-triển-khai): sửa/group trước closure, giữ đọc evidence/recovery/history, version/package mới khi triển khai; không mở supersede/retract cho nhánh resume đã bỏ. **Lượt này chỉ sửa tài liệu, chưa đổi runtime hoặc gói chạy; fresh v5 vẫn có tool.** Gói seal/call/grants cũ giữ contract của nó, không dùng quyết định này để hotpatch hay resubmit.

## Hiện hành sau audit prompt — 04/12/2026: token cap448/freshv5

User yêu cầu tăng retrieval_query ngangsource token limit, sửa permit navigation/partial và nested authority scope; context mới coi là bổ sung, không đối chứng tách biến. Đã nối contract source-bound-v4/policyv2/freshruntime/spec/launchv5. Exact embedding cap448 gồm instruction/specialtokens; bỏ240ký tự, không truncate. Controller8500/1024 và model/pool50/top10 giữ; batchquerydài dùngítitems/recoveryhiệncó, không bảođảm3querycùnggầntrầnfit1024.

[REPORT/lệnh AG mới](pipeline_v2/reviews/cm4_query_token_budget_20261204/REPORT.md), [READY](pipeline_v2/reviews/cm4_query_token_budget_20261204/READY.json). Context bổ sung giữ, diagnostic không quy tác động riêng; oldpackagese89c/f888 vàgrantsgiữ. Codex chỉlocal, chưadeploy/inference. Các mụcv4/query240/đối chứng bên dưới là lịch sử trước yêu cầu này.

Finalfreeze183tests:182PASS/1Windows symlink skip. Gói campaign6aaa3b5febb793a406b0bbb5/bundleea28fe3a43c24dc8d0895d52; entrypoint `python -B -m pipeline_v2.reviews.cm4_query_token_budget_20261204.run_ag`. Thêm--dry-run chỉinargv; lệnhthậtAGchạy, Codexchưagọiremote.

## Hiện hành — 04/12/2026: attribution + retrieval_query, fresh v4

User yêu cầu triển khai nốt [kế hoạch](pipeline_v2/docs/plan/CM4_SOURCE_ATTRIBUTION_RETRIEVAL_QUERY_20261204.md) rồi mới đưa lệnh deploy/inference. Code/local hoàn tất: [REPORT](pipeline_v2/reviews/cm4_attribution_query_20261204/REPORT.md), [READY](pipeline_v2/reviews/cm4_attribution_query_20261204/READY.json), [runbook hiện hành](pipeline_v2/docs/CM4_AG_RUNBOOK.md). Fresh contract source-bound-v3, policy retrieval_query_plus_attributed_source_v1, runtime/spec/launch v4; giữ compact input, caps/model/pool50/top10. Search-needed thay reason bằng query240 trong cùng action; raw attribution cùng composer và provenance được pin xuyên cache/runtime.

177 tests: 176 PASS, 1 Windows symlink skip; actual fresh worker/relocation/group/tokenizer đều kiểm. Campaign mới gồm bốn-arm experiment với 4 query-generation calls có cost riêng rồi fresh full run. Mã run/grant purpose mới; không clear old owner/grant hoặc resubmit unknown. Codex chuẩn bị/local checks; AG/user thực hiện deploy/inference. Chưa remote preflight hay quality mới. Các lệnh và trạng thái cũ bên dưới chỉ là lịch sử; dùng REPORT mới.

## Hiện hành — 04/12/2026: compact input đã kiểm local

User đã chốt triển khai compact input, không thêm lượt/field output của model. [REPORT](pipeline_v2/reviews/cm4_input_compaction_20261204/REPORT.md) ghi code, tests và phép đo bằng pinned tokenizer. Fresh factory dùng runtime v3/catalog v2; legacy v1 giữ cho sealed history. Reason+source dual, model, caps và top10 passages giữ nguyên. P8 đưa attribution vào query vẫn là kế hoạch riêng.

Bộ chính 80 tests: 78 PASS, 2 skip; thêm 4 relocation tests PASS. 12 saved prompts: 49.829 → 36.499 tokens (-26,8%); đây chưa là quality/latency/cost một run mới. Codex không deploy/inference, không sửa gói seal hoặc reset grants. Audit saved T3 của campaign `f8882edef50de77ef682867e` đã có 466 controller requests; các đoạn READY/chưa T3 bên dưới là lịch sử trước run, không phải lệnh áp code mới. Chưa tạo package hay quyền execution mới cho compact input.

## Incident hiện hành — 03/12/2026, T1 provider pin mismatch

Điểm vào mới: [REPORT pin provider](pipeline_v2/reviews/cm4_provider_pins_20261203/REPORT.md). Campaign `85841b920603b513edb7f58d` đã chạy và lỗi `Embedding function pin mismatch` trước spawn; hai checkpoint cùng admission cũ phải giữ nguyên. Không chạy lại campaign cũ để áp code mới.

T1 nay lấy cả hai helper ID từ target `vanmmm400/main` và hydrate trước admission. Successor cố định `retrieval-compare-pin-retry` giữ old owner/grants và reservation 1 request / 51 input tokens; còn 45 embedding requests / 522.669 input tokens. Gate kiểm exact hai generation thực, provider source cũ và task/call lineage trước-sau claim. 39 focused tests PASS, review độc lập không còn P1/P2 xác nhận; gói cuối và lệnh hiện hành ở REPORT. Codex chỉ kiểm local và đọc bằng chứng remote, chưa deploy/inference.

Gói cuối **READY_FOR_AG_PREFLIGHT**: 56 final local tests PASS; 165 active / 252 code+compatibility pins và 17 old execution receipts giữ nguyên. Lệnh AG tại root: `.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/f8882edef50de77ef682867e.json`. T1/T3 cùng bundle `8379ee69a56742d336c30b26`; chưa actual Linux/provider/semantic validation.

Các mục relocation/completion bên dưới là lịch sử; chỉ dùng lệnh mới tại REPORT pin provider.

## Incident hiện hành —03/12/2026, T1 lỗi Windows-origin/Linux-root

AG chạy oldT1callfc-01M8XJKDFC5MWYQFFX14Q09SMQ; lỗiValueError trongfresh_compute_bindings trướcsidecar/provider/correctnesscheckpoint. Oldmatchedowner/grant cònheld; freshT3chưaadmitted theoAGsnapshot. [REPORTfix/retry](pipeline_v2/reviews/cm4_relocation_20261203/REPORT.md) làđiểmvàomới. Khôngclearoldgrant/owner, khôngresubmitoldcall/campaign71f970...; retryoncefence riêng recheckterminal/alltasks/failure-onlystate rồichạynewnamespace giữquota.

Freshcodebindings nay repo-relativeversioned+verifierriêng; legacyoriginprojectorgiữnghiêm. RelocationT1/T3tests đãpass, newpackagegate/guardedretry đãREADYlocal:4/4exactmanifestrelocationPASS,6retrytestsPASS,0provider;actualLinux vẫnAGgate. Cácgóicompletionbêndưới ghi trạngtháitrướcLinuxincident, khôngđượcxemreadytái-submit.

LệnhAGmới: `.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/85841b920603b513edb7f58d.json`. Samebundleacaddd3b2bd5a1c548d6b97a cho retryT1vàT3. Khôngpopoldowner/cleargrant; guardretryrecheckfailureonlystate+terminalalltasks. Ready/bằngchứngxemrelocationREPORT. Codexchưachạyremote.

## Điểm vào hiện hành —03/12/2026

Phần triển khai/localgates kế hoạch hợp nhất CM4 đã hoàn thiện; [REPORT cuối và lệnh AG](pipeline_v2/reviews/cm4_completion_20261203/REPORT.md), [CM4_CURRENT](pipeline_v2/docs/CM4_CURRENT.md), [runbook](pipeline_v2/docs/CM4_AG_RUNBOOK.md). Một sealedcampaign chạy T1matched trên survey gốc rồi T3freshfullreview, cógoldofflineevaluation riêng. Codex chưa inference/deploy hoặc xác minhqualitymới.

P1missingargsdurableprovenance đã nối; P5retiredfactories/validators/directworker đã khoá; P6canonicalprimitives/explicitclosure +archiveexact/xoá41oldsourcefiles xong. Sealedoldbundles/reports/paidunknown/fences giữ. Fresh allowance46embedding/522.720inputtokens;24reranker/149.684.224reservedtokens;controller1109/caps8500/1024/top10passages không đổi. SamefreshRUN+oncegrant.

Lệnh AG trước incident (không submit lại) tại root: `.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/71f970457ee019a897087cb9.json`. Cả T1/T3 cùngbundle3299d4a43edafd3712164507; savedcall chỉcollect, unknownadmission dừng; khôngsửagóicũ.

Các mục bên dưới là paid/historical flow; không dùng để khởi chạy freshprofile mới. Remote state chưa refresh trong localcompletion; AGpreflight phải kiểm owner/call trước chạy.

## Paid continuation — một lệnh cho AG

User yêu cầu nhanh gọn, tập trung hiệu quả. Dùng [AG_QUICK](pipeline_v2/reviews/cm4_attempt_identity_20261202/AG_QUICK.md): `.venv/Scripts/python.exe pipeline_v2/reviews/cm4_attempt_identity_20261202/run_ag.py`. Script tự nối preflight/deploy/upload/submit/collect; có saved call thì chỉ collect. **Default đã chuyển sang bản sửa lazy SDK từ gen145**; gói696b đã terminal, không submit lại. [REPORT_SDK_REPAIR](pipeline_v2/reviews/cm4_attempt_identity_20261202/REPORT_SDK_REPAIR.md): actual145+old proxy+lazy SDK+real Engine PASS,34focusedtestsPASS, còn968/5/6. Bootstrap chỉ đổi SDK handle, giữ old solver/spec/baseline. Codex chưa deploy/submit mới; các mục696b bên dưới là lịch sử.

## Hiện hành — 02/12/2026, đã sẵn gói tiếp tục từ paid checkpoint142

> Thông tin lịch sử: gói696b đã terminal tại145. Gói hiện hành sửa SDK là96ca4f73271274c9b70290fc/package5f5cbbe52e01c1f669493605-a9c755ab5852; actual145 gate và exact-package preflight PASS,0 model mới/remote writes. Dùng lệnh ở đầu file. [Ready mới](pipeline_v2/reviews/cm4_attempt_identity_20261202/READY_SDK_REPAIR.json).

**Dùng [AG_RUN_ADOPT](pipeline_v2/reviews/cm4_attempt_identity_20261202/AG_RUN_ADOPT.md)**, không chạy lại AG_RUN_RETRY hoặc submit692 đã terminal. Control bundle696b5e6b7328ac4480567c2d, package `cache/cm4-prepared/8f4baea773dfe2c99997fba6-1033aadb6851`, stage paid-run-adopt; giữ execution692/spec/profile/paths/baseline95. Còn968 controller/5 embedding/6 reranker, upload5 files26.661.741byte, không upload lại archive12,4GB. Actual paid recovery PASS, regression63tests0fail/error1WindowsSkip, review độc lập không còn P1/P2 xác nhận, exact-package remote preflight PASS/model0/remote writes0. Đã chuẩn bị; AG/user deploy CPU theo module, upload, submit một lần và collect saved call mới. Chưa Codex deploy/submit/inference. [Ready](pipeline_v2/reviews/cm4_attempt_identity_20261202/READY_FOR_AG_ADOPTION.json).

## Bối cảnh — 02/12/2026, retry692 chạy live rồi preempt

Main direct TaskGetInfo xác nhận preemption15:43:22 và replacementfinished15:43:41; retry692/fc01M8TXPTT6X3YX76TCZ5HWPTCS terminalRuntimeError. Exportreadonly gen142SHA0bc54049e7c0693324eb59f31f51d9414dfb92c508cf1bc7945f04f6e3b48743/2314blobs138.150.468byte tại cache/r142;563events141req139actions/baseline95/helper18+18. SavedGPUcallfc01M8TYQVXFN6WXT4GFC0TSMAD4 read6778in116outstop,0newprovider. [REPORT](pipeline_v2/reviews/cm4_attempt_identity_20261202/REPORT.md).

Đã sửa worker_restart: stable_input_id grammar hẹp base hoặc:num-num, giữ raw grants/edges/version và same fc/config/terminal predecessor/same app guards. Suffix cause là suy luận mạnh, chưa có raw replacement ID trực tiếp. Actual paid Engine gate PASS, giữ old spec/profile/563event prefix; recover141+execute once =>141req140act/report660577+13447/charged662481+14471/deltaRestore khớp,0provider. Host adoption đã triển khai và đóng gói như mục trên; fixed once proof+lineage riêng, không clear old locks.

## Hiện hành — 02/12/2026, chuẩn bị một retry pre-execution sau lỗi contract

User giao “làm đi để chạy”. Main đã RPC read-only xác nhận old call9f37 terminal HarnessError source audit, old worker finished, CPU idle0, target run path ABSENT, source5+old2 grants giữ nguyên. [REPORT_RETRY](pipeline_v2/reviews/cm4_source_contract_order_20261202/REPORT_RETRY.md). Stage `live-checkpoint-retry` mới dùng once fence cố định theo predecessor, không clear old grants hoặc reset95/94/helpers18+18/caps1014/5/6. Same TARGET01 hợp lệ vì chưa có state; server recheck terminal/taskchain/owner/target trước-sau claim đầu, authenticated same-input restart được restore CP mới. Ready/result có retry_lineage gắn proof.

Bundle6920525583f690949cdc44a9/package `cache/cm4-prepared/d70f011579431138b3a0f56b-887cc9818145`,225pins/upload5files23.223.476byte/overlay1.372.160byte, deploy command -m. Main53tests0failure-error1WindowsSkip/network0/hashstable; advanced7tests+secondbundle/inputrejectPASS/noP1P2. **Remote preflight và actual-worker đúng bundle đều PASS**: nhập source379/bootstrap382,95/94/charged465531/10872/helper18+18giữ, realEngineadmit96/input1904,deltaRestorekhớp,campaignfloor826912/9848/newfloor0/0,0provider. **[AG_RUN_RETRY](pipeline_v2/reviews/cm4_source_contract_order_20261202/AG_RUN_RETRY.md) đã sẵn chạy** inspect/preflight/CPUdeploy/upload/onesubmit/collectsavednewcall; không old9f37submit. Codex chưa deploy/upload/submit/inference/remote owner writes.

## Hiện hành — 02/12/2026, contract source helper audit có lỗi thứ tự cộng float

AGbáov10startupđãPASS nhưngcall9f37terminalfailureởinspect_source `source changed after contract was pinned`,0newmodel/notargetcheckpointtheosnapshotAG; hai live-checkpoint successor fences đãclaim vàCPUidle. [REPORTmới](pipeline_v2/reviews/cm4_source_contract_order_20261202/REPORT.md). Main/implementer/reviewer tái hiện18rerankdurationscộng`+=`theoglobchưasortchora nhiều tổngfloat lệch1e-14. Chưacódifftrựctiếptrêncloudnênremoteattributionvẫnlàsuyluận.

Đãsửaruntimelive_checkpoint.py bằngSourceAuditRPCJournal sortrelativepaths, dùngnguyênpinnedRPCJournal.usage; sortedusageexactfrozencontract22.923641022999988,helper18+18/363285tokens,95/94giữ. Strictcomparecòngiữ, diagnostics8JSONpaths+hashkhônginvalues. Khôngsửajournal.pyđãpin/oldcontract/receipt/caps/owner. Userkhôngcầncứuoldcall; khôngcollect/resubmit/clearfence/RPC/deploytrongđợtfixnày. Gói9f37chứaauditcũ; áp dụngruntimefixphảibundlenhậncode mới,vàscopechạykhôngđượcvượtgrantsđãclaim.

Main14tests0failure-error1Windowsskip167,148s +fullreversedglobinspect_sourcePASS_EXACT tổng201,739s, networkcấm0provider/remote;3focusedfinaltestsPASS5,306s. ReviewerđộclậpfullbuildcontractreversedglobexactfrozenSHA d92f77a69cce93e94030776d720eb93bdb7d51b0b374d93eeb3a4dc95ac6f537 và3testsPASS. [Validation](pipeline_v2/reviews/cm4_source_contract_order_20261202/validation.json). Chưapack/deploy/runtimecloudconfirmbảnsửamới.

## Hiện hành — 02/12/2026, user bỏ mục tiêu cứu call, chỉ sửa lỗi deploy

User **“ko cần cứu, hết lỗi là đc”**. Bỏ phương án theo dõi/cứu call9f37; giữreceipt lịch sử. Nguyên nhân đã sửa trong producer/runbook: `modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app`; realSDKimportermetadata kiểm đúng package, bộ25tests0failure-error1Windowsskip, hashcodefixđãkiểm. Chưadeploy/cloudstartupverification bởiCodex; AG/userápdụnglệnhmớicholầndeploytiếptheo. Khôngtựcancel/resubmithoặccấpallowance mới. [REPORT cập nhật](pipeline_v2/reviews/cm4_deploy_module_incident_20261202/REPORT.md).

## Hiện hành — 02/12/2026, call9f37 pending do lệnh deploy file sai module

AG báo CPUv9 crash-loop `ModuleNotFoundError:app`, call`fc-01M8TQHZE99JFWHC7FEZ6AZ0HD`/input`in-01M8TQHZF2AESWH8DE4P0SP7A5` PENDING/backlog1; targetstate/fence chưa thấy theo snapshotAG. MainxácnhậnlocalSDKimporter thực tạo bare`app` khideployfilepath, phải **`modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app`**. Lệnhsai doCodexproducer/runbookđưa. [REPORT](pipeline_v2/reviews/cm4_deploy_module_incident_20261202/REPORT.md). Sửa futurecommands/runbookchung, oldAG_RUNgắncảnhbáodừng; khôngsửasealedgói/admission/submission.

Collectoroldgóivẫnvalidateseals/closedplan/caps bằnglegacyargvexactchỉkhirequire_worktreeFalse; currentinspect/upload/submitoldgóibịtừchối. Khôngresend/cancel/deploy/RPCbởiMain; SDKkhôngchứngminhqueuedinputpinolddefinitionhaynhậnnewversion, nênchưakhẳngđịnhredeploycứuđượccall. Quyềngeneration95khôngtựcấpCPUreplacement. Trướchủy/thayphảixácminhterminal/alltasksfinished/idle/5grants/newfence/state, khôngcleargrant. SnapshotremotechưađượcMainrefresh.

## Hiện hành — 02/12/2026, đã duyệt generation mới và triển khai stage live-checkpoint

User trả lời **“Cho luot moi”**: cho bỏ nhận kết quả generation95, dùng lượt mới trong remaining allowance, giữunknown/reservation1.904in+1.024out vàkhôngreplayaction. [REPORT mới](pipeline_v2/reviews/cm4_live_continuation_20261202/REPORT_APPROVED.md)/[authorization](pipeline_v2/docs/operations/templates/cm4-live-checkpoint-approval-20261202.json). Đã cóledger380unknown/381stop/382approvedabandonment; core/import/carryhelpers18+18+allowanceseals; worker/native/runtime/service/app/handoffstage`live-checkpoint`, child`cpu-survey-053591-B-continue-20261202-01`, capsnew1014/5/6, sameinputrestartoriginalbaseline95. Oldowner+5sourcegrants/fencesgiữ, historicalunknowncostkhôngreleaseowner; savedterminalkhôngrerun.

Reviewphát hiệnP1recoveryequalpayloadnhầmoldraw: đã thêmrequestID+rawcaptureseal vàoeffecttrướcRPC, recoverđòiđúngbinding; independentreprochặn0reply/RPC,5bindingtestsPASS. FixedpaidcachecurrenthelperIDs, allowanceJSON+sealcopybyteexact, emptyM3root, prechecklatecallIDbeforeledger, preparestatus vàdeltacostfloor. Core11tests1Windowsskip/abandon5PASS; regression76tests0failure-error2skips(network0/codehashstable). [Evidence](pipeline_v2/reviews/cm4_live_continuation_20261202/regression_approved.json)/[review](pipeline_v2/reviews/cm4_live_continuation_20261202/independent_review_approved.json). Sourceauditgiữnguyêncácsolver/modelcodepinngoàiruntime, chỉledgerbridgecóngoạilệvớiproofreplay379state/context/costnguyên.

Góicuối`cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68`, bundle`9f37d217d486b4e9791a5a5a`,SHA`9f37d217d486b4e9791a5a5ace7bf769910597e48a479d1e726dc9e47e1e58f0`,5uploadfiles21.223.135byte/reusebase12.428.840.960byte khônguploadlại. **[Actualworker/sourcegate](pipeline_v2/reviews/cm4_live_continuation_20261202/actual_approved_prefix_9f37d217d486.json) PASS** đúngbundle: request96 mới/input1904, source95/94/charged465531/10872 giữ, helpers18+18/deltaRestorekhớp, floor826912/9848/newfloor0/0, unknownreservationgiữ,0provider. Repeatpreparegiữ12immutablefilehash/mtime,224codepins; [AG_RUN](pipeline_v2/reviews/cm4_live_continuation_20261202/AG_RUN.md) đãsẵninspect→remotePreflight→CPUdeploy→upload→onesubmit→samecallcollect. Gói3563trướcP1fix và5bdeCPUrehearsal khôngdùng. CodexchưaRPC/deploy/upload/submit/inference mớitronglượtauthorization; AG/user làactorcloud.

## Hiện hành — 02/12/2026, source gen412 đã tải và kiểm; chưa có live launch

Theo yêu cầu chuẩn bị chạy tiếp pipeline thật, Main đã read-only export đủ 412 sealed generations/1.716 blobs/90.147.503 byte vào `cache/b412`, restore và replay 379 events/95 requests/94 actions; context/cost/helpers khớp baseline. Còn 1.014 controller/5 embedding/6 reranker, known floor826.912in/9.848out; giữ reservation request95 1.904in+1.024out, owner và mọi grant/fence. [REPORT](pipeline_v2/reviews/cm4_live_continuation_20261202/REPORT.md)/[gate](pipeline_v2/reviews/cm4_live_continuation_20261202/actual_source_gate.json)/[lệnh kiểm local](pipeline_v2/reviews/cm4_live_continuation_20261202/AG_RUN.md).

Core `live_checkpoint.py` audit/import/carry đã chuẩn bị; chưa nối worker/service/stage. Request95/effect82 thiếu persisted callID/raw; gate thật `VERIFIED_SOURCE_LAUNCH_BLOCKED`. Nhánh attestation chỉ kiểm hash đã bị loại bỏ. Đang chờ user chọn có cho bỏ nhận generation95 và tạo generation mới trong allowance còn lại, giữ nguyên unknown/reservation hay chỉ dùng đúng oldcall. Chưa kích hoạt bỏ unknown/resend/reset. Không dùng old B-resume submit hoặc gói CPU rehearsal5bde để tiếp tục gen412; chưa live package/deploy/upload/submit/inference. Test positive ID giả chỉ ở bản sao tạm, không phải provider evidence.

Tester10tests/9pass/1Windowssymlinkskip/0failure-error89,158s; Main actualsourcegate0provider/networkcấm chạy2lần khớp. Implementer/reviewer chuyên sâu hếtusage, Mainreviewcore+siết exacteffect/admission/rawseals và bỏhash-onlyattestation; chưanghiệmthuworker/service. Chi tiết phạmvi và hạnchế ởREPORT.

## Hiện hành — 02/12/2026, đã gom prepare và runbook AG cố định

User giao **“làm đi”** cho một lệnh chuẩn bị sau codefix. Dùng `.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff prepare`; tựreusebase/codeoverlay→archive-reference→sealedplan/uploadinventory/commands. Code/request giống nhau trả cùngpackage nguyênbytes/mtime, code đổi cónamespace mới, partial/admittedpackage khôngoverwrite. [Runbook cố định](pipeline_v2/docs/CM4_AG_RUNBOOK.md): inspect→read-onlypreflight→CPUdeploy→upload→onesubmit→samecallcollect; collector khôngbịcurrentworktreedrift chặn, account/env/owner/runstate và no-resend vẫn kiểm.

**[REPORT](pipeline_v2/reviews/cm4_prepare_handoff_20261202/REPORT.md)**: Main40tests0failure-error1Windowssymlinkskip/network0; reviewer38tests1skip/noP1intestedflows. Positivelive-template transformations dùngrealstagevalidators giữnestedcontracts/caps, chưaproviderexecutioncloud. Realdefaultprepare vàrepeatPASS,11immutablefilehash/mtimegiữ,235sourcepinsverified. Package `cache/cm4-prepared/5d6b68fa95567ee5ba8031f1-79cf4a6d9b2c`, bundle`5bde38935b7cc691d4b990f4`,4uploadfiles20.610.385byte/overlay1.290.240byte, reuse12.428.840.960bytebase khôngcopy.

**Default chỉ CPU rehearsal,0modelcalls; chưa remote preflight/deploy/upload/submit.** Không phải plan chạy tiếp gen412 hoặc cấp allowance mới. Live stages yêu cầu approvedlaunchtemplate, chỉtop-levelmanifestđổi, service/sourcecontract/grants giữ. AGphảisetMODAL_PROFILEvanmmm400+MODAL_ENVIRONMENTmain, chạypreflighttrướcdeploy; giữowner/fences/unknowncũ và khôngdùnggóimớiđểbypass. `cli.py`/corepacker/runtime/models khôngđổi trongtaskautomation.

## Hiện hành — 02/12/2026, đã sửa local same-input worker restart

User giao **“sửa để chỉ cần restart lại work bị ngắt”**, sau đó “tiếp tục”. Code mới hỗ trợ fresh-case/A-B/B-resume cùnginput/call: atomicidentitygrant+immutabletakeoverchain/TaskGetInfo terminalproof→restorelatestsealedCP→restoreoriginalbaseline/helpercache/journals/quota→samecall/returnedraw recovery trướcprepare→tiếptụcrun. Savedterminal trảlại, marker/releaseidempotent khôngpopforeignowner; partialtailJSONquarantine+forensic; childterminate/wait và deltadiagnosticriêng giữlastcut. Không đổi solver/model/prompt/phases/caps/resources.

**[REPORT+cách kiểm](pipeline_v2/reviews/cm4_worker_restart_20261202/REPORT.md)**: Main97testsPASS/1historicalclassskip/0failure-error/0network,17solverhashesunchanged; realEngine6casesPASS; realWorkerpaidfixture1request/1action+helper1/known3/reserve3 quaDeltarestore giữbaseline/cost,0provider. Reviewđộclập16newtests+6controllercases+2parentinterruptcasesPASS, khôngthấyP1trongphạmvi; Mainthêm2quarantine/containmenttestsPASS. First96tests1erroroldcachehashfixture đượcgiữvàphânloại skip cóhashproof, khôngloosenguard hoặc sửaoldcachemanifest.

**Chưa deploy/sealbundle/submit/inference hoặc owner/grant mutation.** Cần bundle vàCPUdeployment mới đồngbộ đểápdụng cho input mới, khôngauto-adopt old982e/gen412 (thiếurestartidentity/baseline, effect82unknown). MissingcallID/ambiguousRPC/activeactionchưaverified vẫngiữunknown/reservation, khôngresend. Chưatestpreemptionthậttrêncloud; không dùngoldsubmit đểthửbảnsửa. Fileschínhworker_restart.py/restart_service.py/runtime.py/worker.py/cache_bridge.py/delta_checkpoints.py/app.py vàclaim/finishservices.

## Hiện hành — 02/12/2026, đã xác định worker B bị preemption

Theo yêu cầu xác định nguyên nhân, Main đọc trực tiếp TaskGetInfo/call graph/logs: **worker đầu bị Modal preempted**, exception ghi `Container terminated due to preemption`, finished21:05:38,861410+07 ngày01/12. Worker thay thế start21:05:40,941129, traceback21:05:43 ở survey_b_resume_service.py:125 target-existing guard. Logworkerđầu21:05:36 có KeyboardInterrupt và failure_checkpoint_error ValueError, chưa biết nguyên nhân riêng của ValueError. [Bằng chứng và hậu kiểm cập nhật](pipeline_v2/reviews/cm4_sbr2_incident_20261201/REPORT.md), rawmetadata `worker-cause-metadata.json`,2containerlogs. Không còn coi preemption là giả thuyết; không phải kết luận từ riêng KeyboardInterrupt. Chỉread-onlyRPC,0model/deploy/submit/ownerwrites; chưa fullgen412restore/effect82resolution hoặc runtimefix. Approvalread trước đó bị usage-limit là lịch sử, lần đọc lifecycle mới đã thực thi qua review bình thường. Khả năng restartcùnginput là lỗi runtime cần sửa; chưa mở sang adaptercứugen412riêng.

## Hiện hành — 02/12/2026, B continuation đã lỗi worker restart; không submit lại

AG đã chạy bundle982e108606aa4f65c34ffdb7/call `fc-01M8RVNCG3F04MPMPTXSYF0KNJ`, nhưng collect terminal TransportError với RuntimeError guard target tồn tại khi worker thay thế. **Không dùng lại submit trong AG_RUN B-resume phía dưới.** Theo AG: survey xong29requests/186213input/4665output/12790byte assessed, helpers18+18, retrieval chưa xong; latest gen412SHA5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7/seq379,95admitted94replied94actions, effect82 unknown chưa có persisted submission. Không xả parent owner/fences, không resend request95, không reset quota/cache. Main kiểm saved local failure/submission/code; chưa độc lập restore cloud gen412 vì read-only RPC không qua được automatic approval review do usage limit.

**[Hậu kiểm](pipeline_v2/reviews/cm4_sbr2_incident_20261201/REPORT.md)** và **[kế hoạch recovery](pipeline_v2/docs/plan/CM4_SURVEY_B_WORKER_RESTART_RECOVERY_20261202.md)**: survey requests giảm23,68%/input giảm12,33%, helper input tăng18,83%; chưa kết luận total savings hoặc F1. Cần pin actual sealed tip, reconcile effect82 bằng same-call/receipt evidence, restore toàn prefix+helpers/cache/reservations rồi triển khai same-input restart và child checkpoint adapter. Thiếu submission không chứng minh RPC chưa xảy ra. Hiện **chưa có bundle recovery gen412 sẵn chạy**, chưa sửa production nhánh mới; không quay lại fixed-request13 seed hoặc fresh helper allowance. Không inference/deploy/submit/owner mutation trong lượt hậu kiểm.

## Hiện hành — 01/12/2026, continuation B đã triển khai và sẵn cho AG chạy

User giao **“triển khai đi rồi cho ag chạy”**. **[AG_RUN hiện hành](pipeline_v2/reviews/cm4_survey_b_resume_20261201/AG_RUN.md)** có code/operator thật cho inspect→CPUdeploy→upload→onesubmit→samecallcollect→evaluate/compare. Không dùng oldA/Bsubmit hoặc plan-onlyrunbook. Bundle **`982e108606aa4f65c34ffdb7`**, SHA `982e108606aa4f65c34ffdb7f173f0cedea4fdaddddb9d60a32a185667e3aeeb`,216pins; plan `cache/sbr2/plan.json`,bundle `cache/sbr2b`; upload5files20.582.393byte/overlay1.218.560byte. Target `cpu-survey-053591-B-resume-20261201-01`,stage `survey-b-resume`,newcontrollercap1096,cumulative1109/helper23/24.

Đã read-only RPC/export B thực: tip44SHA26533fc62f8f059037e39a89329ee6e9dbf9d913f65c4c35b1d831de3f80fbb4,51events/203blobs5.065.039byte tại `cache/sbr1e`. ActualrealEnginegate v2:13requests12→13actions,79473in/2222outkhôngđổi,13manifests+prefixDeltaRestore,nextpreview7417tokens, network/providercấm. Contractv2 tại `cache/sbr2/source-contract.json` dùng schema+orderedtypedrawrows choSQLiteidentity, rawDBheader khôngportable (Windows3.42/cloudsnapshot3.44.2); sbr1/sbr1b giữ nhưngkhôngchạy. Chain/blob/prefix/source/receiptchecks vẫnnguyên.

**[REPORT](pipeline_v2/reviews/cm4_survey_b_resume_20261201/REPORT.md)**, [177tests/0failure-error/2skiphistorical](pipeline_v2/reviews/cm4_survey_b_resume_20261201/validation.json), [actualBpreflightv2](pipeline_v2/reviews/cm4_survey_b_resume_20261201/actual_source_preflight_v2.json). Implementer10coretests/portableheader+rownegative; independent16tests+staticreview, reviewerhếtusage trướcfinalintegration; Mainactualgate+broadsuite. Seed/repair event hẹp/execute13/durableCP/cacheboundary/providergate/lineageaccounting đãtíchhợp; giữparentownerB suốtchild, onesourcefence, failureunknownkhôngrelease, chỉcleanno-pending/effectunknown mớireleaseglobalowner. Chỉread-onlyRPC bởiCodex, **0inference/deploy/upload/submit hoặc owner/grant mutation**. AG chỉchạycloudtheorunbookmới; source/tip/owner đượckiểm lại servertrướcprovider.

## Hiện hành — 01/12/2026, đã kiểm lại fix và tạo plan triển khai continuation cho AG

Người dùng giao **“ktra lại và tạo plan cho ag làm”**. **[AG_RUN mới](pipeline_v2/reviews/cm4_survey_b_resume_plan_20261201/AG_RUN.md)** và [plan chi tiết](pipeline_v2/docs/plan/CM4_SURVEY_B_RESUME_20261201.md) giao AG export source B read-only → dedicatedresume adapter/service/operator → gate actual-prefix0provider → một child `cpu-survey-053591-B-resume-20261201-01` → evaluate/compare lineage riêng. **Chưa có adapter/CLI/bundle resume sẵn chạy**, không dùng oldsubmitB.

Main chạy lại38focusedtestsPASS17,419s, sourcehashkhớp158tests/2skip trướcđó; frozenGPU/modeldeploymenthashesgiữ, verifiedBresultsha/prefixusage13req12act79473in2222out. Reviewer `tester_advanced` đãreview code vàplan read-only, khôngthấydefectmới trongfix; chỉ ra cần eventrepair riêng (khôngrequest_reconciled), resume predicate cho cacheboundary/helperaccounting/export, giữstrictguard và lineage. [Recheck](pipeline_v2/reviews/cm4_survey_b_resume_plan_20261201/recheck.json)/[Review](pipeline_v2/reviews/cm4_survey_b_resume_plan_20261201/REVIEW.md).

Phương án giữ globalowner campaignB suốtchild, per-source successorgrant+oncefence; không clear/transfer owner trước chạy. Chỉ repair `cm_auto_query_view.survey_packet_pending=[]`, khôngfullcm_context/receipt edits; execute pending13→checkpointdurable trước newprovider. Cumulativecaps1109, còn1096newrequests/1097actionslots trước pending13, helper23/24; khôngdoublecount79473/2222. Gate actualtip/ledger/rawreply/owner chưađạt tạiMain vì chưaexport, khôngmặcđịnhgen44. Codexlượt này khôngsửa production/RPC/deploy/model/grants; AGtựtriểnkhai+kiểm theo plan rồi mới chạy phần B cònlại.

## Hiện hành — 01/12/2026, A/B đã terminal; đã sửa local lỗi packet replay của B

**[REPORT hiện hành](pipeline_v2/reviews/cm4_survey_packet_fix_20261201/REPORT.md)** và [audit](pipeline_v2/reviews/cm4_survey_packet_fix_20261201/audit_results.json): A partial/error null,397requests,15queries workflow done,124byte chưa assessed,F1 quan sát0,2857. B failure `Context changed since admission` sau13successfulreceipts/12actions,79.473input/2.222output,assessed4.783/12.790byte; chưa retrieval, không tính là tiết kiệm hoặc F1 kém của thuật toán. Result/terminal-review hashes đã đối chiếu provenance;35A/18B proposition-signal anchors verified nguyên văn. Không tự restore full cloud ledger; ownerB/idle là snapshot AG báo, Main0RPC.

Đã tái hiện canonical diff duy nhất `survey_packet_pending` bằng engine hash bằng sealedbundle; prepare bỏ delta clear khi ghi đè auto_query_view ở bước đọc tiếp. Đã sửa Engine cộng dồn navigation deltas, giữ strict context guard. Test mới execute sau completed-multi→single, restore, multi→multi và reject unrelated drift; test operator được cô lập HOME tạm sau khi live đã có admission. **158tests/0failure-error/2skip lịch sử**, cấm network0attempt; review độc lập chưa khả dụng do usage limit. Không sửa snapshots/results/model decisions, không deploy/model/grant release.

**Không chạy lại AG_RUN/submit A/B cũ.** Code mới không khớp sealed bundle `adb4...`, giữ nguyên để hậu kiểm. B grant/global owner theo AG vẫn giữ; không clear để mint fresh run. Chưa có continuation plan/bundle mới. Hướng đúng: xác minh checkpoint/receipt13/manifest và không có provider unknown, repair navigation replay có provenance trong child, thực thi pending action13 từ reply đã trả tiền rồi dùng allowance B còn lại1096requests (1097actionslots trước pendingaction13),23embed/24rank. Không resend request13, reset cost hoặc sửa source/modellabels. `invalid_current_permit` của16needs khi còn survey là guard phase chưa đóng, không tự là lỗi needs.

## Hiện hành — 01/12/2026, đã chuẩn bị A/B survey để AG chạy

Người dùng giao **“cho ag chạy”**: chuẩn bị đúng hai fresh run A rồi B trên 053591. **[AG_RUN hiện hành](pipeline_v2/reviews/cm4_survey_ab_20261201/AG_RUN.md)** có toàn bộ lệnh inspect/deploy CPU/upload/submit/collect/evaluate/compare. A source-order/single/legacy; B mechanical-observe/multi/sentence, group 3/windows 2/batch cap 3. BM25 chỉ observe, không tự chạy C. Cùng bundle/model/corpus/snapshot/caps; không import responses/history giữa arms. Grant đóng theo campaign+arm; B cần A terminal sạch cùng bundle và evaluation A. Unknown/failure giữ owner/grant, chỉ collect cùng saved call, không reset old grant.

Bundle `adb4c2465cf4a340f922b0b2`, SHA `adb4c2465cf4a340f922b0b21af3ecdd6e065617b90700c1cd5b3563fa0431b3`, 214 pins; plan `cache/sab01/plan.json`, upload **6 files / 20.488.385 byte**, overlay 1.167.360 byte, tái dùng archive/snapshot đã có. Run IDs `cpu-survey-053591-A-20261201-01` và `cpu-survey-053591-B-20261201-01`. Mỗi arm 1109 controller/23 embedding/24 reranker requests, tổng trần 2218/46/48; payload8500/output1024 giữ. CPU deploy duy nhất, không deploy GPU/reingest/upload base tar.

**[REPORT](pipeline_v2/reviews/cm4_survey_ab_20261201/REPORT.md)**: 155 tests/0 failure-error/2 skip thiếu artifact cũ, network bị cấm/0 connect attempts; actual B Engine/tokenizer và guards/accounting/legacy đã kiểm. Native specs/preflight plan thực cùng common fingerprint, chỉ khác 3 survey options. Reviewer độc lập vẫn hết usage, Main kiểm cuối. Terminal survey audit mới ghi phase cost, retry/unknown, needs/read order/unassessed; bỏ sót ngữ nghĩa cần kiểm nguyên văn sau chạy. Codex **0 RPC/deploy/upload/submit/model**, chưa kết quả A/B. Run 053591 cũ phía dưới đã terminal partial, không dùng lại old submit.

## Hiện hành — 01/12/2026, đã triển khai local phần tối ưu survey được duyệt

Đã thêm scorer cơ học/hàng đợi, BM25 chỉ trong nhóm cùng điểm cố định (observe/local), multi-span ban đầu 2 windows/batch cap 3, sentence/citation boundaries và bounded continuation/park/reopen cho câu dài. Giữ khảo sát A trước tìm B, raw/hash/offsets, context/output caps; không sampling/classifier/summary toàn án hoặc policy dừng sớm mới. Legacy defaults giữ; chỉ bật options mới trong fresh namespace, không dùng lại sealed bundle/plan cũ.

**[REPORT + cách bật](pipeline_v2/reviews/cm4_survey_priority_20261201/REPORT.md)**, [validation](pipeline_v2/reviews/cm4_survey_priority_20261201/validation.json), [source audit](pipeline_v2/reviews/cm4_survey_priority_20261201/source_audit.json). Kiểm local cấm network: 139 tests, 0 failure/error, hai skip entries do thiếu pilot lịch sử. Có tokenizer thật và nguồn 053591 giữ reporter/ranh giới câu, CPU benchmark; chưa chứng minh giảm token, semantic recall/F1 hoặc cloud latency. Hai subagent hết usage trước independent final acceptance; Main hoàn tất kiểm code cuối. Codex không gọi inference/deploy/submit; run 053591 dưới đây vẫn terminal partial, không resubmit.

## Hiện hành — 01/12/2026, án 053591 đã chạy và đánh giá offline

Run `cpu-fresh-053591-20261201-01`, call `fc-01M8QPJFV77KTE6FDBFESAW2HT` đã terminal `partial`, error null. **Không dùng lệnh fresh submit bên dưới để chạy lại.** 397 requests / 395 actions; 15/15 queries và 145/145 cặp đã final, pending 0. 70 final unresolved giữ riêng ngữ nghĩa nhưng không block queue. Partial do source survey còn 124 byte `[13188,13312)` chưa assessed theo policy cho phép partial coverage; không phải lỗi queue tái diễn.

**[Báo cáo hậu kiểm](pipeline_v2/reviews/cm4_053591_postrun_20261201/REPORT.md)**: verified 286 refs/hash/offset và recompute evaluation AG; observed TP 1 / FP 2 / gold chưa thu hồi 3, precision 33,33%, recall 25%, F1 0,2857; `final_micro=null`. Shortlist giữ 2/4 gold; model chọn đúng 038147, bác nhầm 030760 và chọn sai 034951/094029. Lỗi nguồn B trích C vẫn xuất hiện. Gold chỉ offline; chưa adjudicate toàn bộ decisions hoặc replay full delta chain.

Compile p50 0,116 giây; worker elapsed 6228,264 giây, submit→collect khoảng 106 phút 33 giây theo AG. Remote wait bao durable checkpoints: không quy toàn 34 phút transport−provider cho GPU idle; AG nhận định startup 28 phút chưa có evidence. Stats được giữ trong review. Tổng known input 2.093.913 / output 35.028; retry/unknown mới 0; helper 15 embedding + 15 reranker. Quota còn 712 controller requests / 714 actions / 8 embedding / 9 reranker. AG báo owner đã xả, tasks/containers 0; grants và old unknown giữ. Codex không RPC/deploy/inference hoặc sửa production ở lượt hậu kiểm. Không rerun chỉ để đổi cờ partial; nếu tối ưu tiếp cần đo riêng checkpoint/transport trước.

## Hiện hành — 01/12/2026, completion/queue đã sửa; chạy án mới053591

User giao sửa completion/queue, giữ host fix rồi chọn một án mới và đưa lệnh AG. Đã triển khai final-insufficient là quyết định workflow hợp lệ, giữ semantic labels/counts; query không conclude khi còn candidate chưa final. Historical concluded+pending vẫn active (artifact thật41pending/12active,188finalunresolved giữ), không sửa lịch sử. Query trace tách workflow counters, engine final tách workflow_complete/semantic_review_status; source/survey/approved work chưa làm vẫn blockcomplete. Model/prompt instructions/3labels/phases giữ; thay action gating và báo cáo. Readonce budget guard giữ. Implementer69testsPASS,Main69PASS24,560s.

**[AG_RUN hiện hành: án mới053591](pipeline_v2/reviews/cm4_fresh_053591_20261201/AG_RUN.md)**: cập nhật riêngCPU/upload5file20.329.377byte/1runmodelthật/collectsamecall/evaluateoffline cảpartial rồi báo cáo. Không thêmgate/smoke. Chọn source-only13.312byte/29paragraphs/7citationmarkers, không dùng goldđápán đểchọn; sourceSHA3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989. [Selection](pipeline_v2/reviews/cm4_fresh_053591_20261201/selection.json).

Bundle `48db6ff83182ea36c05b844b`, SHA `48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9`,208pins,plan `cache/f053591/plan.json`,run `cpu-fresh-053591-20261201-01`,stagefresh-case. Fresh independent0events/cache/unknown/importedcost, cùngcorpus/index/snapshot/model/chunk/reranker/accountIDs; finitequota1109controllerreq/actions,23embedding/24reranker từprofilecũ, khôngresetoldcampaign715/7/8. Freshbindings currentcode khôngnhậppaidcache; legacystrictguard giữ. Per-casegrant+globalowner, failure/unknown giữclaim, khôngresend. Terminal-reviewblob theoSHA phục vụevalkhôngtải2GB, goldchỉoffline.

Main21unit/protocoltestsPASS3,847s, actualfreshworker/Engine/tokenizer/newadmit/deltarestorePASS13,991s/networkcấm, helpercost/unknownfixturePASS12,070s. Reviewer kiểm41pendingprojection/freshbindings/modelpins trướcusage-limit; chưa independentfinalacceptance toànnhánhfresh, Mainhoàntất kiểm. [REPORT](pipeline_v2/reviews/cm4_fresh_053591_20261201/REPORT.md)/validation ghi hashes. Codex0RPC/deploy/upload/inference/admission; chưamodeloutcome/semanticquality mới. Oldrun065831 partialF1quan sát0 vàunknowndee22/grants giữ nguyên; khôngdùngoldplan đểchạylại.

## Hiện hành — 01/12/2026, solver terminal partial; đã chấm output quan sát và sửa lỗi host local

Run `cpu-delta-gen272-20261130-01`, call `fc-01M8PPF7FYXPV98GZHMM1DYS6B` đã terminal **partial**, `external_unknown_work_remaining`, whole_case_complete=false. Thêm99calls/actions,419.805input/8.198output, tổng614requests/608actions;5cache đã dùng hết,0helper mới, còn715controller/716actions/helper7/8. AG báo0tasks/containers,globalownerNone; grants giữ. Không submit/collect lại như một run đang chạy.

**[REPORT hiện hành](pipeline_v2/reviews/cm4_clean_partial_20261201/REPORT.md)** và[metrics](pipeline_v2/reviews/cm4_clean_partial_20261201/metrics.json): đã xác minh terminaltail2447..2450/native-result/trace bằngmetadata302→303/telemetryhash, chưarestoretoànchain. Đánh giá gold offline bằng evaluator hỗ trợ partial: prediction004268 không nằm trong5gold, observedTP0/FP1/P=R=F1=0, **final_micro=null**, không gán cặp chưa xử lý lànegative.3gold vào shortlist nhưngkhôngselect,2gold chưa vào shortlist. Gold/chẩn đoán chỉ ởreview artifacts, khôngruntimepayload. Case047054 cùngneedA19704..20051 cóđoạnShore22 khớpnhưngmodelbác vìBtríchFCA;selected004268 chỉcùngjudge/chủđề. Có16refs verifiedhash/offset và2frozenpayload/token/rawreplypack;khôngsửa modeldecisions.

Blocker không chỉdee22unknown:28query đều partially_resolved và41pairs chưafinal nhưngđãđóngquery;188finalunresolved bịcompletionreducer tínhunfinished vàlocked, nên chỉ xử lýembedding chưađảm bảo complete. Olddee22 ledgerchỉstarted/no persistedreceipt, không đủchứngcứ choresend; giữreserve/unknown. Chưađổi completion/stoprule hoặcreopen.

Hostdefect đã xác minh và sửa local tại `cm4_citation_p3/controller_budget.py`: đọc state.requests mộtlần thay vì deepcopytoànbộ mỗi receipt. Tracecompile2386,799s +replygap2364,343s (~24s mỗi lượt); khôngđổgap39phútcho checkpoint. [Benchmark](pipeline_v2/reviews/cm4_clean_partial_20261201/budget-benchmark.json) actualgen272 StateView100/300/515requests,old→fixedmedian1,070→0,016s/5,755→0,048s/15,018→0,083s. Đây làguardlocal, chưasolvercloudspeedclaim. Main20testsPASS/reviewer8+600randomized14boundaryparityPASS. **Chưa deploy/preparebundle mới**; oldsealed5eplan/codepins giờkhácworkingtree, giữlịch sử khôngrebind. Codex0RPC/model/deploy lượt này. Cần bàn completion/đóngquery vàunknown trước newlive, khôngmở thêmgate đểđợi đánhgiá.

## Hiện hành — 30/11/2026, CPU delta gate cloud đạt; đã chuẩn bị chạy tiếp thật từ gen272

AG deployCPUv4/gatecall `fc-01M8PKZE7MFAWRYE7MCGDSXSKK` PASS actual2053events/sourceGEN9038.../DB55944...; rawrows/stateprojection/owner giữ,3tails SQLitebackup0 (7rows3,86MB1,601s;0rows0,861/1,076s),0model/solver. Billing chưa biết, không suy ra tốc độGPU. Gate receipts giữ tại `cache/cm4-g272-gate`.

**[AG_RUN hiện hành: chạy solver tiếp thật](pipeline_v2/reviews/cm4_gen272_clean_20261130/AG_RUN.md)**: cập nhật CPU app, upload11files39.336.689byte rồi một successor/collectsamecall tới terminal; không thêm gate/smoke. Bundle `5e2156f4de392ff75f5bec36`, SHA `5e2156f4de392ff75f5bec36558ff349d806663dde8ed426b7f38bd8ec7b9eb1`,206pins,plan `cache/g272c/plan.json`,target `cpu-delta-gen272-20261130-01`,stage `continue-clean-boundary`. Source2053events/515requests/509actions,giữabort1697/reserve2325/1024, khôngredispatch89calls/action2053. Trần814controller/815actions/helper7/8/cache5; model/prompt/phases/caps giữ. Handoverglobalowner có kiểm và per-sourcegrant, giữ sourcegrants/CPUgategrant; unknown/failure giữowner đểinspect. Không uploadtar/snapshot/sourcebackup hoặc deployGPU/reingest/reset.

Main43testsPASS3,963s +actualworker/import/compile/newadmit/registry/deltarestorePASS325,681s/no socket, sourceDBhash giữ; actualspec/router bác model/budgettamper. Hai subagentsusage-limited trước code/reviewfinal; Main hoàn tất, chưa independentfinalreview. Codex0RPC/deploy/inference/upload/admission. [REPORT](pipeline_v2/reviews/cm4_gen272_clean_20261130/REPORT.md),validation mới có hashes. Tiếp theo AG chạy hết án rồi Codex terminalevaluation gold/F1/refs/lossfunnel; chưa semanticcomplete/goldPASS. Các lệnh tải hoặc gategen88/gen272 bên dưới giữ lịch sử, không chạy lại.

## Hiện hành — 30/11/2026, gen272 full audit đạt; CPU delta gate riêng

AG export đủ7.046files/2.010.031.338byte, seal9038e29d...; Main kiểm lại toàn inventory và2.195seals PASS121,301s. [Audit cuối](pipeline_v2/reviews/cm4_gen272_state_audit_20261130/audit-final.json) PASS86,677s:2053events,515requests/**509actions**,89successfulcalls/actions, payload/tokenizer/schema/raw/92refs hash-offset khớp,511guardboundaries/full-incremental prediction/progress/warnings parity. Sealed finaltrace cũng509;508 là số trong báo cáo AG. Lượt89 result2053 xong, không pending/active/inflight/final; oldabort1697/unknownreserve2325/1024 giữ, không thêm abort hoặc resend. Còn814controller/815actions,helper7/8,cache5. Prediction004268.txt là model state, chưa gold/F1.

**[AG_RUN hiện hành: CPU gate gen272](pipeline_v2/reviews/cm4_gen272_delta_gate_20261130/AG_RUN.md)** thay lệnh tải/CPUgate-gen88 bên dưới. Newstage `delta-gen272-rehearsal`, target `cpu-delta-gen272-rehearsal-20261130-01`; chỉCPUdeploy/upload4file/1CPUinput/collectsamecall rồi dừng. Dùng `cache/cm4-g272-gate/plan.json`, codeoverlay `cache/cm4-g272-overlay`; không reprepare hoặc dùng olddeltafrom88. Gate giữ oldglobal+2grants, thêm dedicated per-gen grant giữ cả khi lỗi. Không solver/model/GPU, không tar/snapshot/sourcebackup upload. Main24testsPASS, actual2053projectionPASS41,711s; reviewer actual40,340s và adversarial result/cachedreceipt validation PASS. [REPORT](pipeline_v2/reviews/cm4_gen272_delta_gate_20261130/REPORT.md),validation chứa pins cuối. Codex0remote/deploy/inference. Saucloudgate mới chuẩn bị clean-boundary successor riêng, chưa lệnhsolver hoặc preemptionPASS.

## Hiện hành — 30/11/2026, sửa MAX_PATH cho backup gen272

AG prefill dừng local ở file path267 ký tự, chưa export/Modal RPC mới; bản partial1.123files/247.052.822byte đã được Main kiểm hash toàn bộ, giữ nguyên. Collector chuyển backup sang `cache/g272` trực tiếp; preflight toàn7.046 paths filemax247/directorymax214 trước copy hoặc RPC, không đổi registry/relativekeys/sourcehash. Dùng partial cũ như nguồn reuse, không xóa/move/overwrite. **Main đã prefill thật PASS5.767files/1.391.795.430byte; còn1.279files/618.235.908byte.** **[AG_RUN mới](pipeline_v2/reviews/cm4_gen272_shortpath_20261130/AG_RUN.md)** thay prefix dài; chỉ kiểm receipt prefill rồi export phần thiếu, không prefill lại. Không dùng delta từgen88 hoặc resubmit call cũ; owner/grants/unknown/budget giữ. Kết quả local/test và prefill thực tế ghi ở [review mới](pipeline_v2/reviews/cm4_gen272_shortpath_20261130/REPORT.md); chưa remote seal/DBaudit.

## Hiện hành — 30/11/2026, old successor đã dừng ở gen272; lấy mốc này trước nối delta

AG đã chạy old c80a9a/pre-effect và hủy CPU call `fc-01M8NZKJ9X62A5AVXFSWJPQEBH` lúc20:33+07, TERMINATED, gen272 V1 reason stage_failed. Theo AG request89 đã returned/action/progress_guard seq2053, cumulative515requests/508actions; chưa audit DB. **Mục này thay các lệnh tiếp tục từ gen88 bên dưới.** Không collect/resubmit oldcall hoặc chạy delta successor đã pin gen88.

**[AG_RUN hiện hành: terminal proof + backup gen272](pipeline_v2/reviews/cm4_gen272_stopped_20261130/AG_RUN.md)**: prefill hash-verified local rồi export read-only phần thiếu, dự kiến618MB thay tải toàn2,01GB;19localtestsPASS. SHA9038e29d.../7046files, source `cpu-pre-effect-20261130-01`, profilevanmmm400/main; chưa remote seal/fullDB/replay. Giữ owner/grants/budget/unknown/reserve2325/1024. Codex chưa Modal/deploy/model. Sau backup mới audit89requests/88actions/cache/usage rồi cập nhật contract delta từ272 và CPUgate; chưa chạy model bằng plan delta gen88. [REPORT](pipeline_v2/reviews/cm4_gen272_stopped_20261130/REPORT.md).

## Hiện hành — 30/11/2026, checkpoint delta local đạt; chỉ chạy CPU gate tiếp

Đã triển khai V2base+logicalSQLtail/CASartifactdelta,writerregistry+IPC consistentcut,3effectbarriers,dirtyM3snapshotfallback,immutableparentrefs vàterminaltelemetry riêng. V1source/reader giữ,compactionexplicit. Normalbarrierkhôngrglob/backup/hashfullDBcontroller;firstnewstorevẫnbackupmộtlần. Sourcehashpinned sparse/retrieval/helperwriters đãgiữbyteexact bằngworker-onlywrappers,legacy/indexbindingsPASS;khôngrecompute/rebuild.

Main62testsPASS2,328s +actualgen88worker/deltarestore1testPASS185,866s,0provider/socket. Benchmarksameactualeventsđầu/giữa/cuối,medianlocalfull→delta0,057→0,015s/1,290→0,039s/4,130→0,045s,commitno-op;cuốidelta1,72MBtail,marker110bytes,khôngcloud/p95/billingclaim. SourceDB3715.../gen88 giữ,statehistory/unknownreserve2325/1024/cjson1/dee22/903controller7embed8rank/cache10 giữ. Reviewer lậpwritermap rồiusage-limit,implementerconnectionrevoked;Mainhoàn tấtcode/test,chưaindependentfinalreview.

**[AG_RUN hiện hành CPU gate, không model](pipeline_v2/reviews/cm4_delta_checkpoint_20261130/AG_RUN.md)**:CPUdeploy/upload29files44.605.713bytes/rehearse/collect-rehearsalsamecallrồidừng. Finalbundle `4e15f7e2d0ef8ef173244632`,SHA `4e15f7e2d0ef8ef1732446322178d9e4381f14e1ff02cb752fcbc924e804a5bb`,203pins;finalplan `cache/cm4-delta-run-20261130-final`. Rehearsalrun `cpu-delta-rehearsal-20261130-01`/delta-rehearsal,0model/solverinputs,1CPUinputcóCPU/Volumebilling. Successor `cpu-delta-20261130-01` chưachạy;submitcóCPUgate. Oldc80/bfb922plansobsolete,khôngreuse/reset. [REPORT](pipeline_v2/reviews/cm4_delta_checkpoint_20261130/REPORT.md),[benchmark](pipeline_v2/reviews/cm4_delta_checkpoint_20261130/benchmark.json),[plan](pipeline_v2/docs/plan/CM4_DELTA_CHECKPOINT_20261130.md). Codex0remote/deploy/inference/upload/admission. CầnCloudVolumegate trướcmodel;storagePASSkhôngtựchứngminhsolverautoresume/allpreemption/semanticCOLIEE.

## Đang triển khai — checkpoint delta, 30/11/2026

User đã giao triển khai CM4_DELTA_CHECKPOINT_20261130. **Không dùng AG_RUN c80a9a/pre-effect bên dưới trong lúc code đã đổi.** Gói đó giữ nguyên làm lịch sử; cần bundle và namespace mới sau nghiệm thu delta. Chưa deploy/Modal/inference lượt này. Backend V1/nguồn gen88 giữ; V2 base+SQL tails/artifact registry đang được kiểm crash/restore/benchmark. Trạng thái nghiệm thu và lệnh AG cuối sẽ được cập nhật ở mục mới phía trên khi hoàn tất.

## Hiện hành — 30/11/2026, SDK3 source PASS; đã chuẩn bị successor gen88

SDK3 thực tế thu đủ stdout/stderr, exit0,197/197 old mounted code hashes khớp f128, history v2 không đổi; minCPU0/quiescence đạt. Main và reviewer đã kiểm. Kết hợp gen86→87→88/source invariants xác định generation.spawn28 chưa được gọi (metadata/Volume RPC có thể đã xảy ra); underlying checkpoint exception vẫn chưa biết. Không còn cần probe hoặc tải backup lại.

Đã triển khai event append-only `request_aborted_before_provider` trong childseq1697, giữ nguyên events2..1696, unknownreceipt/reserve2325/1024/chargedslot/exposure, không fake response/usage0/action. Guard phân biệt unresolved unknown với abort đã xác minh; new normal request có ID mới/retry_ofNone. Carry32helper records/10cache còn, historical/current pins, campaignfloor2.840.156in/58.592out; cumulativebudget giữ, còn903controller/7embed/8rank. Per-gen grant+globalowner chống successor trùng, giữ grant account migration cũ. Checkpoint race/diagnostics fix nằm trong bundle; model/prompt/phases giữ nguyên.

**[AG_RUN hiện hành: chạy tiếp thật](pipeline_v2/reviews/cm4_pre_effect_continuation_20261130/AG_RUN.md)**: deploy chỉ CPU → upload **29file/44.532.780byte** → submit một successor → collect samecall. Bundle `c80a9a091efc3d15d0c695c9`,SHA `c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6`,200codepins; plan `cache/cm4-pre-effect-run-20261130`,target `cpu-pre-effect-20261130-01`,stage `continue-pre-effect`. Tái dùng tar12GB/snapshot5GB/sourcegen88 trực tiếpvolume; không GPUdeploy/reingest/freshreset/oldrecovery. Plan bindings kiểm lại PASS, chưa admission/upload/remote bởi Codex.

[REPORT](pipeline_v2/reviews/cm4_pre_effect_continuation_20261130/REPORT.md),validation mới có source/artifact/code hashes và tests. Implementer35event/budget/harnessPASS; reviewer10event+7proof/workerPASS; Main frozen normalworker drypreview/newadmit PASS135,095s với socketconnect cấm,sourceDBhash3715...không đổi; final39launch/runtime/checkpoint/budgetPASS0,614s. Đây chưa cloudsuccessor hoặc semantic/COLIEE PASS. Nếu lỗi giữ admission/grant/callID/reserve, không retry hoặc reset budget; collect chỉ cùng call, không fixed host GPUdeadline.

## Hiện hành — 30/11/2026, cli2 chưa thu hash; đã đổi sang SDK PIPE capture

Lần cli2 fail missingmarker, chưa attest197files;cleanupmin0/quiescence vàhistoryfunctionpinsđạt,0functioninputs/modelcalls. CóCPUwarm46,609swall/billingunknown;giữcả2namespacefailure,khôngsửareceiptunknown. SDK1.5.3CLI no-ptykhôngjoinprintingtask vàbỏwaitexitcode;causeactualemptyoutputchưabiết vìoutputcũkhônglưu.

Reviewtool nowdùngSDKTaskCommandRouterClient/_ContainerProcessPIPE thật,đợistdout/stderr/wait đồngthời,trackedrouterbắttimeouttrướcSDKnuốtEOF,giữboundedrawstreams+exit/phase/error/complete/SHA tronghash-exec-receipttrướcvalidate. Khôngproduction/model/prompt/budget/guardchanges. **41localtestsPASS0,386s**,gồm14realSDKprocess-readerfakeRPC/21probe/2historicalClick/4audit. RealModalmanagedloop+PIPEfakeclientrouter smoke ngoài sandboxPASS0remote; sandboxstartup8stimeoutchildđãdừng. Subagentsusage-limitedsautưvấnSDK;Mainhoàntấtbảncuối,chưaindependentfinalreview/cloudPASS.

**[AG_RUN hiện hành sdk3](pipeline_v2/reviews/cm4_gen88_probe_sdk_capture_20261130/AG_RUN.md)**:offlinemanagedloopsmoketrướcCPUwarm→mộtprobe outputmới `cache/cm4-gen88-cpu-source-probe-20261130-sdk3`→trảminCPU0/quiescence. CóCPUbilling/autoscalermutationtạm,0functioninput/model/GPU/Volume/Dict/grantwrites. KhôngCLIcontainerexec/redeploy/tải/cutover/upload18GB/recovery. [REPORT](pipeline_v2/reviews/cm4_gen88_probe_sdk_capture_20261130/REPORT.md),validationmớigiữhashesoldreceipts/sourceSDK. ProbePASSchỉattestsource,khôngtựresend/reconcile;gen88/seq1695unknown/reserve2325/1024/cjson1/dee22/remaining903/7/8/cache10/grantsgiữ. Codex0remote/deploy/inference.

## Hiện hành — 30/11/2026, sửa CLI parser rồi probe lại namespace mới

Probe CPU trước thất bại trước khi hash: thiếu `--` khiến Click bắt Python `-I` thành option Modal. Không có source attestation; 6 receipts failure giữ tại `cache/cm4-gen88-cpu-source-probe-20261130`. Cleanup min0/quiescence đã xác nhận, app/function/history trước–sau không đổi; 0functioninput/modelcall nhưng CPUwarm48,567s wall, billing chưa biết.

Đã sửa **review tool** thành `container exec --no-pty <ta> -- python -I -S -B -c ...`; tester thêm testparserClick thật khônginvoke/RPC. **Main27testPASS0,235s; independent27PASS0,233s**, gồm2parser/21probe/4audit; chưa cloudPASS. Không sửa production/unknown/budget hoặc report cũ. **[AG_RUN hiện hành](pipeline_v2/reviews/cm4_gen88_probe_cli_fix_20261130/AG_RUN.md)** probe một lần với output mới `cache/cm4-gen88-cpu-source-probe-20261130-cli2`; khôngdefaultoutput cũ/redeploy/tải/cutover/model. Có minCPU1→0/quiescence vàCPUbilling tạm. [REPORT](pipeline_v2/reviews/cm4_gen88_probe_cli_fix_20261130/REPORT.md),validation mới giữ hashes6receipts. Gen88audit/replay/remaining903/7/8/cache10/unknownreserve/grants vẫn nguyên; probePASS chưatựcấpquyềnresend/reconcile. Codex0remote/inference.

## Hiện hành — 30/11/2026, full gen 88 audit đạt; probe source CPU cũ trước successor

Mục này thay các lệnh tải/quickcollect/cutover bên dưới. Gen88 đủ **5.140 files/1.149.283.953 byte/1.621 seals**, Main kiểm hash toàn bộ và audit actual PASS100,111s. DB SHA `3715a3745a4314bc8aaf3d9277fe3861f6ccd5fd6b46f3eb2e9f35b3ef677676`,1.696events; full/incremental replay cùng usage/final/prediction/canonicalprefix.27 response/action mới khớp raw/schema/aliases; cả28 attempted payload khớp frozen prompt/schema/cap/exacttokenizer. Last1694admit/1695unknown/1696stop, không action/pending/active/inflight; exposure không tăng do unknown.

State426requests/420actions,153citationdecisions/132unresolved,prediction004268.txt; cachelegacy2/4+wave8/16consume/còn10,helper32records giữ. Remaining903req/904actions,8.907.924in/10.111.228total,helper7/8. Campaignfloor2.840.156in/58.592out, giữreserve2325/1024/cjson1/dee22 vàgrants. Đây không phải semantic/F1 hoặc authorization resume. Unknown guard hiện vẫn chặn; oldsamecall recovery không dùng được.

**[AG_RUN hiện hành: CPU source probe](pipeline_v2/reviews/cm4_gen88_state_audit_20261130/AG_RUN.md)**: không redeploy trước probe; attestation197codefiles của unchangedolddeployment, pin history/functionID, tạm minCPU1 rồi trả0/quiescence, không functioninput/model/GPU/Volume/Dict/grant writes. Có CPUcontainerstart/billing/autoscalermutation tạm, không gọi read-only toàn bộ. Kết quả chưa tự cho phép resend/reconcile. [REPORT](pipeline_v2/reviews/cm4_gen88_state_audit_20261130/REPORT.md),[audit](pipeline_v2/reviews/cm4_gen88_state_audit_20261130/audit.json),tests/review trong validation mới. Codex0remote/inference; checkpointfix local chưa deploy; sourceunknown không đổi. Sau attestation mới chuẩn bị contract pre-effect-aborted/successor; không bypassguard hoặc gán fake success/usage0.

## Hiện hành — 30/11/2026, đã sửa hai lỗi checkpoint; tải nốt gen 88

Mục này thay lệnh quickcollect/cutover cũ. Actual quickcollect đã kiểm: 10 file/13.062.649 byte, seals gen 84–88, prompt/schema/cap effect 28 và 4 source pins f128 khớp. Chuỗi generation hỗ trợ mạnh lỗi checkpoint trước SDK theo implementation đã review; chưa đo trực tiếp helper hashes trong CPU image, underlying exception cũ đã mất. Giữ unknown/reserve 2325/1024, không tự resend. Call graph thiếu cả child đã biết success nên không dùng absence làm chứng minh no-RPC.

Đã sửa race có thể tái tạo khi heartbeat append telemetry lúc checkpoint hash/copy: chỉ 3 telemetry path được snapshot bounded prefix; DB/evidence giữ strict checks. Đã thêm diagnostic phase/source/error code trước ACK lỗi và worker giữ reference. Không đổi model/prompt/phases/transport unknown policy/budget. Main chạy **57 test PASS 1,205s**, gồm 12 test mới, 14 runtime, 27 diagnostics cũ và 4 reuse tests; independent acceptance ghi trong validation mới. Chưa deploy/chạy cloud bản sửa.

Local prefill gen 88 đã copy và kiểm hash **4.755 files/757.595.930 byte** từ gen 300+quickcollect, không sửa nguồn/hardlink. **[AG_RUN hiện hành chỉ tải backup](pipeline_v2/reviews/cm4_checkpoint_failure_diagnostics_20261130/AG_RUN.md)** dùng exporter `--resume`, chỉ còn **385 files/391.688.023 byte**; chưa full gen 88/replay/recovery. [REPORT](pipeline_v2/reviews/cm4_checkpoint_failure_diagnostics_20261130/REPORT.md), [audit evidence](pipeline_v2/reviews/cm4_checkpoint_failure_diagnostics_20261130/audit.json). Giữ target vanmmm400/main, gen88 SHA44a54765..., source grants, 10cache ready/1blocked, allowance903/7/8 và unknown cũ. Codex0 remote/deploy/inference. Sau backup mới audit DB1696events và chuẩn bị successor; không dùng oldcutover hoặc freegrant.

## Hiện hành — 30/11/2026, account cutover đã chạy; chỉ lấy evidence request28

**Mục này thay các lệnh cutover/recovery bên dưới.** Actual local receipt xác nhận migration1.583events sang `vanmmm400/main`, pending local action98 được xử lý; baseline398requests/393actions.11files/18.081.167.625byte đãupload, oldCPU terminalFAILURE đãlưu. Không deploy/upload/cutover lại. CPU mới `fc-01M8NKD0RB3AFSB1VXYZ7C71G6` hoàn tất với nativeunknown:27newactions/28requests,113.348in/2.217out known,0newhelpers/1cache read. Request28 `31a15d6d...` RuntimeError/modal_submission_uncertain/call_id=null chưa xác định đã tới provider. Cumulative426req/420act, prediction004268.txt, safe_to_resume=false. Còn903controller/7embedding/8reranker,10readycache/1blocked;giữunknownreserve2325/1024 vàcjson1/dee22.

**[AG_RUN hiện hành chỉ đọc](pipeline_v2/reviews/cm4_account_submission_unknown_20261130/AG_RUN.md)**: tải journal effect28/rawrequest/manifest nếu có,metadata gen84..88 vàCPUcallgraph rồi dừng; không resend hoặc freegrant dùglobalowner=null. Gen88 SHA `44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444`,5.140files/1.149.283.953byte theoAG,chưalocal. Quickcollector tránh tải toàn1GB ngay; exporter đầy đủ có sẵn khi cần. [REPORT](pipeline_v2/reviews/cm4_account_submission_unknown_20261130/REPORT.md), [audit local receipts](pipeline_v2/reviews/cm4_account_submission_unknown_20261130/audit.json).

27offline testsPASS:12export/12quick/3realproxy-transportfailureboundaries. Cùng error/nullcallID có thể xảy ra trướcSDK, trongSDK hoặc checkpoint sauSDKđãtrảhandle; markerthiếu chưa đủchoresend. Auditactualreceipts/caps/cache/costPASS;campaignfloor2.840.156in/58.592out,unknowns/billing riêng. Independent reviewerusage-limited,chưareviewPASS; Codex0RPC/deploy/inference,productionunchanged. Nextchờevidencethật đểchốtrootcause/recovery,khôngsuytừoutererrornull hoặc task0.

## Hiện hành — 30/11/2026, migration sang vanmmm400 đã chuẩn bị

AG xác nhận workspace `vanmmm400/main` có 4 app và 4 runtime IDs mới, chưa gọi model. Đã triển khai source contract cho 1.583 events, import pending action98, worker xử lý kết luận local trước model mới, tách current execution IDs khỏi historical cache bindings, service/grant và CLI chuyển dữ liệu. Giữ receipt cuối, exposure và chi phí; không thêm request_reconciled hoặc gửi lại model. Test worker cho398 requests/393 actions/142 decisions/125 unresolved, prediction004268.txt,0 provider calls.

5 actual-source/core/worker tests PASS379,004s;3 cache/recovery regressions PASS82,383s.10 acceptance tests do tester độc lập chạy PASS, Main chạy lại10 PASS1,016s;12 scoped regressions PASS1,237s. Tester chạy thêm archive/snapshot suites12PASS/2Windows-symlinkSKIP. Đây là kiểm local/protocol, chưa chứng minh actual cloud migration hoặc chất lượng COLIEE.

**[AG_CUTOVER hiện hành](pipeline_v2/reviews/cm4_modal_account_migration_20261130/AG_CUTOVER.md)**: redeploy CPU → upload11 files/18.081.167.625 byte → đọc terminal graph nguồn → bind và submit một lần, collect cùng call. [REPORT](pipeline_v2/reviews/cm4_modal_account_migration_20261130/CUTOVER_REPORT.md), [validation](pipeline_v2/reviews/cm4_modal_account_migration_20261130/CUTOVER_VALIDATION.json). Bundle `cache/cm4-modal-overlay-20261130-account`, SHA `f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a`,197 code pins, overlay512KB. Plan `cache/cm4-account-cutover-20261130`, target `cpu-account-vanmmm400-20261130-01`, chưa admission/upload; terminal proof chưa bind.

Source tar558.274.560 byte, SHA `b824ff7c111d53041a79de8a1ffaec0bfd4a0ab2bf696e21c3d80db80f832438`,2875 files. Tái dùng tar12GB/snapshot5GB local nhưng phải upload vào account mới. Không deploy GPU lại hoặc đổi model/config. IDs: controller `fu-1QPlhn7RNgezFIPcsmp2Mh`, embedding `fu-5YJMAIEtHPiXsplVULkwWM`, reranker `fu-BX3QmPnUofV0hu90kKKeNh`, CPU `fu-jFvyrwfnzo3v2gMypEmJzj`. Còn931 controller/7 embedding/8 reranker; campaign floor2.726.808 input/56.375 output, không cộng lại32 helpers. Codex0 RPC/deploy/inference. Old cancellation ACK không phải terminal: pending/empty/expired graph thì dừng trước target inference. Lỗi giữ owner/grant, không retry hoặc reset budget.

## Hiện hành — 30/11/2026, backup gen300 và audit đã đạt; nhận diện account mới tiếp

Actual local audit PASS:2.870 files/533.013.483 byte,907 seals,DB1.583 events; snapshot5.054.873.088 byte được Main hash lại khớp13,474s. Request398 seq1582/receipt1583 đã success/received, canonical `conclude_candidate/cites_other` cho043919.txt, chưa action_started/final/inflight/active. Chỉ import pending action và normaldispatch một lần sau migration; **không gọi lại model hoặc append request_reconciled**. Current141 decisions/125 unresolved/prediction004268.txt.

Remaining931 controller requests/932 actions trước pendingdispatch,9.023.597input/10.230.142total; helper7embedding/8rank với259.863in/66.469.888reserved. Cache thực tếlegacy2/4consume/còn2, wave7/16/còn9.98 outputs mới424.864in/8.422out/97committed actions,0helpermới;campaignfloor2.726.808in/56.375out, không cộng lại32helpers. Haiunknowncũ giữ.

**[AG_NEXT hiện hành](pipeline_v2/reviews/cm4_modal_account_migration_20261130/AG_NEXT.md)**: oldexactCPUinput cancel với quiescence/ownergrants giữ/acknotterminal → userloginnew → authenticatedworkspace/environmentidentity → deploy4apps/capture4newIDs(metadataonly) rồi dừng. Chưa upload data/submit. [Post-backup](pipeline_v2/reviews/cm4_modal_account_migration_20261130/POST_BACKUP.md), [audit report](pipeline_v2/reviews/cm4_gen300_migration_audit_20261130/REPORT.md), [audit](pipeline_v2/reviews/cm4_gen300_migration_audit_20261130/audit.json). User chưa xác nhận loginmới. Reviewtools6tests+audit4testsPASS vàindependentreviewguardstoolsPASS; noCodexremote/deploy/inference/profilechanges. Sourceworkspace được ghi trong fence để bác targetcùngworkspace dùprofileđổi.

Account-migration runtime cho1583pending action/currentIDs tách historicalpins còn phải tích hợp sautargetcapture; khôngclaimđãmigrationxong. Sourcebackendpending cần terminal/quiescence proof trước targetinference; cancellationACK/0containers khôngtựlàterminal. Không dùng old377submit hoặc xóaoldowner để giảterminal.

## Hiện hành — 30/11/2026, chuyển sang tài khoản Modal mới; backup gen300 trước

User yêu cầu đổi hoàn toàn tài khoản và xác nhận chưa tạo/đăng nhập mới, sẽ làm sau. AG báo recovery đã nhận call300, chạy98 controller calls mới (424.864 input/8.422 output,0 helper mới), rồi old account hết usage/SIGINT. Source `cpu-recovery-20261130-01`, old CPU `fc-01M8N28TZ6B67MDT50NG2YKYSP` còn backend pending dù0 task/container; poll local đã hủy, không phải terminal proof. Gen300 SHA `b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014`,2.870 file/533.013.483 byte theo AG. Action98 chưa phân loại từ DB local, không gửi lại hoặc tự conclude từ trace.

**[AG_RUN hiện hành chỉ backup tài khoản cũ](pipeline_v2/reviews/cm4_modal_account_migration_20261130/AG_RUN.md)**, [PLAN](pipeline_v2/reviews/cm4_modal_account_migration_20261130/PLAN.md), [REPORT](pipeline_v2/reviews/cm4_modal_account_migration_20261130/REPORT.md). Exporter gen300 có latest/seal checks trước/sau và resume missing-only; snapshot backup giữ5.054.873.088 byte+verified receipt+source manifest.15 tests offline PASS và review độc lập15 PASS,0 Codex RPC/deploy/inference/profile change. Đây chưa phải actual export hoặc account migration.

Next: AG backup source trênaitestvip1 rồi Codex audit DB/raw98 và cache consume; old fencing/quiescence phải có trước cutover, giữ owner/grants cũ. User đăng nhập profile mới sau; chưa có targetworkspace/4newIDs. Không dùng recovery377/1029 hoặc các lệnh submit cũ ở dưới cho gen300/account mới. Phải tách current execution pins khỏi historical cache IDs; worker/future-wave vẫn tham chiếu legacyIDs nên chỉ đổi controllerconstant không đủ. Giữ model/config/app names, cumulative budgets và hai unknown cũ; không cộng lại32helper costs trong campaign nguồn gen300.

## Hiện hành — 30/11/2026, đã triển khai recovery377; AG chạy một successor thật

Đã thêm event append-only `request_reconciled`, source contract/proof, normal local dispatch call300, cache/helper carry và stage/service/grant riêng `recover-native`. Source377 nguyên vẹn; child giữ events2–1190 với header mới và lineage, không bỏ unknown1189/stop1190. Call cũ không gửi lại, không tính lại16 cache. Cumulative controller còn1029 request; helper caps23/24 giữ32 records, còn7/8. Known floor sau đối soát2.301.944 input/47.953 output, unknown cjson1/dee22 giữ riêng.

36 test riêng biệt PASS:6 actual core,2 helper/cache/grant,1 real worker/normal dispatch không model,24 regressions,3 dispatch gates. Worker xác nhận request300/action295/101 decisions/90 unresolved, prediction004268.txt. Reviewer độc lập kiểm code và chạy3 service/cache+3 dispatch tests đạt. Chỉnh allowance reporting cuối đã qua kiểm nguồn thật; giới hạn thực thi không tăng.

**[AG_RUN hiện hành](pipeline_v2/reviews/cm4_cloud_recovery_20261130/AG_RUN.md)**: profile/quiescence → deploy CPU và small overlay upload → kiểm/release đúng terminal old owner → submit một recovery rồi collect cùng call. [REPORT](pipeline_v2/reviews/cm4_cloud_recovery_20261130/REPORT.md). Bundle cuối `cache/cm4-modal-overlay-20261130-recovery-final`, SHA `9f6f805280ee903bdb28f204d52eb6c7649049b83a99a827e7edc8dea553304b`; plan cuối `cache/cm4-cloud-recovery-20261130-final`, target `cpu-recovery-20261130-01`. Các bản trung gian giữ nguyên,0 admission. Tái dùng tar12GB/snapshot, overlay450KiB và metadata khoảng20MB; không Docker local/GPU redeploy/reingest.

Codex chưa deploy hoặc gọi remote/inference. Nếu recovery lỗi thì owner/grant giữ để đối soát, không có auto retry hoặc helper release cho owner recovery mới. Dict handover cần không có worker/operator cạnh tranh, không claim CAS. Không dùng lệnh resume887 hoặc release manifest-failure cũ; không coi test protocol là semantic/COLIEE PASS.

## Hiện hành — 30/11/2026, gen377 đủ; raw call300 đã kiểm binding offline

Checkpoint đủ1.492 file/302.576.874 byte,514 seals,0 sai/thiếu/thừa. Replay1.190 events xác nhận unknown1189 và terminal failure1190 vẫn nguyên. Raw call300 stop6.401 input/151 output qua kiểm manifest/effect/submission, exact rendered prompt/tokenizer, schema/aliases/source refs và native citation validators trong projection bộ nhớ. Candidate023642.txt, relation unresolved; chưa dispatch, chưa sửa final/ledger, chưa đánh giá ngữ nghĩa/gold. Source bundle193 code hashes khớp checkout.

**Đính chính báo cáo trước:** theo matching durable receipts, legacygw3 có1/4 đã consume (còn3), wave mới3/16 (còn13), không phải legacy4/new0. Reviewer độc lập xác nhận. Giữ toàn bộ16 cache/32 helper records, cumulative helper caps23/24 (còn7/8), owner/grants và unknown cũ cjson1/dee22.

[REPORT hiện hành](pipeline_v2/reviews/cm4_gen377_reconciliation_20261130/REPORT.md), [audit cuối](pipeline_v2/reviews/cm4_gen377_reconciliation_20261130/audit-reviewed.json), [kế hoạch recovery](pipeline_v2/reviews/cm4_gen377_reconciliation_20261130/RECOVERY_PLAN.md), [AG_RUN chỉ verify offline](pipeline_v2/reviews/cm4_gen377_reconciliation_20261130/AG_RUN.md). Chưa có lệnh remote resume: cần triển khai event đối soát append-only, successor/grant lineage, historical cache binding và journal carry. Không dùng resume887/release-owner cũ hoặc xóa1189/1190. Codex lượt này0 remote/inference, không đổi production code.

## Hiện hành — 30/11/2026, đã lấy raw call cuối; tải tiếp checkpoint

AG lấy được raw call cũ `fc-01M8MB3VT4B96TA1X6JNY0T9SQ`: stop, 6.401 input / 151 output token; chưa dispatch hoặc reconcile ledger. Reason đúng giới hạn 240 ký tự, chưa có bằng chứng token truncation. Gen377 export lỗi race resolve/mkdir trên Windows; local có 1.049 file đúng hash/size, thiếu 443 file.

Đã sửa riêng review tool: chuẩn bị đường dẫn/thư mục tuần tự và thêm `--resume` để verify/skip file hợp lệ, tải phần thiếu. 7 test PASS cùng review độc lập. [REPORT](pipeline_v2/reviews/cm4_checkpoint_download_resume_20261130/REPORT.md), [audit](pipeline_v2/reviews/cm4_checkpoint_download_resume_20261130/audit.json), **[AG_RUN hiện hành](pipeline_v2/reviews/cm4_checkpoint_download_resume_20261130/AG_RUN.md)**. Codex không gọi remote hoặc đổi production trong lượt này.

AG chỉ tải tiếp đúng partial export rồi dừng. Giữ owner/grants, 16 cache và unknown history. Phải có request/manifest và DB đầy đủ để kiểm binding raw action, đối soát usage và triển khai recovery sau preemption. Hướng dẫn observe/export mới bên dưới là trạng thái trước cập nhật này.

## Hiện hành — 30/11/2026, full run qua16wave+75controller rồi CPUpreempt; chỉ đọc evidence tiếp

AG call `fc-01M8M648MMYK2SQ1VFP47NGWF1`/run `cpu-full-20261130-02` đã migration887,materialize16embedding+16rank và75controllercalls mới,request76/tổng300unknown (`fc-01M8MB3VT4B96TA1X6JNY0T9SQ`,requestca87bd95...,reserve6401/1024). AGsystemlog xácnhận CPUpreemption02:04:58+07,Modalrestartcùnginputbịownerchặnkhôngrundouble. Gen377/stage_failed/seal **ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0**,1492files,seq1190 theoAG. Globalowner nonce `f6a0f59c15bc4b3ea2eafcd8c3ed510b`/oldgrant/successorgiữ;khôngdùngreleasehelperlỗitrướcprovider.

Savedcollectfailure/sourceproof/config/submissionđãaudit. Gen20raw887nayởlocal: Codextựreruninspect_restoredPASS,DB90e4a23d.../prefix8a1515bd.../56diagnosticfileshashđúng. Rawgen377/effects/waves/trace vẫnAGbáo,chưaCodexdownload. [REPORT](pipeline_v2/reviews/cm4_cloud_preemption_20261130/REPORT.md),[audit](pipeline_v2/reviews/cm4_cloud_preemption_20261130/audit.json),[AG_RUN hiện hành READ-ONLY](pipeline_v2/reviews/cm4_cloud_preemption_20261130/AG_RUN.md).

AGreportedwave2284,163s=embedding+lexical1709,407/dense32,112/rank542,573;L4capacitywaitchiphối,chưaclaimGPUbusy/billing. Newcontroller334.817in6197out,75actions/30decisionsmới→100(89unresolved),prediction004268. Tấtcả4legacygw3consume;**0/16newcacheconsume**,16paidmaterializedphảigiữchoresume. Derivedremainingđãreserveunknown:1029requests/1030actions/input9.448.461/total10.662.555,helpers7embed259.863in/8rank66.469.888reserved. Campaignknownfloor2.295.543in47.802out+3unknowns(controller300,cjson1,dee22),chargedslots371/30/28;khôngcộngreservevàoreportedusage.

Preparedreview-onlycollect_evidence.py+4fake-testsPASS: **getexistingGPUcall**→rawforensicchưaactionvalidation/dispatch;**exportlatestgen377**seal/allblobsread-only(4downloadworkers)đểauditlocal. 0newinference/CPUspawn/deploy/ownergrantmutations. AGchỉ chạyhai lệnhread-only trongAG_RUN rồi gửiartifact;khôngsmoke/fullresubmit/releaseownergen377/tínhlại16wave. Pipelinean toànnoresendnhưngchưacópreemption-awareautomaticresume;phảireconcilecall300vàterminalfailurehistorytrước thiết kếresume,mangwavecache/globalbudgetgiữ. Codexlượt này chỉaudit+evidencetools,noproductionchange/remote.

## Hiện hành — 30/11/2026, manifestfix đã chuẩn bị sau lỗi full resume

AG call `fc-01M8M4YBPZBHQ699KPH7NA0CCK`/target `cpu-full-20261129-01` dừng trước Qdrant, target State, successor grant và provider; client wait 170,410s, 0 token mới. Lỗi Codex: `cm_manifest_path` tương đối với `native/session`, nhưng code và fixture dùng `native`. Metadata gen20 thật SHA **48040763fb1706b19f2844aad5a07d646d12afafd4ddc4a32b7c6e6348e81d7b** có 74 file và đủ 4 session manifests. AG báo tasks/container0, old grant giữ, successor/target State chưa có; global owner nonce `d6ce501f41bc4e26bc42118a79289943` còn giữ. Codex chưa release hoặc gọi remote.

Đã sửa riêng `resume.py` so với bundle full cũ, fixture dùng layout thật và thêm wrong-base decoy test. **25 unique scoped tests PASS**; reviewer độc lập kiểm 8 receipt thật c3full và inventory gen20, chưa thấy path/field blocker khác. Raw gen20 blobs chưa được Codex tải/kiểm toàn bộ. [REPORT](pipeline_v2/reviews/cm4_cloud_manifestfix_20261130/REPORT.md), [AG_RUN hiện hành](pipeline_v2/reviews/cm4_cloud_manifestfix_20261130/AG_RUN.md), [validation](pipeline_v2/reviews/cm4_cloud_manifestfix_20261130/validation.json).

New overlay `cache/cm4-modal-overlay-20261130-manifestfix`, bundle **da6553107619334162a05817**, SHA **da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc**, 200KiB code/~19,51MB upload, tái dùng tar/snapshot/datakey. New plan `cache/cm4-cloud-manifestfix-20261130`, target `cpu-full-20261130-02`; 0 new admission/config/remote.

AG: exact terminal owner release → `bind-source` tải ~129MB gen20 blobs qua VolumeRPC, bỏ previewDB, chạy genuine887/raw4/effects4/manifest4 proof tại local trước CPU deploy/spawn → small upload → one full successor/collect cùng call. Submit bắt buộc `PASS_GENUINE_GEN20_LOCAL_SOURCE_PROOF`; nếu audit fail giữ partial download và báo, không bypass. Đây không phải smoke/canary model; cloud vẫn recheck trước effect. Giữ source/old grant/failed receipts, remaining1105/23/24 và floor1.637.426in41.605out/unknown69/cjson1; không freshrestart/resetbudget. Actual corrected cloud full run chưa chạy.

## Hiện hành — 30/11/2026, resume887/full bounded đã triển khai; AG chạy tiếp

User “triển khai đi/tiếp tục”: Main+implementer+testeradvanced hoàn tất migration từ smoke source887/gen20 sang successor mới, boundedmaterialize16 vànativeđếnengine/budgetterminal, khônglặpsmoke. **88PASS/2SKIP/0fail** cuối (73runtime=71PASS2Windows-symlinkSKIP/120,275s;12compute;5dispatch/0,863s). Independentfinal12tests/1,097s+10assertionsPASS,noremainingconfirmedblocker. Fixtures actual870+synthetic4,rawcloud887chưalocal; **AGbind-source đọcgen20hash thật**,jobkiểmfullblob/effects/raw/887 trướcprovider. Khôngclaimactualmigrationđãchạy.

[REPORT](pipeline_v2/reviews/cm4_cloud_full_resume_20261129/REPORT.md),[AG_RUN hiện hành](pipeline_v2/reviews/cm4_cloud_full_resume_20261129/AG_RUN.md),[validation](pipeline_v2/reviews/cm4_cloud_full_resume_20261129/validation.json). Finaloverlay `cache/cm4-modal-overlay-20261130-full-resume`, SHA `6fbbc6ddbbfff9e3bd23a2ff5fb47849a59e650584176f1d6ad02e57a17250a4`,bundle `6fbbc6ddbbfff9e3bd23a2ff`,204.800Bcode/~19,51MBpayload+cùngreference,tái dùngtar12GB/snapshot/datakeykhôngđổi. Localplan `cache/cm4-cloud-full-resume-20261130` chỉtemplate/sourceCPshahashnullchờAG,0admission/configupload/submit/provider/deploy tạiCodex.

Newtargetrun `cpu-full-20261129-01` (IDgiữtừprepare),source `cpu-mount-20261129-201223` gen20/exactevents2–887,unknown871đãcókhôngđónglại;sourcearchiveOUTSIDEnewCP,oldgrant/sourceimmutable. Successorgrantparent atomicmộtlần/khôngpop/resetgrant. Baseline224/219,cumulativecaps1329/1324,remaining**1105controller/input9.789.679/total11.010.994;23embed/24rank**,campaignfloor1.637.426in41.605out/chargedcontroller295+2unknown. Initialcache3ready16missing1blocked,inlineprepare0admittrướcwave16;sourcehelper0proof/allowancefilecopynguyên,allnewwavesglobalcaps. Helperaggregateburstcapchecktrướcprefixspawn,budgetstopkhôngtựtăngallowance.

AGread-onlycheck→bind-sourceVolumeRPC(noCPUcanary)→CPUdeploy/updateoverlay nhỏ→submitđúngmộtfullsuccessor→collectsamecall→báo/dừng. KhôngredeployGPU/scaler/gold/modelsemanticchanges,khôngfreshrestart/resubmitcũ. Sourcegen20bấtkỳlỗihash/latest/effect/unknownchặninference. Jobchạytớiengine/budget/lỗi,unknowncũcóthểkhiếnpartialexternalunknownkhôngwholecasecomplete. Auto-relaunchjobđãadmittedkhôngđượcphép. Actualspeed/cost/modelquality/fullcasechưađo;GPUwaitbao gồmcheckpoint/queuekhôngtáchtừresidual.

## Hiện hành — 29/11/2026, native smoke4 actual đạt; chưa resume/full16

AGcall `fc-01M8KTP75ZAS3FPHCG8SQH2TGE` samecloudrun/bundle188d41bd41447fa4647d689a dừngscope4 cleanpartial/errornull. SavedreceiptauditPASS:4request4action/14.993in269out/providergeneratewall47,510s/transportdelta261,776s/cachehit1tool41,357ms/0newembedrank. Cache1consumed3ready16missing1blocked;campaignfloor1.637.426in41.605out+oldunknown,counters224/219,prediction004268. Hasholdgw3/parent/sourceproductiongiữ;Codex0remote/productionchange.

[ActualREPORT](pipeline_v2/reviews/cm4_cloud_native_smoke4_actual_20261129/REPORT.md),[audit](pipeline_v2/reviews/cm4_cloud_native_smoke4_actual_20261129/audit.json). AGbáo887events/gen20/4rawreceipts+effectsclosed/1newunresolved→70decisions,globalownerempty/nativegrantgiữ/tasks0/container0;rawcloudDB/trace/effects chưa nằmsharedcacheđểCodextựkiểm. Wall558,318s~9m18,setupCPU/modelcoldstartchi phối. GeneratewallkhôngphảiGPUkernel time;remotewaitgồmcheckpointcommit nênresidualkhôngtáchđượcqueueGPU. ChưaGPUutilization/billing/wholecase/F1/full16benchmark.

**Không submitlại smoke hoặcxóagrant/native-result.** Nextworkđềxuất auditedresume/migration từcloudcheckpointseq887 +boundedmaterialize16 trongallowancecũ;khôngseedlạitừ870làmmất4lượt. Worker/runtimehiệnfailclosedexistingnative/safe_to_resumefalse,bundle/checkpoint/grantpin cầnmigrationrõ. Remainingcontroller1105slots/input9.789.679/total11.010.994,helpers23/24. User mới giao smoke;chưaimplement/mintgrant/submitfullruntrongauditnày.

## Hiện hành — 29/11/2026, native smoke4 prepared theo yêu cầu user; AG chạy

User “cho lệnh chạy smoke”: đãprepare/checklocal `cache/cm4-cloud-native-smoke4-20261129`/0remote/admission/modelcall. [AG_RUN](pipeline_v2/reviews/cm4_cloud_native_smoke4_20261129/AG_RUN.md),[REPORT](pipeline_v2/reviews/cm4_cloud_native_smoke4_20261129/REPORT.md). Dùngsamebundle188d41bd41447fa4647d689a/samecloudrun cpu-mount-20261129-201223/checkpoint đãPASS;khôngdeploy/uploadbundlelại. AGhelperupload1configJSON→spawnnative→collectsamecall. Tốiđa4controllercall,0embed/rank/materialize16,khôngfreshrestart/resetallowance/scaler.

Review-localdispatchhelper+5testsPASS0,875s(fakeSDK0provider),admissiontrướcspawn/spawngapnoresend/owner+grantguards/collectunknownscope4. KhôngdùngCPU0modelcollectorcho native. Nativegrantgiữsaujob đểkhôngmintallowance;unknownc3full/dee22reserved69/cjson1 nguyên. After4callhoặclỗiAGbáo/dừng,workerauto-resumelivevẫnchưanghiệmthu. Productioncode/hash nguyên,khôngbắtCPUpreflight lại.

## Hiện hành — 29/11/2026, cloud continuation preflight đã đạt; chưa inference

AGreleaseexactoldownerPASS,deployv3/uploadreference0tarupload;call `fc-01M8KQ0TN1CTK5MVTTN0FBSBQ7`,run `cpu-mount-20261129-201223` đạt **PASS_CLOUD_CONTINUATION_PREFLIGHT**, bundle188d41bd41447fa4647d689a. CodexsavedreceiptauditPASS: descriptor/baseline220/215/ceilings1329/1324/campaign/prediction004268/token4169/seed870+unknown871/cache4ready16missing1blockedkhớp.0modelcall/token,c3full/gw3/M3dee22reserved69/cjson1unknown/hashnguyên. Parentcanonical69pairs/8queries=1citesB7other61unresolved.

[ActualREPORT](pipeline_v2/reviews/cm4_cloud_continuation_actual_20261129/REPORT.md),[audit-final](pipeline_v2/reviews/cm4_cloud_continuation_actual_20261129/audit-final.json). Snapshotlegacy_data_match/data-key/sourcebundle5ac3a7ee7e9d0cf687f34730/5.05GBSHAkhớp,snapshotlookup17,536sbao gồmhash15,068s. AGclientwall362,483s,preflight78,004ssubstage;billing/peakRAMunknown,khôngclaimGPU/perqueryspeed. Cloudcheckpointgen3/dataindex/tasks0/container0/owneremptydoAGbáo,rawcloudchildDB/logschưaCodexdownload. Codex0remote/productionchange.

**AG_RUN mountfix đã dùng xong, không lặp preflight/deploy/upload.** Bước hợp lý tiếp: đềxuấtnative smoke tốiđa4controller/0embed0rank/cache-only trên cùngcloudruncheckpoint,khôngmaterialize16/freshrestart/tăngcap. Chưapreparegrant/config/submitmodeltrongauditnày;liveauto-resume xuyêncontainer vẫnchưanghiệmthu. Khôngđồngnhấtprotocolgatevớisemantic/F1/wholecasecomplete.

## Hiện hành — 29/11/2026, CPU continuation lỗi mount guard; mountfix sẵn sàng cho AG

AG deployv2/uploadreference đúng19.471.203B/7,98s, tar12GBkhônguploadlại; CPUcall `fc-01M8KMGJTV3V0HEYNP7Y3R2JN1`/run `cpu-cont-20261129-192937` dừng sauextract~128s tại snapshots.py bácsymlinkmountroot, trướcQdrant/continuation/provider. Savedreceiptskhớp;0modeltoken/call;CPUusage/billingunknown. AGbáotasks0/container0,State runtrống,giữglobalowner nonce `cbce9955f8ef4853a1e57bcc7ab4e121`. Codex0remote/ownerpop.

Đã sửa **chỉ snapshots.py so với continuation2**: canonicalize trustedVolume roots +is_dir, giữcontaineddescendants/hash/proofguards. **51testsPASS/2SKIP** (Windowskhôngcấpsymlinkprivilege;flag/descendantnegativePASS). Newoverlay `cache/cm4-modal-overlay-20261129-mountfix`, bundle `188d41bd41447fa4647d689a`, SHA `188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a`;metadata/overlay~19,47MB,tar/snapshot/data_key/campaign/unknown/gw3/c3full nguyên. Previous4169tokenprepare thuộcoldbinding,khôngclaimrerunnewLinux.

[REPORT](pipeline_v2/reviews/cm4_cloud_mountfix_20261129/REPORT.md), [AG_RUN hiện hành](pipeline_v2/reviews/cm4_cloud_mountfix_20261129/AG_RUN.md), [validation](pipeline_v2/reviews/cm4_cloud_mountfix_20261129/validation.json). AGread-onlycheck→explicitreleaseexactoldowner (terminalsamecall/sameexception/emptyState/quiescent/audit)→CPUdeploy→smalluploadreference→mộtCPUpreflight0model→collectsamecall→báo/dừng. Scriptreleasekhôngdùngchoownernew/pending/unknownkhác,khôngautopop/retry. Khôngbật16query/native/GPU/scaler;actualmountreuse/wholecase/speedqualitychưanghiệmthu. Failedreceipts/reports/bundlesgiữnguyên.

## Hiện hành — 29/11/2026, cloud continuation/cache đã nối và kiểm local; AG chạy CPU preflight

Theo user “làm đi/tiếp”, đã triển khai data-bound snapshot reuse, small upload reference tới tar diskfix, cache bridge và cloud GPU-wave journal, child continuation bảo toàn prefix c3full. **64 tests local PASS** và real Engine preparation **4.169/8.500 token, 100,776 giây, 0 network/provider**. Child 870 event kế thừa + operational unknown event871; 69 quyết định/evidence/usage giữ. Controller baseline220/215, ceilings1329/1324; cache4ready/16missing/1blocked. M3 dee22 unknown/reserve69 và cjson1 unknown giữ; không fresh restart/reset allowance/resend. 112 gw3 files + parent DB hash trước/sau nguyên.

[REPORT](pipeline_v2/reviews/cm4_cloud_continuation_20261129/REPORT.md), [AG_RUN hiện hành](pipeline_v2/reviews/cm4_cloud_continuation_20261129/AG_RUN.md), [validation](pipeline_v2/reviews/cm4_cloud_continuation_20261129/validation.json). Final overlay `cache/cm4-modal-overlay-20261129-continuation2`, SHA `61edec936aeced3ff9aad1c92b0fd9a73d2aca8fe93049305dd6e3580df3e4df`, bundle `61edec936aeced3ff9aad1c9`; code163.840B/metadata19.470.972B+reference nhỏ; dùng `upload --reuse-bundle 5ac3a7ee7e9d0cf687f34730`, không upload/copy/repack tar12GB. Data key `9de317a25978d2e085185e043d8aa02e9c78c00cf0203140582ef297c768324e` khớp snapshot cũ.

AG đợt kế **CPU deploy → small upload → đúng1 continuation-preflight 0model → collect cùngcall → báo/dừng**, không lặp recorded4/dense hoặc bật16query/GPU/scaler/native. Codex0remote. Actual snapshot reuse/Linux continuation chưa chạy; tốc độ GPU/billing/wholecase/quality chưa nghiệmthu. Native smoke code có giới hạn4controller/cache-only nhưng chưa cấp lệnh ở đây; worker còn fail-closed với native state đã tồn tại, không claim auto-resumeprovider xuyêncontainer. Lỗi realprepare đầu do projected row propositionNone đã sửa/test; giữ failed overlay/child cũ nguyên. Reviewer kiểm inline fullwave/resume + checkpointfault; final nullguard do implementer/Main kiểm realcompile sau reviewer hếtquota.

## Hiện hành — 29/11/2026, cloud CPU rehearsal đạt PASS_CLOUD_RECORDED

AG deploy/upload và CPU Linux rehearsal thành công: app `ap-QlORLRYmTKGLk3tERmm22b`, execute `fu-O4N52KjXa9x8FWLc9H4EeP`, call `fc-01M8K40BH4KX76AAX9TQFV9QVW`, run `cpu-diskfix-20261129-144108`. Saved result/admission/submission/upload được audit local PASS, 4/4 query và 230 passage từ 194 án khớp document hash/source/offsets. 112 gw3 file giữ nguyên; c3full vẫn 870 event/69 quyết định/active unknown, M3 dee22 vẫn started/tokenreceipt null. 0 model call/token mới, Codex 0 remote. [Actual report](pipeline_v2/reviews/cm4_all_modal_actual_20261129/REPORT.md), [audit](pipeline_v2/reviews/cm4_all_modal_actual_20261129/audit.json).

Upload đầu 375,723 giây và collect toàn rehearsal 1.754,865 giây theo AG; full DB verification 415.693 point, snapshot cloud 5.054.873.088 byte đã lưu theo AG. Replay receipt 21,513 giây gồm init/preparation, query timers tổng 7,549 giây; BM25 prepared reused, không phải fresh full retrieval benchmark. Preflight/snapshot/postrun owner receipts chưa được Codex fetch độc lập, report phân cấp evidence. Billing/CPU-seconds/peak RAM chưa biết; không gán zero tokens thành zero cost hoặc cloud speedup.

**Không upload/rehearsal lại hiện tại.** AG_RUN diskfix đánh dấu dùng xong; giữ Input/State Volume và snapshot. Live cache consumer vẫn false, native vẫn chưa chạy model. Bước đề xuất: snapshot reuse theo data binding (hiện key theo bundle/code nên overlay có thể bắt ingest lại) → nối cache/prefetch vào native → protocol xử lý active unknown có audit. Chưa implement bước mới, không fresh-restart/resume/xóa event hoặc gửi call mới trong lượt audit.

## Hiện hành — 29/11/2026, sửa disk request; overlay mới sẵn sàng

AG đã build image thành công (3,71 giây), nhưng Function registration bị bác vì `ephemeral_disk=102400` MiB thấp hơn mức server cho phép. Đã bỏ override để dùng quota mặc định; giữ CPU 4 core, RAM 16 GiB. Cấu hình thật của SDK serialize disk None thành 0. Thêm kiểm dung lượng trống trước extraction, floor bảo thủ 64 GiB cho bundle hiện tại. **44 test local PASS**, tester độc lập xác nhận resource và overlay thật. [Báo cáo](pipeline_v2/reviews/cm4_all_modal_diskfix_20261129/REPORT.md), [AG_RUN hiện hành](pipeline_v2/reviews/cm4_all_modal_diskfix_20261129/AG_RUN.md), [validation](pipeline_v2/reviews/cm4_all_modal_diskfix_20261129/validation.json).

Dùng `cache/cm4-modal-overlay-20261129-diskfix`, manifest SHA256 `5ac3a7ee7e9d0cf687f34730998389e3a1de08e2488b44329577978578b81987`, bundle ID `5ac3a7ee7e9d0cf687f34730`. Code overlay 51.200 byte, tổng bốn file mới 19.356.686 byte; tái dùng tar gốc 12.428.840.960 byte, không copy/repack/xóa base hoặc imagefix cũ. Campaign/budget/unknown giữ nguyên. Codex chưa deploy/upload/gọi provider. AG deploy CPU app → upload lần đầu → CPU rehearsal 0 model call → báo rồi dừng. Quota disk không phải SSD giữ riêng; nếu free-space guard dừng, owner còn giữ và chưa có checkpoint: giữ CPU call/logs để đối soát, không tự pop/resubmit. Server registration và Linux replay sau sửa vẫn chưa chạy.

## Hiện hành — 29/11/2026, sửa deploy image và tái dùng tar đã pack

AG pack thành công 46.419 file, tar12.428.840.960B, rồi deploy CPU app lỗi buildstep sau localmount; chưa upload/rehearsal/modelcall. Đã gộp PYTHONPATH vào env trước add_local_dir; test guard thật SDK1.5.3 tái hiện oldfailure và fixedPASS. 40testsPASS, independent14image/layer + actualoverlayacceptancePASS. [REPORT](pipeline_v2/reviews/cm4_all_modal_imagefix_20261129/REPORT.md), [AG_RUN hiện hành](pipeline_v2/reviews/cm4_all_modal_imagefix_20261129/AG_RUN.md), [validation](pipeline_v2/reviews/cm4_all_modal_imagefix_20261129/validation.json).

**Không repack/xóa base** `cache/cm4-modal-bundle-20261129-131326`. Overlay mới `cache/cm4-modal-overlay-20261129-imagefix`: 3file app/bundle/cli, code51.200B, tổngfilesmới19.356.686B; manifestSHA8951c386e60311e56fbc2adf4b58bc0edc6a70bc128fd03ed5b56c314645abbf, bundleid8951c386e60311e56fbc2adf. Tar gốc size/mtime và manifesthash giữ, khônghashlại12GB; cloudextract phảiverifybase→overlay→final. Campaign/budgets/unknown giữ. Codex0remote; actualnewdeploy/upload/replaychưachạy. AG dùnglệnhmới deploy CPU→uploadoldtar+overlay→mộtCPUrehearsal0modelcalls, khôngGPUredeploy/scaler/c3fullresume/freshcase. OldAG_RUN đánh dấu lịch sử.

## Hiện hành — 29/11/2026, chuẩn bị runtime hoàn toàn trên Modal

Theo user “đưa hết lên Modal/tiếp tục”, đã thêm `experiments/cm4_modal_runtime` và `deployments/modal_cm4_runtime`: CPU coordinator + loopback Qdrant + source/retrieval/native solver, dùng ba GPU service hiện có; bundle/source/hash giữ nguyên, không re-embed. 26 local test PASS, 13 file syntax và SDK1.5.3 app import PASS. Audit dependency 46.419 file / ~11,50 GiB, đủ pilot/upstream/tokenizer; chưa full-pack/upload/deploy/remote Linux test. [Báo cáo](pipeline_v2/reviews/cm4_all_modal_20261129/REPORT.md), [AG_RUN hiện hành](pipeline_v2/reviews/cm4_all_modal_20261129/AG_RUN.md), [kế hoạch](pipeline_v2/docs/plan/CM4_ALL_MODAL_RUNTIME_20261129.md).

AG bước đầu chỉ deploy CPU app mới, pack/upload, cache-only restore/fullverify + snapshot, replay4 query 0GPUcalls rồi báo/dừng. Checkpoint trước provider effect, SQLite scratch/onlinebackup, immutable generation+blobs, atomic globalowner, no resend. Codex0provider/upload/deploy/scaler/gold. 112gw3files+5sourcegốcbyteexact; c3full/cjson1unknown giữ. Không tự native freshrestart/resume c3full; old4cache chưa liveimport và gpu_schedule publishconsumer chưa nối nativecloud. Hai subagent hếtquota trước phầnnativecuối; Main hoàn tất và kiểm, khôngclaim independentendtoendreview. Chi tiết giới hạn trong report.

## Hiện hành — 29/11/2026, thử tối ưu retrieval local đã đo xong

Theo yêu cầu user, Main + implementer + tester độc lập đã thử adapter mới `pipeline_v2/full_search/local_fast.py`, dùng 4 query/embedding gw3 và Qdrant local, 0 provider/deploy/scaler/gold. Bản cuối optimized **9,101 giây/4 query khi dữ liệu đã vào cache**; warm baseline **10,892 → 9,556 giây**, cải thiện quan sát khoảng **12,3%**. Không gán lịch sử 100 → 9 giây cho code: OS/Qdrant/SQLite cache ảnh hưởng lớn. Khởi tạo session vẫn 33–50 giây riêng; chưa đo toàn bộ các need mới. [Báo cáo](pipeline_v2/reviews/cm4_local_retrieval_20261129/REPORT.md), [validation](pipeline_v2/reviews/cm4_local_retrieval_20261129/validation.json).

9 test adapter + 3 regression PASS; final 4 baseline/4 optimized giữ candidate/score/source/offsets/documents. Sai số origin score fallback BM25 lịch sử khoảng e-15 được ghi riêng, không nới dense scores hoặc within-process parity. 112 file gw3 và 5 source gốc giữ nguyên. Adapter đọc/hash shard bằng 2 worker, SQLite main thread, cache managed buffer 128 MiB; không đổi exact search/model/ranking. **Mới opt-in, chưa bật default native/scheduler.** Khi bật live cần thêm adapter hash vào code binding và namespace phù hợp; không reseal/rerun gw3. Chưa cần chuyển retrieval lên Modal theo số đo hiện có; unknown c3full và GPU queue vẫn là việc riêng, không auto-resume/new GPU wave.

## Hiện hành — 29/11/2026, gw3 hoàn tất; chờ GPU L4 vẫn lâu

AG chạy thành công 4 embedding + 4 rerank, tạo 4 cache item; không có controller call hoặc unknown mới. Audit local PASS: 32 RPC JSON seal và 20 item JSON seal khớp; query vector, mapping score, nguồn/hash/byte offsets và cache lookup đều đúng. Codex không gọi provider/deploy/scaler hoặc mở gold. [Báo cáo](pipeline_v2/reviews/cm4_gpu_wave_actual_20261129/REPORT.md), [audit](pipeline_v2/reviews/cm4_gpu_wave_actual_20261129/audit.json).

Tổng 1.264,369 giây: embedding + lexical 267,994 giây, dense 100,058 giây, rerank 896,275 giây. Embedding dùng chung một instance; rerank inference tổng 5,080 giây. AG log ghi chờ GPU_L4; chưa tách chính xác thời gian queue và billing. **Reuse/cache đạt; chưa chốt đạt mục tiêu tốc độ hoặc giảm chi phí.** Không cần lặp canary hoặc chạy lại gw3.

Campaign đã biết 1.622.433 input / 41.336 output; charge 291 controller / 14 embedding / 12 rerank; giữ hai unknown cũ. Allowance còn 1.109 / 23 / 24. C3full vẫn 870 event, 69 quyết định và active action unknown. Bốn cache item chưa được model nhận/xét; còn 16 query đủ điều kiện chưa tính và 1 need bị chặn. Chưa chuẩn bị run mới hoặc bật native worker; ưu tiên xử lý chờ GPU đầu đợt và protocol unknown trước khi chạy tiếp.

## Hiện hành — 29/11/2026, sửa scaler instance, benchmark chuyển sang gw3

AG chạy gw2, setup `--exclusive-services` lỗi `InvalidError: Cannot call .update_autoscaler() on a method`, **0inference/RPCadmission/raw/cache**, chưa cóbenchmarktốcđộ. LỗiCodex: chỉkiểmsignatureFunctionAPI màchưakiểmboundmethodguardSDK1.5.3. Đã sửa providers giữsameClsinstance saupincheck, scaler gọiinstance.update_autoscaler cònsubmission gọimethod.spawn; khôngbỏexclusiveflag/đổicap/model/deploy.

17scheduler+35regressionPASS;3tests mới bắtmethod-vs-instance/sameowner/pinmismatch, có object SDK thật với hydrate/update được mock local;Mainpatchnhỏ/kiểmkhôngclaimindependentreview. **cache/gw3 prepare20eligible/1blocked/0admission/provider**,sample4samequeryhash/411input,tốiđa4embed4rank0controller. Gw2old5filesbyteexactgiữ,appendretired/grantlineage chỉsau0admission,khôngresealoldplan hoặcresetunknown.

[AG_RUN hiện hành](pipeline_v2/reviews/cm4_gpu_wave_scalerfix_20261129/AG_RUN.md),[report](pipeline_v2/reviews/cm4_gpu_wave_scalerfix_20261129/REPORT.md),[validation](pipeline_v2/reviews/cm4_gpu_wave_scalerfix_20261129/validation.json). AGpreflightpools/Qdrant/pinsrồiđúng1wave4,khôngpreparelại/gw2/c3full/full20/controller. Codex0actualscaler/deploy/inference;chưaspeed/billing/qualityclaim. C3fullactiveunknown+cjson1unknown/campaignfloor giữnguyên.

## Hiện hành — 29/11/2026, scheduler GPU đã triển khai; chuẩn bị benchmark gw2

Theo user “thực hiện kế hoạch đi/tiếp”, đã triển khai `cm4_gpu_schedule`: freeze closure permits, hidden cache, durableRPCadmission/spawn/callID/raw/receipt, submitembeddingburst→CPUlexicaloverlap→dense→rerankburst→cache, nativepublishhook/cachecapacity và costreconcile APIs. **Chưaprovider/deploy/scaler/gold.** [Report](pipeline_v2/reviews/cm4_gpu_wave_20261129/REPORT.md),[AG_RUN hiện hành](pipeline_v2/reviews/cm4_gpu_wave_20261129/AG_RUN.md),[validation](pipeline_v2/reviews/cm4_gpu_wave_20261129/validation.json).

**cache/gw2 ready/0admission/cost**,20eligible1908input/1unknownblocked. Chỉbenchmark4query58/59/65/229tokens=411input, tốiđa4embed4rank/0controller;singletonburst/batchsize1, khôngtensorbatchlớn/baselinerepeat. Grantoneowner/physical+logicalcaps;gw1retired0submission trước codefreeze, giữseals/lineage. Khôngpreparelại/c3fullresume/full20 hoặcđổimodel. Optionalexclusivehelpersmin0/max1/window2, khônggiữ3GPUhot;AGphảiđảmbảokhôngjobkhácdùngpool.

14scheduler+35regressionPASS,4recordedsearch/frozenoracleexact;finalMain do testerhếtquota sau7acceptancetests. Thựcconstructor/index/sourceguard+CPUlexical7708cases415693passagesPASS,Qdrantconnectionstub/noGPU. Loweradapter mớiởfull_search/query_attestation.py;runtime.py/hybrid.py giữbyteexactproofv2/sparse, khôngreingest/reembed. Nativecachepublishhookđãkiểmlocal nhưngchưaenabledwholecaseworker;activeunknownc3full vẫnnguyên,nghiêmcấmimplicitresend. ActualGPUwall/billing/qualitychưanghiệmthu;AGchạy4 rồi báo,trướckhibậtđợtlớn/cleanworker.

## Đề xuất tiếp theo — 29/11/2026, gom tính toán GPU theo đợt

Theo user yêu cầu tối ưu idlecost/coldstart, Main thảo luận hai subagent và chốt [kế hoạch mới](pipeline_v2/docs/plan/CM4_GPU_PHASE_SCHEDULING_20261129.md),[biên bản](pipeline_v2/reviews/cm4_gpu_scheduling_plan_20261129/DISCUSSION.md),[feasibility](pipeline_v2/reviews/cm4_gpu_scheduling_plan_20261129/feasibility.json). **Chỉ đề xuất, chưa sửa production/deploy/provider.** Tính trước retrieval của closure-approved needs trong cache riêng, phase GPUembedding→CPUfullsearch→GPUrerank→GPUcontrollerreview; model vẫn chọn/search/review tuần tự và chỉ nhận evidence khi action/receipt đúng. Không giữ3model nóng suốtjob, chưacohost/parallelcontroller. Tester ban đầu ưu tiênlookahead2, sau phản biện đồng ýbulk với itemreceipts/unknownblock/thử4query trước.

Đã kiểm21approved cópermitbound/tokenfit hợp lệ58–229tokens/tổng1977,21queryhash;20eligible1908tokens,mộtunknown69tokens phải xử lýriêng, khôngresend. SDKlocalmodal1.5.3 cóFunction.update_autoscaler,khôngFunction.autoscalerlatest. Needrevision/defer invalidatescache,paid-unused vẫncharged; prefetchkhôngsearched/delivered/assessed. Cần journalcallIDs/parity/benchmarkwall+allocatedGPU/billing trướcrollout; khôngclaimspeedup hoặcđổiP2/gold/F1. Trạngtháic3fullactiveunknown bên dưới giữ nguyên.

## Hiện hành — 29/11/2026, c3full bị dừng giữa embedding, chưa recovery

AGcancel task310; Codex chỉ auditlocal,0provider/deploy/recovery/gold. c3full870events=507seed+91controllerreceipts(success/stop/schema/policyPASS)+91actionstarts+90actionresults, chưafinal/result, active searchseq870/needfff586. M3embeddingdee22e95cb2544cf84323d88ecb2a2ae started,receipt/callID/tokensnull,reserve69giữ; remoteTasks0 doAGbáo khôngchứngminhusage0. Nativeactive/unknown chặnresume, khôngphảihếtbudget; allowance còn1109controller27embed28rank. Khôngrun/recover/fork hoặcxóaadmission/lockfile.

Canonicalcuối **69decisions=1citesB7other61unresolved**,khácbáocáoAG62;prediction004268giữ. Fresh91controller395328in7216out,4embed304in+1unknown,4rank62813in. Freshknownfloor458445in7216out3708949.811182ms;campaignknown1551092in41336out11060740.613223ms+2unknown(cjson1controllercũ,embeddingmới). Charged291ctrl10embed8rank;khôngcộngcumulativelần2. 21approvedneedsgồmneedđangdở.

[Audit/report hiện hành](pipeline_v2/reviews/cm4_citation_completion_interrupted_20261129/REPORT.md),[audit.json](pipeline_v2/reviews/cm4_citation_completion_interrupted_20261129/audit.json). AG_RUNc3fullđãđánhdấudùngxong. Codeembeddinghiện`.remote()`đồngbộsauledger.begin,chưapersistcallIDtrướcwait;muốntiếpcầnđốisoátreceipt/unknownactionvàprotocolthaythếcụthể,nếukhôngcóreceiptgiữunknown/reserve. Bottlenecklifecycle/chờdịchvụrõnhưng79/85%queuecoldchưađotách;giữGPUấm cóidlecost,khôngđổiprompt/gompha/cohosttronglượtaudit. P2riskacceptedgiữ;chưachạyofflinegold/F1/wholecase.

## Hiện hành — 28/11/2026, đã chuẩn bị chạy nốt một án với grant mới

Người dùng giao “làm đi”, rồi “tiếp tục” sau đề xuất chạy tiếp án065831 bằng budget bổ sung. Codex triển khai/local; AG chạy inference, không Codex provider/deploy/cancel. **cache/c3full đã prepare/ready/0admission/provider/cost**, payload đầu2.254tokens. [AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_completion_20261128/AG_RUN.md), [report](pipeline_v2/reviews/cm4_citation_completion_20261128/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_completion_20261128/validation.json), [plan](pipeline_v2/docs/plan/CM4_CITATION_SINGLE_CASE_COMPLETION_20261128.md).

One-off budget continuation chỉ từ exact c3c2 terminalbudget, nhập507events giữ129requests124actions/31decisions/fullsurvey21403/4query39pairs, lastreceipt success nên không knownlength bypass. Solver/baseline snapshots giống hệt parent, evidence/host/model/prompt giữ. Grant mới **1.200controller/32embedding/32rerank**, native combined1329/36/36;payload8500output1024retry0. Old200chargedcontroller+1unknownincluded giữ; campaignceil1400controller37embed36rank; không cộng helper allowance cũ chưa dùng lần hai. Freshdelta/cumulative/inherited và unknown usage tách riêng.

97localtestsPASS; Main hoàn thiện/kiểm do implementer+tester hếtquota, không independentfinalclaim. Disposable native-loop fakeRPC/networkblocked kiểm state/reopen riêng, không actual generation. AG chạy đúng1joblimit1, khôngpreparelại/canary/deploy/rerunoldnamespace; sau terminalquiescent chạy offline evaluator trongAG_RUN để mở gold và báofunnel/P/R/F1/campaigncost. Không autotăngcap/fork/retry hoặcsemanticrepair. Onecase absolute, wholecase/quality/G5 chưa nghiệmthu. Các checkpoint dưới là lịch sử, không dùng lệnh cũ.

## Hiện hành — 28/11/2026, c3c2 runtime đạt; dừng hết allowance controller

AG đã chạy xong `cache/c3c2`: **60/60 controller mới success/stop/schema/compact-policy PASS**, output 30–216, không length/retry/unknown mới; thêm 3 embedding/M3+Qdrant và 3 rerank L4 thành công. Audit local kiểm 244 raw seals, payload/manifest/schema, 31 quyết định cùng refs/hash/offsets, exact seed prefix events 2–267; namespaces lịch sử không đổi. Kiểm read-only độc lập khớp accounting/state. Codex không gọi provider hoặc sửa production.

Terminal `partial/budget/controller_request_cap`, error null, native_final true, safe_to_resume false, whole_case_complete false. Survey full 21.403 bytes nội dung giữ; 4 query/39 cặp/37 candidate, 31 quyết định (1 cites_B/4 cites_other/26 unresolved), prediction kế thừa `004268.txt` vẫn pending_selection. Còn **25 approved needs chưa search và 8 cặp chưa kết luận**; 3 query có closure partially_resolved, 1 chưa closure, cả 4 vẫn unresolved. P2 reasoning risk accepted giữ, không mở semantic repair.

Delta **313.219 input/5.345 output/3.430.399,187343 ms**; campaign known **1.092.647 input/34.120 output/7.351.790,802041 ms**. Controller **199 known + 1 cjson1 unknown = 200/200 charged**, còn 0. Embed 5/16, rank 4/8. Cjson1 usage vẫn null/unknown, reservation giữ; không cộng native cumulative hai lần, không coi chi phí unknown bằng 0.

[Actual report](pipeline_v2/reviews/cm4_citation_compact_pipeline_actual_20261128/REPORT.md), [audit](pipeline_v2/reviews/cm4_citation_compact_pipeline_actual_20261128/audit.json), [remaining work](pipeline_v2/reviews/cm4_citation_compact_pipeline_actual_20261128/remaining_work.json). AG_RUN trước đã đánh dấu dùng xong. **Không run/recover c3c2 hoặc tự fork/tăng budget.** Chốt runtime trên nhánh quan sát, chưa chốt whole-case P3/gold/F1; cần phạm vi/ngân sách mới cụ thể nếu được giao chạy tiếp. Các mục cũ bên dưới là lịch sử, không phải lệnh hiện hành.

## Hiện hành — 28/11/2026, compact canary đạt; pipeline c3c2 sẵn sàng

AGđãcancelAPIackcjson1/clientstopped,moduledeployv3vàcjson2actualPASS:6717input/166output/stop/schema/rawpolicyverified(xgrammarTrue,0.1.33,appf75),0newline/trailingwhitespace/noactiondispatch. [Actual audit](pipeline_v2/reviews/cm4_citation_compact_actual_20261128/REPORT.md). Oldcjson1usagevẫnnull/terminalcancelunconfirmed/reservation1giữ;knownfloor139controller+2embed+1rank/779428input/28775output/componentlatency3921391.614698ms +1controllerunknown,chargedslots140/còn60.

Theo handoffchuẩnbịcheckpoint/pin/budgetmới, đãtriểnkhai profilec3c1knownlength69+cjson2canary và prepare **cache/c3c2**,executionready/0newadmission/provider/cost/firstcandidate047054/input6717. Giữ267seededevents,69requests/64actions/5decisions/full21403survey/1query9candidates;khôngimportcanaryaction/redo paidretrieval. Newcaps60ctrl/14embed/7rank;nativecombined129/15/8,outernew81req/19728432input/61440output,gồmunknownreservevẫnnằmcapgốc. Worker kiểmexpectedpolicyexacttừngresponse,capturetrướcpolicy/Basevalidation/noactionifmismatch/length;freshdelta/inherited/campaignunknown táchriêng.

[AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_compact_pipeline_20261128/AG_RUN.md),[report](pipeline_v2/reviews/cm4_citation_compact_pipeline_20261128/REPORT.md),[validation](pipeline_v2/reviews/cm4_citation_compact_pipeline_20261128/validation.json).89/89MainlocalPASS17,491s+realconstructor/nativeloop/fakeRPC/reopenPASS→70/65,5decisions/surveygiữ;reviewerquotaexhaustedkhôngindependentfinalclaim. Childfrozendiffso c3c1chỉdeploymentapp.py,engine/baseline/evidence/phases/modelgiữ. Codex0cancel/deploy/provider;AGchạy1jobtốiđa60newctrl,khôngredeploy/rerunprobe/parentterminal/forkkhác. Canary1callPASSkhôngbảođảmfuturecomplete/semantic;P3wholecasepending/P2riskacceptedgiữ.

## Hiện hành — 28/11/2026, compact canary bị lỗi import deployment

AG báo deployv2 CLI thành công nhưng runtime ModuleNotFoundError'app'/crash-loop trướcenter; cjson1 callfc-01M8H3KVPRSZEG12P8R2K9T0R9 vẫnpending/no raw/result. **Lệnhfile-pathtrongAG_RUNdoCodexđưa làsai vớiimageincludefalse/package-onlylayout.** Đãsửasang`python -m modal deploy -m pipeline_v2.deployments.modal_qwen36_27b.app`,đốichiếuSDK1.5.3/help+repo20/11vàtáitạoremotelayoutoffline2testsPASS. App.pyhashf75/probeoldc4e giữ,khôngvôhiệuhóacjson1plan.

[AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/AG_RUN.md),[report](pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/REPORT.md),[pending audit](pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/pending_audit.json). ĐượcgiaoAGhủyđúngcallcóevidenceimportfailure (khôngvìGPUwaitlâu),APIackrồidừngtask-194/clientcon,xácnhậnstopped;cancelackkhôngterminalmodelreceipt/usage0. Sauđódeploymodulemode,hydratepin,preparefreshcache/cjson2và1canary. Helpercancel/observeghioutdircache/cjson1-recoveryriêng,khôngsửaparentseals/lock/results;cancelCLIexitnonzeroifnoack,guardkhôngđiredeploy/replacement.

Knownhistorytrướccjson1vẫn138controller+2embed+1rank/772711input/28609output;oldcanary1reservationcharged/tokenlatencyunknown,khôngrelease.61controllerslotscòntrướccjson2/60saunewreservation. Newprobebindrecoveryack+explicitAG--client-stopped+fullparent/recoveryinventory,vẫn6717/1024/rawpolicyverify/noaction/noresend. Codexchỉlocal/fake,**chưacancel/get/deploy/inference**,chưatạorecoverydir/cjson2;actualcompactpolicygenerationchưatest. KhôngđổifixedGPUdeadline/P2/model/cap/phases,khôngrunpipeline/nativeparentterminal.

## Hiện hành — 28/11/2026, actual whitespace loop đã bắt được; chuẩn bị compact JSON canary

AG chạy cache/c3c1 firstnewrequest69:finishlength/1024output,0newactions. Raw3022bytes gồm463ký tự JSONprefix thiếu rootbrace rồi2559whitespace (1706LF/853space). Khôngvá/dispatch. Fork/checkpoint/fullsurvey5decisions giữ, freshdelta6717in1024out/provider89102.01504ms khôngđếmoldlần2. Tổng138controller+2embedding+1reranker,772711input/28609output/componentlatency3895728.025530ms;còn62controller. [Actual audit](pipeline_v2/reviews/cm4_citation_continuation_actual_20261128/REPORT.md),[evidence](pipeline_v2/reviews/cm4_citation_continuation_actual_20261128/audit.json). Khôngrun/recoverc3c1terminal.

Theo “tiếp tục”, đãbậtdisable_any_whitespaceTrue ởapp.py engineconfig, verifyeffectiveenginepolicy vàresponseattestation config/xgrammarversion/sourcehash; model/revision/vLLM/image/prompt/schema/outputcap1024giữ. Verifiedprimarysource vLLM0.19.1 hỗtrợflagxgrammar. Chưadeploy/inferenceactualpolicy mới. [Compact report](pipeline_v2/reviews/cm4_citation_compact_json_20261128/REPORT.md),[AG_RUN hiện hành:deploy→hydratepin→prepare→1call](pipeline_v2/reviews/cm4_citation_compact_json_20261128/AG_RUN.md),[localvalidation](pipeline_v2/reviews/cm4_citation_compact_json_20261128/validation.json). **cache/cjson1 chưaprepare**,vìchưapostdeployfunctionpin;AGkhôngdùngpin cũ nhưproofpolicy mới.

14localfake/ASTtestsPASS+9transportregressionPASS,Mainfocused2trongsuitePASS;advancedreviewerhếtquota nênkhôngclaimindependentfinalreviewlượtnày. History361+425+434+17+449hashesgiữ,Codex0deploy/provider. Canarychỉ1newcontrollertrong62remaining,giữraw/noaction/noretry,saureservationcòn61;policy/sourcehashmismatchfailclosed. NếuPASSAGbáolạitrướckhipreparepipelineforkmới,khôngtựrunhistoricalnamespacecũ. Khônghứahếtmọitruncation hayđóngP3/semantic/F1.

## Hiện hành — 28/11/2026, continuation và raw diagnostic đã triển khai

Theo lệnh “làm đi”, đã thêm `cm4_citation_p3/raw_capture.py` và `continuation.py`, nối worker/execution/CLI, mở đúng một opt-in seam ở Engine.prepare. Default guard giữ nguyên; callback chỉ cho tiếp checkpoint receipt68 confirmedlength/knownusage trong child mới, không fake success/require monkeypatch hoặc tự retry lỗi tương lai. Parent p3c3/probe giữ nguyên; child giữ receipt68/cost, thay run_created bằng config mới và bỏ only terminal stop trong child, atomic seed+sealed provenance/helper artifact guards.

Fresh **`cache/c3c1`** đã prepare/execution-ready, preflight first6717tokens/candidate047054, 0newadmission/provider/cost, inherited68requests/64actions/5decisions/full21403survey/1query9candidates. [Report](pipeline_v2/reviews/cm4_citation_continuation_20261128/REPORT.md),[validation](pipeline_v2/reviews/cm4_citation_continuation_20261128/validation.json),[AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_continuation_20261128/AG_RUN.md),[plan](pipeline_v2/docs/plan/CM4_CITATION_CONTINUATION_20261128.md). AG chạy1job với **63controller/14embedding/7reranker mới**, không survey lại; originalcaps giữ, outercost/floor chỉfreshdelta để khôngđếm inheritedlần2. Fullcase cóthểbudgetpartial, khônghứa complete.

83/83 localtestsPASS; advancedreviewer17scoped +SQLitecrashprobe+freshactualconstructor/native-loop integrationPASS:1fakeRPC/actionnew→69/65,cost6717/30/125ms,reopenkhôngcall/eventmới;5decisions/fullsurvey/9candidates giữ;raw runtime đãseal. Child treatment150Python chỉengine.py đổi guard hạ tầng; baseline145Python/maps và host/evidence improvements giữ. Codex0actualproviders/deploy, chưaAGgeneration/semantic/F1/e2ecomplete. Markerthiếuseal failclosed,khôngauto sửa. Bước hiện hành AGthực thi mới, khôngrun/recover parentterminal hoặc probe.

## Hiện hành — 28/11/2026, actual probe received_stop, chưa tái hiện length

AG chạy đúng1callcache/t68p1:6717input/230output/finishstop,JSON/schema/rawsealsPASS;providerms36744.56745/transport207219.4552. Rawtext556bytes/hash4854f5...073cf2 đãlưu,actionconclude_candidate/cites_other chỉdiagnostic/khôngdispatch. Reason240chars=fieldmaxLength/kếtthúcgiữaref,kháclỗitruncationtoànoutput1024. Khôngclaimlỗiđãhết/rootcausehoặcsemanticđúng. [Actualreport](pipeline_v2/reviews/cm4_citation_t68_probe_actual_20261128/REPORT.md),[audit](pipeline_v2/reviews/cm4_citation_t68_probe_actual_20261128/audit.json).

Cộngdồn137controller+2embedding+1reranker,765994input/27585output/componentlatency3806626.010490ms;63controllerremaining. Reviewerđộclậpkiểmbindings/6seals/schema/raw/costPASS,434oldp3c3hashesgiữ. Codex0newprovider/productionedits;khôngchạylạit68p1/p3c3. Rawcapture lengthactualchưathử (probemớiđistop),chỉfakecoverage;schemaRPCwireordercũunknown. Bướcsauđềxuất mangrawdiagnosticvàoruntimechính,chưaimplement/retry/continuation/đổicap;P2riskaccepted/P3wholecasependinggiữ.

## Hiện hành — 28/11/2026, đã chuẩn bị AG probe một lượt request68

Theo yêu cầu “cho lệnh AG chạy thử”, đã thêm standalone [probe](pipeline_v2/reviews/cm4_citation_t68_probe_20261128/REPORT.md), prepare **cache/t68p1** ready/0admission/0provider,exactliteralpayload/renderprompt6717input/cap1024,schema canonicalhash từmanifest/modelpin giữ. Rawproviderenvelope+generatedtext được ghi trước frozenBase rejectlength; khôngsurvey/retrieval/actiondispatch/prediction/gold. Mộtnewrequest dùng1trong64controllerremaining,khôngtăngcap/retry. [AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_t68_probe_20261128/AG_RUN.md),[preflight](pipeline_v2/reviews/cm4_citation_t68_probe_20261128/preflight_inspect.json).

9/9fake-provider testsPASS61,974s, reviewerđộclập nghiệmthu stablehashE9625EEA...35454E:rawcapture/knowncostsalvage/callIDbeforepoll/pending samecall/locks/noresend/tamper. Không production/snapshotedits/Codexcalls. Oldcachep3c3terminalfailurekhôngresume;434hashesgiữ. Probe chỉchuẩnbị, chưaactualgeneration; schemaRPCwirekeyordercũkhônglưu,khônghứa táitạolạichuỗigenerated. AGchạyđúng1callrồibáoraw/finish/tokens,khôngtựthửlần2.

## Hiện hành — 28/11/2026, tái tạo offline riêng truncation request68

Theo yêu cầu kiểm riêng offline: **8/8 transport/parse/schema cases PASS**, reviewer độc lập chốt, exact frozen6717input/1024cap/hash/tokenizer. length luôn bị chặn kể cả JSON đầy đủ/hợp schema; usage không mất. Control26tokens, contextreserve7741<12288/headroom4547; schema không ép output dài nhưng vẫn có trường không giới hạn. [Report/lệnh local](pipeline_v2/reviews/cm4_citation_p3_truncation_offline_20261128/REPORT.md),[reproduction](pipeline_v2/reviews/cm4_citation_p3_truncation_offline_20261128/reproduction.json). 0provider/productionedits, không resume oldrun. Chưa modelgeneration/rootcause/nativeintegration: rawoutput không lưu; optional Engine fixture bootstrap không hoàn tất, các process thử đã kết thúc. Không tự tăngcap hoặc đổiP2. ScopeactualP3ởcheckpointdưới giữ nguyên.

## Hiện hành — 28/11/2026, actual P3 đã qua reranker; dừng output length

AG đã chạy `cache/p3c3`:68controller/1embedding/1reranker,64actions success,67raw schemas/68inputparityPASS,3malformedsurveybatch và1error outputlength. Tokenizer/encoding/MAX_PATH đã qua trên nhánh actual: diagnostic208units/hashlinkđúng, GPU L4 reranker68pairs/24498input/reservation214units thành công. Survey phủ21403bytes, mớisearch1/29needs;5citationdecisions(1citesB/2other/2unresolved),canonicalpartialprediction004268;28needs/4candidates còn lại, chưawholecasecomplete.

Request68candidate_review047054:6717input/1024output/finishlength/modal_incomplete_generation,raw_model_reply/actionnull/schema null,không action_started;usageknownvàđãtính. Runterminalfailure/safe_to_resumefalse; **không run/recover/resend cache/p3c3**. Không đoán nội dung raw đã bị transport bỏ,không tự tăng cap/retry hoặc sửaP2. [Audit actual/bước tiếp](pipeline_v2/reviews/cm4_citation_p3_actual_20261128/REPORT.md), [receipt audit](pipeline_v2/reviews/cm4_citation_p3_actual_20261128/audit.json), [failed exact request](pipeline_v2/reviews/cm4_citation_p3_actual_20261128/failed_request.json).

Tổng3physicalattempts/cùng1logicalqueryarm:136controller+2embedding+1reranker,759277input/27355output,componentlatency3769881.443040ms (providercontroller+embeddingRPC+rerankelapsed).136controllercallIDsriêng/0unknownlần3;parent361+425hashes giữ,solver170/baseline165filesđúngpins. Main+reviewerđộclập kiểmreceipts/provenance;modelsemantic/goldchưaadjudicate. Codex0newcalls/0productionedits/chưapreparensmới. Còn64controller/14embedding/7reranker theo capgốc; khôngrestartsurveylại ngay. Bướcđềxuất:giữ rawincomplete diagnostic nhưng cấmdispatch,probeisolatedexactpayload nếuđượctriểnkhai tiếp;continuationcheckpoint065831cần hỗtrợmới,chưa cósafeimport. Cácmục dưới làcheckpointlịch sử.

## Hiện hành — 28/11/2026, sửa MAX_PATH và chuẩn bị namespace ngắn

AG chạy runtimefix: 55 controller requests (52 accepted/3 invalid_survey_batch nhưng 55 schema/stop/parity PASS), survey hoàn tất ở scope partial, 1 embedding + Qdrant/BM25 success. Dừng trước reranker vì budget_reservation path 266 UTF-16 units; diagnostic 260 units cũng không ghi được. Run terminal failure/safe_to_resume=false, không resume/recover/resend. Hai physical attempts cộng **68 controller +1 embedding, 376.718 input/13.809 output**, controller-provider + embedding-client-RPC 1.971.926,445710 ms; 0 actual reranker. Hai namespace cũ giữ đúng 361+425 hashes.

Đã thêm classic-Windows path guard trước staging/adapter/worker bootstrap/admission, giữ full SHA và Windows settings. **71 unit tests +15 scripted native actions PASS**, reviewer độc lập chốt; actual local diagnostic216/rerankerreservation222 units ghi thành công, RPC giả/network forbidden. Frozen baseline/treatment file maps giữ nguyên; không đổi host/evidence/model/phases/P2 reasoning. [Report](pipeline_v2/reviews/cm4_citation_p3_pathfix_20261128/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_p3_pathfix_20261128/validation.json).

Fresh **`cache/p3c3`**, 1 citation job065831, current binding/execution-ready, 0 admission/provider; longest planned path214 units. Còn **132 controller/15 embedding/8 reranker**, tổng actual+new caps nằm trong cap gốc. **Survey bắt đầu lại**, checkpoint chỉ xuất lưu; adapter hiện tại không import survey-only065831 an toàn. Nếu chạy là physical attempt3/cùng1logical query-arm, có thể budgetpartial, không autoextend. [AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_p3_pathfix_20261128/AG_RUN.md). Codex0new inference/deploy; AG/user chạy. Actual GPU reranker/final citation/end-to-end chưa kiểm, P3 chưa full complete; P2 risk accepted không gate lại.

## Hiện hành — 27/11/2026, actual13calls dừng do tokenizer/encoding; đã sửa và prepare run mới

AG chạy065831/citation thật saukhibậtDocker/Qdrant vàkiểmpins:13/13controllerresponses success/stop/schema/inputparity,71825input/2516output/provider275223.519111ms/transport441179.907ms.0embedding/rerank. Action13search_needed bịFileNotFound do snapshotthiếu6embeddingtokenizerassets; workerCP1252stdoutlàmhostUTF8parsefail,outerunknown/knowncost0. Nativeledger đủknownusage,13started/12results,activeactiontrue/nativefinalnull. **Giữ361file namespace lỗi, khôngrecover/resend/chépassetvàođó.** [Auditkhôiphụccostriêng](pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/failed_run_audit.json),khôngsửaouterhistory.

Đã sửa executionpin/copy6lockdeclaredassetsbothroots+data_dependency; baseline/treatmentPython145/150giữnguyên nhưngdependencyfilemaps tăng6. Adapter-Xutf8/binarylogs/strictASCIIfooterparser, khôngdecodecảFrenchtrace. **66unitPASS +15native-scriptedactions fullsearchroute PASS**,13responsesactualchỉreplayTEMP→search_needed→surveyclose→realDualSearch/rerankerreservation quanhfakeRPC; networkdenied,reviewerđộclậpchốt. Chưaactualembedding/Qdrant/rerankerGPU/semantic/F1. [Report](pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/REPORT.md),[validation](pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/validation.json).

Freshready`cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127`:1citationjob/0newadmission/provider,**187controllerrequests/actions còn lại**,1.5895Minput/191488output/1.780988Mtotal;embed16/rerank8giữ,newglobal211requests/21.381372Minput/191488output. Parent13call+newupperboundtrongrequest/tokencaps cũ;2physicalattempts/cùng1logicalqueryarm. Newrunbắtđầusurveylại, cóthểlặpcôngviệc; khôngoldunknownresume, khôngautoextend. [AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/AG_RUN.md). PhâncôngAGgọiprovidergiữnguyên,Codex0newcalls/deploy. P2reasoningriskđãchấpnhận, khônggate/repairloop.

## Hiện hành — 27/11/2026, đã prepare lệnh chạy thật citation-only cho AG

Theo yêu cầu “cho lệnh” sau khi người dùng chấp nhận lỗi suy luận, đã chuẩn bị `cache/cm4-citation-p3-live-citation-065831-20261127`:065831/chỉcitation_native_v2/1job,executionreadytrue,pairedfalse,first4289token,0admissions/provider. Khôngbaselinejob; snapshotbaseline chỉgiữprovenance. PhâncôngCodexprepare/AGgọiModalgiữnguyên. [AG_RUN hiện hành](pipeline_v2/reviews/cm4_citation_p3_live_single_20261127/AG_RUN.md), [receipt](pipeline_v2/reviews/cm4_citation_p3_live_single_20261127/preparation.json), [config](pipeline_v2/reviews/cm4_citation_p3_live_single_20261127/runtime_config.json).

Capbounded:controller200req/200actions/1.7Minput/payload8500/output1024,total1.9048M,retry0;embedding16req/131072input;rerank8batches/19.6608Mreserved;global1job/224requests/21.491872Minput/204800output. Đây làtrần không phải forecast, cóthểpartial trướccomplete; khôngautoextend/retry hoặcchạythêmbaseline. KhôngfixedGPUhostdeadline. SemanticP2giới hạnđãchấpnhận, khôngxinlại/gate; historicalNOT_PASSED_CLOSED giữ.

Thêm optionalarmsubset/CLIprepare--arm, defaultpairedgiữ; filtertrướcspec/preflight, singlearmkhôngpaired. 60/60testsPASS, reviewerđộclậpkiểmcode/tests/manifest, snapshotmapsbằngoldrun; worker/controllerguardkhôngđổi, khônglặp12scenarioscũ. Oldinfrastructurebindingscũchỉarchival, khôngreseal. Codex0inference/deploy/commit/push; AGchạyproviderthật theoAG_RUN này, khôngpreparelạinamespaceđãcó.

## Hiện hành — 27/11/2026, người dùng chấp nhận giới hạn suy luận P2

Người dùng xác nhận chấp nhận lỗi suy luận và yêu cầu không dùng nó để tiếp tục chặn chạy thật. [Risk acceptance](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/MODEL_RISK_ACCEPTED.md): P2historicalNOT_PASSED_CLOSED giữ nguyên nhưng **không còn là runtime gate**; known_p2_limitations được chấp nhận cho config mới, không hỏi lại/không semanticrepair. Không có blocker kỹ thuật xác nhận còn mở sau57unit+12native-scriptedscenarios/AGrecheck.

Actualprovider/decoder/embedding/reranker chưa kiểm là mục tiêu chạy thật đầu, không điều kiện đòi PASS trước. Còn chuẩn bị finite run config/budget và fresh execution namespace thaylocal1request/job/allowproviderfalse; AG/người dùng thực thi Modal theo phân công cũ, Codex chưa được chuyển quyền inference/deploy. Không sửa namespace đãseal, không tự mặc định budget20fulljobs. Phạm vi khởi đầu đề xuất065831/haiarms; tránh xin lại từngcohort/baseline/config/P2risk như approvals mới.

## Hiện hành — 27/11/2026, AG chạy lại và chốt local P3 budgetfix

AG chạy lại57/57unit và12/12nativeworker-scriptedscenarios PASS,0provider. Codex đối chiếu hai scratchreceipts: byte-identical với storedcitation/legacyreceipts, current10P3filebinding khớpvalidation/manifest. Namespace localv2 vẫn2prepared/0submitted/executionreadyfalse; baseline159files/solver164files (145/150Python) không đổi. [AG acceptance audit](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/ag_acceptance.json), [report](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/REPORT.md).

**Chốt code/local preparation P3**, không remainingblocker xác nhận ở budget/recovery đã review. Không actualprovider/embedding/reranker/retrieval/semantic/F1acceptance; P2vẫnNOT_PASSED_CLOSED, paid10queries/20jobs giữ. Bước provider nếu được giao riêng: bounded1query/haiarm trước, config/budget và namespace mới; không tự chạy inference hoặc mởP2repair. Lượt này chỉđối chiếu vàghi nhận,0productionedits/0newtests/0providercalls.

## Hiện hành — 27/11/2026, sửa blocker controller budget do AG phát hiện

AG chỉ ra đúng native Engine bypass Harness._turn: finite Budget trong ledger chưa cưỡng chế requests/actions/input/total. **Rút lại kết luận hard-cap an toàn từ checkpoint49tests/20preflight**; không paid run từ namespace đó. Đã thêm external `cm4_citation_p3/controller_budget.py`, guard ở actual admission/action writes theo durable usage, reserve nextoutputcap, stop sau writer unwind và chặn overage/unknown sau receipt. Không sửa frozen solver hoặc shared host/evidence code.

Đồng thời sửa recover seal finalpartial/budget/failure/unknown từ receipt inspect, không rerun worker/đếm reservation lần hai; nếu worker còn sống thì không seal sớm. Legacy partial inspect/run giữ supported witness +host citation matches, citation dùng reducer gốc. Reranker mẫu50pairs không đủ bảo đảm search50cases: tối đa150–300leads theo code trước dedup, cần định cỡ riêng khi có paid smoke.

**57/57 local unit tests +12/12 real-native worker scenarios với controller giả PASS**, network forbidden/0actualproviders, reviewer độc lập nghiệm thu bản cuối. Mỗi arm kiểm request/action/input/total/too-small/pendingresume; caps giữ,0call cho quá nhỏ, resume/terminalrepeat không thêm request. [Report](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/validation.json), [independent review](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/independent_review.md), [AG commands](pipeline_v2/reviews/cm4_citation_p3_budgetfix_20261127/AG_RUN.md).

Fresh local namespace `cache/cm4-citation-p3-budgetfix-local-v2-20261127`:firstoldproposalquery065831/twoarms,2prepared/0admissions/0provider, allconfirmationsfalse/executionreadyfalse; firstpayload4239/4289. Baseline/treatment solver maps bằng namespace cũ (145/150Python +commonconfigs),700historicalfiles hashes giữ; old20job namespace giữ nguyên và infrastructurebinding cũ, không resume. Localv1 giữ integrationhistory trước recoveryraceguard. Có một fixture total cap đầu dùng cachedpreviewexacttokens thất bại vì runframe lệch vài token; giữ riêng record, fixture cuối slack128 +exactboundaryunit kiểm rõ.

**P3 paid giữ, chưa chốt 10queries/20jobs hay actual-provider smoke**. Nếu cần bước provider, chỉ đề xuất bounded1–2query với authorization/budget riêng; không tự đổi model/corpus/K hoặc mở lại P2 prompt/context/judge repair. P2 vẫn NOT_PASSED_CLOSED. Scope integration hiện chỉsource-survey navigation, không actualtransport/embedding/reranker/semantic/F1/G5. Codex0inference/deploy/commit/push.

## Hiện hành — 27/11/2026, runtime P3 đã nối và preflight local hoàn tất

Theo lệnh người dùng “hoàn thành nốt P3/làm đi/tiếp tục”, đã nối hai arm chạy toàn pipeline native bằng snapshot riêng; không mở lại sửa P2. P2 vẫn `NOT_PASSED_CLOSED`. Baseline Python 145 files giữ nguyên; treatment150files, common diff chỉ passage_review.py với hooks opt-in không bật ở worker. Host/evidence files live/runtime_snapshot/query_review/evidence_packet/engine giữ hashes cũ.

**49/49 local tests PASS; 20/20 native first-payload preflight PASS**, input3.523–4.289/cap8.500, outputcap1.024. Source/hash/UTF-8 offsets20rows, schema, imports đúng snapshot, native finite budgets và run gate đã kiểm. 700 historical files/5 older namespaces +last run giữ hashes; hai P3 drafts giữ nguyên. [Report](pipeline_v2/reviews/cm4_citation_p3_runtime_20261127/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_p3_runtime_20261127/preflight_validation.json), [AG commands](pipeline_v2/reviews/cm4_citation_p3_runtime_20261127/AG_RUN.md).

Namespace `cache/cm4-citation-p3-runtime-preflight-20261127`:10proposedqueries/20preparedjobs/7708candidates,0admissions/0provider. Budget1controllerrequest/job chỉ kiểm construction; all confirmationsfalse, provider executionfalse, execution-readyfalse. Phải chốt budget/cohort/baseline/config và prepare namespace mới trước AG model run; không flip flag trên spec đã seal. Dev namespace giữ lịch sử integration, binding cũ, không dùng inference.

Global budget reserve cả envelope/job trước admission, không release hay đếm hai lần khi resume; cùng caps/controller/embedding/reranker cho cả hai arm. Worker giữ khóa khi host chết; unknown/in-flight/active-action không resend. Raw receipts/logs giữ đủ provenance; thiếu telemetry giữ null và cộng riêng known component floors. Evaluator gold offline/fullcohort, native partial/budget không complete, diagnostic không superiority/P2-pass claim.

Implementer hoàn tất worker; reviewer độc lập chạy43tests trước, tìm lỗi đã sửa; hết quota trước final acceptance. Main kiểm49tests và20preflight bản cuối; không claim independent final PASS. Chưa actualprovider/decoderlaterbranches/semantic/F1/G5/full290,0inference/deploy/commit/push.

## Hiện hành — 27/11/2026, đã audit lần thử cuối và đóng vòng sửa P2

AG hoàn tất `cache/cm4-citation-last-auto-20261127`: 18/18 success/stop, 49.170 input/1.729 output token; provider 170.734,693193 ms. Sáu final pairs/query closures ở safe boundary; full case vẫn chưa complete, ngoài scope52permits/284pairs. Diagnostic prediction=[], labels0cites_B/4other/2unresolved; không gọi đó là accuracy0% hoặc official F1.

[Audit và quyết định dừng](pipeline_v2/reviews/cm4_citation_last_results_20261127/REPORT.md) kiểm seals/87 events/18 raw schemas/63 source rows và 5 historical namespaces PASS. Auto evidence thật sự đã nhận: Q49 attribution nằm cả trong a_ref model chọn, Q56 B[17], Q39 full source. Canonical host summary đúng 6/6, model reason giữ nguyên. Actual paths chỉ direct negative/unresolved; không identity check/frozen final, không claim mọi branch đã được model kiểm.

**Stop rule đã trigger: đóng vòng P2, không thêm prompt/judge/context iteration hoặc semantic retry.** Q38 loại trừ Walker/B thiếu căn cứ dù quote/judge/para bridge; Q49 lặp attribution/loại trừ thiếu căn cứ sau khi đã nhận context. Không cần dùng Q52 làm fact-error chắc chắn: B thực sự là appeal, việc gán cùng order với A chưa chứng minh. Q39 đã sửa factual paragraph count; binary disputed vẫn null.

P3 vẫn 20 planned jobs/0 admission, execution-ready=false, baseline snapshot giữ nguyên; không tự chạy P3/full290 với cấu hình citation này. Bước này Main chỉ audit, 0 calls/0 production edits; không có independent agent review mới do quota checkpoint trước. Chưa đề xuất/triển khai thí nghiệm tiếp; hướng tiếp theo cần được chốt riêng.

## Hiện hành — 27/11/2026, bản thử P2 cuối đã prepare, chưa model

Theo lệnh “thử lần cuối”, package `cm4_citation_last` tự cấp literal A context và B pointer/hit context, giữ refs gốc riêng, bổ sung bằng UTF-8 gaps để tránh lặp text. Context có cả ở review và frozen final. Host tạo query summary từ accepted relations, giữ nguyên `model_reason`/raw response. Phases/model/final5fields giữ nguyên; không judge mới.

Preflight ban đầu vượt cap với full navigation; bản chốt là **fixed supplied packet**, không optional reads trong review. Đây là controlled-packet diagnostic, không autonomous-navigation/evidence-only causal trial. Shared `passage_review.py` chỉ thêm opt-in hooks; code binding đổi, không resume old completed P2 bằng code mới. P3 baseline snapshots vẫn giữ bytes cũ.

**97/97 local PASS** (94 scoped+3 native), actual tokenizer24scriptedpayloads input1.105–6.820/6finals, outputmẫu99. Tester hết quota sau khi viết tests; Main cập nhật/chạy bản cuối, independent final review chưa hoàn tất. [Report/checks](pipeline_v2/reviews/cm4_citation_last_20261127/REPORT.md), [kế hoạch và điểm dừng](pipeline_v2/docs/plan/CM4_CITATION_LAST_TRIAL_20261127.md), [lệnh AG hiện hành](pipeline_v2/reviews/cm4_citation_last_20261127/AG_RUN.md).

Namespace `cache/cm4-citation-last-auto-20261127`:6pairs Q38/Q39/Q49/Q52/Q56/Q58,0providerrequests/0rawdelivery,first1134token,budget60,input8500/output1024. Original58closure giữ nguyên,52permits/284pairs ngoài scope;5historicalnamespaces hashes khớp,P3vẫn20planned. Nếu model vẫn lặp lỗi nguồn/fact trên packet, dừng vòng P2 này; không semantic retry/prompt-v3/judge/auto-P3/full290. Codex không inference/deploy/commit/push.

## Hiện hành — 27/11/2026, đã nhận và audit P2 follow-up; P3 inference vẫn giữ

AG hoàn tất `cache/cm4-citation-p2-phase-context-20261127`: 22 success/stop, 65.846 input/2.091 output token, provider 247.425,654426 ms; không retry/error/unknown/read calls. Scope/review complete cho 7 cặp ở safe boundary; native_final=null và full case chưa complete đúng phạm vi. Prediction vẫn 020605, labels 1 cites_B/4 other/2 unresolved; Q52 đổi label, binary prediction không đổi.

[Audit kết quả riêng](pipeline_v2/reviews/cm4_citation_p2_followup_results_20261127/REPORT.md) kiểm 22 raw schemas, 105 events, 27 source/hash/byte rows và 4 historical namespaces PASS. Endpoint chấp nhận new read nested anyOf ở 7 requests nhưng có 0 read outputs, chưa kiểm E2E read trên model thật. Cả 7 raw excerpt sets bằng P2 cũ; toàn payload khác metadata/prompts/summary. Không có causal/F1 claim.

Đã hết lỗi No excerpts và đã cung cấp accepted summary. **Không chốt closing hoàn toàn**: Q52 unresolved nhưng close đổi thiếu identifiers thành mismatch; Q58 làm mờ uncertainty. Host vẫn giữ partial/reducer đúng. Q39 reason nói B chỉ 1–4, trái index 1–6 đã nhận; Q49 ghép reporter/quote chain và Q56 bác từ khác context còn thiếu căn cứ. G4 semantic chưa nghiệm thu; disputed binary giữ null.

P3 draft-v2 vẫn 20 planned jobs, không admission, adapter/gates pending; không mở P3 paid inference/full290. Bước này chỉ audit, 0 new calls/0 production edits; hai reviewer độc lập đã kiểm. Solver code/P3 snapshot giữ nguyên. Chưa chuẩn bị lượt inference hay patch tiếp.

## Hiện hành — 27/11/2026, hạ tầng P3 chuẩn bị riêng; đang chờ kết quả P2

Theo lệnh người dùng, đã thêm package riêng `cm4_citation_p3` và draft cohort/baseline/lifecycle/evaluator. **31/31 local tests PASS**, tester độc lập kiểm bản cuối; không sửa shared/native/P2 code. P2 code binding và immutable plan được kiểm nguyên vẹn; P2 ledger do AG chạy có thể tăng, Codex không ghi. Chưa nhận/chốt model result P2 follow-up trong bước này.

P3 draft hiện hành `cache/cm4-citation-p3-infrastructure-draft-v2-20261127`:10 query đề xuất/20 job planned,7708candidates,145solverfiles,0admissions/0providercalls. Count/cohort/budget/baseline/config đều chưa phê duyệt. Baseline là current legacy code candidate đã snapshot, không giả pre-citation baseline; import baseline giữ nguyên bytes qua thay đổi treatment. Draft đầu giữ lịch sử, v2 bổ sung recent P1/P2 source exposure exclusions trước mọi P3 outcomes. Không cleanholdout claim.

[P3 report/checks](pipeline_v2/reviews/cm4_citation_p3_20261127/REPORT.md), [kế hoạch](pipeline_v2/docs/plan/CM4_CITATION_P3_INFRASTRUCTURE_20261127.md), [inspect/reuse](pipeline_v2/reviews/cm4_citation_p3_20261127/PREPARE.md). **P3 default run bị chặn, adapter native-v2 thật chưa nối**; shared live.runtime hiện không support promptv2 đầy đủ, không silently fallback. Sau P2: chốt/sửa citation version, nối adapter snapshot riêng, xác nhận baseline/cohort/budget/config rồi prepare final. Chưa P3 model/G5/F1/full290, không deploy/commit/push.

## Hiện hành — 27/11/2026, P2 phase/context follow-up đã triển khai và prepare

Đã sửa nhiệm vụ citation-v2 theo phase và summary đóng query từ accepted final records; thêm exact literal B paragraph/occurrence route trong read_case_passages và A-context ưu tiên quanh anchor/support gốc. Giữ phases, final5fields, reducer, model/caps và host/evidence improvements. Không host semantic veto hoặc bắt mọi ca đọc. Helper được code-bind; v1/legacy projections giữ nguyên.

**128/128 suite +1 restart riêng PASS (129 checks khác nhau)**, reviewer độc lập không còn blocker. Tokenizer thật60payload1.105–7.333/14finals, outputmẫu96, dưới cap8500/1024; chưa decoder/model follow-up. [Report/final checks](pipeline_v2/reviews/cm4_citation_p2_followup_20261127/REPORT.md), [kế hoạch](pipeline_v2/docs/plan/CM4_CITATION_PHASE_CONTEXT_20261127.md), [lệnh AG hiện hành](pipeline_v2/reviews/cm4_citation_p2_followup_20261127/AG_RUN.md).

Namespace mới `cache/cm4-citation-p2-phase-context-20261127`:7pairs/0providerrequests/0rawdelivery,firstpreview1.140token,budget200,full58closuregiữ/283outside. Bốn namespace P0v2/P1/P2 baseline bytes không đổi, old P2 không resume bằng code mới. Codex0inference/deploy/commit/push. Chưa semantic/G4/F1/full290; AG cần thử actual decoder/completion/source scope/closing reasons, phân biệt B index metadata với raw reads và không quy labels thay đổi thành quality metric. Checkpoint bên dưới giữ lịch sử.

## Hiện hành — 27/11/2026, P2 model thật hoàn tất; semantic và full 290 còn giữ

AG đã chạy đủ native 7 cặp: **22/22 requests success/stop**, 61.683 input + 2.089 output token, provider 249.896,58 ms, transport 432.482,15 ms, không retry/unknown. Prediction diagnostic chỉ `020605.txt` (1 cites_B / 5 cites_other / 1 unresolved). Scope/review complete và safe boundary; `native_case_complete=false`, `native_final=null` đúng phạm vi, 51 permit/283 cặp ngoài scope chưa xử lý.

[Audit kết quả](pipeline_v2/reviews/cm4_citation_p2_results_20261127/REPORT.md) kiểm seal/binding/105 events, 22 raw responses với actual wire schema, 8 requests có nested anyOf và 27 source excerpt rows với hash/offset/text bytes. **Protocol PASS cho các đường thực chạy**, không chứng minh mọi schema branch/read tool hoặc semantic quality. Namespace gốc không đổi; Codex 0 calls mới/0 sửa production trong lượt audit.

Q38 bridge có căn cứ, Q21 phân biệt được target cục bộ, Q58 giữ unresolved/negative control. Q39/Q49/Q52/Q56 còn thiếu căn cứ cho assertive khác án. Không tự ép binary labels. P1/P2 cùng corpus nhưng khác cả 7 tập excerpt spans, không thể quy thay đổi label cho việc không dùng read tools. Q49 support span gốc không tự là drift; B trích C không tự loại B.

Bảy query-close reasons đều nói không có excerpts dù candidate card giữ kết luận trước (kể cả Q38 select). Actual candidate_list instructions prefix final citation task trong khi chỉ offer conclude_search_query; đây là xung đột phase cần sửa hẹp. Host vẫn giữ accepted edges/outcomes. Đề nghị tiếp theo: tách nhiệm vụ navigation/closure, summary kết luận đã khóa, xử lý targeted evidence gaps bằng navigation/readiness hiện có; chưa triển khai patch hoặc lệnh inference mới. Không thêm judge, không bắt mọi ca đọc thêm, không mở full 290. Hai subagent đã review read-only artifact/semantics/schema.

## Hiện hành — 26/11/2026, schema alignment và P2 native nhỏ đã prepare

Đã triển khai nativeargs policy `citation_native_refs_v2`:5fields không đổi, nestedanyOf buộc Bidentityrefs cho cites_B/cites_other, unresolvedđượcrỗng; unbound/noBpoolchỉunresolved. Hostsemantic/source/readinesschecks giữ nguyên, P0/P1final_fields không đổi. NativeInputPolicy opt-inpromptv2 pin registry/engineconfig/payload; không promptv3/judge/callbắtbuộcmới, native vẫn reject reftrùng, không promoteP1dedup.

Package `cm4_citation_p2` dùng7pairsQ21→070847,Q38→020605,Q39→008851,Q49→087624,Q52→038636,Q56→024069,Q58→041791. Full58closure/sourcegate nguyênvẹn; safe-boundaryhook opt-in dừngexperiment sau7concluded, không marknativecasecomplete/consume51ngoàiscope. Scope/reviewcomplete/pending táchriêng; predictioncitationedges; snapshot+ledgerseal/resume/unknownnoresend/checkpointnonterminalđược kiểm.

**96/96 local PASS**, reviewđộclậpkhôngcònblocker. [Report](pipeline_v2/reviews/cm4_citation_p2_20261126/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_p2_20261126/local_validation.json), [AG lệnh hiện hành](pipeline_v2/reviews/cm4_citation_p2_20261126/AG_RUN.md). Namespace `cache/cm4-citation-p2-native-small-20261126`:7pairs/7B/10hits,firstpreview1.323token,0providerrequests/rawdelivered/edges;requestlimit200 đãpin. Tokenizer thật28scriptedphasepayloads1.213–6.461,7finalschemas/outputmẫu96;khôngphảimodelcompletion.

NestedanyOf cầnAGtestdecoderthật; P2native/model/semantic/G4/F1chưađạt. Full290 vẫnheld, không chạyoldfullnativepreflight vìcodebindingđãđổi. OldP0/P1namespaces kiểmbytesgiữnguyên; host/evidencemanager/progressguardcải tiến vẫngiữ. Implementerhếtquota saupatchđầu,Mainhoànthiệnvàkiểmlocal, reviewerđộclậpchốtbảncuối; khôngâmthầmthaymodel. Codex0inference/deploy/commit/push. Cáccheckpointcũgiữlịchsử.

## Hiện hành — 26/11/2026, P1 complete37, native vẫn held

AG complete27/27 continuation, không duplicate mới/retry10; đủ **37calls =36strictsuccess+1formatrecovered**, parent invalid không đổi. CostP1 **179.480input/9.594output/1.051.006,81ms providerlatency**. Labels19cites_B/16other/2unresolved; cả16positive P0v2 vẫnpositive, thêm3positive,10unresolved→other. Q58giữ5/5binarynot_select, không đồng nghĩa mọireasonđúng. [Audit final37](pipeline_v2/reviews/cm4_citation_p1_results_20261126/REPORT.md), [source/hash/offsets](pipeline_v2/reviews/cm4_citation_p1_results_20261126/source_packets.json), [validation](pipeline_v2/reviews/cm4_citation_p1_results_20261126/validation.json).

Review37records (haiagentread-only+Main) thấyP1giúpQ49/Q18/sourceattribution, nhưng Q56 đã nhậnB[17]vềophthalmology vẫnchọnVISX; Q39_008851 nhận hếtB1–6/EOD vẫnchọnApara7; Q52replyaffidavit vsAtlantisTwo vẫnidentitybridgeyếu. Q21dịchtargetDubé→neighborHargrave, cầnbind/rebind rõ, không tựbácBtoànA. 32binarylabels vẫnnull. 4otheremptyidentityrefsQ20/Q22/Q46/Q48 dù Bopeningđượcoffer; schemaalignmentphảitáchkhỏisuy luận.

Không mởnative290 haypromptv3/vòngcontextnữa. Bước code tiếp được đề xuất: conditionalBrefs schema+hostparity giữ5fields/nojudge, testdecoderthật riêng; chốtcontrols/source-scope trướcpromotion. **Chưa triển khai alignment trong audit này, chưa có lệnh inference mới.** Codex0newcalls/0productionedits, giữmọisnapshot/result/hash. G3cóevidence; G4positiveacceptancechưađủ, G5chưa. P1 và continuation AG_RUN đánh dấucomplete.

## Hiện hành — 26/11/2026, P1 dừng duplicate-only; continuation 27 đã prepare

Parent P1 đã nhận10calls: **9success/1invalid**, Q19_059569 lặp cùng `b_refs` hai lần; receipt/JSON/schema hợp lệ. Giữ nguyên toàn bộ raw/status/seals/cost49.951input/2.402output/259.782,79ms; không retry10. Đã thêm host policy `stable_role_ref_dedup_v1`: schema gốc phải hợp lệ trước, chỉ bỏ ref giống hệt trong cùng role, giữ thứ tự/label/reason/raw và audit; không salvage JSON/ref/receipt sai. Old invalid được dẫn xuất offline riêng, không relabel success/semantic.

**38/38 local PASS**, independent review không còn blocker. [Report/validation](pipeline_v2/reviews/cm4_citation_p1_recovery_20261126/REPORT.md), [lệnh AG hiện hành](pipeline_v2/reviews/cm4_citation_p1_recovery_20261126/AG_RUN.md). Namespace `cache/cm4-citation-p1-continue-dedup-20261126` chỉ27unadmittedjobs, 0newcalls;108requestfiles bằng bytes parent,181parentfilespin; remaininginput129.529. Giữ source/prompt/schema/model/caps/nativebinding. Parent chỉ inspect archived, không run bằng code mới. Root continuation binding true; nested parent binding false expected.

AG chạy27mới, không gửi lại10 hoặc tạo hai continuation cùng parent. Analysis mới hợp9strict+1offlineformatrecovered+27new, giữ cost parent một lần và tách future normalizations. Native290pairs held; sửa host định dạng không chứng minh semantic/F1. Codex0newcalls, khôngdeploy/commit/push. Các checkpoint cũ bên dưới giữ lịch sử.

## Cập nhật — 26/11/2026, P1 smoke 4 PASS, tiếp tục cùng cohort

AG đã chạy4/37 P1, cả4success/received/stop, không unknown/admission pending, usage20.215input/1.054output/98.353,15ms providerlatency. [Smoke audit](pipeline_v2/reviews/cm4_citation_p1_20261126/SMOKE4.md), [snapshot](pipeline_v2/reviews/cm4_citation_p1_20261126/smoke4_validation.json). AG tiếp tục33calls theo frozenplan đã giao; không cầnxinconfirm lại cùngscope, không prepare/sửaprompt/cap. Codex chỉ đọc/audit0calls, native290pairs vẫnheld.

Q01 còn reason thiếu cầu nối A→B; Q04 mới có A reporter+para39 khớp B[39] tríchLemieux, không bác chỉ vì BquoteC. Chưaadjudicate positive haysemantic/F1. 4reason240chars không phải JSONtruncated/finishlength; ghi giới hạnreasonaudit, giữ arm hiện hành.

## Hiện hành — 26/11/2026, P1 evidence đã prepare, chưa inference

Đã triển khai [P1 theo policy thống nhất](pipeline_v2/docs/plan/CM4_CITATION_P1_EVIDENCE_20261126.md) trong package mới `experiments/cm4_citation_p1/`. Giữ prompt v2, schema shape năm fields, model/caps và toàn bộ old excerpts/refs; thêm context ±1.200 byte theo role và literal A citation pointers, không bare A headings/supra inference/gold targeting. Không sửa runtime native/evidence manager/host guard/P0 package.

**29/29 local PASS**; review độc lập không còn blocker host/protocol. [Report](pipeline_v2/reviews/cm4_citation_p1_20261126/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_p1_20261126/local_validation.json), [lệnh AG hiện hành](pipeline_v2/reviews/cm4_citation_p1_20261126/AG_RUN.md). Namespace `cache/cm4-citation-p1-context-20261126`: 37 new jobs, 0 admission/result/provider call, 222 new rows; exact input3.342–6.680/tổng179.480 (+85.123 soP0v2), output mẫu178–371/cap1.024. 10 pointers; Q39_008851 thiếu B[7] được log. Pin781 reference files/24 raw sources, old namespaces+native code/prepared binding giữ nguyên.

AG kiểm pin rồi smoke4 và phần còn lại nếu protocol hợp lệ. Giữ native290pairs chưa chạy; P1 offline không chứng minh runtime tự đọc/bind đúng source. `missing_native_required_B_refs` báo riêng, bound/readiness not_assessed; không nới validator. Không gọi model/deploy/commit/push bởi Codex, chưa semantic/F1 mới. Các checkpoint trước giữ theo lịch sử.

## Hiện hành — 26/11/2026, P0 v2 complete; native giữ, đề xuất P1 evidence

AG complete **37/37 v2 success**, 16cites_B/8cites_other/13unresolved, 94.357 input/6.348 output token, provider latency494.541,39ms. Tổng111calls/252.583input/20.989output, chưa native290pairs. [Audit nguồn/hash/offsets và quyết định bước tiếp](pipeline_v2/reviews/cm4_citation_v2_results_20261126/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_v2_results_20261126/validation.json).

Q58 vẫn5/5 binarynot_select (1other/4unresolved), không gọi đây là tụtprecision/recall; Q19reporter-match không đượcBexcerpt hỗ trợ nhưng chưa chứng minh reporterB thực khác. Haiotheremptyidentityrefs không đạt nativeprecondition; không nới validator. Model vẫn suy luận thiếu cầu nối A→B ở nhiều quotechains. 32ca chưaadjudicatedbinary; chưa positiveacceptance/F1.

Không sửa promptv3 hay runtime trong lần audit này. Đề xuất P1 đóng băng chính sách bổ sung Acontext/Battribution/citedparagraph từ nguồn gốc, giữ promptv2 để đo evidence riêng, áp dụng toàn37ca. Không dùng Aownparagraphnumber làm Bcitationpointer; không hứa phục hồi supra đãredacted. Chưa triển khai/prepareP1, chưa có lệnhinference mới; Codex0newcalls. Các artifacts/kết quả cũ giữ nguyên; hướng dẫn P0v2 được đánh dấu đãcomplete.

## Hiện hành — 26/11/2026, P0 v1 complete; chuẩn bị citation_v2, giữ native

AG chạy **74/74 P0 v1 success**: 158.226 input / 14.641 output token, provider latency 1.464.312,23 ms. Native chưa chạy. Audit độc lập xác nhận factual/attribution errors, không suy 24 vs 10 positives thành false-positive metric: chỉ 5 Q58 có binary negative (đều PASS), 32 ca khác giữ null; chưa có adjudicated positives. Giữ nguyên results/seals v1. [Report/audit](pipeline_v2/reviews/cm4_citation_v2_20261126/REPORT.md).

Thêm **prompt-only citation_v2 trong P0**, positive cần evidence A→B itself, giữ cả trường hợp thiếu metadata/B quote C; không thêm fields/judge/phase. Native runtime/contract/evidence/host không đổi. **15/15 local PASS**, independent review không còn confirmed blocker. Namespace mới `cache/cm4-citation-p0-v2-20261126`: 37 new calls, 0 admission/result/provider calls; reuse 74 comparators đã complete, pin 557 reference files. Schema và toàn bộ payload ngoài prompt/version khớp 37/37; exact input 1.996–3.271 token. [Validation](pipeline_v2/reviews/cm4_citation_v2_20261126/preflight_validation.json), [lệnh AG mới](pipeline_v2/reviews/cm4_citation_v2_20261126/AG_RUN.md).

AG chạy P0 v2 trước, chưa mở native 290 pairs hay promote prompt mới. Archive inspect chỉ đọc hỗ trợ `--allow-code-drift`; run vẫn bác drift trước cả lock. Không gọi model/deploy/commit/push bởi Codex trong lần sửa; chưa semantic/F1 của v2. Các checkpoint dưới giữ theo thời điểm cũ.

## Cập nhật — 26/11/2026, sửa blocker loader P0 do AG phát hiện

Runner P0 đã bỏ `modal.Function.from_id`, resolve instance `Qwen` qua `modal.Cls.from_name`, hydrate/kiểm method ID theo plan trước spawn. **9/9 test P0 PASS**, thêm 3 ca qua `transport=None` với real transport/SDK stub, sai pin và lookup failure/no-resend. Không đổi CM4/evidence/host/prompt/schema. [Report](pipeline_v2/reviews/cm4_citation_probe_loader_20261126/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_probe_loader_20261126/preflight_validation.json), [AG lệnh hiện hành](pipeline_v2/reviews/cm4_citation_contract_20261126/AG_RUN.md).

P0 mới `cache/cm4-citation-p0-loaderfix-20261126`: 74 job giữ đúng payload/schema/spec/thứ tự, 0 admission/result/provider calls. Namespace cũ giữ nguyên hash nhưng code binding cũ không resume. Native preflight vẫn load PASS, không cần prepare lại vì chỉ runner P0 đổi. AG đã báo deployment pin khớp; Codex chưa lookup lại qua mạng/inference/deploy. Chạy smoke 4 calls ở namespace mới trước; chưa semantic/F1 mới. Các kết quả 145 tests bên dưới là checkpoint trước khi AG tìm ra nhánh loader bị bỏ sót.

## Hiện hành — 26/11/2026, final theo quan hệ viện dẫn citation_v1

Đã triển khai [kế hoạch citation reconstruction](pipeline_v2/docs/plan/CM4_CITATION_RECONSTRUCTION_TASK1_20261126.md): giữ phases/lượt khóa packet hiện có, final chỉ `cites_B / cites_other / unresolved` + refs + một reason. Host khóa source hypothesis từ A spans/hash và kiểm provenance; model quyết định semantic. Prediction chỉ hợp unique B có cạnh `cites_B`, không relevance assessment/selector cũ hoặc host auto-select. Giữ pending/unresolved riêng; thiếu metadata không tự bác, B trích C không tự loại. Không thêm judge/call bắt buộc.

**145/145 local PASS**, gồm 4 native integration citation; legacy replay read-only 3.451 event/832 guard outcomes giữ state/usage/prediction/queries. [Report và giới hạn](pipeline_v2/reviews/cm4_citation_contract_20261126/REPORT.md), [validation](pipeline_v2/reviews/cm4_citation_contract_20261126/validation.json), [lệnh AG](pipeline_v2/reviews/cm4_citation_contract_20261126/AG_RUN.md). Tester độc lập chưa hoàn tất do usage limit; Main chốt code/checks, không coi independent review cuối PASS.

P0 local `cache/cm4-citation-p0-preflight-20261126`: 37 historical decisions × 2 arm, 74 initial submissions đã prepare, 0 provider calls; probe không publish canonical edge/không cấp gold vào payload. Native `cache/cm4-citation-review-021095-preflight-20261126`: 58 permit/290 pairs/166 B/472 passages, input đầu 1.976 token, 0 requests. AG kiểm deployment pin rồi smoke/schema/token/semantic trước native/multi-query. Chưa inference/deploy/F1/commit/push. Code binding đổi: namespace mới nếu binding khác, không resume seal lịch sử. CLI survey-first/replay mới mặc định citation_v1; shared caller khác giữ legacy, không trộn contract trong run.

## Hiện hành — 26/11/2026, giữ evidence và fit packet CM4

Đã triển khai đúng ba phần: bounded role refs thay last3 support refs, receipt-based readiness trước khóa/direct negative, interval dedup giữ original lineage và fit đúng rendered request. Frozen context không raw rows; actual unfit quay draft bằng admission transition replay được, không âm thầm bỏ selected evidence. **82/82 local PASS** trên code binding cuối; integration native select/not_select/union/permit/resume/unknown-no-resend giữ đúng. [Report](pipeline_v2/reviews/cm4_evidence_packet_20261126/REPORT.md), [validation](pipeline_v2/reviews/cm4_evidence_packet_20261126/validation.json), [kế hoạch](pipeline_v2/docs/plan/CM4_EVIDENCE_PACKET_RETENTION_READINESS_FIT_20261126.md).

Pinned tokenizer benchmark cùng raw evidence tăng33–44 input tokens, gate<=128 và median/p95 overhead đạt trên samples; early p95 first-pass fail và confirmation40 mẫu có đủ trong report. Final prepare một exact count, không sáu frozen probes. Receipt coverage833/833 khớp independent union. Không inference/deploy/semantic/F1/commit/push. Không đổi model/retrieval/top-k/prefix900/attribution±1200. Code binding đổi: prepare namespace mới cho run model tiếp; không resume namespace seal cũ.

## Hiện hành — 26/11/2026, sửa tốc độ progress_guard

Đã đo riêng collection/state copy, tính progress, dựng query/conclusion và trace serialize/write. Guard run thật cộng **2 giờ 58 phút 39 giây / 832 lượt**; bottleneck là getter `state.catalog` deepcopy toàn catalog trong loop (giữa 1.423 lần, cuối 2.589 lần). Host mới bind collection một lần, tích lũy coverage từ durable events/received receipts, trace delta query + counters và snapshot ở startup/resume/mỗi 64 guard/cuối run. Giữ seq/prefix hash/request/action/source refs để truy ngược.

Replay read-only **3.451 event**: cache parity mọi event, **832/832 outcome** khớp trace thật, final state/usage/prediction 14 B và search_queries giữ nguyên. Chính `_prime_guard` khớp 832 native + 2 bootstrap boundary, không đếm thêm imports của prepare kế tiếp; đã sửa legacy resume bỏ auto-view. Benchmark cùng snapshot đầu/giữa/cuối (seq345/1725/3447) median **252,87 → 29,62 ms; 10.218,85 → 46,36 ms; 27.425,48 → 59,31 ms**. Đây là guard offline, không hứa tốc độ end-to-end; cache maintenance/rebuild/checkpoint đo riêng.

**54/54 PASS** (50 unit/regression + 4 integration scripted local trên code cuối). [Report và evidence](pipeline_v2/reviews/cm4_progress_guard_20261126/REPORT.md). Không inference/deploy/commit/push. Code binding đổi: prepare namespace mới trước lần chạy model tiếp, không sửa/resume namespace lịch sử đã seal. Worker API không đổi.


## Hiện hành — 25/11/2026, AG review dual bằng pha CM4 sẵn có

Nghiệm thu local **28/28 ca đạt** (24 native regression + 4 integration; hai fixture kỳ vọng terminal state sai đã sửa và rerun riêng PASS, production không đổi). Native select/not_select, union selected, next permit, idempotent/crash resume và unknown-no-resend/evaluator đã kiểm. [Validation](pipeline_v2/reviews/cm4_dual_review_replay_20261125/validation.json). Namespace final còn0providerrequests, code/sourcebinding cuối PASS; AG có thể thực hiện lệnh sau metadata pin check.

Đã bổ sung package adapter `pipeline_v2/experiments/cm4_review_replay/`, không sửa CM4 production: đưa kết quả dual đã freeze vào **native Engine/passage_review/identity/conclude_candidate**. Người dùng xác nhận **model chốt select/not_select; final là hợp tất cả B được select, khử trùng**, reranker chỉ cấp ứng viên. Giữ top5cases/permit:58permit/290pairs/166B/472passages; không rerun survey/search/embedding/reranker, chỉ controller review do AG gọi. Importhostprovenance riêng không giả modelreceipt/delivery/assessment. Host tự cấp permit kế sau queryconcluded; nativepending/partial giữ nguyên.

Prepare thật namespace **`cache/cm4-dual-review-replay-021095-final-20261125`**:1.752tokens, source/code/plan/frozenrequest PASS,0providerrequests,0deliveredrefs,0assessments. Controllerpin `fu-sCh7xIUzGXV26SRHi0gRBi` phải metadata-check trên profile hiện hành trước run. [Lệnh AG](pipeline_v2/reviews/cm4_dual_review_replay_20261125/AG_RUN.md), [report/validation](pipeline_v2/reviews/cm4_dual_review_replay_20261125/REPORT.md), [kế hoạch](pipeline_v2/docs/plan/CM4_DUAL_REVIEW_REPLAY_20261125.md). Namespace `cm4-review-replay-impl-*` là intermediate/scriptedfixture; không dùng AG. Chưa inference/deploy hoặc newsemantic/F1. Các checkpoint dưới là lịch sử thử nghiệm trước modelreview.

## Kết quả mới — 25/11/2026, offline MAX so với need-RRF

AG đã hoàn tất no-review v3 đủ 58/58 single+dual và freeze/score thật; artifact đã được Codex kiểm khớp. Bản hợp top5/permit có single194 án/2gold, dual166 án/4gold. Theo yêu cầu tiếp, Codex thử offline **global MAX** và **RRF thứ hạng case trong 57 nhóm need** (`k=60`), dùng mọi scored passage, K5/10/20. Gold hits tương ứng: single MAX **0/0/0**, single RRF **1/1/1**, dual MAX **1/1/1**, dual RRF **1/1/1**. RRF đưa `011064.txt` lên hạng2single/hạng1dual nhưng không thêm gold trong top20 dual; top5 MAX dual nhạy tie (0–1 gold).

[Report/phép tính](pipeline_v2/reviews/cm4_no_review_aggregation_20261125/REPORT.md), [protocol](pipeline_v2/reviews/cm4_no_review_aggregation_20261125/PROTOCOL.md), [metrics](pipeline_v2/reviews/cm4_no_review_aggregation_20261125/run-final/metrics.json), [raw FP audit](pipeline_v2/reviews/cm4_no_review_aggregation_20261125/false_positive_audit.json). **11/11 kiểm offline PASS**, có tính lại độc lập mọi thứ hạng/điểm từ checkpoint; 4 FP audit entries/3 B giữ raw hashes/spans, thấy same-rule/nested quotation khác identity. **0 provider calls mới**, không sửa production/namespace/receipt/params sau khi xem kết quả. Original freeze giữ nguyên. Gold đã lộ: discovery diagnostic một án, không phải holdout hoặc policy đã chứng minh tốt nhất. Intermediate run-v1 bị guard chặn do script hash đổi, run-final đã seal theo script cuối.

## Hiện hành — 25/11/2026, no-review v3 dùng reason + nguyên văn

Nghiệm thu code cuối: **33/33 local PASS** (25 package + 8 regression), reviewer độc lập không thấy blocker. [Validation](pipeline_v2/reviews/cm4_no_review_20261125/validation_reason_dual.json) có logs và preflight; chưa inference/deploy/new gold metrics.

Người dùng đã làm rõ: **single = `decision.reason` model viết sẵn trong survey; dual = reason đó + `permit.query_text` nguyên văn A/citation đã khóa**. Không sinh query mới, không controller generation, không survey mới hoặc review B. Cả hai giữ raw query để rerank, pool50, max passage score → top5 án/permit → hợp ID. Tất cả 58 reason khớp requested_args.reason và khác query raw; 55 reason + 57 raw = 112 text duy nhất. Đây là ablation reason-only vs reason+verbatim, không phải source-only baseline CM4 cũ.

Namespace mới **`cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125`**, reranker `fu-iyM7JdEhLXeZ7H2d7LqDN9` theo metadata AG cung cấp: prepare/load binding PASS58, cả reason/raw fit embedding, 0 provider calls; constructor controller bị cấm trong kiểm prepare thật và không bị gọi. Không resume namespace v1/v2 (kể cả `*-verbatim-*`). [Report v3](pipeline_v2/reviews/cm4_no_review_20261125/REASON_DUAL_REPORT.md), [AG chạy mới toàn58](pipeline_v2/reviews/cm4_no_review_20261125/AG_RUN.md), [preflight](pipeline_v2/reviews/cm4_no_review_20261125/preflight_reason_dual.json). Codex chỉ local; inference embedding/reranker do AG/người dùng chạy. Các checkpoint bên dưới là lịch sử.

## Đính chính mới — 25/11/2026, reranker trên aitestvip1

AG metadata lookup xác minh reranker hiện hành `fu-iyM7JdEhLXeZ7H2d7LqDN9`; ID `fu-S8RKhdaJennebaBP7lTrH2` trong namespace no-review `*-final-20261125` thuộc tài khoản cũ. **Không run namespace đó** dù local binding PASS. Codex đã prepare mới `cache/cm4-no-review-021095-aitestvip1-20261125`: 58 permit, cùng survey bytes, load_prepared PASS, 0 provider calls; namespace cũ giữ nguyên cả ba hash. Không đổi code; ID mới dựa trên metadata AG cung cấp. [Evidence](pipeline_v2/reviews/cm4_no_review_20261125/rebind_aitestvip1.json), [lệnh AG đã sửa](pipeline_v2/reviews/cm4_no_review_20261125/AG_RUN.md): hydrate ID theo profile thay vì chép từ plan cũ; chạy một permit rồi tiếp tục đủ 58 nếu single/dual thành công. Codex vẫn không inference/deploy.

## Thử nghiệm riêng — 25/11/2026, single/dual không review B

Người dùng chọn **điểm reranker làm điểm cuối**, tái sử dụng survey đầu tiên của `021095.txt` (closure seq557/T142, 58 permit), dual = query nguyên văn + câu diễn giải do controller tạo. Package mới `pipeline_v2/experiments/cm4_no_review/` giữ CM4 production; cùng query nguyên văn để rerank cả hai đường, pool50, max passage score mỗi án, tối đa 5 án/permit rồi hợp ID. Không có review/identity B hoặc assessment supported. [Thiết kế](pipeline_v2/docs/plan/CM4_NO_REVIEW_AB_20261125.md), [báo cáo](pipeline_v2/reviews/cm4_no_review_20261125/REPORT.md), [lệnh AG](pipeline_v2/reviews/cm4_no_review_20261125/AG_RUN.md).

**30/30 local PASS** (22 test mới + 8 regression), có provider fixture toàn luồng/resume và review read-only độc lập. Final prepare `cache/cm4-no-review-021095-final-20261125` có 58 permit, plan/source/code/tokenizer/frozen-request verified, **0 provider calls**; giữ chi phí survey lịch sử 142 request, 794.926 input/27.818 output token. Intermediate `*-preflight-*` bị code drift, không dùng để run. Admission chưa có result dừng rõ, không tự resend. Codex không inference/deploy; AG dùng lệnh mới, không resume hay sửa run survey cũ. Chưa prediction/F1 mới, chưa commit/push. Lỗi semantic survey cũ giữ nguyên để hai đường có cùng đầu vào.

## Checkpoint hiện hành — 25/11/2026, giảm metadata survey và giữ vùng đọc

Sau AG pilot `cache/cm4-host-fixes-pilot-20261125-002954` (129 request/950.777 input token, dừng context_unfit trước T130, chưa retrieval), đã triển khai [mục 20 của kế hoạch runtime](pipeline_v2/docs/plan/CM4_INCREMENTAL_RUNTIME_SNAPSHOT.md#20-giới-hạn-metadata-survey-và-giữ-ngân-sách-cho-nguyên-văn--25112026). [Báo cáo/binding/lệnh](pipeline_v2/reviews/cm4_survey_budget_20261125/REPORT.md): canonical history/validation đầy đủ ở host, model view clip settled vào current/support windows + summary, preview gọn và detail/member pages theo yêu cầu, enum lookup giữ exact eligibility, fitter không co budget-created fragment tới từng codepoint. Bound version chỉ bật với `model_controlled_v1 + compact_catalog_v1`; full/default giữ path cũ.

**412/412 test PASS** (320 CM4 + 92 shared/evaluator), differential 10 baseline stage theo normalization H3/H4 đã khai báo. Context seed thật trước T130 cấp **307 byte `[39913,40220)` ở 6.188 token**, assessed 39.647 byte giữ nguyên; đây là fixture Engine/source/tokenizer thật, không full historical ledger replay/model continuation. Metadata-only JSON packet T129 19.861 → 15.467 byte (~22,1%), không phải token/end-to-end saving.

Preflight thật `cache/cm4-survey-budget-final-20261125`: **4.635 token**, `[0,927)`, frozen body/schema/count và code/source binding verified, 0 provider calls. Ban đầu DLL/Git bị Application Control chặn; về sau chạy lại bình thường, không thay dependency/bypass. Code vẫn chưa commit/push. Codex không inference/deploy; AG dùng namespace mới/binding hiện tại, không resume run/preflight cũ. Worker API không đổi nên không cần deploy lại. Chưa có live speedup/noninferiority/F1 sau thay đổi này.

## Checkpoint hiện hành — 25/11/2026, hoàn tất local H1–H5 của audit host

Đã thực hiện [kế hoạch 5.7](pipeline_v2/docs/plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#57-kế-hoạch-sửa-năm-lỗi-host-phát-hiện-qua-audit--24112026) theo yêu cầu “sửa đi”. [Báo cáo/binding/acceptance mới](pipeline_v2/reviews/cm4_host_stall_fixes_20261124/REPORT.md) ghi trước–sau; audit lỗi cũ giữ nguyên. **396/396 test PASS** (304 CM4 + 92 shared/evaluator), 23 regression/acceptance H1–H5 được Main chạy lại trên code cuối. Agent triển khai/test độc lập đã chạy ca của họ; hết quota lúc chốt nên Main hoàn tất nghiệm thu, không đổi model thay thế.

H1 reconcile context placeholder theo union accepted primary spans với lineage đúng parent/ref/revision/request generation; không dùng supports/deferred/delivery để giải quyết semantic need. H2 durable repair v2 tách khỏi warn: batch lỗi lặp chuyển single fallback, lỗi không fallback dừng rõ và giữ validated selection; không gửi lại unknown. H3 reread attribution B khi thiếu current context, giữ purpose cursor qua identity/restart, revisit không tăng new coverage. H4 valid quote context giữ quote độc lập; failed quote lặp vào bounded repair. H5 root hiện hành không offer lại, host chặn no-op. Selector/repair/lineage metadata có encoding mới, source hash/offset/provenance và closure/consumed snapshots giữ nguyên.

Preflight cuối `cache/cm4-host-stall-fixes-final-20261125`: **4.930 token**, `021095.txt [0,927)`, source/code/frozen-body/schema/count verified, **0 provider calls**. Các preflight `*-20261124`/`*-v2-*` ở đợt H1–H5 là trung gian trước generation binding, không run với code hiện tại. Differential 10 stage chỉ normalize metadata H3/ref dẫn xuất và empty host-only H4 guard đã xác minh; delta +9 fixture token được tính từ admissions, không tuyên bố strict byte-parity. 225 file run/audit/review lịch sử hash khớp trước/sau.

Không inference/deploy/commit/push đợt này, chưa có quality/F1 hay tổng token/speedup sau H1–H5. Người dùng/AG chuẩn bị namespace mới để chạy; không resume STOP run hoặc namespaces binding cũ. Không cần deploy lại worker vì sửa host, API controller/reranker không đổi. Regression source-fit không còn tự ghi đè receipt repo; muốn xuất receipt dùng `CM4_ACCEPTANCE_REPORT_DIR` trỏ report mới.

## Checkpoint mới — 24/11/2026, need_more_context tạo việc đọc thật

AG pilot `cache/cm4-rendered-fit-pilot-20261124-191750` không còn raw rỗng nhưng mắc ở 54 byte `[1899,1953)`: T04–T150 có 147 request `need_more_context`, 848.652 input token; tổng 150 request/865.748 input, chưa retrieval. [Báo cáo/audit mới](pipeline_v2/reviews/cm4_context_request_20261124/REPORT.md) giữ hash artifact và chi phí đầy đủ; fragment bị cắt nên yêu cầu context của model là hợp lý.

Đã tách logical paragraph scope khỏi packet window, refill có tôn trọng skip, đăng ký context request unresolved riêng và đọc thêm trước/sau tại admission. Không yêu cầu quote cho request không selector; có selector thì giữ anchor. Chặn lặp theo target + actual A evidence, không theo reason/revision; batch/neighbor/context mới được phép. Không auto fulfill sau closure; skip/hidden/no-work menu giữ đúng quyền model. Sửa ở engine/source_gate/survey_policy và một host-only field trong model_view. Không đổi model/chunk retrieval/reranker/output cap/deployment/global loop guard.

Bản cuối **373/373 test PASS**, review độc lập 14 ca cuối PASS, differential baseline 10 stage đạt. Replay local ba quyết định model đã ghi trên byte/tokenizer thật → T04 nhận **652 byte `[1899,2551)`** ở 6.585 token; fault-inject fragment cũ + request T04 → cùng vùng ở 6.720 token, giữ 1.897 assessed bytes. Đây là scripted replay với fixture tools, không model/gold/full ledger replay. Preflight `cache/cm4-context-request-final-20261124` **4.931 token**, binding/source/frozen-count verified, 0 provider calls. Namespace cũ không resume; AG prepare mới, kiểm progression trước khi để chạy dài. Chưa có inference sau sửa, quality/F1 hay push; không cần deploy lại worker cho sửa host này.

## Checkpoint mới — 24/11/2026, sửa đọc A rỗng sau pilot

AG đã chạy `cache/cm4-model-survey-pilot-20261124-165720`, STOP sau T25: T03–T25 có 23 request `excerpts=[]`, 85.776 input token; chưa chuyển retrieval. Đã xác minh artifact read-only, không quy lỗi host thành chất lượng suy luận. [Báo cáo/audit mới](pipeline_v2/reviews/cm4_survey_read_fit_20261124/REPORT.md) ghi root cause và giới hạn.

Working tree sửa fitter source-bound dùng chung cho explicit/skip target/auto/current span khi catalog tăng. Giữ requested/offered/pending và UTF-8; không fit raw tối thiểu thì trả unfit trước admission. Subset ref tra excerpt đang dựng; tail có ref riêng để đọc trước assessment. Fitter full-counter trung gian chỉ cấp 256 byte rồi 6 byte nên **chưa đạt**. Bản cuối riêng model-controlled dùng `model_survey_rendered_fit_v1`, fit bằng exact frozen renderer; bind policy trong fingerprint/config/payload. Full-coverage giữ `legacy_evidence_plan_v1` và baseline differential 10 stage đạt.

Trigger context sau T02 + nguồn/tokenizer thật cấp đủ **1.024 byte `[1302,2326)` ở 6.455/8.500 token**, preview/admission/restart và gate nguyên vẹn. Đây là scripted context seed với map fixture, không full ledger replay hay xác minh ngữ nghĩa. Bản cuối **267 CM4 + 92 shared/evaluator = 359/359 PASS**. Preflight cuối `cache/cm4-survey-rendered-fit-final-20261124` **4.919 token**, binding/source/frozen-count khớp, 0 provider calls. Các namespace `cm4-survey-read-fit*` trước đó là bản trung gian không khớp binding cuối. Không resume run STOP; AG prepare namespace mới. Không cần deploy lại worker cho sửa host; Codex không inference/deploy, code vẫn chưa commit/push.

## Checkpoint hiện hành — 24/11/2026, model chốt khảo sát opt-in

Đã bổ sung review và triển khai [mục 5.6 source survey](pipeline_v2/docs/plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#checkpoint-triển-khai-local-24112026), trên HEAD nền `9f75d5a`. Xem [báo cáo cuối](pipeline_v2/reviews/cm4_model_controlled_survey_20261124/REPORT.md) và receipts: **349/349 test PASS**, differential default baseline 10 stage đạt; code/source/frozen-count verified trên ba preflight, **0 provider calls**. Working tree chưa commit/push đợt này.

Prepare thêm `--survey-completion-policy model_controlled_v1` cùng `--survey-first` và reranker để bật chốt sớm. Mặc định `full_coverage` giữ khảo sát đầy đủ. Có map/hidden/needs, skip-before/read/reopen, ghim root gom qua trang, explicit closure/resume và fork decision revision; consumed query/member snapshots giữ nguyên. Partial A/unresolved không bị đổi thành full hoặc làm mất prediction. Prompt full/phase và evaluator đã đồng bộ; runtime generic context replay đủ dùng.

Preflight mới compact/phase **4.879 token** và full/full **7.982** cùng `021095.txt [0,927)`; baseline compact/phase **3.443** với `[0,929)`. Browser/catalog mới có overhead; chưa có tổng usage, speedup live, recall/F1 hay noninferiority. Namespace `cache/cm4-model-survey-{compact,full,baseline}-v2-final-20261124` khớp binding cuối; bản không có `v2` là trung gian, không resume. Người dùng/AG chạy inference/deploy; Codex chỉ local/preflight. Các checkpoint cũ bên dưới giữ nguyên theo mốc lịch sử.

## Checkpoint hiện hành — 24/11/2026, incremental runtime và input profiles

Working tree đã triển khai [kế hoạch runtime/snapshot](pipeline_v2/docs/plan/CM4_INCREMENTAL_RUNTIME_SNAPSHOT.md#19-checkpoint-triển-khai-local--24112026). Đọc [báo cáo local](pipeline_v2/reviews/cm4_incremental_runtime_20261124/REPORT.md) trước các mốc 23/11 phía dưới: suffix runtime/index, compile frame và profile catalog/instructions/paging đã có code. Prompt/navigation mới là opt-in, full/full/manual giữ mặc định. Bản cuối **313 test PASS**; preflight án gốc **3.443 token, 0 inference**. Có exact baseline differential và local projection/token measurements, chưa có live speedup hoặc xác minh chất lượng model. Chuẩn bị namespace mới vì code binding thay đổi; người dùng/AG chạy inference/deploy, Codex chưa gọi provider. Các mô tả “đề xuất/chưa triển khai” trong phần lịch sử được giữ nguyên, xem checkpoint ngày 24/11 trong kế hoạch để biết phạm vi đã làm.

## Bàn giao đầy đủ sau pull — 23/11/2026

Đọc [checkpoint chi tiết 23/11 trong file bàn giao cũ](pipeline_v2/docs/RETRIEVAL_HANDOFF_20261114.md#checkpoint-bàn-giao-đầy-đủ--23112026-thay-đổi-kể-từ-lần-pull-gần-nhất) trước các mốc lịch sử. Phạm vi từ lần pull `dce7163` ngày 20/11 lúc 20:00:43 +07:00; checkpoint ghi thay đổi theo từng khâu/file, pilot và lỗi đã gặp, kiểm local, artifact không chuyển và cách tiếp quản.

Code hiện hành: engine `cm4-query-review-v31`, live `cm4-live-v3`, output cap 1.024; controller pin source `fu-EebPFmRFbonO5T97FTMSH4`. Profile source-bound chạy một truy vấn nguyên văn đã khóa; `--survey-first` khảo sát A trước và tự cấp vùng nguồn kế tiếp khi xác định được. Đọc mốc kiểm đóng gói trong file bàn giao; prepare namespace mới, người dùng/AG chạy inference/deploy. Các mô tả v30/v2/output 512 phía dưới là lịch sử.


## CM4 — 23/11/2026, khảo sát hết A trước khi tìm

Profile thử dùng `--survey-first` cùng `--reranker-function-id` khi prepare namespace mới. Có thể thêm `--profile-timing` để ghi từng khâu, số lần gọi, p50/p95 và lượt chậm nhất. Giữ các cờ của prepare khi chuyển sang run bằng cách dùng đúng namespace; lệnh run chỉ cần `--run-dir`.

Model khảo sát A trước, gửi tối đa ba quyết định mỗi lượt. Host gom các mục có cùng ref citation đã khóa hoặc theo liên kết được model xác nhận. Lượt chốt B nhận nhãn định danh, host ghi kết quả và tự quay về trang ứng viên. Chốt trực tiếp bằng citation chỉ áp dụng khi hai ref cho thấy cùng định danh và chỉ có một B. Quét corpus hiện tại không thấy header đạt quy tắc hẹp. Duy trì trần 1.024; 1.536 là tùy chọn thí nghiệm sau khi có số đo. Xem [kế hoạch](pipeline_v2/docs/plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md) và [tiến độ](pipeline_v2/docs/PROGRESS.md). AG thực hiện pilot live.

## CM4 — 22/11/2026, khóa nguyên văn A và kiểm định danh B

Profile bật reranker dùng permit chỉ chứa quyền chạy truy vấn từ span A đã duyệt. Model chọn ref hoặc trích nguyên văn, có thể gắn ngữ cảnh theo vai trò và quay lại sửa permit trước khi chạy. Host dùng mệnh đề và citation được chọn để dựng một truy vấn nguồn. Phần A chưa xét vẫn có đường mở lại. Trước `select`, model yêu cầu `request_identity_check` với ref A, ref tự định danh B và ref quy tắc trong B. Lượt tiếp theo chỉ chốt định danh. Kết luận âm có thể chốt trực tiếp trong lúc review. Quyết định hợp lệ vẫn chốt một lần theo lượt tìm và B.

Xem [kế hoạch và ca kiểm](pipeline_v2/docs/plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md) và [PROGRESS](pipeline_v2/docs/PROGRESS.md). Chuẩn bị namespace mới để chạy pilot. Đo recall của truy vấn nguyên văn so với baseline diễn giải và kiểm ca dương định danh bằng nguồn thật trước khi nghiệm thu ngữ nghĩa.

## Chỉ đạo hiện hành — 21/11/2026, một kết luận duy nhất cho B

Nhánh dual-query/rerank dùng `conclude_candidate` đúng một lần cho mỗi `(search_query_id, B)`. Mặc định không chọn nhưng `pending`, không phải phiếu phủ định. Model chốt `select` khi đủ căn cứ hoặc chốt `not_select` khi kết thúc xem xét mà không đủ/không đúng nguồn. Đã chốt thì không sửa hoặc thu hồi, kể cả mở lại/resume; model vẫn được đọc tiếp, rời tạm và mở lại. Nhiều passage trong top 10 của cùng B là evidence cho một kết luận chung. Các ghi chú sửa phiếu ở checkpoint v2 bên dưới là lịch sử.

Tìm trong B phân biệt `new_content`, `already_read`, `no_hits` bằng source spans và receipt; `revisit_case_passage` mở lại kết quả cũ có chủ đích. `read_passage_attribution` chỉ mở ngữ cảnh trước/sau khoảng ±1.200 byte để model kiểm tra người nói/nguồn, không khẳng định host nhận diện đúng câu attribution. Đối chiếu [kế hoạch mục 8](pipeline_v2/docs/plan/CM4_DUAL_QUERY_RRF_RERANK.md) và kiểm local ở [PROGRESS](pipeline_v2/docs/PROGRESS.md). Không tự inference/deploy; chuẩn bị namespace mới trước pilot AG, không resume artifacts v2 với binding mới.

## Chỉ đạo mới — 21/11/2026, nhóm passage top 10 và quyền đọc của model

Nhánh dual-query/reranker thử nghiệm được đổi sang mở trực tiếp án B từ thẻ kết quả, bỏ bước bắt buộc survey toàn bộ/gán priority. Chỉ nhóm các passage thuộc top 10 hit đã giữ, không mở rộng từ pool rerank. Khi mở B, giao các vùng cùng án theo thứ tự nguồn trong ngân sách; model chọn đọc tiếp, đánh giá hoặc `return_to_candidates` và có thể mở lại B. Không tự rời B khi có một phiếu `select`. Giữ riêng tiến độ chưa đọc/chưa đánh giá và kết luận partial khi còn ứng viên chưa giải quyết.

Đối chiếu [PROGRESS](pipeline_v2/docs/PROGRESS.md) và [kế hoạch dual-query](pipeline_v2/docs/plan/CM4_DUAL_QUERY_RRF_RERANK.md). Đợt này chỉ triển khai/kiểm local, không gọi inference hoặc deploy Modal. Pilot cũ `cache/cm4-dual-query-20261121-082213228` đã dừng ở T41 trong vòng lặp priority; không dùng receipts đó để tuyên bố nghiệm thu hành vi mới. Khi chạy lại phải `prepare` namespace mới vì code/prompt binding thay đổi. Nhánh không bật reranker vẫn giữ survey contract cũ.

## Điểm bàn giao hiện hành — Pilot CM4 v30 và hướng tiếp theo cho COLIEE Task 1

Mục tiêu là trả về tập án trong corpus mà án A tham chiếu. Dùng micro precision, recall và F1 để so kết quả, kèm số lượt, token và thời gian chạy. Bắt đầu bằng hai việc offline: xác minh danh tính B trước khi chọn và dùng lại phần khảo sát khi truy hồi trả cùng tập kết quả. Các mục bên dưới là lịch sử của những phiên bản trước. [Đề bài Task 1](https://coliee.org/COLIEE2026/tasks/task1) · [Cách tính điểm](https://coliee.org/COLIEE2026/evaluation)

### Code và bằng chứng cần đối chiếu

- Run nguồn `cache/cm4-query-review-v30-ag-20261120-105534942`, án A `021095.txt`, engine `cm4-query-review-v30`, commit nền `7c230e5`. Đối chiếu source đang dùng với `plan.json` và `plan.code_binding` nếu có run. Commit nền chỉ xác định điểm xuất phát vì run bind cả code trong working tree.
- Code chính ở `pipeline_v2/experiments/context_manager_v2/`. Xem `engine.py` và `query_review.py` cho trạng thái từng query, `tool_repair.py` cho lỗi refs, và `pipeline_v2/agent_harness/{selection,ledger}.py` cho điều kiện chọn án. Đọc [AGENTS.md](AGENTS.md) trước khi sửa.
- Nếu có run nguồn, đọc `semantic_review.md`, `semantic_steps.md`, `result.json`, `session/events.sqlite3`, manifests và retrieval diagnostics trong namespace đó. Đọc ledger lịch sử ở chế độ chỉ đọc. Nếu máy kia chỉ có repo, dùng các fixture và suite hiện có để tái hiện các lỗi mô tả bên dưới, rồi bổ sung regression đúng ca sửa. Ghi rõ phần nào kiểm bằng fixture và phần nào kiểm được với run thật. Chuyển cache và receipts cũ là tùy chọn.

### Những phần đã sửa và phạm vi kiểm

| Mốc | Thay đổi đã có | Bằng chứng và giới hạn |
|---|---|---|
| RT1 · Chẩn đoán retrieval | Ghi kết quả từng kênh case BM25, passage BM25 và dense passage ngoài payload. Liên kết query, need, operation, refs A và thứ hạng RRF/hits đã giao. Giữ riêng lỗi, unknown và trường hợp dense scan chạm cap. | Cached hybrid trên Qdrant và verifier provenance đã đạt, 0 inference mới. Dùng để tìm gold rơi ở kênh, fusion hay cutoff khi có evaluator. |
| RT2 · Đoạn A bị cắt | Cho phép tìm từ span raw đủ ý dù paragraph bị chia trang. Host giữ source hash, UTF-8 byte span và text hash. | 41 unit test và 9 kiểm tra từ corpus thật đạt. Đây là kiểm contract và nguồn. |
| RT3 · Điều hướng A và tokenizer | Bản đồ nhiều cấp có ref mở vùng con, byte span và preview literal. Vùng vừa ngân sách có thể mở nguyên văn. Vùng lớn dùng bản đồ và subdivision. Tokenizer và chat template được pin để đếm payload thật. | Xem các checkpoint RT3 và replay CM4. Profile RT3 lịch sử có output 384, khác launcher CM4 v30. |
| RT4/RT5 và nhánh thử nghiệm | CM4 nhận `issue` và `source_proposition`. Chỉ `issue` gửi retrieval, còn mệnh đề do model diễn đạt để truy vết. Output mỗi lượt lên 512. Repo có profile RT5 bounded với tối đa 5 embedding request. Pilot CM4 dùng nhánh `uncapped` bên dưới. | Phân biệt profile và scope nghiệm thu. Launcher CM4 live yêu cầu `experiment_mode=uncapped`. |
| M6 selector và đọc B | Host tổng hợp assessment theo ứng viên. Explicit passage lead mở đúng đoạn retrieval và đúng need. Hybrid hỗ trợ tới 50 án theo RRF trên các danh sách kênh đã có. | M6 selector bảo thủ có kiểm định danh header. CM4 live hiện bật `model_attribution` / `model_support`, vì vậy cần mốc xác minh B ở phần làm tiếp. |
| CM4 v24–v25 · Một query đang mở | Khóa query tới khi có conclusion. Survey đủ tập kết quả rồi mới mở raw B. Có priority, receipt-based coverage, kết luận partial và trạng thái dang dở tách riêng. Source gate cho mệnh đề chưa có citation và span partial đủ ý. Có `read_query_span` để ghép cửa sổ liên tục đã được giao. V25 bỏ alias gate và công cụ anchor/citation cũ khỏi catalog live. | V25 đạt 126 test local. Pilot thật dừng trước T5 vì map thừa ở results mode. |
| V26 · Map chỉ ở query mode | Bỏ dựng map A ngoài query mode. Đếm cap map trên payload đã compact, giữ mã định danh đầy đủ ở host. Map thực sự không vừa có lỗi terminal được ghi. | 129 test CM4 và 11 test navigation đạt. Replay trước T5 đạt. Pilot vượt T5 rồi AG STOP khi mới survey 10/50 và chưa mở raw B. |
| V27 · Focus và survey | Khi query còn mở, chặn thay đổi source gate ở schema và host. Giữ đường đọc A. Hiện `query_gate_paused`, trang đang xem và `next_unseen`. Loại lượt gán lại cùng priority. | 132 test đạt. Replay T08/T12/T44 đạt. Pilot đủ năm tập 50 thẻ, mở raw 3 án rồi AG STOP do lặp mệnh đề đã tìm. |
| V28 · Preview, đọc B và mệnh đề đã tìm | Thẻ survey có preview literal tối đa 320 ký tự, gắn span/hash. `read_next` dẫn về ứng viên ưu tiên chưa đọc. Trước khi kết luận phải đọc hoặc hạ ưu tiên có lý do. Query có hits và chưa có raw B chỉ được kết luận partial. Mệnh đề đã tìm bị loại khỏi lựa chọn tìm mới và có thể mở lại qua `revisit_source_need`. Prompt bổ sung giữ điều kiện pháp lý, phân biệt người nói, chiều A tham chiếu B và kiểm ngày khi đã xác minh. STOP sau admission và trước gửi được ghi là operator stop với `submission_attempted=false`. | 135 test đạt. Pilot 250 lượt mở raw 59 án B và dừng khi dựng payload lượt 251. |
| V29 · Vùng A không còn vừa | Khi full region vượt cap do feedback/catalog thay đổi, cấp payload điều hướng tới bản đồ cha hoặc subdivision. Lượt này chưa giao raw và chưa tăng coverage. | 136 test đạt. Dựng lại đúng boundary T250 cho payload 1.940 token với tokenizer thật, 0 request Modal mới. |
| V30 · Phân trang nhu cầu nguồn | `unresolved_source_needs` và enum `defer_source_need` chỉ xuất tối đa năm mục. `show_source_need_page` chuyển trang theo ref được cấp và giữ nguyên focus. Host giữ toàn bộ trạng thái và ẩn các thao tác gate khi query còn mở. | 137 test đạt. Với 96 mục giả lập, map giảm từ 9.550 xuống 5.198 token và fallback từ 9.419 xuống 2.065 token. Pilot v30 chưa đi qua nhánh phân trang này. |

Chi tiết implementation và evidence nằm ở [bàn giao retrieval RT1–RT5](pipeline_v2/docs/RETRIEVAL_HANDOFF_20261114.md), [luồng CM4](pipeline_v2/experiments/context_manager_v2/CM4.md) và [báo cáo v28–v30](pipeline_v2/reviews/cm4_survey_focus_fix_v1/PILOT_20261120.md). Lịch sử đã test local, pilot live và điểm Task 1 cần được báo riêng khi tiếp quản.

### Uncapped đã chạy như thế nào?

- **Ngân sách cộng dồn:** profile `uncapped` dùng `2**60` cho số request/action và input token cộng dồn của controller, cùng số request và input token cộng dồn của embedding. `max_total_tokens=null`, `max_retries=0`. Pilot không phát `--max-turns`, nên `max_turns=null`. Các giá trị cực lớn phục vụ thí nghiệm quan sát khả năng model đi được tới đâu.
- **Giới hạn từng lượt:** CM4 có 8.500 input và 512 output. Map có cap 2.400. Source deployment controller khai context 12.288. Launcher mặc định nâng `search_limit` lên 50 khi dùng settings mặc định. Nếu truyền `--settings` riêng thì đọc giá trị thật trong plan. Cần phân biệt giá trị `search_limit=3` trong JSON profile gốc với 50 của pilot CM4.
- **Điều kiện dừng:** pilot dùng loop guard `warn`, tiếp tục ghi cảnh báo cycle/no-progress và cho AG giám sát. File `STOP` được xử lý ở ranh giới an toàn. Lỗi context, nguồn hoặc provider vẫn có thể kết thúc run. Lượt đã admission nhưng chưa gửi, lượt đã gửi chưa rõ kết quả và lượt đã có receipt được ghi và đối chiếu riêng.
- **Chờ GPU:** controller dùng `wait_seconds=null` để poll cùng call. Khi Modal đang chờ GPU, chỉ đạo hiện hành là AG tiếp tục chờ và giám sát request gốc, tránh gửi trùng hoặc cắt chỉ vì chờ lâu. Phân biệt thời gian xếp lịch với thời gian model chạy và lý do người dùng dừng cả pilot. Xem [hướng dẫn AG](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md).
- **Môi trường pilot:** profile Modal `g38180254`, controller Qwen 27B pin `fu-TfWPSIRNQIkZWM1W5O7HEv`, Qwen3-Embedding-4B trên L4 và Qdrant local collection `coliee_m3_full_ef2f4d6950a5b9fd`. Dùng tokenizer, sparse index và vectors đã pin. Tạo namespace mới khi đổi code, máy hoặc settings và đối chiếu binding trước khi chạy. [Bàn giao endpoint và accounting](pipeline_v2/reviews/cm4_survey_focus_fix_v1/MODAL_ACCOUNT_20261120.md)

Uncapped là cấu hình đã dùng để thu bằng chứng ở pilot v30. Việc đề xuất ngân sách hữu hạn cho thử nghiệm tối ưu Task 1 ở phần làm tiếp cần được chốt dựa trên dữ liệu discovery. Đây chưa phải thay đổi đã triển khai.

### Kết quả pilot v30

AG dừng theo yêu cầu của người dùng vì thời gian và chi phí. Run kéo dài **26.072,776 giây, khoảng 7 giờ 15 phút**, với **501 lượt controller**, **476 action**, **2.525.932 input token**, **43.792 output token** và không có usage unknown trong run này. T501 đã nhận phản hồi, STOP chặn action tại `after_reply_before_action`. Kết quả ghi `operator_stop_file`, `pending_selection` và `prediction=null`. Retrieval có năm query và ba request embedding, tổng 121 token. Q4 và Q5 dùng lại kết quả Q3.

Cả năm query khảo sát đủ 50 thẻ. Ledger giữ 250 cặp query–ứng viên, 119 án duy nhất trong pool và 79 án duy nhất được cấp raw. Bốn query đã kết luận và Q5 còn đang review. Model được cấp raw A ở `[0, 16061)` trong tổng 48.635 byte, khoảng 33%, và mới sàng lọc tới đoạn đánh số [18]. Phần nhận định từ [89] nằm ngoài vùng đã cấp. V30 vượt mốc từng gặp lỗi context ở v28. Đường dự phòng context và phân trang nhu cầu nguồn chưa phát sinh trong pilot v30.

Mỗi hàng dưới đây tính từ lượt phát lệnh tìm tới lượt kết luận. Q5 tính tới T501. Khoảng giữa các hàng có các lượt đọc A và xác định nhu cầu.

| Query | Lượt | Span A, byte | Text gửi retrieval | Controller / input token | Thẻ / raw B | Kết luận |
|---|---|---|---|---:|---:|---|
| Q1 | T015–T107 | `[5805, 6186)` | `leave to file reply affidavit judicial review` | 93 / 443.277 | 50 / 25 | `no_supported_source_found` |
| Q2 | T117–T255 | `[7580, 7829)` | `standard of review prothonotary discretion` | 139 / 679.049 | 50 / 36 | `partially_resolved` |
| Q3 | T257–T357 | `[7829, 7999)` | `standard of review interlocutory prothonotary` | 101 / 500.632 | 50 / 28 | `partially_resolved` |
| Q4 | T359–T462 | `[7999, 8574)` | `standard of review interlocutory prothonotary` | 104 / 534.569 | 50 / 28 | `partially_resolved` |
| Q5 | T464–T501 | `[8574, 8660)` | `standard of review interlocutory prothonotary` | 38 / 193.560 | 50 / 6 | Dừng giữa review |

### Các lỗi có bằng chứng và tiêu chí nghiệm thu

1. **Nhầm B trích án X thành B là X.** AG đối chiếu 12 án tạm `supported` và xác định chúng đều sai danh tính đối với nguồn F.C.A. được nêu ở [18]. Raw A còn `315 N.R. 175 (F.C.A.)`. Các B là quyết định Federal Court trích lại nguồn đó hoặc nguồn liên quan. Bảy B ra đời sau A theo ngày AG kiểm được. CM4 live hiện dùng `model_support=True`, nên đoạn trích trong B có thể được model gán `supported` mà thiếu bằng chứng nhận dạng của chính B. Tái hiện bằng A, đoạn B trích án thứ ba và header B. Regression phải giữ B ở `unknown` hoặc loại khỏi nguồn cho mệnh đề đó khi thiếu hoặc mâu thuẫn định danh. Ca positive cần giữ được khi A khớp định danh của chính B. Mười hai nhận định của AG chỉ áp dụng cho nguồn đang xét ở [18]. Chưa đối chiếu gold của cả án.
2. **Q4–Q5 duyệt lại cùng tập kết quả Q3.** Ba query dùng span A khác nhau nhưng gửi cùng text. Q4–Q5 nhận cùng 50 án, cùng thứ tự, có receipt `search_reuse` trỏ về Q3. Hai vòng dùng lại vẫn tốn **142 lượt controller và 728.129 input token**, khảo sát thêm 100 thẻ. Q4 mở raw 28 B, trong đó 23 B đã mở trong Q3. Cả 6 B Q5 mở đều đã mở trong Q3 hoặc Q4. Như vậy 34 lần cấp raw tính theo hai query chỉ thêm 5 B duy nhất trong nhóm Q3–Q5. Tổng run dành **165 action chuyển trang và 53 action đổi ưu tiên**, khoảng 46% action đã thực thi. Regression cần giữ lịch sử query riêng nhưng dùng lại thẻ đã khảo sát, danh tính đã xác minh và raw đã cấp khi nguồn khớp. Mệnh đề hoặc evidence mới vẫn có đường đánh giá riêng. Đo số lượt tránh được trên replay và phân biệt với chi phí live thực tế.
3. **Tool ref trùng làm tốn thêm lượt.** Có 24 reply bị từ chối vì `duplicate_evidence_refs` ở `container_refs`, tốn 118.378 input và 5.710 output token. Q2 có 15 lượt lỗi. T180–T184 lặp lại ref giống hệt trong cùng trường. Thử khử trùng giữ thứ tự ở trường mà ref mang nghĩa tập hợp, sau đó áp dụng lại validation về quyền dùng ref, vai trò và provenance. Regression phải bao gồm cả ref trùng hợp lệ và ref sai hoặc ngoài payload. Giữ reply gốc và accounting.
4. **Độ phủ A và mệnh đề còn thiếu.** T003 đóng cả [2] là thủ tục, che hai căn cứ về tài liệu có thể có sẵn sớm hơn và việc tách vụ án. Ở Q1, text tìm làm mất điều kiện về thời điểm tài liệu có thể được cung cấp. Đoạn [18] lại chiếm bốn query, tổng 383 lượt controller và 1.907.810 input token. Phần nhận định [89] trở đi chưa được cấp. Xem raw của `021095.txt` và review theo lượt. Sàng lọc theo span phải để các mệnh đề khác trong cùng paragraph còn đường xét.

### Thứ tự làm tiếp

1. **Mốc đầu · Xác minh danh tính B.** Rà `witnessed_identity` hiện có và đường `model_support` của CM4. Phân biệt định danh trong header B với citation nằm trong thân B. Dùng ngày và cấp tòa khi chứng cứ xác minh được. Đối với citation bị che, thử đường kiểm nhận dạng dựa trên các bằng chứng còn thấy và giữ `unknown` khi thiếu căn cứ. So ca positive và ca B chỉ trích lại X trước khi đổi selector rộng hơn.
2. **Mốc đầu · Giảm công việc lặp.** Tách cache pool, lịch sử khảo sát và evidence theo B khỏi kết luận theo mệnh đề. Khi receipt cho thấy kết quả giống hệt, giữ đường đến các ứng viên hoặc evidence chưa kiểm. Xác minh danh tính B một lần theo hash nguồn. Khử trùng refs hợp lệ và kiểm lại guard. Hai mốc đầu yêu cầu regression local và review độc lập. Nếu có ledger v30, dựng lại các điểm Q4–Q5 và chuỗi T180–T184 mà giữ nguyên run nguồn. Khi thiếu ledger, chạy fixture và báo giới hạn tái hiện.
3. **Đề xuất sau hai mốc đầu · Thử giảm survey và đọc A có ưu tiên.** So khảo sát 50/50 với shortlist đọc sâu dựa trên dấu hiệu định danh và điểm retrieval. Giữ danh sách top 50 ngoài prompt để đo candidate recall. Tận dụng các dấu hiệu còn thấy trong corpus, cấu trúc A và vùng nhận định để chọn mệnh đề. So query theo định danh còn thấy với query theo mệnh đề trên discovery. Giảm lặp trên cùng cụm nguồn, giữ quyền xét span khác khi nó đặt câu hỏi độc lập.
4. **Đề xuất đánh giá · Chốt ngân sách qua so sánh trên discovery.** Đo gold vào pool, qua shortlist và vào prediction cuối. So với BM25/hybrid hiện có trên cùng cohort, báo micro precision, recall, F1, số lượt, input/output token, latency và thống kê án dừng sớm. Khi tới ngân sách, thử đường chốt tập án đã qua xác minh và ghi rõ trạng thái dừng. Chọn ngưỡng chi phí từ kết quả đo. Tách gold ở evaluator và giữ test queries ngoài quá trình chỉnh hệ thống. Xem [kế hoạch đánh giá](pipeline_v2/docs/plan/AGENT_AND_EVALUATION.md).

Máy kia tiếp quản kiểm và triển khai local trước. Báo riêng lỗi retrieval khi gold chưa vào pool và lỗi chọn án khi gold đã vào pool. Pilot v30 chưa có prediction cuối hoặc evaluator gold nên chưa kết luận thay đổi F1. Nếu cần pilot live sau kiểm local, người dùng hoặc AG chạy theo [hướng dẫn AG](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md) với namespace mới. Quy định chờ request đang pending GPU vẫn áp dụng cho lượt đã gửi.

## CM4 v30

V30 phân trang các nhu cầu nguồn đủ điều kiện hoãn. Host giữ toàn bộ trạng thái và chỉ cấp tối đa năm lựa chọn mỗi lượt cùng đường chuyển trang. Dùng namespace mới theo [hướng dẫn AG](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md). Số token đối chiếu nằm trong [báo cáo kiểm](pipeline_v2/reviews/cm4_survey_focus_fix_v1/PILOT_20261120.md).

## CM4 v29 sau pilot v28

Pilot `021095.txt` hoàn tất 250 lượt rồi dừng `context_unfit` khi dựng lượt kế tiếp. V29 cấp đường chia nhỏ hoặc quay về bản đồ cha nếu vùng A đang mở vượt ngân sách. Dùng fresh namespace theo [hướng dẫn AG](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md) và xem [evidence pilot](pipeline_v2/reviews/cm4_survey_focus_fix_v1/PILOT_20261120.md). Giữ nguyên receipts run v28.

## CM4 v28 sau pilot v27

Bảng thay đổi pipeline từ base `7c230e5`, phạm vi file, evidence và giới hạn nghiệm thu được ghi tại [PROGRESS.md — cập nhật 20/11/2026](pipeline_v2/docs/PROGRESS.md).

Pilot v27 đã khảo sát đủ 5 tập kết quả nhưng chỉ mở raw 3 án B, sau đó AG dừng vì lặp screening ở `p000020`. V28 thêm preview có provenance, đường quay lại `read_next`, điều kiện kết luận và loại mệnh đề đã xử lý khỏi lựa chọn tìm mới. Xem [báo cáo pilot và yêu cầu kiểm v28](pipeline_v2/reviews/cm4_survey_focus_fix_v1/PILOT_20261120.md) và [lệnh AG](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md). Dùng namespace mới và giữ chỉ đạo chờ GPU vô hạn bên dưới.

## Modal mới — 20/11/2026

**Quy định chờ GPU mới:** người dùng yêu cầu AG chờ vô hạn khi Modal pending cấp worker, không tự kill/STOP/cancel/redeploy hoặc gửi probe/request mới vì chờ lâu. Giữ request gốc và theo dõi read-only đến kết quả; tiếp tục run khi có GPU. Chỉ dừng theo chỉ đạo người dùng hoặc lỗi terminal thật. Không áp loop/no-progress của model lên thời gian scheduler chờ. Chi tiết ở mục 4 [AG_CHECK](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md).

AG chuyển profile và deploy hai dịch vụ; code controller pin hiện `fu-TfWPSIRNQIkZWM1W5O7HEv`. V27 pilot mới có 4 controller replies nhưng dừng giữa query embedding, attempt vẫn started/remote usage unknown, chưa tới survey. Đọc [bàn giao account và điều kiện chạy lại](pipeline_v2/reviews/cm4_survey_focus_fix_v1/MODAL_ACCOUNT_20261120.md). Không retry chỉ vì client đã kill; xác định call gốc trước. Chưa đổi GPU/cap/model, chưa có semantic/live acceptance v27. Không tự inference/deploy.

## Checkpoint mới nhất — 19/11/2026

**V27 hiện tại:** sau run AG v26 STOP ở 10/50 survey và 0 raw B, khóa gate mutations khi active query, thêm next-unseen/progress và bỏ priority assignment không đổi. Giữ đọc A, coverage thật, warn/STOP và cap 8500/512. Đọc [REPORT v27 và lệnh AG](pipeline_v2/reviews/cm4_survey_focus_fix_v1/REPORT.md); không resume v26 STOP bằng code mới. Kết quả local không phải semantic/live PASS.

**Checkpoint sửa map v26:** không dựng map ngoài query mode; cap map đếm theo CM4 projection thật. Run AG v25 đã xong 4 lượt rồi crash trước lượt 5, chưa có survey/B assessment. [Báo cáo v26](pipeline_v2/reviews/cm4_map_projection_fix_v1/REPORT.md) giữ lịch sử; dùng lệnh v27 ở trên cho pilot tiếp. Codex vẫn không tự inference/deploy.

**Cleanup trước bản sửa map:** v25 chuyển gate sang v4 chỉ còn `search_needed` / `no_search_needed` / `need_more_context`; v26 giữ contract này. Không cấp tool citation/nháp anchor của luồng cũ; recovery hints chỉ trỏ tool đang được cấp. [CM4.md](pipeline_v2/experiments/context_manager_v2/CM4.md) và [MODEL_CONTEXT_FLOW.md](pipeline_v2/experiments/context_manager_v2/MODEL_CONTEXT_FLOW.md) đã tách lịch sử khỏi hướng dẫn hiện hành. Xem [kiểm cleanup](pipeline_v2/reviews/cm4_query_review_v24/CLEANUP.md). Phải prepare namespace mới, không chạy plan revision cũ.

**Đợt Q1–Q4 sau review:** người dùng đã yêu cầu làm toàn bộ [kế hoạch CM4 query review](pipeline_v2/docs/plan/CM4_QUERY_REVIEW_PLAN_20261119.md). Engine mới `cm4-query-review-v24` / live `cm4-live-v2`: khóa từng search query, survey trước deep read, gate nhu cầu nguồn/partial span và loop warn mặc định. Đọc [báo cáo local](pipeline_v2/reviews/cm4_query_review_v24/REPORT.md) và [lệnh giao AG](pipeline_v2/reviews/cm4_query_review_v24/AG_CHECK.md) để biết kết quả nghiệm thu thực tế. Chưa có live/semantic PASS mới; Codex không tự inference/deploy. Chuẩn bị namespace mới, không resume plan v23 bằng code v24. Các checkpoint v23 phía dưới là lịch sử trước đợt này.

Đọc **mục Checkpoint bàn giao mới — 19/11/2026** trong [RETRIEVAL_HANDOFF_20261114.md](pipeline_v2/docs/RETRIEVAL_HANDOFF_20261114.md) trước các phần lịch sử dưới đây. Lần push này chuyển selector/M6, explicit passage leads, M6 hybrid output đến 50 và ba bộ thử nghiệm context (CM4 hiện `cm4-anchor-flow-v23`), cùng tests/settings/tài liệu. Không chuyển run/cache/evidence local cũ. Có lỗi fixture regression M6 đã tái hiện và hướng dẫn xử lý trong checkpoint; chưa nghiệm thu live/semantic. Tạo namespace mới khi đổi máy/code, giữ unknown admissions, không tự resend. Codex chỉ chuẩn bị code/lệnh và kiểm local; người dùng/AG chạy inference/deploy.


## Bàn giao retrieval mới ngày 14/11/2026

Nếu tiếp tục đợt tối ưu retrieval RT1–RT5, đọc thêm `pipeline_v2/docs/RETRIEVAL_HANDOFF_20261114.md` trước khi thao tác. Tại checkpoint này RT1/RT2 đã nghiệm thu engineering, RT3 chờ AG review cuối; profile mới input 8.500/context source 12.288 chưa nghiệm thu live. Pull commit bàn giao chứa cả code/tests/hướng dẫn mới, không chỉ base `c0ab182`. File bàn giao ghi phạm vi selector máy kia, trạng thái AG và gate trước RT4. Các nội dung phía dưới giữ làm lịch sử nền/khôi phục assets.

Cập nhật kết quả AG: deploy v2 báo exit 0 nhưng canary 8.500 của call `fc-01M7CBMZWGZDPFSPB4BBT9WB94` timeout/unknown, đã yêu cầu cancel; actual provider usage chưa biết. Không resend run đã admission hoặc coi context live PASS. Theo yêu cầu bàn giao mới nhất, chỉ push code/tests/hướng dẫn cần thiết, không yêu cầu chuyển run/evidence/inventory cũ; người dùng tiếp quản phần tiếp theo theo file bàn giao mới.

Cập nhật ngày 10/11/2026. Đọc file này trước, rồi `AGENTS.md`, `pipeline_v2/docs/PROGRESS.md` và ba tài liệu trong `pipeline_v2/docs/plan/`. Các đoạn trạng thái cũ trong tài liệu kỹ thuật là checkpoint lịch sử. Tiến độ dưới đây phản ánh kết quả hiện hành.

## Cập nhật checkout đã có dữ liệu Pipeline V2

Sau khi pull, dùng lại raw corpus, các bundle đã seal, cache embedding và sparse index tại đường dẫn cũ. Kiểm collection Qdrant nếu dùng hybrid. Phần tiến độ M4–M6 mới nhất nằm trong [PROGRESS.md](pipeline_v2/docs/PROGRESS.md).

Để kiểm đường chạy M6 trên máy đích, cài dependencies và chuẩn bị tokenizer controller đã pin nếu máy chưa có. Lệnh `prepare` kiểm nguồn, index, tokenizer và payload ban đầu với 0 request inference.

```powershell
& .venv/Scripts/python.exe -m pip install -r pipeline_v2/requirements-m4-local.txt
& .venv/Scripts/python.exe -m pipeline_v2.m4_live prepare-tokenizer --tokenizer-dir cache/tokenizers/qwen36_27b_fp8
$run = "cache/m6-preflight-$(Get-Date -Format yyyyMMdd-HHmmss)"
& .venv/Scripts/python.exe -m pipeline_v2.m6_live prepare --settings pipeline_v2/reviews/m6_local_v1/live_preflight_settings.json --run-dir $run
```

Settings trên dùng BM25. Với hybrid, chạy thêm `diagnostic-hybrid` bên dưới hoặc dùng [settings kiểm tích hợp hybrid](pipeline_v2/reviews/m6_hybrid_local_v1/live_settings.json) cho một thư mục preflight mới. Các log và ledger lịch sử được giữ trên máy đã chạy. Chuẩn bị thư mục run mới cho các lượt thử trên máy đích.

## Mục tiêu và các quyết định đã chốt

COLIEE Task 1 nhận query case A và trả tập candidate cases được A thực sự viện dẫn hoặc sử dụng theo nhãn chuẩn. Agent truy tìm nguồn và evidence A→B, phân biệt source identity, vị trí đoạn và cách sử dụng. Tương đồng nội dung là tín hiệu truy hồi. Lập luận của đương sự, lời tòa và trích dẫn lồng giữ attribution riêng.

Trước query xây kho raw nguồn, cấu trúc, metadata quan sát được, passages, chỉ mục và công cụ đọc. Chưa xây doctrine/AU hoặc citation graph bằng suy luận toàn corpus. Nhãn chỉ dùng ở nghiên cứu/evaluator tách khỏi solver. Discovery/holdout và exposure ledger đã khóa ở M0. Kế hoạch hiện tại dùng micro-P/R/F1 trên unique `(query,candidate)`, đủ denominator. Kiểm lại protocol chính thức trước M7, giữ riêng mọi metric bổ sung.

- Marker `[số]` đầu dòng là boundary độc lập, role `current_case`, `quoted` hoặc `unknown` dựa evidence. Thứ tự số không điều khiển reset/gộp đoạn.
- Chunk bắt đầu từ paragraph theo cấu trúc. Parent dài tách theo tokenizer. BM25/dense dùng cùng core body và IDs, analyzer/tokenizer riêng được khai báo.
- Hit child `12b` mở full parent 12 và hàng xóm theo source order, giữ spans, hashes và pending continuation. Không dùng marker ±1 để tìm hàng xóm.
- Query vừa budget agent đọc toàn văn. Query dài dùng map, preview có provenance, context ưu tiên và mở thêm theo nhu cầu. Tokenizer/model/budget agent M4 còn cần chốt.
- Giữ nguyên tiếng Pháp, hiện chưa phân tích ngữ nghĩa hoặc tune riêng. Không dùng language metadata làm bộ lọc bỏ nguồn.
- Codex viết/sửa production. AG review, viết test độc lập và chạy các lệnh được giao. Codex chỉ đưa lệnh Modal để người dùng/AG chạy theo yêu cầu hiện hành.

## Tiến độ và nghiệm thu

| Mốc | Trạng thái |
|---|---|
| M0 | Khóa nguồn train, cohort 10 discovery + 10 holdout và exposure ledger. Embedding đã chốt sau checkpoint M0. |
| M1 | Nghiệm thu raw registry, UTF-8 offsets và cấu trúc marker/quotation/unknown theo contract. |
| M2 | Nghiệm thu toàn train, 7.708 án, 382.343 parents, 415.693 passages, tối đa 448 full-input tokens, mapping parent/context. |
| M3 | Full embedding/cache/Qdrant integrity đã nghiệm thu. BM25 sparse hai kênh và hybrid local dùng vector cache đã qua AG review. Còn các công cụ case/phrase/identity/context và query embedding thật. |
| M4 | Chưa có harness agent hoàn chỉnh. Cần tool delivery ledger, budgets, resume/fallback và invalidation assessments. |
| M5 | Chưa có baseline lịch tìm/đọc cố định end-to-end cho V2. |
| M6 | Chưa có controller thích ứng và targeted review. |
| M7 | Chưa chạy đánh giá khóa/F1. |

Full ingestion có 6.496 batch thành công, 55.346.360 input tokens và 55.360.576 padded tokens. Ledger còn 1 attempt `started` bị ngắt, tokens/elapsed `null`. Giữ nguyên khoản usage unknown này. Full DB có 415.693 points. Không cần embed lại corpus.

Sparse review đạt 37/37 unit/regression và 6/6 nhóm kiểm thử độc lập, 0 lỗi production chặn nghiệm thu. 16 phép đối chiếu corpus khớp IDs và điểm tuyệt đối. Ba truy vấn hybrid Qdrant local khớp từng kênh và top 20 RRF với bản SQLite. Tổng BM25 còn 0,41–0,61 giây. Mở session khoảng 35–39 giây, nên dùng một session xuyên nhiều truy vấn. Peak working set Python khoảng 523 MiB. Dense exact search và kiểm vector hiện chiếm phần lớn latency. Xem `pipeline_v2/reviews/m3_sparse_ag_review_v1/`.

## Tài sản và fingerprint hiện hành

| Tài sản | Đường dẫn hoặc giá trị |
|---|---|
| Raw train | `data/task1_train_files_2026/cases/` |
| Nhãn evaluator | `data/task1_train_files_2026/clean_task1_train_labels_2026.json` |
| M0 / M1 | `pipeline_v2/artifacts/m0_20261105_v2/`, `m1_20261105_v2/` |
| Navigation | `pipeline_v2/artifacts/m2_navigation_20261106_v3/` |
| Passages | `pipeline_v2/artifacts/m2_passages_20261106_v1/` |
| Full run | `pipeline_v2/artifacts/m3_full_train_20261108_v1/` |
| Sparse | `pipeline_v2/artifacts/m3_sparse_20261110_v1/`, 403.896.521 sealed bytes |
| Compatibility chain | `m3_pilot_20261106_l4_v1/`, `m3_opt_v2_index_20261108_v1/`, `m3_opt_v2_compat_20261108_v1/` dưới `pipeline_v2/artifacts/` |
| Full verify receipt | `pipeline_v2/reviews/m3_full_ag_review_v1/step5_verify_stdout.json` |
| Full collection | `coliee_m3_full_ef2f4d6950a5b9fd` |
| Qdrant | Docker local `qdrant/qdrant:v1.20.0`, REST `http://127.0.0.1:6333` |
| Modal app / class | `coliee-pipeline-v2-embed-m3-opt-v2` / `Embedder`, GPU L4 |
| Embedding | `Qwen/Qwen3-Embedding-4B`, revision `5cf2132abc99cad020ac570b19d031efec650f2b`, 2560-dim normalized FP32 output, BF16 weights |
| Tokenizer assets | `pipeline_v2/vendor/qwen3_embedding_4b_tokenizer/5cf2132abc99cad020ac570b19d031efec650f2b/` |

Các hash dùng đối chiếu, không sửa để vượt guard.

```text
accepted M2 seal
0ed42d51023adaf47c1205fa925f18f31b7aacb58b0c8e44c7d23288d123dda6
full implementation aggregate
e4b8b358697c67073134fe5c5929e770d5c9c1e0b30f2cd98fc686b1227e3503
sparse implementation aggregate
dd4eeb17401cbda28f9a14d7f9300fffde3765397e94e9bfe775385c7f2e5c7e
full manifest SHA-256
7bdf2bb5dda4b324147f5332f4c4a0ed95b15a953b2d3c40fe9f184ca74d45b0
full lexical.sqlite3 SHA-256
6ad1f818618bd6d4d66e0b89c3b06a5bc033da4ac19c86030859fdf9b8bc03fa
full verify receipt SHA-256
b841927b07e001435779a3575e3abccfd0f564e81680e63b801f39049b0ccd08
```

Full cache gồm 6.496 cặp `.npz`/`.json` trong `vectors/`, tổng 4.466.141.805 bytes. `lexical.sqlite3` là 4.357.505.024 bytes. Giữ ledger, invocations, receipts, manifests và seals cùng run. Code full phụ thuộc cả optimization/pilot readers và source/navigation/passages. Giữ nguyên modules/config đã bind hash khi thêm module mới. Sửa byte của code đã khóa có thể làm chain từ chối mở.

## Đợt dọn repo và Git

Nhánh bàn giao là `codex/pipeline-v2-handoff`, sau đó cập nhật `main` tới cùng commit. Dọn phần triển khai/thử nghiệm cũ ở `knowledge_base`, `research_bundle`, `kos_sample`, root `tests`, các `author_batch_*.py`, hướng dẫn bàn giao cũ và IDE files. Giữ 11 exposure manifests tại đường dẫn gốc trong `knowledge_base/pipeline_v1/` vì M0 vẫn bind chúng. Ba tài liệu nghiên cứu liên quan được đưa sang `pipeline_v2/docs/research/`. Giữ toàn bộ code/config/artifact/review thuộc V2 và `.codex` điều phối.

Các artifact V2 khoảng 14,3 GB giữ local và Git ignore, cùng `data/`, môi trường và secrets. Code, tài liệu, review và tokenizer vendor được đưa vào Git. `.gitattributes` giữ nguyên bytes dưới `pipeline_v2/` để bảo toàn hashes. Sau cleanup, Main đã chạy `unittest discover` đạt 204/204 tests trong 19,926 giây. Đối chiếu commit/receipt cuối của nhánh để biết kết quả kiểm bổ sung.

## Chuẩn bị máy mới

Clone nhánh bàn giao hoặc `main` đã cập nhật. Dùng checkout ngắn trên Windows và chạy từ repo root.

```powershell
git clone -c core.longpaths=true https://github.com/ducvan1909/coliee-case-retrieval.git
Set-Location coliee-case-retrieval
git rev-parse --show-toplevel
git status --short
py -3.12 -m venv .venv
& .venv/Scripts/python.exe -m pip install -r pipeline_v2/requirements-m3-local.txt
```

Requirements local pin NumPy 2.4.4, Modal 1.5.3, requests 2.33.1 và tokenizers 0.22.2. Torch/Transformers chạy trong image Modal đã khóa. Tạo lại `.venv` trên máy mới.

Git không chứa toàn bộ runtime lớn và secrets. Chuyển riêng các thư mục sau từ máy cũ, bảo toàn đường dẫn tương đối và raw bytes.

1. `data/` chuẩn, đặc biệt raw train và nhãn evaluator.
2. Toàn bộ `pipeline_v2/artifacts/` để giữ chain M0→M3, pilot compatibility, cache và accounting. Không chỉ copy sparse index.
3. Kiểm đủ tokenizer assets trong `pipeline_v2/vendor/` theo lock sau clone.
4. Kiểm đủ evidence/review được code dẫn chiếu, đặc biệt full verify receipt.
5. Dữ liệu Qdrant Docker chuyển riêng bằng snapshot/backup nhất quán. Named volumes là `coliee_pipeline_v2_qdrant_storage_v1` và `coliee_pipeline_v2_qdrant_snapshots_v1`. Dừng writer trước backup, kiểm restore trên máy mới.

Compose mới tạo server/volume trống. Có thể nạp lại collection bằng quy trình cache-only bên dưới. Đây là script vận hành dùng các adapter hiện có, chưa có CLI restore riêng. Trước hybrid thật phải khôi phục collection rồi verify so cache. Không chạy `m3_full run` để thử khi chưa kiểm đầy đủ cache, vì đường đó có thể gọi model cho batch thiếu cache. Helper restore pilot có giới hạn RAM khi áp cho full corpus, xem M3_FULL.md.

Nếu cần auth Modal, copy `pipeline_v2/.env.example` thành `pipeline_v2/.env` rồi nhập credential local, hoặc dùng SDK profile đã đăng nhập. Không commit `.env` hay in token. Tên app hiện hành lấy từ `configs/m3_full.json` và `m3_opt_v2.json`; tài liệu pilot lịch sử có app khác.

Runtime chính dùng repo root tương đối. Đường dẫn `E:/...` trong receipts/script review là lịch sử máy đo. Không chỉnh receipts, seals hoặc raw để đổi ổ đĩa. Nếu script review hardcode đường dẫn, tạo script review mới dùng root mới và ghi rõ. Guard báo drift sau copy thì kiểm thiếu file, line endings và SHA-256 trước khi tiếp tục.

## Kiểm tra sau chuyển máy

Fixture tests chạy trước, không cần Docker/Modal.

```powershell
& .venv/Scripts/python.exe -m unittest pipeline_v2.tests.test_m3_sparse_index pipeline_v2.tests.test_m3_lexical_reader pipeline_v2.tests.test_m3_hybrid_dense pipeline_v2.tests.test_m3_hybrid_fusion -v
& .venv/Scripts/python.exe -m pipeline_v2.m3_sparse --help
```

Sau khi copy đủ raw/artifacts/vendor, thử lexical local. Mở session kiểm snapshot nên có thể mất hàng chục giây.

```powershell
& .venv/Scripts/python.exe -m pipeline_v2.m3_sparse search --channel passage --query "standard of review" --query-case 095448.txt --limit 100 --unique-cases
```

Sau khi Docker Engine chạy và collection đã restore, kiểm schema/count rồi diagnostic dùng vector cache. Các lệnh này không cần Modal.

```powershell
docker compose -p coliee-pipeline-v2 -f pipeline_v2/deployments/qdrant/compose.yaml up -d
Invoke-RestMethod -Uri http://127.0.0.1:6333/collections/coliee_m3_full_ef2f4d6950a5b9fd
& .venv/Scripts/python.exe -m pipeline_v2.m3_sparse diagnostic-hybrid --query "standard of review" --query-case 095448.txt --passage-id 095448:88b488d43fde1389756a8dd7
```

Full DB verification kiểm đủ 415.693 vectors/payload/IDs, mất khoảng 25 phút trên máy cũ. Chạy một lần sau restore, lưu stdout và exit code vào review mới.

```powershell
& .venv/Scripts/python.exe -m pipeline_v2.m3_full verify --run-dir pipeline_v2/artifacts/m3_full_train_20261108_v1
```

## Khôi phục chi tiết từ artifacts local và cache đặt ở root

Quy ước trên máy mới là đặt vector cache tại `cache/vectors/` ở root repo. Nếu người dùng đặt tên khác, Codex hỏi tên hoặc kiểm inventory rồi sửa đường dẫn nguồn trong lệnh copy. Runtime vẫn đọc tại `pipeline_v2/artifacts/m3_full_train_20261108_v1/vectors/`. Chuyển cache về vị trí runtime bằng copy bảo toàn bytes, giữ bản nguồn ở root cho đến khi nghiệm thu xong. `cache/` và `restore_input/` đã được Git ignore.

### Chuẩn bị gói từ máy cũ

Dừng các writer trước khi copy, gồm full ingestion, benchmark có ghi ledger và mọi tiến trình đang sửa artifact. Nếu có SQLite WAL, để ứng dụng đóng kết nối bình thường trước khi copy toàn thư mục. Giữ cả file phụ còn tồn tại, tránh lấy riêng DB đang được ghi.

```text
<repo-moi>/
  cache/
    vectors/                       # 6.496 .npz + 6.496 .json, nguyên tên file
  restore_input/
    artifacts/                     # copy cây pipeline_v2/artifacts từ máy cũ
      m0_20261105_v2/
      m1_20261105_v2/
      m2_navigation_20261106_v3/
      m2_passages_20261106_v1/
      m3_pilot_20261106_l4_v1/
      m3_opt_v2_index_20261108_v1/
      m3_opt_v2_compat_20261108_v1/
      m3_full_train_20261108_v1/     # giữ manifest, seal, lexical, ledger, execution state...
      m3_sparse_20261110_v1/
      ...                          # giữ các checkpoint khác nếu chuyển toàn bộ
  data/                            # dữ liệu chuẩn copy riêng
```

Nếu đã tách `vectors/` sang `cache/vectors/`, có thể bỏ bản vector trùng trong gói `restore_input/artifacts/` để giảm dung lượng vận chuyển. Giữ mọi file khác của full run, đặc biệt `manifest.json`, `seal.json`, `lexical.sqlite3`, `execution_state.json`, `ledger.sqlite3` và lịch sử invocations/receipts. Giữ chain pilot compatibility trong bảng phía trên. Clone Git đã chứa vendor tokenizer, review receipt và 11 exposure manifests.

Kiểm trên máy cũ ngày 10/11/2026 xác nhận cache còn 6.496 `.npz` tổng 4.422.922.572 bytes và 6.496 `.json` tổng 43.219.233 bytes. Tổng 4.466.141.805 bytes, khoảng 4,16 GiB. Ledger có 6.496 committed batches, 6.496 success attempts và 1 started attempt lịch sử. Số lượng là kiểm inventory, bước kiểm SHA-256 theo schedule ở dưới mới xác nhận nội dung.

Chỉ vector cache không đủ tái tạo nguyên checkpoint hiện tại. Các manifest, metadata/schedule, upstream source bundles và compatibility receipts cần được chuyển cùng. Nếu thiếu, Codex liệt kê phần thiếu và dựng revision mới có nghiệm thu khi được giao. Không tự tạo receipt thành công, sửa seal hoặc chỉnh hash để nối snapshot mới vào lịch sử cũ.

### Copy về vị trí runtime

Chạy PowerShell từ root repo sau khi clone và cài môi trường. Ví dụ này yêu cầu đích artifacts mới, tránh trộn với một run đã có.

```powershell
$artifactSource = Join-Path (Get-Location) 'restore_input/artifacts'
$artifactTarget = Join-Path (Get-Location) 'pipeline_v2/artifacts'
if (!(Test-Path -LiteralPath $artifactSource -PathType Container)) { throw 'Thieu goi artifacts nguon' }
if (Test-Path -LiteralPath $artifactTarget) { throw 'Dich da ton tai. Kiem inventory/hash truoc khi merge, khong ghi de tu dong.' }
robocopy $artifactSource $artifactTarget /E /COPY:DAT /DCOPY:DAT /R:1 /W:1
if ($LASTEXITCODE -ge 8) { throw 'Copy artifacts that bai' }

$vectorSource = Join-Path (Get-Location) 'cache/vectors'
$vectorTarget = Join-Path $artifactTarget 'm3_full_train_20261108_v1/vectors'
if (!(Test-Path -LiteralPath $vectorSource -PathType Container)) { throw 'Thieu cache/vectors' }
if (!(Test-Path -LiteralPath $vectorTarget)) {
    robocopy $vectorSource $vectorTarget /E /COPY:DAT /DCOPY:DAT /R:1 /W:1
    if ($LASTEXITCODE -ge 8) { throw 'Copy vectors that bai' }
} else {
    Write-Output 'Dich vectors da co tu goi artifacts. Kiem cache theo schedule o buoc tiep theo.'
}
```

Nếu artifacts đã có local trên máy mới, bỏ bước copy artifacts. Chỉ thêm `vectors/` khi đích chưa có. Khi đích chứa cache dở, giữ evidence và đối chiếu hash từng file trước khi bổ sung từ nguồn. Không dùng `/MIR`, không xóa run hoặc ledger để xử lý lỗi copy.

### Kiểm đầy đủ cache trước khi ghi Qdrant

Đoạn sau chỉ đọc snapshot và cache. Nó kiểm toàn bộ schedule, SHA-256 của từng `.npz`, metadata, IDs, input hashes, fingerprint, shape và vector norms qua adapter đã có. Thiếu/hỏng bất kỳ batch nào sẽ dừng bằng lỗi. Chạy từ root repo, chờ hoàn tất, giữ stdout và exit code nếu cần báo cáo chuyển máy.

```powershell
@'
from pathlib import Path
from pipeline_v2.full_corpus.runner import load_plan, batches
from pipeline_v2.full_corpus.storage import ReadonlyCache

root, run, manifest, lexical = load_plan(
    Path.cwd(), 'pipeline_v2/artifacts/m3_full_train_20261108_v1')
try:
    cache = ReadonlyCache(run, manifest['embedding_fingerprint'],
                          manifest['profile']['embedding']['dimensions'])
    batch_count = point_count = 0
    for number, docs in batches(lexical):
        values = cache.get_batch([p['passage_id'] for p in docs],
                                 [p['exact_input_sha256'] for p in docs])
        if values is None:
            raise RuntimeError(f'Missing cache batch {number}')
        batch_count += 1
        point_count += len(docs)
    if (batch_count, point_count) != (6496, 415693):
        raise RuntimeError('Unexpected full cache coverage')
    print({'status': 'PASS', 'batches': batch_count,
           'points': point_count, 'model_requests': 0})
finally:
    lexical.close()
'@ | & .venv/Scripts/python.exe -
if ($LASTEXITCODE -ne 0) { throw 'Cache audit that bai. Dung khoi phuc DB.' }
```

`load_plan` cũng kiểm source hashes, full seal và compatibility chain. Vì vậy lỗi thiếu M0/M1/M2/pilot assets phải được giải quyết trước khi dùng full cache. Giữ nguyên đường dẫn tương đối khi đổi ổ hoặc tên thư mục checkout.

### Khởi động Qdrant và nạp lại từ cache

Mở Docker Desktop Linux Engine. Cấu hình Compose đã có image Qdrant 1.20.0, cổng loopback 6333/6334 và hai named volumes. Chạy `docker compose ... up -d` như mục trên, sau đó kiểm API. Nếu dùng DB backup đã restore và full verify PASS thì bỏ bước nạp lại này.

Script bên dưới chỉ dùng `ReadonlyCache`, `FullQdrant` và các hàm kiểm snapshot. Nó kiểm hết cache trước khi tạo/sửa collection, rồi upsert theo batch 64. Nó không khởi tạo embedder hoặc gọi hàm inference. `run_lock` tránh writer cùng run của repo. Dừng mọi writer DB khác trong thời gian restore. Script tạo lock DB nếu chưa có, dữ liệu vector và lịch sử usage được đọc nguyên trạng. Log tiến độ ở console, nếu bị ngắt có thể chạy lại để bỏ qua các batch đã khớp DB.

```powershell
@'
from pathlib import Path
from pipeline_v2.full_corpus.runner import (
    load_plan, batches, make_store, guard, verify_batches)
from pipeline_v2.full_corpus.storage import ReadonlyCache
from pipeline_v2.retrieval.cache import run_lock

root, run, manifest, lexical = load_plan(
    Path.cwd(), 'pipeline_v2/artifacts/m3_full_train_20261108_v1')
try:
    cache = ReadonlyCache(run, manifest['embedding_fingerprint'],
                          manifest['profile']['embedding']['dimensions'])
    with run_lock(run):
        count = 0
        for number, docs in batches(lexical):
            values = cache.get_batch([p['passage_id'] for p in docs],
                                     [p['exact_input_sha256'] for p in docs])
            if values is None:
                raise RuntimeError(f'Missing cache batch {number}')
            count += len(docs)
        if count != manifest['passages']:
            raise RuntimeError('Cache coverage differs')
        guard(root, manifest)
        store = make_store(manifest)
        if store.server_info()['version'] != manifest['profile']['qdrant']['version']:
            raise RuntimeError('Qdrant version differs')
        store.ensure()
        store.validate_existing(lexical)
        if store.count() > manifest['passages']:
            raise RuntimeError('Unexpected collection count')
        upserted = skipped = 0
        for number, docs in batches(lexical):
            guard(root, manifest)
            values = cache.get_batch([p['passage_id'] for p in docs],
                                     [p['exact_input_sha256'] for p in docs])
            if values is None:
                raise RuntimeError(f'Cache disappeared at batch {number}')
            if store.matches(docs, values):
                skipped += 1
            else:
                store.upsert(docs, values)
                upserted += 1
            if number % 100 == 0:
                print({'batch': number, 'upserted': upserted,
                       'skipped': skipped, 'model_requests': 0}, flush=True)
        guard(root, manifest)
        result = verify_batches(lexical, cache, store, manifest)
        print({**result, 'upserted_batches': upserted,
               'skipped_batches': skipped, 'model_requests': 0}, flush=True)
finally:
    lexical.close()
'@ | & .venv/Scripts/python.exe -
if ($LASTEXITCODE -ne 0) { throw 'Restore Qdrant that bai. Giu log va resume sau khi sua nguyen nhan.' }
```

Nếu DB có ID/payload/vector khác snapshot, adapter sẽ báo lỗi. Giữ nguyên collection để kiểm tra, không xóa tự động. Cache thiếu/hỏng phải lấy lại file từ máy cũ hoặc bản backup. Một lần restore có thể mất nhiều phút đến hàng chục phút, riêng full verify trước đây khoảng 25 phút. Tránh để Windows sleep khi chạy.

Đây là đoạn hướng dẫn mới, đã kiểm cú pháp Python nhưng chưa chạy restore thật trong đợt cập nhật tài liệu. Codex trên máy mới cần thử một collection tạm bằng fixture/cache nhỏ trước khi chạy toàn bộ nếu chuyển thành tool production. Sau restore, chạy CLI `m3_full verify` và diagnostic hybrid ở mục kiểm tra sau chuyển máy, lưu evidence mới. Chỉ chốt phục hồi khi full verify PASS đủ 415.693 points và diagnostic có provenance đúng.

### Khi thiếu artifact ngoài vector cache

M0, M1, navigation, passages và lexical/sparse indices có code dựng local. Tuy nhiên rebuild có thể thay manifest, elapsed time, collection identity và seals, làm chain hiện tại từ chối mở. Dựng vào output mới, kiểm lại theo milestone và tạo revision/config/receipt mới khi cần. Chỉ riêng cache gốc không phục hồi được lịch sử ledger hoặc chứng nhận compatibility bị mất. Nếu mất cache vector thì việc tạo lại vector cần Modal và một run trả phí được người dùng/AG thực hiện.

Ưu tiên lấy đủ artifact đã có trên máy cũ, chuyển cache vào root như quy ước, copy về vị trí runtime và kiểm hash. Giữ gói nguồn cho đến khi full cache audit, DB verify và diagnostic hoàn tất.

## Việc Codex tiếp tục làm

Đọc `docs/plan/M3_FULL_SEARCH.md`, `reviews/m3_full_search_plan_ag_review_v1/` và review sparse. Draft full-search còn mô tả lựa chọn đã điều chỉnh trong code, như dense một request exact top 4.096. Chốt decision delta trước triển khai phần còn lại, giữ policy các kênh đã nghiệm thu.

1. `search_case` và query-reading helpers `case_map`/`case_anchors`. Tìm trong án đã biết, cho phép đọc query case, trả handles/preview/coverage có provenance.
2. `search_phrase` trên raw stream xuyên ranh giới chunk. Khóa matching mode, Unicode casefold mapping, char↔UTF-8 byte offsets, repeated matches và cursor. Mọi hit round-trip đúng raw bytes.
3. `search_identity` cho tên/citation quan sát được, kèm raw source spans và method version. Giữ rõ lead chưa xác minh danh tính.
4. `open_source` đọc M2 JSON đã seal, mở full parent + neighbors, dedup raw intervals, byte budget/pagination và requested/delivered/pending. Tránh tokenize/rebuild cả case chỉ để mở hit. Agent token budget áp ở M4.
5. AG kiểm local các công cụ mới. Codex chuẩn bị manifest/lệnh cho một query embedding thật qua Modal bằng `m3_sparse search-hybrid`; người dùng/AG chạy, lưu latency/usage/errors, Main nghiệm thu để chốt M3.

Khi tích hợp harness, giữ session xuyên nhiều tools. Guard hiện lặp khoảng 7 lần mỗi hybrid query, có thể gom tại biên request nếu tests vẫn bắt drift/invalidation. `revalidate()` mở session thứ hai tạm thời, cần tính thêm catalog heap khi chạy nhiều worker. AG đã ghi hai mục này non-blocking.

Sau M3 mới triển khai M4 rồi M5–M7 theo plan. Chưa tự chốt controller model/tokenizer/budget, threshold selector, reranker, approximate dense policy hoặc tune trên holdout. Giữ request/token/latency cả lỗi và retry. Báo đúng phạm vi nghiệm thu engineering và đánh giá nhãn.

## Prompt mở đầu cho Codex mới

> Đọc CODEX_HANDOFF.md và AGENTS.md. Kiểm checkout, commit, runtime assets và fingerprints thực tế. Tôi đặt vector cache ở cache/vectors/ tại root repo. Dùng mục khôi phục chi tiết để copy artifacts/cache về đúng vị trí, kiểm đủ cache và phục hồi Qdrant local bằng cache-only khi DB chưa có. Kiểm script bằng collection tạm trước khi dùng full, ghi báo cáo restore riêng và giữ nguyên ledger lịch sử. Báo phần đã phục hồi, phần thiếu và tiến độ M0–M7. Sau đó chốt decision delta của M3 full-search rồi triển khai search_case/case_map/case_anchors, phrase/identity và open_source theo thứ tự phụ thuộc. Giữ modules/config/artifacts đã bind hash, thêm revision/module mới khi cần. Dùng implementer và tester theo AGENTS.md. Chuẩn bị lệnh Modal để tôi hoặc AG chạy. Thiếu data/DB chỉ chặn kiểm tích hợp tương ứng, vẫn tiếp tục code và fixture tests làm độc lập được.
