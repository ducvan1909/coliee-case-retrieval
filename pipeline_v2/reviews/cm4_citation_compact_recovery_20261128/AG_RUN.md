# AG — hủy call lỗi import, deploy module mode, canary mới

> **Đã hoàn tất: cancel APIack cjson1 (usage vẫn unknown), deployv3 modulemode, cjson2 received_stop/166output/policyverified/rawschemaPASS. Không chạy lại lệnh cancel/deploy/run bên dưới.** [Actual audit](../cm4_citation_compact_actual_20261128/REPORT.md). Bước tiếp là prepare pipelinecheckpoint với pins/budget mới, không tự resume terminalnamespace cũ hoặc nhập canaryaction.

Lệnh deploy file-path trong hướng dẫn trước là sai với image chỉ gắn file theo package và include_source=False. Lỗi đã được tái tạo offline: `app` không import được từ remote layout; `pipeline_v2.deployments.modal_qwen36_27b.app` import được. Giữ nguyên app.py/hash/policy/model/cap; sửa lệnh thành **module mode**.

**Cho phép AG hủy đúng call `fc-01M8H3KVPRSZEG12P8R2K9T0R9`**, đã có evidence startup crash-loop `ModuleNotFoundError: No module named 'app'`, rồi dừng task-194 đang poll call đó. Đây là xử lý deployment hỏng đã xác định, không hủy vì GPU chờ lâu. Không hủy app/container khác, không gửi thay thế trước khi API hủy đã ack và xác nhận client cũ dừng.

Codex chỉ chuẩn bị/kiểm local; không tự cancel/get/deploy/generate. Giữ nguyên cache/cjson1/admission/submission/lock/raw/results; không sửa seals, không xóa lock hoặc ghi statuscancelled giả. Recoveryreceipt lưu namespace riêng; APIack không được gọi là model terminalreceipt hay usage0.

## 1. Hủy đúng call và dừng client cũ

Tại G:\Git\coliee-case-retrieval, profileaitestvip1:

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/recover.py cancel --run-dir cache/cjson1 --out-dir cache/cjson1-recovery
if ($LASTEXITCODE -ne 0) { throw 'Cancellation not acknowledged; stop here, do not redeploy or submit a replacement.' }
```

Sau cancel APIack, dùng quản lý task của AG dừng **task-194 và đúng tiến trình probe con** nếu chúng vẫn poll. Chỉ dừng các process gắn cache/cjson1/callID trên; không kill toàn bộ Python. Kiểm task/process đã kết thúc trước khi dùng cờ --client-stopped bên dưới. Cờ là xác nhận của AG, không phải script tự chứng minh process đã chết. Nếu không thể xác định process, dừng và báo lại, không gửi probe mới.

Nếu cancel command bị gián đoạn/có recoveryrequest chưa ack: không chạy cancel lại tự động; có thể kiểm cùng call bằng `recover.py observe --run-dir cache/cjson1 --out-dir cache/cjson1-recovery`, không spawn call mới. Pending/terminal error/returnresult phải báo theo receipt thực; không tự gán cancelled. Có lateproviderresult thì lưu riêng recovery, không nhập action.

## 2. Kiểm local packaging rồi deploy đúng mode

```powershell
.venv/Scripts/python.exe -B -X utf8 pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/test_packaging.py -v
if ($LASTEXITCODE -ne 0) { throw 'Packaging check failed; do not deploy.' }
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_qwen36_27b.app
if ($LASTEXITCODE -ne 0) { throw 'Module-mode deploy failed; do not prepare/run.' }
```

Không dùng `modal deploy pipeline_v2/deployments/modal_qwen36_27b/app.py`. Ghi deploymentversion mới và moduleidentity theo package, giữ pin/model/revision/vLLM/image/GPU/policy. Không sửa app.py để đổi hash chỉ nhằm che deployment cũ; appsha vẫn phải khớp plan mới. Nếu log vẫn `app.Qwen.*` hoặc `No module named 'app'`, dừng báo evidence, không tạo thêm call.

## 3. Hydrate pin, prepare canary replacement một lần

```powershell
$compactFunctionOutput = & .venv/Scripts/python.exe -c "import modal; r=modal.Cls.from_name('coliee-qwen36-27b-fp8-l40s','Qwen')(); print(r.generate.hydrate().object_id)"
if ($LASTEXITCODE -ne 0) { throw 'Hydrate failed; no replacement is allowed.' }
$compactFunctionId = ($compactFunctionOutput | Select-Object -Last 1).Trim()
if ($compactFunctionId -notmatch '^fu-[A-Za-z0-9]+$') { throw 'Unexpected function ID; stop without submitting.' }
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/probe.py prepare --run-dir cache/cjson2 --controller-function-id $compactFunctionId --parent-run-dir cache/cjson1 --recovery-dir cache/cjson1-recovery --client-stopped
if ($LASTEXITCODE -ne 0) { throw 'Prepare failed; do not call run.' }
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/probe.py inspect --run-dir cache/cjson2
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not call run.' }
```

cache/cjson2 phải là namespace mới; không tạo lại nếu đã có. Prepared6717input/cap1024/0admission, đúng1newrequest. Script yêu cầu recoveryack và --client-stopped, giữ exactpayload/renderprompt/canonicalschema/sourcehash, apppolicy/sourcehash/installedxgrammarversion phải được verify trong result. SchemaRPCkeyorder cũ không lưu nên không claim exactdecoderreplay.

## 4. Chạy đúng một call

```powershell
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/probe.py run --run-dir cache/cjson2
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_recovery_20261128/probe.py inspect --run-dir cache/cjson2
```

Chờ cùng call, không fixedhostdeadline, không resend/cancel chỉ vì chờ lâu. Nếu startup lỗi xác định, policy mismatch, length, unknown hoặc IOerror: giữ receipts/raw, báo lại, không tự thêm lần thử/đổi model/cap. Không chạy pipeline hoặc recover terminal native namespaces trong bước này.

## Accounting và đầu ra

- Trước cjson1: known138controller+2embedding+1rank,772711input/28609output/componentlatency3895728.025530ms. cjson1 đã có thêm1submission/reservation nhưng input/output/providerlatency thực **unknown**, không báo tổng complete bằng knownfloor này. Reservation vẫn trừ1: còn61controller trước cjson2,60sau reservation mới; không release dựa trên việc không có container sống.
- Báo cancellationrequest/APIack/observation/localtaskstopped riêng, không coi cancelack là terminal usage receipt. Deploy/startup resource time riêng nếu có; không coi0GPUresource chỉ vì generate chưa chạy.
- cjson2: callID/finish/token/provider/transportlatency, raw hashes/policy/effectiveconfig/xgrammarversion/appsha; JSON đóng đủ/schema và whitespace-tail. Không actiondispatch/predictioncommit. Kết quả model là mới, không sửa lịch sử lỗi cũ.
- CanaryPASS thì dừng gửi báo cáo để chuẩn bị pipeline checkpoint/pin/budget mới; không tự mở lần3 hoặc fullrun.
