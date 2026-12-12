# Đo ngữ cảnh Pha 1 và nghiệm thu Pha 2

Đo local ngày 12/12/2026. Mục tiêu là xác định đúng bàn giao, dependency và bằng chứng với lượng output đọc nhỏ hơn. Baseline tài liệu là commit `5813939`, Pha 1 là `fa3c50a`. Trong lúc kiểm, công việc khác đưa bản vá runtime `638ebda` vào checkout. Các phép đo AST dưới đây dùng engine tại `638ebda`.

## Kết quả ba tác vụ

| Tác vụ | Bằng chứng và kết quả |
|---|---|
| Tìm bàn giao receipt 171 | README → CM4_CURRENT → CM4_AG_SCHEMA_CONTINUATION xác định đúng fresh parent, schemafix child, query case 024310.txt. Khi có commit mới, đối chiếu handoff và chuyển con trỏ tới CM4_AG_RELEASE_CONTINUATION, run releasefix. PASS về đường dẫn và nội dung, đã phát hiện trạng thái đổi giữa các lần đọc. |
| Tìm dependency tên cũ | source_closure từ pipeline_v2.run và train_run cho 200 file, bằng tập source_pins trong schemafix RUN. Có context_manager_v1/core.py, cm4_citation_probe/prompts.py, uncapped_probe/runner.py và compatibility. PASS. |
| Tra điểm dừng và in-flight | SQL read-only mode=ro của events.sqlite3 tìm seq293 kind request_result, request 5332b56970e1214d95f5de229b37f5ceaccb126eb4d770f87522b437a6c845dc, status malformed, schema_validation rejected, error response_rejected:ValidationError. Status cho 74 requests/72 actions, request/action in-flight false. Trace cùng request xác nhận stage chờ controller. PASS cho receipt và native in-flight. Helper in-flight và tổng lineage cần đối soát riêng. |

## Phép đo lượng đọc

- Đọc toàn bộ ba file theo đường khởi động cũ (README, AGENTS, CODEX_HANDOFF tại 5813939) là 294.702 bytes. Ba file theo đường mới trước cập nhật releasefix (README, AGENTS, CM4_CURRENT) là 15.989 bytes, giảm khoảng 94,6%. Đây là mô phỏng đọc toàn file theo chỉ dẫn, chưa phải telemetry phiên agent.
- Status schemafix trước bản vá có JSON full 56.714 bytes, bản lọc các trường status/drift/errors và query case usage/in-flight/runtime_status là 1.538 bytes khi dùng cùng json.dumps. Giảm khoảng 97,3%. Bản rút gọn cần kèm đối chiếu receipt/helper gốc khi audit.
- Engine có 322.550 bytes, 4.575 dòng. AST outline CLI có 102 symbols, 13.962 bytes. Đọc thêm Engine.reply gồm decorator (dòng 3727–4035) cho 25.348 bytes JSON. Tổng outline và source là 39.310 bytes, thấp hơn khoảng 87,8% so với mở cả engine một lần.
- Số byte output AST gồm metadata và JSON escaping. So sánh cùng một tác vụ trên cùng file, dùng kết quả để chọn khoảng source cần đọc. Chưa đo token thực, latency phiên agent hay số lượt đọc của người dùng.

## Phần Pha 2 đã triển khai

CLI `tools/cm4_symbols.py` dùng ast/tokenize trong thư viện chuẩn, đọc source trực tiếp từ checkout, trả qualified names và khoảng dòng. Cờ `--symbol` lấy đúng source, gồm decorator. Tên không có hoặc trùng trả lỗi rõ. Source được parse tại máy, không import target. Root theo vị trí script, đường dẫn phải nằm trong repo. stdout JSON UTF-8.

```powershell
./.venv/Scripts/python.exe -B tools/cm4_symbols.py pipeline_v2/experiments/context_manager_v2/engine.py
./.venv/Scripts/python.exe -B tools/cm4_symbols.py pipeline_v2/experiments/context_manager_v2/engine.py --symbol Engine.reply
./.venv/Scripts/python.exe -B -m unittest tools.tests.test_cm4_symbols -v
```

Tester độc lập kiểm nested async, decorator/Unicode/spans, ambiguity, path traversal và source có lệnh gây lỗi nếu execute. 4 tests PASS, CLI smoke trên symbol thật PASS. Link và diff whitespace được kiểm local.

## Quyết định sau phép đo

- Giữ scoped rg và cách lọc status ở CM4_CURRENT. Việc tra receipt hiện làm được bằng ledger read-only, chưa có bằng chứng về tác vụ lặp đủ để thêm CLI audit/usage mới.
- Dùng outline AST cho file lớn. Kết quả tra symbol có line spans để đọc vùng liên quan và nơi gọi bằng rg.
- Chưa có benchmark tìm kiếm chứng minh cần bộ lọc toàn repo. Dependency active nằm ở nhiều thư mục tên cũ nên chỉ thu hẹp theo tác vụ.
- Skill vận hành sẽ xét khi xác nhận cả Codex và AG phát hiện được cùng quy trình. Runbook và monitoring tiếp tục cung cấp nội dung chuẩn.

Run releasefix đang được AG vận hành độc lập khi kiểm. Các trường RUNNING/PAUSED và usage là snapshot, cần đọc lại tại thời điểm thao tác. Đợt công việc này chỉ kiểm local và thêm công cụ điều hướng. Kết quả retrieval/COLIEE được đánh giá theo workflow của campaign.
