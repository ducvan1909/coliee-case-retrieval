# AG: chạy lại query case 053591.txt với code mới — 05/12/2026

Đây là **một fresh run từ trước survey**, trên `ducvan122006/main`, dùng toàn bộ controller Qwen3.8-27B-FP8. Không tiếp tục survey/checkpoint cũ. Không chạy paired E1 hoặc tự mở E2 nhiều query case. Không thay model, corpus, top-k, quota hoặc xóa grants/owners.

Tại `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_053591_20261205.run_ag --dry-run
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_053591_20261205.run_ag
```

Chỉ chạy lệnh thật sau dry-run exit0. Lệnh thật thực hiện tuần tự:

1. Kiểm pins/account/environment và global CPU owner; owner đang giữ thì dừng, không xóa kể cả app đang idle.
2. **Deploy lại riêng CPU app** để nhận code/prompt/context mới. Không redeploy controller, embedding hay reranker đã pin. Lưu deploy log và actual CPU function ID; nếu deploy không rõ kết quả, giữ admission/log và trả Codex, không tự redeploy.
3. Lookup bốn actual targets, giữ controller/helpers đúng IDs đã xác minh trước, tạo launch/bound plan mới write-once với CPU ID thực tế. Không sửa snapshot cũ.
4. Kiểm/upload immutable bundle: base archive khoảng11.58GiB và overlay/manifest/spec. Tài khoản mới không được giả định có base archive đã upload ở tài khoản cũ. Nếu remote bytes tồn tại phải trùng SHA/size; không overwrite. Không re-embed hoặc tự đổi index; CPU sẽ kiểm đầy đủ dữ liệu và restore/build Qdrant từ vectors đã có.
5. Atomic fence và submit **một CPU call**, lưu call ID rồi collect đúng call đó. Worker chạy survey → closure → retrieval/review → kết thúc. Cơ chế same-input restart hiện có xử lý preemption; operator không submit CPU call thay thế.
6. Lưu result và tải `terminal-review.json` bằng ref SHA/size từ result nếu có. Mọi lỗi/partial/unknown giữ nguyên grants, call ID, checkpoint và raw; không tăng allowance hay tạo run mới.

Run ID: `cpu-qwen38-053591-current-20261205-01`. Journal local ở thư mục `execution/` cạnh tài liệu này; remote state ở `runs/<run_id>/`. Quá trình upload/index verification có thể lâu trước request model đầu tiên; không diễn giải thành agent quay lại survey.

Nếu mất kết nối hoặc cần thu lại kết quả đã submit:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_053591_20261205.run_ag --collect-only
```

Lệnh collect không deploy/upload/submit mới. Admission không có saved call ID là unknown: dừng, không retry. Không chạy lại `prepare.py` để bỏ qua source mismatch; báo Codex chuẩn bị successor.

## Thay đổi được dùng và trần chạy

- Configured fresh v2: `writer_source_v1`, giữ nguyên context nguồn thực writer nhận cho assessment và identity cùng search query; tách context hiển thị khỏi target được chọn, không thêm lượt model để tạo context.
- Prompt/thuật ngữ mới `query case` / `candidate case`; source attribution và `retrieval_query` trong lượt model hiện có; dual search source + search query model viết, fusion/rerank hiện có.
- Survey priority/multi-span/sentence và luồng một chiều; giữ pool50 và **top10 passages** hiện tại.
- Controller caps8500input/1024output mỗi request, tối đa1109requests; tối đa9,426,500input/1,135,616output tokens nếu dùng hết trần. Đây là allowance, không phải dự báo chi phí.
- Embedding tối đa46requests/522,720input tokens; reranker24requests/149,684,224reserved tokens. Không reset quota giữa các phase, không retry để vượt trần. Không fallback model.

## AG phải trả lại

- Full log, exit code; CPU deployment receipt/log, bound plan/launch, upload receipts, admission/submission, call/input/task IDs nếu có; trạng thái terminal/partial/unknown.
- `execution/result.json`, `returned-raw.json`, `terminal-review.json` nếu có và vị trí remote checkpoints/blobs. Không gọi complete nếu còn partial/unknown hoặc thiếu refs cần review.
- Requests/tokens/latency theo survey/query/review/identity và helpers, gồm failed/invalid/retries/unknown; cold start/host compile/index restore thời gian riêng. Không mặc định billing/idle/money bằng0 khi không có telemetry.
- Prediction cuối và số nhu cầu/shortlist/opened/finalized/pending; gold chỉ dùng đánh giá offline, không upload vào model/corpus input.
- Kiểm chỉ đọc app scale-down sau kết thúc. Không gọi thêm GPU smoke/inspect để kiểm idle và không đụng owner cũ.

G1 đã chứng minh runtime/protocol trên pins trước; lượt này kiểm trajectory thật với code/context mới. Kết quả một discovery query case không chứng minh Qwen3.8 tốt hơn trên toàn bộ benchmark.
