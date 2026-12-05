# AG — deploy compact JSON rồi thử đúng một call

> **Đã dùng và phát hiện lỗi lệnh deploy file-path: container import `app` thất bại, call cjson1 đang pending/usageunknown. Không thực hiện lại quy trình cũ.** [AG_RUN khôi phục hiện hành](../cm4_citation_compact_recovery_20261128/AG_RUN.md) hướng dẫn hủy đúng call có evidence importfailure, dừng client, deploy bằng modulemode và chuẩn bị namespace mới. Không xóa/ghi đè cache/cjson1.

Mục tiêu: chặn kiểu sinh khoảng trắng cấu trúc đã quan sát được trong cache/c3c1. Thay engine config thành `{"backend":"xgrammar","disable_any_whitespace":true}`; giữ model/revision/vLLM/image/prompt/schema/cap1.024. Không sửa JSON bị cắt để thi hành. Không chạy pipeline/fullsurvey hoặc namespace cũ trong bước này.

**Phân công:** Codex đã chuẩn bị code và kiểm local; AG/user thực thi deploy và một request canary. Hiện chưa deploy bản sửa, chưa hydrate functionID mới, chưa tạo cache/cjson1. Không dùng pin cũ như bằng chứng policy đã đổi: provider phải trả cả effectiveconfig, xgrammarversion và deployedsourcehash khớp.

## 1. Deploy bản sửa

Trong G:\Git\coliee-case-retrieval, profile phải là aitestvip1. Không đổi model/GPU/image/vLLM hoặc nângtoken cap.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_qwen36_27b.app
if ($LASTEXITCODE -ne 0) { throw 'Deploy failed; do not prepare or run the canary.' }
```

Deployment dùng app hiện hành coliee-qwen36-27b-fp8-l40s; sau bước này runtime policy của app đổi. Các historical namespace giữ nguyên seals/pins để audit, không run/recover chúng sau deploy. Không có yêu cầu chạy lại embedding/reranker/Qdrant.

## 2. Hydrate pin mới, rồi prepare namespace mới

Lệnh hydrate chỉ lookup metadata, không gọi generate. Script probe sẽ kiểm lại đúng instance/pin trước admission. Nếu cache/cjson1 đã có thì inspect/báo lại, không xóa hoặc prepare chồng.

```powershell
$compactFunctionOutput = & .venv/Scripts/python.exe -c "import modal; r=modal.Cls.from_name('coliee-qwen36-27b-fp8-l40s','Qwen')(); print(r.generate.hydrate().object_id)"
if ($LASTEXITCODE -ne 0) { throw 'Hydrate failed; no canary is allowed.' }
$compactFunctionId = ($compactFunctionOutput | Select-Object -Last 1).Trim()
if ($compactFunctionId -notmatch '^fu-[A-Za-z0-9]+$') { throw 'Unexpected function ID; inspect without submitting.' }
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_json_20261128/probe.py prepare --run-dir cache/cjson1 --controller-function-id $compactFunctionId
if ($LASTEXITCODE -ne 0) { throw 'Prepare failed; do not call run.' }
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_json_20261128/probe.py inspect --run-dir cache/cjson1
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not call run.' }
```

Preflight phải ready/0admission/input6717/outputcap1024/new_request_limit1. Literalpayload/renderedprompt và saved canonicalschema khớp request68/69. SchemaRPCwirebyteorder gốc không lưu, nên không hứa exactdecoder replay. Không nhập gold hoặc diagnosticmodeldecision vào run thật.

## 3. Chạy một canary, không thêm lượt thứ hai

```powershell
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_json_20261128/probe.py run --run-dir cache/cjson1
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_compact_json_20261128/probe.py inspect --run-dir cache/cjson1
```

Giữ process/call đang chờ, không hostdeadline, không kill/rerun. Mọi admission dù pending/unknown/failure/success đều chặn resend. Nếu deploy/lookup/policy mismatch hoặc output vẫn length: giữ raw/receipts, báo lại, không tự chạy thêm hoặc nâng cap. Không gọi run/recover cache/c3c1, cache/p3c3, cache/t68p1.

Chỉ1request mới trừ trong62controller remaining, còn61sau reservation. Retry0, embedding/reranker0. Trước canary tổng138controller+2embedding+1reranker,772711input/28609output/componentlatency3895728.025530ms; cộng mọi usage mới kể cả failure/length. Deploy/coldstart resource time báo riêng nếu có, không gọi đó là0chi phí chỉ vì chưagenerate.

## Kết quả cần gửi Codex

- Profile/deployversion/functionID mới; result.structured_outputs_policy phải có effectiveconfigxgrammar/disable_any_whitespaceTrue, xgrammar_version và deployment_source_sha256 khớp app.py đãpin. Thiếu/sai metadata phải giữ statusfailure, không coi PASS dù JSON hợp schema.
- request/callID, finishreason, tokens, providerlatency/transportelapsed, rawcapturepaths/hashes. Kiểm JSON đóng đủ/schema và có còn khoảng trắng kéo dài ngoài chuỗi không. Khoảng trắng trong reason/source strings vẫn là nội dung hợp lệ, không được xóa.
- Khôngdispatch action hoặccommit prediction; một lầnstop là canaryPASS cho lượt đó, không bảo đảm mọi output tương lai hoặc semanticquality.
- Nếu canaryPASS, **dừng gửi báo cáo** để chuẩn bị checkpoint/pin/budget mới cho pipeline. Không tự chọn namespace cũ để chạy tiếp. [Actual whitespace audit](../cm4_citation_continuation_actual_20261128/REPORT.md).
