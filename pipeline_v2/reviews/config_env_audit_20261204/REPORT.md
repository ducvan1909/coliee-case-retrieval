# Rà soát cấu hình phân tán và .env — 04/12/2026

## Kết luận

Có cấu hình bị code cứng và lặp ở nhiều tầng, đủ để gây lỗi khi đổi tài khoản, environment, deployment hoặc model. Tuy nhiên, đưa tất cả literal vào `.env` không giải quyết được: loader hiện chỉ nhận bốn biến Modal, một số settings bị ghi đè sau khi đọc, và nhiều validator khóa giá trị để bảo vệ run đã seal.

Đề xuất: `.env` chọn thông tin máy/tài khoản và profile; profile có version giữ cấu hình model/runtime tập trung; lúc prepare tạo một cấu hình hiệu lực đầy đủ rồi seal vào plan/spec. Execute/resume/collect dùng cấu hình đã seal. Không sửa pin của run cũ theo `.env` mới.

Đây là audit, chưa triển khai refactor, chưa thay `.env`, model, deployment hay quyền chạy.

## Phạm vi và cách kiểm tra

- Đọc `CODEX_HANDOFF.md`, `PROGRESS.md`, `CM4_CURRENT.md`, hướng dẫn repo và source hiện tại; working tree đã có nhiều thay đổi trước audit.
- Quét tĩnh 218 file Python ngoài `reviews`, `compatibility`, `tests`, `artifacts`, `vendor`; tất cả parse AST thành công. Kiểm kê 20 file cấu hình JSON/YAML và `.env.example`, đối chiếu các chỗ nạp/ghi đè/validate được nêu dưới đây. `inventory.json` liệt kê file, hash và vị trí pattern để kiểm tra lại.
- Đọc thêm entrypoint của gói query-replay retry hiện hành trong `reviews`; không coi toàn bộ review scripts và lịch sử là cấu hình production cần chuyển đổi.
- Có review độc lập của `tester_advanced` về account/environment, app/volume, pin và luồng prepare → remote.
- Không đọc giá trị credential, không nạp `.env` thật, không import/chạy deployment, không gọi Modal/Qdrant/inference/network. Đây là kết quả đọc source, chưa phải thử đổi account/model trên runtime.

## Các phát hiện cần xử lý

### 1. Ưu tiên cao: account/environment và function ID khóa ở nhiều tầng hiện hành

Evidence:

- `experiments/cm4_modal_runtime/fresh_case.py:12` khai báo bốn function ID; `:26–31` trả target cố định `vanmmm400/main` kèm deployment hashes.
- `experiments/cm4_modal_runtime/account_migration.py:273–279` kiểm lại đúng account/environment và bốn ID. Dù tên là migration, fresh factory vẫn import và gọi validator này.
- `experiments/cm4_modal_runtime/handoff_prepare.py:61,132,428` có default và hai điểm từ chối target khác.
- `experiments/cm4_modal_runtime/query_replay.py:83,130` sử dụng fresh factory/target, nên đây còn là phụ thuộc của query replay hiện hành.
- `deployments/modal_cm4_runtime/restart_service.py:80–83` kiểm workspace literal và lookup CPU trong `main`; `experiments/cm4_modal_runtime/query_replay_generation.py:154` cũng lookup controller trong `main`.

Hệ quả: đổi `MODAL_PROFILE`/`MODAL_ENVIRONMENT` chưa đủ; target mới bị từ chối hoặc lookup vẫn vào environment cũ. Function ID phụ thuộc deployment/account nên cũng phải thay đồng bộ.

Đề xuất: `.env` cung cấp profile/environment và đường dẫn target profile khi prepare gói mới. Target có workspace, app/class/method, storage names và các function pin đã xác minh. Fresh validator kiểm target đã resolve thay vì dùng validator migration cố định. Giữ verifier tương thích cho historical packages. Không bỏ kiểm function ID; có thể xác minh/hydrate ở preflight do AG chạy rồi seal ID vào gói mới.

### 2. Ưu tiên cao: .env chưa phải cấu hình chung của mọi entrypoint

