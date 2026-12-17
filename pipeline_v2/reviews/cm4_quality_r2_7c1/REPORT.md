# R2.7c.1 — kiểm tương thích B2

**PASS mock/local; sửa hai lỗi P1 và một guard P2 trên base 015320c97da5db8afffd6f503ea78fed656d6b94.** Tài liệu main6ec7817; implementer và tester độc lập. Không merge main, không sửa checkout, bundle, journal, measurement hoặc môi trường AG.

## Lỗi có ca tái hiện

| Mức | Base 015320c | Bản sửa |
|---|---|---|
| P1 thiếu arm | context_enabled=true nhưng thiếu CONTEXT vẫn validate PASS | Khi bật CONTEXT phải có đủ BASELINE/PROPOSITION/CONTEXT cho mọi search query trước token/client; mặc định tắt giữ hai arm |
| P1 mất search query | History hai search query, bỏ mọi input rows của một search query vẫn import thành công hai arm còn lại | Kiểm tập scope input được chọn bằng tập history |
| P2 alias khác lineage | Đổi riêng admission_sha256 hoặc original_preparation_binding vẫn có cùng signature | Thêm preparation_binding, original_preparation_binding, admission_sha256 và new_mapping_status vào signature |

[REPRO.json](REPRO.json) ghi kết quả local; [reproduce_base.py](reproduce_base.py) đọc source base từ Git và dùng artifact giả. Đã báo P1 ngay trong chat khi xác nhận. Không có bằng chứng bundle AG hiện tại thiếu coverage hoặc khác lineage.

Forecast chỉ đọc dùng chung helper/signature với execute; giữ proposed_reservations là tổng logic và thêm physical_forecast. Đồng thời không coi logical arm từng FAILED_SAFE là alias trong forecast vì execute vẫn cần retry reservation cho arm đó. B2 retries=0 không mở retry.

## Kiểm thử

Main **43/43 PASS, 19,921s**; tester độc lập **43/43 PASS, 20,520s**. Kiểm schema AG với metadata đầy đủ, original prepared/admission, duplicate text khác refs, query/documents drift, thiếu arm/search query, arm order, receipt SUCCESS hỏng, version drift, crash trước alias, collect/resume, UNKNOWN và hai OS processes bật reuse.

Regression **32/32 R2.7b + 31/31 DualSearch/shortlist/evidence PASS**. Evaluator khớp oracle AG phần A trên fixture chung: Top10 refs, rank delta, Recall/MRR và gold paths; tổng gold giả tăng nhưng mất gold ở một query case vẫn gate=false. Không phải quality B2 thật.

Checksum gói AG chỉ đọc: **18/18 phần B, 11/11 phần A** khớp, xem [AG_SOURCE_CHECK](AG_SOURCE_CHECK.json). Không truy cập measurement B2 hiện hành, không gọi GPU/provider. Full mock chặn socket và RealTransport.submit.

Đối soát chỉ đọc 51 locators lịch sử Production: original preparation/admission binding, query và ordered documents, canonical refs từ hash/span đã ghi và case_rank của 3.847 slots đều khớp; 12 duplicate-text excess slots vẫn giữ hit refs riêng. Đây là kiểm metadata host, không rehash corpus bytes hoặc chạy importer/tokenizer thật.

## Forecast đủ 51 search query

[MOCK_B2.csv](MOCK_B2.csv) ghi từng scope. [Blueprint](B2_BLUEPRINT.json) chỉ giữ inventory identifiers, document counts và query-equality classes; mọi văn bản/query/score đều giả, không dùng gold/verdict để selection hoặc execution.

| Chỉ tiêu | Logic | Vật lý sau reuse |
|---|---:|---:|
| Lượt / requests | 153 | 124 |
| Document pairs | 11.541 | 9.437 |
| Batches | 1.518 | 1.240 |
| Token reservation giả | 2.954.496 | 2.415.872 |

29 alias; physical BASELINE51/PROPOSITION50/CONTEXT23. Forecast khớp mock receipts/SQLite:124 SUCCESS,29alias,retries0,in-flight0. Resume và collect không thêm send hoặc charge token lần hai. Token256/pair chỉ SIMULATED, không là dự toán token thật hoặc readiness live.

## Base và ảnh hưởng B2

Dùng commit sửa đã nghiệm thu làm base mới **trước khi khóa phép đo chưa gửi**. Không thay code/commit/pins trong measurement đã khóa hoặc đang chạy trên015320c. Nếu thiếu coverage, lineage sai, UNKNOWN hoặc receipt bất thường thì giữ nguyên state và dừng theo monitoring để đối soát. Codex không migrate/fresh/resume hoặc đổi base AG.

Base cũ thực thi đúng124request khi input B2 đầy đủ và lineage đồng nhất; P1 là thiếu guard trước gửi, không phải bằng chứng B2 thực đã bị thiếu hoặc gửi trùng. Code/identity hash đổi làm journal cũ bị từ chối resume đúng thiết kế; không sửa manifest để vượt gate.

## Giới hạn

Rich-schema import là fixture, không phải import toàn corpus với tokenizer AG. Worker/provider/tokenizer thật chưa kiểm. Historical baseline drift vẫn UNKNOWN_NO_VERIFIED_HISTORICAL_SCORE_REUSE khi thiếu reference tương đương; AG cần đối chiếu riêng baseline mới với lịch sử, không mượn score cũ hoặc suy F1 Review.

Không sửa model, worker, DualSearch, pool, passage selection/Top10; không thêm USD cap/hard deadline hoặc bỏ counter guards. Chỉ bốn file harness, hai test mới, gói bàn giao và CM4_CURRENT thay đổi. **Dừng sau R2.7c.1.**
