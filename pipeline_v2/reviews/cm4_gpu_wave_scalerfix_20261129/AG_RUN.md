# AG — benchmark GPU wave sau sửa scaler instance

> **ĐÃ THỰC THI — KHÔNG RUN LẠI.** Gw3 hoàn tất 4 embedding + 4 rerank, tạo 4 cache item, không có unknown mới; tổng 1.264,369 giây. [Audit thực tế](../cm4_gpu_wave_actual_20261129/REPORT.md). Kết quả đã seal và charge một lần. Các lệnh bên dưới là lịch sử; không prepare/run lại gw3 hoặc resume c3full. Validator trước lần chạy đầu không còn áp dụng sau admission.

Namespace hiện hành **`cache/gw3`**, đã prepare, không prepare lại. Thay gw2 lỗi trước submission; giữ toàn bộ artifact lỗi và grant lineage, không có call nào cần retry. Query/budget/model/retrieval giống lần trước: tối đa **4 embedding +4 rerank,0controller**, singletonburst/batchsize1. Không deploy, không chạy c3full hoặc gửi lại embedding unknown.

Đọc [REPORT.md](REPORT.md), [validation.json](validation.json). Trước benchmark cần profile `aitestvip1`, Qdrant green415693points và hai helper pools không có công việc khác. Vì có đổi scaler, **không dùng lệnh này nếu pool đang phục vụ job khác**.

## 1. Preflight read-only

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gpu_wave_scalerfix_20261129.validate --run-dir cache/gw3
if ($LASTEXITCODE -ne 0) { throw 'Pre-first-run validation failed; do not submit.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_gpu_schedule.cli inspect --run-dir cache/gw3
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not submit.' }
$qdrantCheck = Invoke-RestMethod -Uri 'http://localhost:6333/collections/coliee_m3_full_ef2f4d6950a5b9fd'
if ($qdrantCheck.result.status -ne 'green' -or $qdrantCheck.result.points_count -ne 415693) { throw 'Qdrant not ready.' }
```

Mong đợi `PASS_GPU_WAVE_PRE_FIRST_RUN`,20eligible/1blockedunknown,411sampleembeddingtokens,0admission/usage/materialized. Nếu Qdrant chưa chạy, dùng [quy trình Docker/Qdrant](../../docs/M3_QDRANT_DOCKER.md); không rebuild collection hoặc ingest lại. Không chạy validator pre-first-run sau khi đã gửi requests.

Hydrate và kiểm đúng pin +stats, không inference hoặc scaler update:

```powershell
@'
import json
from pathlib import Path
import modal
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME
profile=json.loads(Path('pipeline_v2/configs/m3_full.json').read_bytes())['embedding']
instances=[('embedding',modal.Cls.from_name(profile['modal_app'],profile['modal_class'])(),'encode','fu-kux9tS4zahyx6OgQXrhfN5'),
           ('reranker',modal.Cls.from_name(APP_NAME,'Reranker')(),'score','fu-iyM7JdEhLXeZ7H2d7LqDN9')]
for name,instance,method_name,expected in instances:
    method=getattr(instance,method_name).hydrate()
    assert method.object_id==expected,(name,method.object_id)
    assert callable(instance.update_autoscaler),name
    print(name,method.object_id,method.get_current_stats(),'scaler_owner',type(instance).__name__)
'@ | .venv/Scripts/python.exe -B -X utf8 -
if ($LASTEXITCODE -ne 0) { throw 'Helper pin or SDK instance lookup failed; do not submit.' }
```

Nếu pin/version/stats không phù hợp thì báo lại, không đổi model/deploy. Phần code đã sửa gọi `instance.update_autoscaler`, dùng **chính instance chứa method đã kiểm pin**; không gọi scaler trên method. Chưa có live scaler test từ Codex.

## 2. Chạy một đợt đã cấp budget

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_gpu_schedule.cli run --run-dir cache/gw3 --count 4 --batch-size 1 --exclusive-services
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_gpu_schedule.cli inspect --run-dir cache/gw3
```

Giữ `--exclusive-services`. Hai helpers min0/max1/window2, khôngmin1, không giữ L40S nóng. Lịch submit4embedding → CPU BM25 trong lúc chờ → collect vectors → dense/fusion/passages → submitrerankliêntiếp → cache. Mỗi methodspawn/callID/raw/receipt có journal; lần này mới là inference benchmark đầu tiên nếu tới submission.

Không thêm baseline/canary/controller, không đổi count/batch/cap. Bốn query58/59/65/229tokens,tổng411input; rerank giữ tensorbatch8 và reservationmax9.830.400pairtokens. Grant lấy từ allowance còn27embed/28rank trước wave, không cấp thêm do đổi namespace. Một needunknown69tokens vẫnblocked; cjson1unknowncontroller cũ vẫn giữ.

Chờ cùng call khi pending; không tự ngắt theo thời gian, không tự retry/recover/fork hoặc bỏ scaler flag nếu lỗi. Nếu user yêu cầu dừng, giữ toàn bộ IDs/receipts và báo. Scaler setup lỗi trước submission vẫn là benchmark chưa chạy; không gọi đó là tăng tốc.

## 3. Báo kết quả

- Lệnh/exit, `runs/0001.json`, mọi errors, sốRPC/completed/invalid/unknown;0controller. Không suy toàn bộPASS từ exit0.
- Cache hoàn tất theoitem,orderedpassages/scores/sourcehash/offsets, rawseals và IDs/pins/tokenparity. Parent c3full vẫn870events/69decisions/activeunknown, không có nativeaction mới/gold/F1.
- Phasewalltime,timefirstready,submit→receipt,embeddinginstanceID/load/peak/paddedtokens,rerankload/inference/padding. GPUallocated/billableseconds chỉ báo nếu có bằng chứng provider; nếu không đểunknown. Không cộnglatencycallsoverlap thànhwall/billing.
- So tham khảo sốđo cũ4embeddingRPC2343,256s/4instances và4rerankelapsed520,115s; querykhác nên khôngpairedspeedup. Không thêm calls so sánh trong lượt này.
- Postrun apps/containerstats; nếuhelper cònactive thì báo, không killpooljobkhác. Minfloorvẫn0; khôngredeploy.
- Campaign trướcwave: known1.551.092input/41.336output;charged291controller/10embed/8rank và2unknown cũ. Cộngfreshdelta chỉmộtlần, khôngrelease unknown hoặcđếmcachehitnhưinference mới. Latencyscope song song kháclịch sử, báoriêng.

Gửi kết quả về Codex; không tự chạy20eligible/c3full/native successor. Kết quả thật mới là gate đánh giá tốc độ và chuẩn bị rollout tiếp.