- `deploy_modal.py:16,69–70`: chỉ cho phép `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `MODAL_PROFILE`, `MODAL_ENVIRONMENT`; thêm `MODEL_ID` hoặc `QDRANT_URL` hiện sẽ bị báo unknown setting.
- Đường dẫn mặc định là `pipeline_v2/.env`, không phải `.env` ở root repo; một số CLI có `--env-file` để chọn khác. `.codex/config.toml` là cấu hình công cụ Codex riêng, không nên chuyển model của coding agent sang env của pipeline.
- `deploy_modal.py:91–99`: giá trị không rỗng trong file ghi đè process env; giá trị rỗng giữ nguyên process env.
- `m3_full.py:21–25` nạp env ở nhánh `run`; một số CLI M3 khác có cơ chế tương tự. CM4 handoff/campaign không dùng chung parser này.
- `experiments/cm4_modal_runtime/campaign.py:78,88` và `reviews/cm4_query_replay_checkpoint_20261204/run_ag.py:25,30` lấy profile/environment từ sealed plan để ghi đè process env.

Hệ quả: sửa `.env` có thể không tác động entrypoint đang dùng. Ngoài ra, xóa token trong file chưa chắc chuyển sang SDK profile nếu shell còn token cũ: `build_environment` giữ token process khi file để trống. Đây là nguy cơ cấu hình, chưa kiểm credential thực tế của máy.

Đề xuất: một bootstrap chung nạp cấu hình trước khi khởi tạo SDK/import deployment. Chọn rõ auth mode `sdk_profile` hoặc `token_pair`, kiểm xung đột thay vì phụ thuộc token còn sót trong shell. Công bố thứ tự ưu tiên cho prepare mới: CLI tường minh → process env → `.env` → default của profile. Đây là thay đổi đề xuất so với ưu tiên hiện tại, cần test khi triển khai. Execute/resume vẫn ưu tiên plan đã seal; không retarget plan cũ bằng env.

### 3. Ưu tiên cao: controller model gắn chặt deployment, tokenizer, GPU và validator

- `deployments/modal_qwen36_27b/app.py:12–26`: app/model/revision, image digest, vLLM version, context/output cap, cache volume.
- Cùng file `:46–54,74–76,90–96`: GPU L40S, lifecycle/timeouts, GPU assertion và memory utilization.
- `agent_harness/modal_qwen.py:21–35,46–49`: import trực tiếp model từ deployment Qwen3.6, function ID mặc định và tokenizer asset hashes; `:104–107` kiểm function ID; `:376–378` kiểm model/revision/vLLM/GPU.
- `experiments/cm4_modal_runtime/fresh_case.py:15–29`: khóa deployment hashes; worker `:217–224,263–264` có remote factory riêng kiểm controller ID từ options. Vì vậy literal ID ở generic transport và ID ở fresh target thuộc hai đường khác nhau, không thể thay hàng loạt một ID duy nhất.

Đề xuất: `.env` chọn `COLIEE_CONTROLLER_PROFILE`, còn profile có version chứa model ID/revision, tokenizer lock/assets, serving policy, image/runtime, GPU và giới hạn. Deployment, token counter, transport, receipt validator cùng đọc profile hiệu lực. Đổi model phải tạo pin/tokenizer/gói mới và kiểm local phù hợp; đổi mỗi tên model sẽ không đủ. Kế hoạch chuyển toàn controller sang Qwen3.8 đã có riêng, audit này chưa triển khai kế hoạch đó.

### 4. Ưu tiên cao: settings và code có nhiều giá trị hiệu lực khác nhau

- `experiments/uncapped_probe/settings.json`: output cap512, search limit3, tokenizer directory Qwen3.6.
- `experiments/uncapped_probe/runner.py:43–73`: ép query021095, caps8500/512 và preset budget theo mode.
- `experiments/context_manager_v2/live.py:38–39,194–201`: dùng settings của probe, nếu không truyền settings riêng thì đổi search limit thành50; luôn đổi output cap thành1024 sau validate.
- `experiments/context_manager_v2/query_options.py:13`: cap1024; `engine.py:609` tạo budget với8500 và cap này.
- `experiments/cm4_modal_runtime/runtime_profile.py:9–33`: allowance, survey options, pool50/top10 và8500/1024; `fresh_case.py:55–60,76–81` còn khóa budgets/campaign slots khác.

Hệ quả: settings JSON không mô tả đủ cấu hình hiệu lực; sửa512→1024 ngay trong JSON còn có thể bị validator probe từ chối trước khi CM4 ghi đè.

Đề xuất: tách profile CM4 khỏi preset probe lịch sử, resolve đúng một lần, kiểm kiểu/quan hệ budgets, xuất effective config và fingerprint. Search/pool/top-k, caps và allowance nên ở profile của run, không là biến env đọc tùy ý giữa run. Budget đã cấp và cumulative usage vẫn phải giữ qua resume; đổi default không cấp lại quota cho run cũ.

### 5. Ưu tiên vừa: CPU app, volumes và owner-store bị lặp

- `deployments/modal_cm4_runtime/app.py:13–16` và `experiments/cm4_modal_runtime/handoff_operator.py:8–11` định nghĩa lại CPU app, input/state volumes và owners dict.
- `experiments/cm4_modal_runtime/cli.py:9–10` lặp app/input volume; `evaluation.py:149` có state volume literal riêng.
- Nhiều service lookup CPU app bằng literal, trong đó `restart_service.py:82` còn thuộc retry hiện hành.

Đề xuất: một deployment-target profile dùng chung cho deploy/operator/evaluate. `.env` chọn profile hoặc namespace mới khi prepare. Đổi volume/owners dict là thay đổi nơi lưu state/locks/grants, cần chuyển dữ liệu có kiểm chứng; không coi đổi tên dict là cách reset quyền chạy.

### 6. Ưu tiên vừa: Qdrant endpoint/ports phân tán và có hai ngữ cảnh khác nhau

- `configs/m3.json`, `configs/m3_full.json` giữ URL localhost và timeout.
- `deployments/qdrant/compose.yaml:7–15` giữ host ports6333/6334 và tên persistent volumes.
- `deployments/modal_cm4_runtime/qdrant_service.py:21,29,42,73,101,106,119` lặp địa chỉ/port trong config server, health check, client và snapshot operations.
- `retrieval/qdrant.py:21` chỉ chấp nhận loopback; không mở tùy ý remote URL mà bỏ guard này.

Đề xuất: `.env` có thể chọn host port/URL của Qdrant local và đường dẫn binary/cache phù hợp máy. Sidecar Modal dùng cấu hình nội bộ riêng, sinh URL từ host/port một lần và truyền cho mọi consumer. Không áp URL của máy Windows vào container. Tên collection, vector fingerprint, dimensions và snapshot binding thuộc corpus profile/plan, không đổi ngầm khi sửa endpoint.

### 7. Ưu tiên vừa: embedding đã có JSON nhưng ràng buộc liên profile khiến đổi riêng lẻ không được

- Model/revision/dimensions/max_tokens xuất hiện trong `configs/m3.json`, `m3_opt.json`, `m3_opt_v2.json`, `m3_full.json`, `embedding_selection.json`, `m2_passages.json` và tokenizer lock.
- `retrieval/common.py:37–46` khóa model/revision2560dimensions/448tokens; `optimization_v2/common.py:45–51` so encoding với M3; `full_corpus/common.py:22–28` yêu cầu embedding bằng V2.
- `passages/tokenizer.py:21` khóa model ID; `prepare_m2_tokenizer.py:11–12` khai báo lại model/revision.

Đề xuất: một embedding profile có version và tokenizer lock chung cho run mới; profile stage tham chiếu nó thay vì chép lại. `.env` chỉ chọn profile. Đổi embedding đòi hỏi xem lại chunks, vectors/index/collection và compatibility receipts; giữ nguyên fingerprint và index cũ khi chuyển model là sai. Hiện chưa có yêu cầu đổi embedding/reranker nên đây là việc riêng, không gộp vào migration controller.

### 8. Ưu tiên vừa: reranker có config chung, nhưng phần hạ tầng còn nằm ngoài

- `experiments/context_manager_v2/reranker_protocol.py:3–10` đã tập trung app/model/revision/instruction/context8192/batch8, được client và deployment import chung; không phải tất cả đều đang phân tán.
- `deployments/modal_cm4_reranker/app.py:15,18,28–29,41` giữ volume, dependencies, GPU/lifecycle và GPU assertion.
- `experiments/context_manager_v2/reranker_modal.py:34,71–74` kiểm ID và model/GPU; worker có lookup theo execution_target riêng.

Đề xuất: giữ một model profile chung, thêm serving/deployment profile cho volume/GPU/lifecycle; `.env` chọn profile. Không đưa instruction/model-revision vào nhiều biến rời rồi bỏ receipt validation.

### 9. Ưu tiên sau: tham số hiệu năng, đường dẫn và preset lịch sử

- `full_search/hybrid.py:25–38`: channel budget100, dense cap4096, output cap20, RRF60, timeout120/135, cache32 và đường dẫn runtime/verify receipt.
- `full_search/local_fast.py:24,79,187`: vector cache128MiB và workers2.
- `agent_harness/modal_qwen.py:35–37`: generic wait1080/poll30/reconnect5; CM4 hiện truyền `wait_seconds=None` và kiểm chính sách này tại `context_manager_v2/live.py:550`. Không nhầm generic default1080 thành deadline của CM4 đang chạy.
- `m4_live.py:25–26`, `m5_live.py:20–36`: budgets/byte limits của canary/baseline; đây là preset cũ, không phải nút cấu hình CM4 hiện hành.
- Tokenizer directory Qwen3.6 còn nằm ở settings, probe và một số thí nghiệm cũ.
- `configs/m0.json`, `m1.json`, `m2.json` giữ corpus selection/parser/navigation policy; `m3_lexical.json` và `m3_sparse.json` đã có cache/fetch/block settings. Các mục đã ở JSON cần thống nhất profile/loader nếu có nhu cầu, không cần chép thêm thành một bộ default env cạnh tranh. Source scope, offsets và parser policy vẫn phải đi cùng artifact binding.

Đề xuất: cache size/workers, poll/reconnect interval, đường dẫn local có thể override qua env/profile có validate. Retrieval caps/RRF/tolerances/timeout ảnh hưởng semantics hoặc độ đầy đủ thì thuộc policy có version và provenance. Đường dẫn checkpoint/receipt và preset một lần cần giữ trong historical manifests, không thay tất cả thành default động. Không cần env cho regex luật, schema enums, sentinel, source hashes hoặc literal trong fixture/test.

## Cấu trúc đề xuất

```text
pipeline_v2/.env (local, không commit)
  auth mode, Modal profile/environment, config profile path, local ports/cache
              |
              v
