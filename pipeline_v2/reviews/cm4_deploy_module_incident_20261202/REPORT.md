# CPU startup import failure — 02/12/2026

**Kết quả AG báo sau deploy:** v10 lúc14:32:35+07 đã import/startup thành công và call đang pending được điều phối vào execute. Lỗi module `app` đã qua theo log AG. Sau đó call terminal failure ở contract audit, được xử lý riêng tại [báo cáo lỗi thứ tự helper](../cm4_source_contract_order_20261202/REPORT.md). Đây không phải bằng chứng pipeline đã gọi model hoặc hoàn thành. Phần “chưa deploy” bên dưới mô tả lượt Codex kiểm local trước khi AG áp dụng.

**Phạm vi hiện hành:** User chốt **“ko cần cứu, hết lỗi là đc”**. Bỏ việc cứu/collect call cũ khỏi mục tiêu. Nghiệm thu phần sửa lỗi dựa trên lệnh deploy đúng module và metadata import bằng SDK; không lấy việc input cũ chạy lại làm điều kiện đạt. Các phân tích cứu/hủy bên dưới là lịch sử phương án, không phải công việc đang giao. Chưa deploy hoặc xác minh container cloud khởi động thành công; AG áp dụng lệnh đã sửa ở lần deploy tiếp theo. Receipt cũ giữ nguyên.

**Lỗi nằm ở lệnh deploy do Codex tạo.** `modal deploy .../app.py` nạp source như module `app`; image chỉ có `/opt/cm4/pipeline_v2` và `include_source=False`. Đường import đúng là `pipeline_v2.deployments.modal_cm4_runtime.app`. Sửa lệnh thành:

```powershell
.\.venv\Scripts\modal.exe deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
```

Lệnh trên là cú pháp đúng cho deployment tiếp theo, **không phải cam kết redeploy sẽ cứu input đã xếp hàng** và không phải chỉ dẫn tự chạy lại submit.

## Evidence và phạm vi xác minh

