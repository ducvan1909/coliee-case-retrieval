# P3 — chỉ inspect và chuẩn bị, chưa inference

Namespace hiện hành `cache/cm4-citation-p3-infrastructure-draft-v2-20261127`. [Report](REPORT.md), [validation](local_validation.json), [proposal](draft_validation.json).

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-infrastructure-draft-v2-20261127
```

Inspect trả manifest/records/accounting, không lookup hoặc gửi model. Không dùng `cli run` cho inference: command hiện chặn trước admission, kể cả tự đổi một gate. Không sửa seals/gates trong draft để vượt chặn.

Nếu cần proposal khác sau khi xác nhận số query/config, tạo namespace mới. Ví dụ chỉ draft, không chạy:

```powershell
$p3Draft = 'cache/cm4-citation-p3-proposal-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli draft --run-dir $p3Draft --inventory pipeline_v2/reviews/cm4_citation_p3_20261127/query_ids.json --exposed pipeline_v2/reviews/cm4_citation_p3_20261127/excluded_ids.json --settings pipeline_v2/reviews/cm4_citation_p3_20261127/settings_proposal.json --count 10 --seed 20261127 --baseline-manifest cache/cm4-citation-p3-infrastructure-draft-v2-20261127
```

`--count 10` là proposal hiện tại, không budget approval. Baseline import kiểm bytes origin và giữ copy riêng; citation code snapshot lấy từ workspace lúc draft mới. Baseline lỗi phải dừng, không tự dùng workspace thay thế. Sau sửa infrastructure, draft cũ có thể không load bằng binding mới; baseline importer vẫn kiểm seal/source snapshot gốc độc lập, không cần sửa lịch sử.

Chỉ sau khi đã có predictions thật và final solver freeze mới dùng `evaluate --gold …` offline. Không đưa gold vào inventory/settings hoặc solver args. Evaluator giữ toàn bộ cohort kể cả partial/unstarted, final_micro=null khi chưa complete và tách observed counts với final result. Chưa có lệnh inference P3 được bàn giao.
