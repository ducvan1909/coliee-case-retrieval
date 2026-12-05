# AG chạy đối chứng nguồn và search query — Qwen3.8

Chạy tại `G:\Git\coliee-case-retrieval`, dùng đúng checkout và các artifact local đã pin. Đây là diagnostic riêng; không submit lại full-case run, không deploy hoặc re-embed corpus. Đọc `REPORT.md`, `REVIEW_RUBRIC.md`, `READY.json`, `COST_BUDGET.json` trước khi chạy.

## Kiểm local, không provider

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_20261205.run_ag --dry-run
```

Exit0 xác nhận plan/code/config/tokenizer/source pins và scope, chưa kiểm online SDK hoặc GPU. Không tự chạy lại prepare/build_packets để thay packet hoặc né mismatch.

## Chạy bài đối chứng

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_20261205.run_ag
```

Lệnh thật bootstrap auth từ cấu hình local phải trùng sealed snapshot. Controller là **Qwen/Qwen3.8-27B-FP8**, revision `c3a462cc3d38cf351f3b26cbd763469eeb74ef81`, workspace `ducvan122006/main`; không fallback3.6. Function IDs lấy từ deployment đã lưu, inspect runtime mới kiểm model/revision/source/image/tokenizer/decoder/caps trước generation.

Trình tự:

1. Kiểm full/sparse corpus và toàn bộ vector shards với inventory gốc trước mọi paid request; có log tiến độ. Dùng cache đã có, không cần Docker/Qdrant, không upload12GB hoặc tải weights về local.
2. Tạo grant/fences riêng cho run `needdiag-qwen38-053591-20261205-01`. Nếu global CPU owner đang active thì dừng; không clear owner để chạy chồng.
3. Tối đa1 runtime inspection và32 controller generations:4packet ×3nhánh ×2lần, cộng4packet ×2lần kiểm hiểu nghĩa riêng. Mỗi request và kết quả có receipt/journal. Hai lần temperature0 dùng kiểm ổn định, không coi là mẫu ngẫu nhiên độc lập.
4. Chỉ các kết quả source binding/query budget hợp lệ mới vào retrieval inventory; giữ rõ invalid/no_search/need_more_context. Khóa inventory và khử trùng search texts trước embedding. Không cấp lời giải kiểm hiểu nghĩa cho các nhánh khác.
5. Tối đa56 query embedding calls với Qwen3-Embedding-4B đã pin; không đổi embedding/reranker. Đo riêng case BM25, passage BM25, dense top100 unique candidate cases; dense giữ raw cap4096, loại query case.
6. Dense dùng CPU cosine trên các vector corpus đã seal. Sau khi thu embedding, score các query theo batch trong một lượt đọc shards; score matrix tối đa khoảng178MiB, chưa gồm lexical index/runtime. Không khẳng định bit-exact Qdrant tại ties. Không chạy reranker hoặc final citation selection.
7. Xuất report vào journal, semantic review vẫn pending. Không tự kết luận model yếu ở một bước chỉ từ rank tăng.

## Khi gián đoạn

Journal: `cache/cm4-need-diagnostic/needdiag-qwen38-053591-20261205-01/`.

Chỉ collect các calls đã admit, không mở thêm calls:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_20261205.run_ag --collect-only
```

Chạy lại lệnh thường chỉ tiếp tục các tác vụ đã khóa nhưng chưa admit; calls có ID được collect, kết quả đã có được reuse. Admission không có saved call ID là uncertain: dừng và trả evidence, không xóa file/fence, đổi run ID hoặc tạo request thay thế. Collect-only có thể trả incomplete khi còn tác vụ chưa admit; đó không phải quyền tự tăng budget.

Invalid output được lưu cùng chi phí và không retry; các cell độc lập tiếp tục. Runtime/model/config/source mismatch hoặc transport uncertain làm dừng. Giữ toàn bộ journal cả lần lỗi.

## AG trả lại

- Lệnh, exit code và full stdout/stderr.
- `AG-report-*.json`, `AG-error-*.json` nếu có, toàn bộ `effects/`, `retrieval-inventory.json`, `retrieval/` và admission.
- Runtime/VRAM/startup; request/token/latency từng cell và embedding, gồm invalid/unknown. Billed GPU time và tiền ghi unknown nếu không có telemetry.
- Host preflight và dense batch timing riêng; không cộng batch time lặp cho từng query. Giữ thống kê cache reuse/resume nếu có.
- Không chỉnh source packets, reference hoặc chọn lại query sau khi nhìn rank. Không chạy full-case, deploy, quota reset, reranker hoặc final review trong gói này.

N03/N10 là null-context controls; N13/N15 mới có context mở rộng. Chỉ N10 có hai candidate IDs lịch sử để đo top100 coverage; ba packet khác chưa có target ID xác minh nên recall phải ghi `not_evaluable`, không ghi100%.
