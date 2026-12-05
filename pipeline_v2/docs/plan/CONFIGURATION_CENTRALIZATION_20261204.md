# Kế hoạch tập trung cấu hình account, model và runtime

Ngày: 04/12/2026, Asia/Saigon. Trạng thái: **IMPLEMENTED_LOCAL — chưa sửa .env thật, chưa bàn giao AG/deploy/inference**.

**Cập nhật triển khai cùng ngày:** user giao sửa toàn bộ và báo cáo, chưa AG. Phần tập trung cấu hình C0–C5 đã triển khai/kiểm local qua configured fresh path; [REPORT](../../reviews/config_env_implementation_20261204/REPORT.md) và [hướng dẫn](../../configuration/README.md). C6 không tạo gói/lệnh bàn giao AG theo yêu cầu mới. Default model giữ3.6; migration3.8 và pin/remote quality gates vẫn là kế hoạch riêng. Nội dung PLAN_ONLY bên dưới lưu thiết kế ban đầu; runtime status ưu tiên REPORT.

## 1. Mục tiêu và căn cứ

Đầu vào: [audit cấu hình](../../reviews/config_env_audit_20261204/REPORT.md), [inventory218source/20config](../../reviews/config_env_audit_20261204/inventory.json), CODEX_HANDOFF.md và source hiện tại. Kế hoạch phối hợp với [full-controller migration Qwen3.8](CM4_QWEN38_IDENTITY_ROLE_MIGRATION_20261204.md), không thay các gate chất lượng/vận hành của kế hoạch đó.

Mục tiêu: đổi tài khoản hoặc chọn model/profile cho run mới từ cấu hình tập trung, không tìm-sửa literal trong nhiều module; mọi tầng nhìn thấy cùng giá trị hiệu lực. Giữ khả năng inspect/collect/recovery của run cũ, nguồn/hash/offsets và accounting.

Không gom toàn bộ literal vào env. Phân rõ: lựa chọn theo máy/tài khoản trong `.env`; model/runtime policy trong profile có version; evidence/pin/quota đã cấp trong sealed plan. Đổi model ID không tự làm tokenizer, GPU hay index tương thích.

Tiêu chí tổng: target giả thứ hai chuẩn bị và đi xuyên các lookup bằng fake provider mà không sửa source; config hiệu lực không còn override âm thầm; plan cũ giữ target/model/cost cũ khi `.env` đã đổi; secrets không đi vào package/log/fingerprint.

## 2. Thiết kế cấu hình chốt cho triển khai

### 2.1 Một entry profile để tránh tự tạo thêm cấu hình phân tán

`.env` mặc định vẫn là `pipeline_v2/.env`; CLI mới có `--env-file` và `--config`. `COLIEE_CONFIG` chọn một deployment profile JSON. Profile này tham chiếu các profile có version cho controller, embedding, reranker và run policy. Người vận hành đổi một lựa chọn cấp cao, không phải phối hợp nhiều biến model/revision/tokenizer độc lập.

Ví dụ giao diện dự kiến, chưa được runtime hỗ trợ:

```dotenv
COLIEE_AUTH_MODE=sdk_profile
MODAL_PROFILE=<profile-sdk-local>
COLIEE_CONFIG=pipeline_v2/configs/runtime/current.json
```

`MODAL_PROFILE` là tên profile local nên có thể khác giữa máy. Deployment profile giữ workspace/environment thực cần đối chiếu, CPU/helper app/class/method, input/state/cache volumes và owners dict. Nếu process có `MODAL_ENVIRONMENT` khác profile thì dừng với lỗi rõ; không chọn một bên âm thầm. Profile deployment không chứa tên SDK profile của người khác.

Với `token_pair`, hai token lấy từ process/.env local; workspace được kiểm ở preflight. Với `sdk_profile`, bootstrap bỏ token env khỏi môi trường con mà nó quản lý trước khi SDK khởi tạo; không sửa shell/profile toàn máy. Không trộn một token từ process với token còn lại từ file: cặp credential phải cùng nguồn, nếu không đủ cặp thì lỗi. Auth mode bắt buộc tường minh cho entrypoint mới; lệnh legacy giữ semantics cũ.

### 2.2 Một loader, hai thời điểm sử dụng

