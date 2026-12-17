# R2.7c.1 — bàn giao AG

Đọc [REPORT](REPORT.md), [COMPATIBILITY](COMPATIBILITY.md), [VALIDATION](VALIDATION.json) và [monitoring](../../docs/CM4_AG_MONITORING.md). Quyền B2 thuộc AG theo tài liệu main6ec7817 CM4_R27D_B2_AG.md; các USD/wall proposals lịch sử phần B đã được quyền mới thay thế trong B2. Codex chỉ kiểm mock.

## Quyết định base

Hai P1 trên015320c: thiếu CONTEXT vẫn validate, mất toàn input rows một search query vẫn import. P2: alias signature thiếu lineage. Không có bằng chứng dữ liệu AG đang chạy mắc các lỗi này.

Dùng bản sửa đã nghiệm thu trước khi khóa phép đo chưa gửi. **Không thay base/code/bundle/pins/journal/môi trường measurement đã gửi hoặc đang chạy.** Nếu guard bị vi phạm hoặc UNKNOWN, giữ toàn artifact và dừng theo monitoring, bàn giao phase/request/call IDs/status/reservations/usage cho Codex. Không fresh root, xóa alias/manifest hay sửa receipt. Không submit lại để collect.

## Lệnh chỉ mock

Chạy từ root checkout Retrieval. Output phải mới và thuộc vùng thử local, không là measurement AG.

```powershell
& '<REPO>/.venv/Scripts/python.exe' -B -m unittest discover -s pipeline_v2/experiments/cm4_controlled_rerank/tests -v
& '<REPO>/.venv/Scripts/python.exe' -B pipeline_v2/reviews/cm4_quality_r2_7c1/reproduce_base.py --output-dir '<FRESH_LOCAL_REPRO_DIR>'
& '<REPO>/.venv/Scripts/python.exe' -B pipeline_v2/reviews/cm4_quality_r2_7c1/mock_b2.py --output-dir '<FRESH_LOCAL_MOCK_DIR>'
& '<REPO>/.venv/Scripts/python.exe' -B -m pipeline_v2.experiments.cm4_controlled_rerank dry-run --bundle '<FRESH_LOCAL_MOCK_DIR>/bundle.json'
```

Rehearsal lưu bundle/measurement/VALIDATION.json/MOCK_B2.csv trong output local, chặn network/real submit. Không dùng nội dung hoặc token giả để execute thật.

## Kiểm trước gửi do AG thực hiện

Giữ Production_complete đúng hai run,51search query/3847documents mỗi biến thể, đủ BASELINE/PROPOSITION/CONTEXT. Verify original preparation/admission và mapping theo index, không suy từ text/score trùng. Xác minh signature cả lineage,153logic/124physical/29alias,11541/9437pairs,1518/1240batches. Đếm token thật bằng tokenizer được AG cấp quyền chuẩn bị; fake/UNKNOWN không mở gate. Không dùng token2415872 của fixture.

Dry-run tách proposed_reservations logic và physical_forecast.reservations vật lý. Budget counter lấy theo số vật lý đã xác minh, giữ requests/attempts/pairs/batches/padded tokens, retries0/inflight1. cost_usd và năm time limits unsupported vẫn null+ack đầy đủ; không cần USD cap/hard deadline. NOT_CHECKED vẫn cần xác minh real/token/authorization theo kế hoạch B2.

UNKNOWN giữ worst-case reservation và dừng mọi gửi. Collect chỉ saved receipt/call ID cùng attempt, không submit lại. Báo logical/physical/cache riêng, giữ usage/cost lỗi và unknown; không coi thiếu evidence là tiết kiệm.

Evaluator chỉ đọc gold sau results snapshot. So PROPOSITION/CONTEXT với baseline mới; so baseline mới với lịch sử bằng reference tương đương riêng. Thiếu reference thì drift UNKNOWN, không ép dùng score cũ. Không suy F1 Review hoặc bật default production.

**Dừng sau R2.7c.1; gói này không chứa lệnh execute thật hoặc thay đổi measurement B2 của AG.**
