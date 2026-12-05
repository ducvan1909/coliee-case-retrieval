# Kết quả tập trung cấu hình — 04/12/2026

Trạng thái: **Đã triển khai code và kiểm local. Không bàn giao AG trong lượt này, không deploy/upload/inference.**

## Thay đổi

| Phần | Đã xử lý |
|---|---|
| Loader/auth | Shared schema/loader, precedence rõ, strict keys/types/ranges, SDK profile/token-pair tách biệt; bỏ stale token trong child env, cặp token cùng nguồn; lỗi/provenance/snapshot không chứa secrets |
| Một điểm chọn cấu hình | `.env` chọn `COLIEE_CONFIG`; entry JSON tham chiếu model profiles và policy; CLI check/freeze offline; configured child nhận snapshot đã resolve, không đọc lại alias khác |
| Account/target | Spec mới `cm4-configured-fresh-v1`, target mới; lookup controller/embedding/reranker/CPU lấy app/class/method/environment/function pin cùng nguồn, đối chiếu actual workspace; storage CPU cũng lấy từ snapshot |
| Model/runtime | Profiled controller transport dùng đúng tokenizer/template/assets/context/GPU/runtime/receipt contract của run. Generic controller/reranker deployment recipes nhận explicit frozen snapshot. Giữ static validator API cho historical receipts |
| Token/retrieval | Engine nhận Budget tường minh; continuation payload, passage fit và fallback dùng budget thay vì cap global; worker truyền cả pool và review limits. Fresh configured settings không qua preset probe512 rồi override1024 |
| Resources | Cache/workers/poll/reconnect từ snapshot; Qdrant sidecar config/health/restore/snapshot/client dùng endpoint chung; local URL/Compose host ports có override kiểm xung đột |
| Seal/bundle | Snapshot/receipts nằm trong spec, transitive JSON profile closure có hash; config overlayv2 cho phép đúng runtime/model/policy profiles, giữ v1 restrictions; chặn env/credential files/path escape |
| State/recovery | Run-ID fence giữ config, same-call takeover giữ grant; không resend unknown. Configured identity/baseline tách local path mapping; giữ origin proof khi relocation, delta ghi explicit replacement; terminal saved-result dùng cùng marker/owner cleanup |

Tài liệu dùng cấu hình: [configuration/README](../../configuration/README.md). Kế hoạch nguồn: [CONFIGURATION_CENTRALIZATION](../../docs/plan/CONFIGURATION_CENTRALIZATION_20261204.md).

## Kiểm tra đã thực hiện

1. Tester độc lập:47 tests của ba suite cấu hình và M4, tất cả PASS. Bao gồm auth/secret sentinel, two-target/four-role lookup, function/source pins, immutable snapshots, bootstrap child nhận đúng profile, Qdrant URL/port conflict, Engine actual payload4000/512, portable identity, run fence và terminal cleanup.
2. Hồi quy `context_manager_v2`:435 tests,433 PASS và2 SKIP do source/artifact lịch sử không có. Discovery dùng package top-level `-t .`; lần gọi thiếu top-level trước đó lỗi relative import, không tính là PASS.
3. Main chạy21 tests worker/handoff/delta IPC/cache bridge/effect binding:19 PASS,2 SKIP. Không phát hiện regression trong các nhánh legacy được chạy.
4. Preflight **actual configured worker với corpus/tokenizer local thật**, patch toàn bộ Modal class/function lookup thành lỗi nếu được gọi: baseline8500/1024,pool50/top10 và alternative workspace/environment/apps/caps6000/512,pool7/top3 đều PASS. Initial payload lần lượt5442 và5440 tokens; chưa admission hay provider request. Bằng chứng source cuối: `actual-worker-0832372c2991-results.json` (hashes khớp toàn bộ source hiện tại). Các bản preflight trước còn giữ riêng, không dùng làm proof bản cuối.
5. Import ba deployment recipes CPU/controller/reranker bằng **Modal SDK local thật**, khóa `_Client.from_env` để chặn RPC:PASS. Đã sửa thứ tự image env trước các local-copy layers; đây là build-recipe validation, không phải remote image build/GPU smoke. Evidence: `sdk-recipe-check.json`.
6. AST227/227 source files PASS; không có trailing whitespace trong các file Python production mới; liên kết nội bộ của hướng dẫn/báo cáo đều tồn tại.47 config/M4 tests được Main chạy lại trên source cuối và lưu stdout ở `final-config-tests.txt`.

Lệnh test local chính:

```powershell
.\.venv\Scripts\python.exe -B -m unittest pipeline_v2.tests.test_configuration_centralization pipeline_v2.tests.test_configuration_integration pipeline_v2.tests.test_configuration_deployment pipeline_v2.tests.test_m4_modal_qwen -v
.\.venv\Scripts\python.exe -B -m unittest discover -s pipeline_v2/experiments/context_manager_v2/tests -t . -v
.\.venv\Scripts\python.exe -B -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_fresh_case_worker pipeline_v2.experiments.cm4_modal_runtime.tests.test_handoff_prepare pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_ipc pipeline_v2.experiments.cm4_modal_runtime.tests.test_cache_bridge pipeline_v2.experiments.cm4_modal_runtime.tests.test_controller_effect_binding -q
```

`validate_worker_local.py` tái hiện actual-worker preflight; output là **inventory local dùng cho kiểm thử**, không phải sealed execution package hay gói cho AG. Không thay manifest/seal/corpus/checkpoint lịch sử. Không cộng số lượt test lặp thành số test độc lập duy nhất.

## Review và lỗi đã sửa trong quá trình nghiệm thu

Review `tester_advanced` tìm được và đã sửa: CLI guard gọi hàm chưa được định nghĩa; child bootstrap làm mất profile được chọn; so sánh spec tuyệt đối khi đổi root; saved-result return bỏ qua terminal cleanup. Bổ sung immutable fence cho cùng run ID để config khác không tạo grant mới. Cấu hình source không đủ hoặc sai pin bị từ chối; không chỉ kiểm format hash.

## Phạm vi còn cố định có chủ đích

Historical migration/retry/probe và các CLI chạy artifact cũ giữ account/model/source/receipt pins theo hợp đồng cũ. Không thay toàn bộ literal trong các nhánh này thành env động. M3 source/config đã nằm trong corpus compatibility map được giữ; bootstrap M3 chỉ xử lý auth. Model/endpoint/policy của execution mới đi qua configured path; env mới không retarget historical plan.

Default model vẫn Qwen3.6, embedding/reranker và encoding/index hiện có giữ nguyên. Generic profile hỗ trợ chọn model cho run mới nhưng không tự xác nhận pin/GPU/chất lượng cho model khác. Full-controller migration3.8 và remote experiments vẫn thuộc kế hoạch riêng, chưa thực hiện trong lượt cấu hình.

Không chủ động đọc giá trị credential hoặc `.env` thật; không in/log/commit credential hay ghi chúng vào resolved snapshots. Không sửa `.env` thật. Không có gói AG, command deploy/upload, remote readiness hay quality/cost claim mới. Mọi số đo token ở trên là local prompt preparation; **provider requests/input/output/latency phát sinh đều0**, không có failure/retry provider cần bỏ qua.

Git `diff --check` vẫn báo không ở work tree dù `rev-parse` nhận đúng checkout; không ghi PASS cho lệnh đó. Thay thế bằng kiểm UTF-8/AST/whitespace của file mới và inventory hash trước/sau. Chi tiết file thay đổi được lưu ở `changed_files.json`; đây là diff so với audit của lượt trước, không đại diện toàn bộ dirty tree đã có sẵn.