- Prepare mới: CLI tường minh → process env → file `.env` được chọn → default không bí mật. Profile giải quyết từ entry config; kiểm schema/type/range/unknown keys, dependency và xung đột. File env được chỉ định mà thiếu phải báo lỗi, không bỏ qua. Giá trị rỗng có ý nghĩa theo field, không dùng chung quy tắc blank-retains-secret của loader cũ.
- In/read-only local `config check` chỉ xuất effective config đã loại secrets và nguồn của mỗi field; không import Modal deployment, tải model hoặc gọi network. Lệnh mới dự kiến, chưa có sẵn ở thời điểm lập plan.
- Execute/resume/collect: dùng target/model/policy/pins đã seal. `.env` chỉ cung cấp auth để truy cập đúng workspace đó và các local-path override được cho phép; không đổi semantics của run. Auth không khớp target thì chặn trước spawn.
- Bootstrap phải chạy trước SDK/deployment import; không đặt `load_env()` ở một module được import quá muộn. Không gọi `getenv` rải rác trong worker hoặc validator.

### 2.3 Object hiệu lực và fingerprint

Loader trả một cấu hình bất biến về mặt sử dụng, gồm deployment target, model identities, run policy và local resource settings. Snapshot không có secrets được ghi vào plan/spec, có schema version và provenance field. Những module phía sau nhận object/section tường minh.

Phân fingerprint model/encoding, retrieval policy và execution deployment; đổi profile SDK local/cache path không làm mất khả năng dùng corpus cache hợp lệ. Function ID, workspace/environment và deployment-source digest phải nằm trong execution binding; model revision/tokenizer/template/runtime contract trong model binding. Root Windows tuyệt đối không nằm trong portable semantic identity; paths trong package là repo-relative, local mapping giữ riêng. Không hash credential hoặc ghi giá trị credential vào provenance.

Giá trị entry config `current.json` chỉ được resolve ở prepare; worker nhận bản sao nội dung đã seal, không mở lại alias `current.json` trên máy khác. Bundle phải chứa transitive profile dependencies bằng allowlist/schema, chặn `.env`, `.env.*`, `.git`, `.aws`, symlink/path escape và field credential. Chỉ cho phép upload template `.env.example` nếu thực sự cần, mặc định không đưa vào runtime bundle.

### 2.4 Function pin không còn phải sửa source khi redeploy

Profile khai báo app/class/method; function IDs là kết quả xác minh deployment, không tự bịa hoặc mặc định theo account cũ. Quy trình có hai giai đoạn: Codex prepare gói/config chưa có quyền execution; AG deploy và tạo receipt function IDs/source/model/workspace/environment thực; bước bind/finalize tạo sealed execution plan mới từ receipts. Sai hoặc thiếu pin thì không READY. Không sửa plan đã seal tại chỗ. Các ID khai báo tường minh trong target import phải được đối chiếu actual preflight.

## 3. Các đợt triển khai, scope và gate

| Đợt | Phần việc / file ownership dự kiến cho implementer | Điều kiện nghiệm thu |
|---|---|---|
| C0 — kiểm kê và bảo vệ legacy | Main chốt entrypoints mới/legacy, baseline effective settings, dependency/code pins, artifact cần inspect/collect; dùng inventory audit | Danh sách consumer, giá trị hiện hành và allowlist literal lịch sử; không thay source/config cũ để làm baseline khớp |
| C1 — loader và profile schema | `pipeline_v2/configuration/` mới; `configs/runtime/`, `configs/models/`, `configs/policies/` mới; `.env.example`; CLI bootstrap mới | Check local không network; precedence/auth/empty/unknown/type/range/path tests đạt; import không side effect |
| C2 — target/account/storage | `cm4_modal_runtime/handoff_prepare.py`, `handoff_operator.py`, `campaign.py`, `fresh_case.py`, native/spec/bundle và các current services được trace; deployment `modal_cm4_runtime/app.py`; controller/helper lookups, query replay generation, evaluation | Target thứ hai đi prepare→spec→fake-worker→collect; không còn account/main/app/volume literal quyết định target trên đường mới; sai workspace/ID chặn trước spawn |
| C3 — controller profile dùng chung | `agent_harness/modal_qwen.py`, `context_manager_v2/live.py`, `prompt_profiles.py`, worker/native/effects/raw capture và deployment transport theo kế hoạch3.8 | Render/count/fit/send/receipt/cache/recovery cùng profile; giữ3.6 baseline riêng; thêm3.8 với pins thật theo kế hoạch model, không thêm router theo phase |
| C4 — CM4 policy và local resources | `runtime_profile.py`, query options/engine budget consumers, fresh budgets; Qdrant sidecar/compose; local fast cache/workers/poll settings | Bỏ dùng probe512 rồi override1024; profile CM4 tự đủ; một cap được truyền xuyên; local URL/ports đồng bộ; thay resources không đổi corpus fingerprint |
| C5 — entrypoints còn lại và tài liệu | M3 CLI/deploy adapters, embedding/reranker consumers cần nối loader; runbook, README, handoff và config reference | Mọi entrypoint active được phân loại và xử lý; config/hardcoded scan còn lại có lý do; legacy CLI/receipts không bị đổi semantics |
| C6 — gói và bàn giao AG | Main nghiệm thu bundle closure/config pins, local tests/review, lệnh deploy/preflight/bind/smoke/run/collect | Local gate và package gate đạt; AG có gói/lệnh cụ thể, không yêu cầu chỉnh literal Python bằng tay |

