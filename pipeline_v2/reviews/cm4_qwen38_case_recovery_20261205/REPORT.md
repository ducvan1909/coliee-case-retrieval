# Query case 053591: configured cloud gate failure và successor — 05/12/2026

Run `cpu-qwen38-053591-current-20261205-01` **thất bại trước survey/provider**. Không có prediction. Đây là lỗi orchestration host của gói Codex bàn giao, không phải lỗi suy luận Qwen3.8. Không sửa run cũ thành PASS.

## Nguyên nhân và khoảng trống kiểm thử

`configured_service.execute_configured()` tạo configured spec v2 hợp lệ rồi gọi `runtime.run_native()`. Hàm runtime chưa có nhánh configured v1/v2 nên đi vào legacy gate đòi `work/preflight.json` và `recorded.json`. Configured path không tạo hai file legacy đó; CPU function ném FileNotFoundError trước khi spawn worker.

70 tests và actual worker prepare ở gói trước có PASS nhưng actual proof gọi thẳng `worker.execute`, bỏ qua coordinator → runtime gate. Dry-run cũng không execute cloud coordinator. Chúng không đủ để chứng minh đường orchestration thực. Bộ kiểm bổ sung phải đi qua service và actual `run_native`, cùng subprocess thực cho preflight và negative guards; không giải quyết bằng tạo giả file PASS.

## Bằng chứng đã đọc trực tiếp

`PREDECESSOR.json` khóa bằng chứng từ read-only Modal export, source launch và local admission/submission. `predecessor-state/` giữ đúng năm file của run cũ:

- Generation1 + seal: reason `configured_initialized_before_provider`, chỉ `work/configured-spec.json`, không stores/tails/ledger/effect admission.
- Spec blob nguyên bản.
- Failure diagnostic FileNotFoundError cho legacy preflight và Qdrant tail log.

Call `fc-01M91ZQWM0WNBWF92G6AME24ZC` có graph FAILURE, không child. CPU container task đã kết thúc; **task/container status SUCCESS khác input/call FAILURE**, không nhầm hai mức này. Read-only get cùng call tái hiện FileNotFoundError. Owner/grant/fences cũ và checkpoint được giữ nguyên. Số model/helper requests0 dựa trên call failure trước spawn worker và exact pre-provider checkpoint; không dựa riêng vào GPU log trống.

## Sửa runtime và index lifecycle

- Runtime explicit configured v1/v2 branch; helper kiểm manifest hash, full spec reconstruction/source/receipts, authorization và controller ceiling. Không rơi vào legacy gate, không bỏ validation.
- Coordinator kiểm helper **trước** Qdrant và runtime kiểm lại trước worker.
- Sau cold restore/full vector verification: lưu Qdrant snapshot + verified receipt, commit và tìm lại bằng data binding trước provider. Snapshot hit vẫn kiểm database schema/count/version với configured resources. Save/commit/discovery lỗi thì dừng.
- Progress logs có extract begin/end, validation, snapshot lookup, restore batches, save/commit/discovery và worker launch. Không phỏng đoán agent đang ở survey chỉ từ trạng thái CPU pending.

Run cũ chưa lưu snapshot, scratch Qdrant đã bị xóa khi exit. Không có cách khôi phục index trong scratch đã mất từ checkpoint chỉ chứa spec. Successor có thể phải cold restore một lần nữa; bản sửa lưu snapshot sau khi kiểm xong để những lần tiếp theo dùng lại. Thời gian khoảng41phút36giây của run cũ bao gồm extract/verify/restore; chưa có telemetry tách từng phần.

## Successor và owner không bị reset

Successor cố định `cpu-qwen38-053591-gatefix-20261205-01`, stage `configured-recovery`. Cùng query case, model/config/policy/caps và corpus; sửa host runtime/index lifecycle, không đổi retrieval hoặc model prompts của gói cũ. Vẫn fresh từ trước survey vì predecessor chưa bắt đầu survey.

Recovery chỉ hợp lệ với exact proof hash trong module. AG trước deploy/bind/upload/submit và CPU service trước/sau grant kiểm lại terminal task/call failure, graph không provider child, toàn bộ state inventory/hash và old owners/grants/no takeover. Có thay đổi, unknown hoặc successor đã admit/state tồn tại thì chặn, không redeploy hay resend.