- User chuyển báo cáo AG: CPU v9 startup lặp `ModuleNotFoundError: No module named 'app'`, call `fc-01M8TQHZE99JFWHC7FEZ6AZ0HD`, input `in-01M8TQHZF2AESWH8DE4P0SP7A5`, PENDING/backlog1; chưa thấy target run/fence mới. Đây là snapshot AG cung cấp; Codex chưa thực hiện RPC để xác minh trạng thái remote hiện tại hoặc lưu raw logs cloud riêng.
- Local admission/submission thật tồn tại trong `cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68/execution/`, đúng bundle9f37, child `cpu-survey-053591-B-continue-20261202-01`, stage `live-checkpoint`. Không xóa/sửa các receipt này.
- SDK Modal1.5.3 local: `cli/import_refs.py:89–95` dùng `inspect.getmodulename` và `spec_from_file_location` cho file path; `_utils/function_utils.py` chọn bare module cho file và tên package cho module mode; `_runtime/user_code_imports.py:509` gọi `importlib.import_module(function_def.module_name)`.
- Test thực thi chính importer/FunctionInfo SDK, không gọi deploy/client: file mode tạo `app`, module mode tạo `pipeline_v2.deployments.modal_cm4_runtime.app`.
- Tài liệu chính thức yêu cầu module mode cho source package: [project structure](https://modal.com/docs/guide/project-structure), [deploy CLI](https://modal.com/docs/cli/latest/deploy).

Root cause local phù hợp trực tiếp với log AG. `backlog=1`, không có runner hoặc graph rỗng không tự chứng minh toàn bộ lịch sử chưa có execution. Không kết luận tổng phí Modal bằng0; chỉ chưa có evidence model call theo báo cáo AG.

## Đã sửa

`handoff_prepare.py` sinh `deploy_cpu` với `deploy -m pipeline_v2.deployments.modal_cm4_runtime.app`; runbook chung được sửa. Runbook9f37 đã gắn cảnh báo không chạy lại vì package đã admitted.

Không sửa manifest/plan/commands/complete/admission/submission của gói9f37. Sửa producer làm current worktree khác pins cũ là điều dự kiến; gói này không còn được current-worktree inspect/upload/submit chấp nhận. Tuy nhiên **collector vẫn kiểm được gói cũ**: nhánh inspection không yêu cầu worktree chỉ chấp nhận một trong hai dạng command đã biết, còn toàn bộ artifact seals/caps/plan derivation vẫn kiểm. Không nhận argv tùy ý, không tạo quyền resubmit, không bỏ call/receipt checks.

## Phân tích call pending trước khi user bỏ mục tiêu cứu

**Phương án cũ, đã bỏ theo yêu cầu user:** thử một lần corrective CPU deploy bằng module mode và theo dõi call đã lưu. Không tiếp tục dành công việc cho việc cứu input này. Khi áp dụng deployment mới, không coi input cũ được sửa theo là điều đã được chứng minh.

[deploy_scope.json](deploy_scope.json) xác nhận so với224 code pins của9f37, chỉ `handoff_prepare.py` đổi (producer/operator local); CPU app và code chạy pipeline không đổi. Không cần build/upload bundle mới chỉ để sửa cách gọi deployment. Source child vẫn lấy đúng sealed bundle9f37. Đây không phải quyền nới source pin cho code solver/runtime khác: nếu phát hiện drift khác thì dừng trước deploy.

Review SDK độc lập xác nhận `_Invocation.create` gửi function ID/input, còn server cấp `function_def` cho container. SDK không chứng minh input pending đã pin definition cũ hay có thể dùng definition mới. Cùng function ID sau redeploy không giải quyết câu hỏi này.

`FunctionCall.get_call_graph` được SDK ghi rõ best-effort, không real-time; `cancel` ACK không chứng minh tất cả worker đã kết thúc. Do đó không hủy rồi lập tức gửi lại mặc định. Quyền user “Cho luot moi” trước đây áp dụng cho generation95, không tự chuyển thành quyền hủy/thay CPU invocation này.

Hai đường xử lý cần phân biệt:

| Đường | Điều kiện / evidence cần có | Hành động chưa được thực hiện |
|---|---|---|
| Giữ call, sửa deployment | Deploy đúng module; theo dõi chính saved call. Chỉ kết luận cứu được nếu task của call đó import package thành công/execute nhận đúng source contract | Codex chưa redeploy; chưa biết queued input có nhận definition mới |
| Hủy và replacement có kiểm soát | Có quyền hủy/thay thế rõ; giữ receipt cũ; xác nhận old call terminal, mọi task kết thúc, CPU idle; kiểm cả5 source grants, successor fence/tip grant và target run/checkpoint/effects/helpers | Chưa cancel, chưa tạo replacement admission/launch, chưa xả owner/fence |

Nếu đã có successor fence hoặc run state, không clear để gửi input mới; phải dùng same-input restart hoặc continuation phù hợp trạng thái thật. Nếu xác minh được old input kết thúc trước execute, có thể chuẩn bị replacement giữ cùng source/caps sau quyết định vận hành; không xóa admission cũ để làm submit hiện có chạy lại.

Collect chính call đã lưu vẫn dùng:

```powershell
$env:MODAL_PROFILE = 'vanmmm400'
$env:MODAL_ENVIRONMENT = 'main'
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff collect --package 'G:\Git\coliee-case-retrieval\cache\cm4-prepared\a2c06ca12d4870c03e123e63-652d3e13ec68'
```

Collect chỉ chờ/lấy cùng call, không sửa được startup deployment. Không chạy lại `preflight`/`submit` trên gói admitted để thử.

## Kiểm tra

[validation.json](validation.json)/[log](validation.log): các test importer thật, command generation, legacy sealed collection, tamper/caps, operator no-resend. Test negative legacy plan vẫn bị từ chối cho execution mới. Đã kiểm trên gói9f37 thật với `require_worktree=False`, hashes của complete/plan/commands/manifest/admission/submission không đổi. Một lượt test importer ban đầu dùng nhầm thuộc tính `_spec.include_source` không có trong SDK; đã bỏ assertion đó, giữ test trực tiếp module identity.

Không RPC/deploy/upload/cancel/submit/inference bởi Codex trong đợt hậu kiểm này. Không đóng gói lại hoặc cấp allowance mới; remote lifecycle và quyết định xử lý call đang pending còn mở.