loader + schema validation dùng chung
              |
              +-- target profile: workspace/app/class/storage/function pins
              +-- controller/embedding/reranker model profiles
              +-- policy: token caps/retrieval/survey/run allowances
              |
              v
effective config không có secrets + provenance + fingerprint
              |
              v
sealed plan/spec -> deploy/operator/worker/receipt validators
```

Tên biến mới dưới đây là đề xuất, chưa được code hiện tại hỗ trợ:

```dotenv
COLIEE_AUTH_MODE=sdk_profile
MODAL_PROFILE=<local-profile>
MODAL_ENVIRONMENT=<environment>
COLIEE_TARGET_PROFILE=pipeline_v2/configs/targets/current.json
COLIEE_CONTROLLER_PROFILE=pipeline_v2/configs/models/controller-current.json
COLIEE_RUN_PROFILE=pipeline_v2/configs/runs/cm4-current.json
COLIEE_QDRANT_URL=http://127.0.0.1:6333
COLIEE_VECTOR_CACHE_MIB=128
COLIEE_VECTOR_WORKERS=2
```

Không ghi token secrets vào effective config, fingerprint có giá trị secrets, package, report hoặc commit. Có thể ghi auth mode và tên nguồn cấu hình; credential chỉ truyền local tới SDK.

## Thứ tự triển khai và tiêu chí nghiệm thu đề xuất

1. Làm loader/schema/effective config và cấu hình target trước; nối đồng bộ prepare, bootstrap, CPU lookup, controller/helpers và validator. Dùng target giả thứ hai trong test để tìm literal account/main còn sót ở đường hiện hành.
2. Tập trung controller profile, phối hợp với kế hoạch migration Qwen3.8; nối tokenizer/template/hash/context/output/runtime và receipt validation trước khi chuẩn bị gói AG mới.
3. Tách CM4 run profile khỏi probe; bỏ các ghi đè rải rác bằng resolve tập trung. Kiểm cap/budget từ prepare đến payload/provider và cost accounting.
4. Tập trung Qdrant/local resources, CPU storage names và reranker serving settings. Giữ embedding/historical policy ngoài scope cho đến khi có yêu cầu.

Local tests cần có: auth mode không dùng token shell còn sót; unknown key/type/range bị chặn; target thứ hai đi đúng app/environment; config được nạp trước SDK/import deployment; fake lookup kiểm sai function pin bị chặn trước spawn; `.env` đổi không đổi resume/collect plan cũ; model/tokenizer/runtime lệch bị chặn; đổi run profile tạo fingerprint mới; old manifests/receipts/grants không bị sửa hoặc reset; secrets không xuất hiện trong effective config/error/package.

Audit đã thực thi: source scanning, AST parse218/218, đọc/trace các nhánh nêu trên, independent review account/runtime. Chưa chạy behavioral tests vì chưa có refactor; không có kết quả đổi account/model thực tế hoặc deploy/inference mới.
