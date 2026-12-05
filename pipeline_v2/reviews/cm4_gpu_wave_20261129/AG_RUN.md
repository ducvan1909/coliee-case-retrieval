# AG — benchmark một đợt GPU, bốn query thật

> **ĐÃ THỰC THI — LỖI SCALER TRƯỚC SUBMISSION, KHÔNG DÙNG LẠI.** Gw2 có0RPC nhưng setup gọi method.update_autoscaler saiSDK1.5.3. Đã sửa code và chuyển grant chưasubmit sang freshgw3; giữ gw2plan/execution/artifacts. [AG_RUN hiện hành](../cm4_gpu_wave_scalerfix_20261129/AG_RUN.md),[report sửa lỗi](../cm4_gpu_wave_scalerfix_20261129/REPORT.md). Phần dưới chỉ lưu lệnh đã thử, không cấp quyền rerun hoặc bỏ flag.

Namespace hiện hành **`cache/gw2`** đã prepare, **không prepare lại**. Chỉ chạy helper retrieval của bốn need chưa search; không chạy controller/native review, không deploy và không gửi lại embedding unknown. Mục tiêu kiểm scheduler, receipts, cache và thời gian thực trước khi mở đợt lớn. [REPORT.md](REPORT.md), [validation.json](validation.json).

