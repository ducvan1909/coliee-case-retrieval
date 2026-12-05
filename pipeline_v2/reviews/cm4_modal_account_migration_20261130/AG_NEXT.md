# AG — ngừng input cũ và nhận diện runtime tài khoản mới

Backup đã hoàn tất. **Không chạy lại export checkpoint hoặc snapshot.** Gen300 và snapshot đã có local; các bước sau chưa chuyển dữ liệu, chưa chạy inference và chưa cho phép submit pipeline trên tài khoản mới.

## 1. Ngừng đúng input cũ sau backup

Thực hiện trên profile cũ `aitestvip1`, không có worker/container hoặc operator khác chạy lại nguồn. Giữ toàn bộ owner/grants cũ.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.fence_source --confirmed-no-active-workers
if ($LASTEXITCODE -ne 0) { throw 'Old input cancellation needs inspection; preserve audit, no cutover or retry.' }
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Tool kiểm backup/seal/latest300 và đúng old owner, chỉ gọi `cancel(terminate_containers=False)` cho `fc-01M8N28TZ6B67MDT50NG2YKYSP`, rồi kiểm latest còn nguyên. Không pop owner/grants, không stop app rộng. Kỳ vọng `SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED`, lưu `cache/cm4-account-old-fence-20261130`.

Tool cũng ghi workspace nguồn bằng authenticated metadata lookup. Target guard sau đó so với workspace thật này; đổi tên profile của tài khoản cũ không vượt được kiểm tra.

Đây là cancellation acknowledgment, không giả là quan sát terminal receipt hoặc biết billing. Sau lỗi/ack mất kết nối không chạy lại mù: giữ admission/failure để đối soát. Không submit target khi input cũ chưa được fence hoặc đang có worker cạnh tranh.

Trước target **inference**, vẫn cần xác nhận input cũ terminal/quiescent riêng; các bước deploy/metadata bên dưới chưa cấp quyền inference, kể cả đã có ACK và0 container.

## 2. Người dùng đăng nhập tài khoản mới

Người dùng thực hiện tương tác trình duyệt, không gửi token vào chat:

```powershell
.venv/Scripts/python.exe -m modal token new --profile cm4-new --activate
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal profile list --json
```

Xác nhận `cm4-new` trỏ workspace mới, không chỉ là alias khác của tài khoản cũ. Ghi tên workspace và environment thật. Các lệnh dưới chỉ chạy **sau login**, chưa có login thì dừng tại đây. Không có token environment overrides; tool sẽ bác mà không in credential.

## 3. Kiểm danh tính trước deploy

Điền đúng workspace/environment đã xác nhận. Giá trị placeholder cố ý làm dừng để tránh deploy nhầm account:

```powershell
$acctProfile = 'cm4-new'
$acctWorkspace = '<WORKSPACE_MOI>'
$acctEnvironment = '<ENVIRONMENT_THAT>'
if ($acctWorkspace.StartsWith('<') -or $acctEnvironment.StartsWith('<')) { throw 'Fill the verified target workspace and environment first.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.target_runtime --profile $acctProfile --workspace $acctWorkspace --environment $acctEnvironment --identity-only --output cache/cm4-account-target-identity-20261130.json
if ($LASTEXITCODE -ne 0) { throw 'Authenticated target differs; no deploy.' }
```

Lookup danh tính chỉ gọi metadata API; không chạy model. Nếu output đã tồn tại thì đọc và báo, không overwrite hoặc tạo namespace khác để bỏ guard.

## 4. Deploy bốn app vào environment đã xác nhận

```powershell
.venv/Scripts/python.exe -m modal deploy --env $acctEnvironment -m pipeline_v2.deployments.modal_qwen36_27b.app
if ($LASTEXITCODE -ne 0) { throw 'Controller deployment failed; stop.' }
.venv/Scripts/python.exe -m modal deploy --env $acctEnvironment pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py
if ($LASTEXITCODE -ne 0) { throw 'Embedding deployment failed; stop.' }
.venv/Scripts/python.exe -m modal deploy --env $acctEnvironment -m pipeline_v2.deployments.modal_cm4_reranker.app
if ($LASTEXITCODE -ne 0) { throw 'Reranker deployment failed; stop.' }
.venv/Scripts/python.exe -m modal deploy --env $acctEnvironment -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deployment failed; stop.' }
```

Giữ model/revision/protocol, app/class/Volume names và GPU cấu hình hiện hành. Bốn app ở account mới độc lập với account cũ. Chưa upload tar12GB/snapshot5GB hoặc chạy canary/inference; deploy/build có thể có thời gian/chi phí riêng, ghi số thực tế nếu có. CPU app sẽ còn cần cập nhật sau khi runner migration gen300 được tích hợp; deploy bước này chỉ để nhận diện endpoint mới.

## 5. Seal metadata bốn IDs mới rồi dừng

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.target_runtime --profile $acctProfile --workspace $acctWorkspace --environment $acctEnvironment --output cache/cm4-account-target-20261130.json
if ($LASTEXITCODE -ne 0) { throw 'Target endpoint capture failed; no inference or submit.' }
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Tool hydrate metadata bốn endpoints, không gọi `generate/encode/score/execute`. Kỳ vọng4 function IDs khác nhau và khác source IDs, `new_model_requests:0`, `migration_execution_authorized:false`. Gửi target record, identity record, fence audit, deployment outputs/timings và final app/container state về Codex.

Không sửa constant IDs, old manifests/plan/cache, xóa grants, dùng old recovery377/1029 hoặc submit run cũ trên account mới. Codex cần bind current execution IDs riêng và chuẩn bị migration spec cho **accepted pending action98**. Request98 đã success/received, nên không gửi lại, không append `request_reconciled` và không cộng lại cost/exposure. Giới hạn còn931 controller requests/7 embedding/8 reranker, không reset vì Dict account mới rỗng.