New authenticated once grant **mang đúng owner cũ đang giữ**, không xóa/ghi đè global owner và không thay grants cũ để vượt gate. Fixed successor fence + atomic operator fence ngăn clone/race; admission thiếu call ID là unknown; saved call chỉ collect. Known terminal successor mới được ghi terminal marker và trả global CPU slot theo cơ chế hiện có; evidence/grants của predecessor vẫn còn. Unknown giữ slot để kiểm tra.

Provider allowance giữ controller1109/embedding46/reranker24, predecessor dùng0; không reset giữa phase/restart hoặc mở thêm quota. Chi phí CPU/bootstrap failed run phải giữ riêng, không coi0modeltokens là0cost. CPU billed seconds/idle/money hiện unknown; AG ghi elapsed và bill thực nếu có.

## Bundle và lệnh

Chỉ deploy CPU; giữ controller/helper targets đã pin. New overlay/manifest/spec upload nhỏ; base archive12,428,840,960bytes đã VERIFIED_REMOTE_BYTES trên chính `ducvan122006/main` được tham chiếu bằng immutable archive reference từ upload cũ. Không upload lại12GB hoặc trỏ sang account cũ. Extraction vẫn kiểm mọi file theo base/overlay manifest.

Local preparation và actual isolated preflight/test results: xem VALIDATION/READY, ACTUAL_NATIVE_PREFLIGHT.json và FINAL_TESTS.txt. Local PASS không chứng minh cloud throughput, model semantics, full-run completion hoặc F1. Codex không deploy/inference hay mutate remote owner/grant trong lượt này; chỉ read-only export evidence.

Actual final bundle preflight đã đi qua **production `runtime.run_native` → isolated Python subprocess → real worker prepare**: PASS,5462input tokens,0provider; legacy preflight/recorded files không tồn tại. Shim chỉ chặn mọi provider lookup/collection, không thay logic worker. Kiểm service → actual run_native → subprocess riêng dùng fake Qdrant/extraction/checkpoints và child receipt; không gọi đó là full cloud/index trajectory. Cold snapshot save/commit/discovery rồi snapshot-hit/resources forwarding đã kiểm ở đường service.

Recovery review độc lập có15tests mới kiểm exact proof/zero prefix, retained owner/allowance, atomic grant và same-call takeover, thay đổi state/task/graph, chặn redeploy khi successor fence/state tồn tại. Generic operator15tests giữ one-shot/unknown/raw-result semantics. Các con số test đầy đủ/skips trong VALIDATION. Một lần thử broad test cũ `test_delta_worker` không chạy được vì fixture đòi source lịch sử `cm4_review_replay/adapter.py` đã xóa; không sửa fixture ngoài phạm vi, không tính nó là PASS. Một tên module snapshot gõ sai đã đổi sang `test_snapshot_reuse`. Không có model/provider request ở các lần lỗi local này.

Bộ kiểm cuối: **109 test invocations,107PASS và2skip** (Windows không có quyền tạo mount symlink); không failure/error. File cloud-gate import fixture test class nên trong15invocations của module có6test mới và9configuration tests kế thừa; không báo15test orchestration mới. Lần combined trước chạy trúng bản fixture negative snapshot chưa tách namespace nên FileExistsError; giữ TESTS_ATTEMPT_1.txt và sửa fixture bundle riêng, FINAL_TESTS.txt là lần chạy lại đã chốt. Không sửa production để bỏ qua kiểm snapshot.

Main đã chạy production recovery preflight chỉ đọc trên Modal sau khi khóa gói: exact task/call/state/owner checks PASS, successor fences/state chưa tồn tại,0remote writes/deploy/modelcalls. Đây là quan sát tại lúc kiểm; AG vẫn phải kiểm lại ngay trước các bước mới. Manifest cuối42006aca4b3e366032bcb405bfd25623dbaac027f2e93805457f48eab0852294, upload trước launch36,119,839bytes (không gồm archive12.43GB dùng lại).

Lệnh AG: [AG_RUN.md](AG_RUN.md). Không rerun original run_ag; collect original saved call chỉ trả lại terminal failure, không thể tiếp tục code mới trong call đó.