C1→C2→C3→C4→C5→C6 là thứ tự chính; không triển khai song song các file shared. Trong C3, trước hết chứng minh refactor giữ profile3.6 hiện hành, rồi thêm treatment3.8 theo gate của kế hoạch migration. Tách kết quả thay cấu hình khỏi kết quả đổi model. Không tạo một bộ profile3.8 thứ hai độc lập với kế hoạch migration.

### Phạm vi cụ thể cần giữ trong từng đợt

- C2: tách validator target mới khỏi `account_migration.validate_target` cố định. Old migration/retry guards tiếp tục đối chiếu đúng historical account/IDs. Đổi storage namespace không phải reset owner/grant: nếu có dữ liệu cần chuyển thì lập manifest/copy/verify/explicit adoption riêng trước khi chạy; không tự chuyển data trong refactor.
- C3: giữ exact model/revision/tokenizer/template hashes, runtime image/version, structured-output policy, GPU assertion, context/output caps trong profile tương ứng. Target account không được tự làm lỏng kiểm model; model profile không ghi function ID dùng chung mọi account. Model metadata chưa xác minh thì profile ở trạng thái chưa sẵn sàng, không dùng `main/latest` thay pin.
- C4: baseline vẫn8500 input/1024 output, pool50/top10, embedding/reranker và retrieval policy hiện hành. Kiểm input+output+template overhead theo context thật. Cho phép profile mới có caps khác sau khi validate và cấp quyền run mới; không hardcode lại các giá trị baseline trong generic validator. Allowance config là yêu cầu, grant/remaining usage mới là quyền thực thi; env không tăng quota run đang chạy.
- C4: `.env` có thể override local cache/workers/ports theo allowlist, có field provenance. URL local và sidecar container là hai section riêng; giữ loopback guard. Không đưa Qdrant máy Windows vào Modal. Runtime policy RRF/pool/batch/tolerances phải đi cùng cache binding phù hợp, không đổi giữa lượt.
- C5: configs embedding/lexical/sparse hiện có đã chứa nhiều cấu hình hợp lệ. Chuyển nguồn cấu hình cho execution mới mà giữ exact encoding, tokenizer lock, vectors/index và corpus seals; không rebuild/re-embed. Lịch sử của M0–M6/probe và settings fixture không cần tự động env hóa. `.codex` thuộc coding agent, ngoài phạm vi env của pipeline.
- C5: `deploy_modal.parse_env/build_environment` và code hashed của các M3 artifacts có thể đang thuộc upstream compatibility map. Không sửa trực tiếp helper/validator legacy rồi kỳ vọng corpus cũ vẫn load. Ưu tiên adapter/entrypoint mới và verified legacy source closure; thay binding cần version/receipt mới, không cập nhật hash cũ cho qua kiểm tra.

## 4. Ma trận kiểm thử bắt buộc