## 1. Kiểm read-only

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list
.venv/Scripts/python.exe -m modal container list
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gpu_wave_20261129.validate --run-dir cache/gw2
if ($LASTEXITCODE -ne 0) { throw 'Prepared wave validation failed; do not submit.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_gpu_schedule.cli inspect --run-dir cache/gw2
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not submit.' }
$qdrantCheck = Invoke-RestMethod -Uri 'http://localhost:6333/collections/coliee_m3_full_ef2f4d6950a5b9fd'
if ($qdrantCheck.result.status -ne 'green' -or $qdrantCheck.result.points_count -ne 415693) { throw 'Qdrant not ready.' }
```

Profile phải `aitestvip1`. Không có task native c3full hoặc công việc khác đang dùng hai app helper. Hướng dẫn này cấp quyền độc quyền tạm thời cho embedding/rerank pools trong benchmark; **nếu có công việc khác thì dừng báo lại**, không đổi scaler/cancel của công việc đó. Controller không được giữ nóng cho benchmark này.

Validate mong đợi `PASS_GPU_WAVE_PRE_FIRST_RUN`, 20 eligible/1 unknown blocked, 0 provider/fresh admission và cache chưa materialized. Không chạy validator pre-first-run sau khi đã submit. Kiểm phương thức/pin bằng hydrate, không inference:

```powershell
@'
import json
from pathlib import Path
import modal
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME
p=json.loads(Path('pipeline_v2/configs/m3_full.json').read_bytes())['embedding']
for name,method,expected in [
    ('embedding',modal.Cls.from_name(p['modal_app'],p['modal_class'])().encode,'fu-kux9tS4zahyx6OgQXrhfN5'),
    ('reranker',modal.Cls.from_name(APP_NAME,'Reranker')().score,'fu-iyM7JdEhLXeZ7H2d7LqDN9')]:
    method=method.hydrate()
    assert method.object_id==expected,(name,method.object_id)
    print(name,method.object_id,method.get_current_stats())
'@ | .venv/Scripts/python.exe -B -X utf8 -
if ($LASTEXITCODE -ne 0) { throw 'Helper pin/stat lookup failed; do not submit.' }
```

Giữ nguyên deploy/model/revision/index/prompt. Nếu pin khác, báo lại, không tự redeploy hoặc sửa file plan. `gw1` đã retired trước admission do chốt code; không dùng. `gw-dry` chỉ là artifact phát triển trước grant, không chạy.

## 2. Chạy đúng một đợt bốn query

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_gpu_schedule.cli run --run-dir cache/gw2 --count 4 --batch-size 1 --exclusive-services
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_gpu_schedule.cli inspect --run-dir cache/gw2
```

Đây là **bốn singleton embedding gửi liên tiếp**, chưa tensorbatch4. Bốn query được chọn không dùng gold, gồm58/59/65/229tokens, tổng**411inputtokens**. Tối đa**4physicalembedding RPC/4logicalqueries/411input**, **4rerank RPC/9.830.400reservedpairtokens**, **0controller**. Rerank giữ batch nội bộ8, model/source/query không đổi. Không tự tăng count/batch hoặc chạy baseline lặp; grant đã chặn namespace thứ hai ăn lại allowance.

Lịch thật: submit cả4embedding → CPU BM25 trong lúc chờ → collect/persist vector/attest → Qdrant dense/fusion/passages → submit rerank liên tiếp → collect/cache. `--exclusive-services` dùng đúng SDK1.5.3 `update_autoscaler`, đặt min0/max1/window2 cho helper pool; không có warmfloor1 vô hạn và không kill call. Hết lượt/các calls drain xong, containers có thể scale về0. Không đổi hoặc giữ nóng L40S.

Giữ nguyên tiến trình/call khi chờ lâu, không host deadline tự ý. Nếu user yêu cầu ngắt khẩn cấp thì không tự restart: call IDs/raw/receipt đã ghi phải được inspect trước. Script có thể in progress `pending`; đó không phải lỗi terminal.

`run` lưu receipt/usage/timing trong `cache/gw2/runs/0001.json`. Khi có lỗi, giữ toàn bộ artifact và báo lại, không coi exit0 hoặc một số cache có kết quả là tất cả đã đạt. Không gửi thêm call; resume/collect cùng ID do Codex xác định từ receipt trước.

## 3. Báo cáo cần có

- Bốn embedding/bốn rerank đã submit/completed/invalid/unknown, IDs/pins/tokens, request/response/hash/seals; logicalquery và physicalRPC tách riêng. Nếu không có passages, rerank có thể ít hơn4, báo đúng.
- Bốn cache item có complete result; source/hash/offsets, orderedpassages và scores được giữ. **Cache có kết quả không có nghĩa model đã đọc hoặc xét.** Parent c3full870events/69decisions/activeunknown vẫn nguyên; không có native search action mới, không mở gold/F1.
- Wall time của từng phase, thời gian submit→receipt, embeddingremote/model_load/instanceID/peakallocated/reserved/paddedtokens, rerankinference/load/paddedtokens. Nếu dashboard/CLI cung cấp containerlifetime/billableGPUseconds thì ghi nguồn và giá trị; nếu không có thì để chưa biết. Không lấy tổng latency của calls chồng nhau làm wall time/billing hoặc khẳng định100%GPUutilization.
- So mô tả với số đo trước (4embedding clientRPC2343,256s/4instance;4rerankelapsed520,115s) nhưng đây là query khác; không gọi là pairedspeedup/qualitycomparison. Không thêm4baseline requests chỉ để có số đẹp.
- Sau lượt, kiểm Tasks/container/state; báo nếu helper chưa về0. Không gọi shutdown app khác. Scaler vẫn min0/max1/window2; không đểmin1 được tạo thủ công. Không redeploy để “khôi phục” cấu hình trong lượt này.
- Cộng delta tokens vào campaignknownfloor trướcbenchmark**1.551.092input/41.336output**, giữ2unknown cũ(cjson1controller,dee22embedding). Trướcbenchmarkcharged291controller/10embedding/8rerank. Tối đa thêm4embed4rank; không đếm cachehit lầnhai. Latency phase song song và clientRPC lịch sử có scope khác nhau, báo riêng thay vì cộng chồng.

Gửi kết quả về Codex. **Không chạy `c3full`, không tiếp20query, không native review hoặc prepare successor** theo lệnh này. Nativeunknown vẫn cần đối soát/protocol riêng. Một đợt thật đạt mới cho căn cứ mở bước tiếp theo; protocolPASS không chứng minh citation/gold/F1.