| Nhóm | Trường hợp / bằng chứng |
|---|---|
| Loader/auth | CLI/process/file/default; duplicate/unknown/empty/type/range; sdk_profile có stale shell token; token pair thiếu hoặc đến từ hai nguồn; giá trị secret sentinel không xuất hiện trong stdout/error/config/package |
| Target | Hai fake workspaces, ít nhất một environment khácmain; deploy/lookup controller+embedding+reranker+CPU và volumes/owners/evaluate dùng đúng section; tên SDK profile local khác workspace vẫn hợp lệ nếu actual identity đúng |
| Freeze và tương thích | Prepare với cấu hình A, đổi `.env`/aliascurrent sang cấu hình B rồi resume/collect vẫn dùng cấu hình A; fake identity sai bị chặn; đọc old exact manifests/receipts/checkpoint bằng legacy path; không clear grants/unknown calls |
| Model/cost | Hai profile giả khác tokenizer/template/count/context; mọi phase và query helper theo admitted profile; mismatched receipt rejected; binding/cache không trộn model hoặc account; retries/failure/unknown vẫn cộng slot/token/latency đúng |
| Caps/policy | JSON effective và actual Engine payload/provider max_tokens bằng nhau; boundary context/input/output; thay cap trong profile mới không bị constant cũ ghi đè; cumulative allowance/grant không reset khi resume |
| Resources/relocation | Đổi Qdrant port: config/health/client/snapshot đồng bộ; localhost/remote guard; cache workers hợp lệ; Windows→Linux relocation không đổi semantic identity; profile closure đủ và từ chối credential/path escape |
| Regression/source | Pipeline source/hash/offset refs và decisions trên deterministic fixture không đổi do refactor; focused tests của module bị ảnh hưởng và actual Engine/worker integration bằng fake provider. AST parse hoặc schema PASS riêng không đủ nghiệm thu |

Tester viết tình huống độc lập trước, kiểm lại code cuối. Dùng `.venv/Scripts/python.exe`, không gọi inference/deploy để thay local tests. Chỉ broaden test suite khi code chạm rộng hơn hoặc có failure cần giải thích.

## 5. Tương thích và rollback

Tạo config schema/spec/launch version mới khi contract thay đổi. Không fallback run mới sang global3.6/default account khi thiếu field. Unknown version từ chối rõ; historical versions chỉ qua exact compatibility adapter/code được xác minh, không tự cấp execution từ quyền inspect/collect.

Giữ package/checkpoint/receipt cũ bất biến. Trước refactor xác minh có thể chọn exact code/config theo bundle cũ cho collect/recovery; nếu không có artifact cần thiết thì báo blocker, không hotpatch historical hash. Adapter mới không được sửa hoặc suy diễn lại model identity trong receipt cũ.

Rollback là chọn profile/package cũ cho run mới hoặc dùng exact sealed execution khi quyền recovery còn hợp lệ. Không đổi model/account giữa run đang admitted; unknown provider calls tiếp tục unknown cho đến khi có receipt, không resend để thử cấu hình.

## 6. Giao việc và bàn giao

Main giữ kiến trúc/schema/quyết định nghiệm thu. Với mỗi đợt đáng kể: giao implementer scope/file rõ; tester độc lập chỉ sửa test; dùng tester_advanced thay tester khi review state/cache/resume/accounting. Tối đa hai subagent; không cho hai agent sửa cùng file. Ownership bảng trên là dự kiến, cần chốt theo source cuối trước giao việc.

Codex triển khai/local/package/lệnh. AG/user deploy, hydrate actual identity/pins, smoke và inference theo gói được chuẩn bị; local config refactor không tự mở quyền Modal. Gói có README thao tác: đổi account, chọn model, kiểm effective config, prepare/bind, đổi local port, collect run cũ. Không yêu cầu operator sửa function IDs/hash trong source.

Kết quả cuối: shared loader/schema; profile ví dụ không secret; active consumers đã nối; tests/report; new sealed package/version khi cần; runbook/lệnh AG. Báo riêng code hoàn tất, local validation, remote validation và chất lượng model. Quality/cost3.8 theo kế hoạch migration, không suy ra từ việc config tests PASS.

## 7. Trạng thái hiện tại

Đã triển khai loader/profile/schema và configured runtime theo báo cáo cập nhật đầu trang. Những check/review bên dưới ghi nhận lúc lập kế hoạch; kết quả nghiệm thu triển khai xem REPORT. Không thay source/hash của gói lịch sử. Lệnh query-replay retry cũ giữ trạng thái riêng; không dùng kế hoạch này làm lệnh chạy hoặc lý do resubmit.

Review độc lập `tester_advanced`: chưa thấy blocker trong kế hoạch; đây là review tài liệu/source, chưa chứng minh runtime. Đã kiểm liên kết nội bộ của plan và UTF-8. `git diff --check` chưa chạy được do Git báo không ở work tree, kể cả khi truyền explicit git-dir/work-tree; không ghi nhận PASS cho check này.
