# CM4 Phase 1 · Chỉ dẫn thực hiện E1-Compact cho Codex

**14/12/2026 · PLAN_ONLY · Mốc duy nhất là kiểm chứng ngoại tuyến trước khi thử với model thật.** [Bản ngắn cho người đọc](CM4_E1_OVERVIEW.md)

## 1. Kết quả phải bàn giao

Sửa lỗi xác định căn cứ khi `anc=null` trong E1-Compact, kể cả khi một câu được xử lý qua nhiều lượt. Chứng minh bằng test âm, test dương và replay rằng không có quyết định nào làm tăng sai phạm vi đã đánh giá. Bàn giao diff, test, đối soát trước/sau và kết luận **đủ điều kiện đề xuất thử riêng** hoặc **còn vướng mắc**. Đạt mốc này thì dừng.

Không tạo nhánh kiến trúc mới, không tối ưu thêm token, không viết transport hay nối prototype vào runtime. Không gọi provider, helper, Qdrant, inference hoặc deploy. Không tạo, resume hay migrate campaign. Không thay model, tokenizer, caps, chunking, retrieval, reranker, schema production, Source Gate hoặc điều kiện `full_assessed`.

## 2. Kiểm tra đầu vào trước khi sửa

Chạy tại checkout triển khai bằng PowerShell.

```powershell
git rev-parse --show-toplevel
git status --short --branch
git rev-parse HEAD
Get-Content AGENTS.md -Encoding UTF8
Get-Content pipeline_v2/docs/CM4_CURRENT.md -Encoding UTF8
Get-Content pipeline_v2/docs/CASE_TERMINOLOGY.md -Encoding UTF8
$p = 'pipeline_v2/experiments/cm4_phase1_batch_prototype'
$r = 'pipeline_v2/reviews/cm4_phase1_e1_refinement_20261214'
Get-Content "$r/INTEGRATION_INPUTS.md" -Encoding UTF8
Import-Csv "$r/BENCHMARK_V2_METRICS.csv" | Where-Object { $_.config_label -eq 'E1_Compact_flat_hybrid' -and $_.data_tag -like 'HISTORICAL*' }
git ls-files -- $p $r
```

Khi chuyển máy, đọc thêm phần phục hồi trong `CODEX_HANDOFF.md`. Lúc lập kế hoạch, prototype và các review AG chỉ có ở máy local, chưa được Git theo dõi. Ghi SHA-256 của nguồn prototype, cấu hình, fixture và số liệu tham chiếu trước khi sửa. Giữ bản đối chiếu ngoài Git. Không giả định clone mới có đủ đầu vào. Nếu thiếu, báo chính xác đường dẫn và phần kiểm chứng bị chặn. Không dựng lại đáp án từ bảng tổng hợp.

Đọc `REPORT.md`, `COVERAGE_GAP_AUDIT.md`, `SOURCE_GATE_READINESS.json` và `REQUEST_ACCOUNTING.md` trong thư mục review trên. Đối chiếu code tại checkout. Nếu chỉ dẫn AG mâu thuẫn với phạm vi ở đây, giữ phạm vi hẹp của kế hoạch này.

## 3. Phân công và giới hạn file

Main xác nhận đầu vào, giữ mốc so sánh, review diff và nghiệm thu. Theo AGENTS.md, giao implementer và tester độc lập, tối đa hai subagent. Tester có thể chuẩn bị test trước, phải chạy lại trên code cuối.

| Chủ trách | Được sửa trong thư mục prototype | Mục đích duy nhất |
|---|---|---|
| Implementer | `common_validation.py`, `arch_e.py`, `state_machine.py` | Kiểm tra refs, anchor và xung đột với quyết định đã nhận trước khi commit |
| Implementer, chỉ khi cần | `prompts.py`, `replay_fixtures.py` | Đồng bộ hướng dẫn và cách biểu diễn fixture với quy tắc anchor, giữ nguyên quyết định lịch sử |
| Tester | `tests/test_e1_anchor_contract.py` mới | Tái hiện lỗi, kiểm tra hồi quy và replay không ghi vào artifact cũ |
| Main | `pipeline_v2/reviews/cm4_e1_anchor_validation_20261214/` mới và mục trạng thái ngắn trong `CM4_CURRENT.md` khi có bằng chứng mới | Báo cáo, số liệu nhỏ, lệnh tái lập và giới hạn |

Các file còn lại chỉ đọc, kể cả `v1_snapshot/`, các test cũ, `schemas.py`, `planner.py`, `evidence_gate.py`, `benchmark_v2.py` và toàn bộ review cũ. Nếu lỗi đòi đổi schema, định dạng checkpoint hoặc phạm vi file, cô lập bằng test, ghi blocker và hoàn thành phần độc lập. Không tự mở rộng mốc.

## 4. Giữ cố định điều kiện so sánh

| Thuộc tính | Giá trị |
|---|---|
| Contract | `E1_Compact`, `cm4-batch-e1-compact-v2`, `allow_subspan=False`, `allow_same_unit_continuation=True` |
| Văn bản | `existing_domain`, `flat_sentence`, giữ nguyên ID, SHA-256, offsets UTF-8 và provenance |
| Planner | `hybrid_planner`, `on_demand`, `overflow_policy='hybrid'` |
| Token | 3.800 token nguồn mỗi batch theo planner, mục tiêu đầu ra 720, trần input 8.500, output 1.024, context 12.288 |
| Giới hạn recovery hiện có | 2 repair/batch, độ sâu split 6, 2 mở rộng context/unit, 6 continuation/batch |
| Số cuộc gọi thật | 0 provider, 0 helper, chi phí phát sinh 0 |

Không mở sang `full_source` hoặc miễn trừ 9.108 byte ngoài miền trên 5 query case. Không thay D, E1-Full, E1-Minimal, bản đồ điều hướng hay cách chia câu. Không dùng gold hoặc số nhu cầu lịch sử để chọn batch. Giữ `rq` là search query tách biệt với căn cứ nguyên văn của query case.

## 5. Trình tự thực hiện

### 5.1. Khóa lỗi bằng test trước khi sửa

Dùng hai câu giả lập có ID `S001`, `S002` trong cùng batch. Gọi `validate_e_batch_response` với `st=complete`, `ns=[]`, `mc=[]`, `cont=null`. Mỗi need có `attr=court`, `rc=authority_reference`, `ok=true`, `rq` hợp lệ và khác nhau. Hai mẫu sau đã bị validator cũ chấp nhận sai.

| Mẫu | Refs của từng need | Anchor | Kỳ vọng |
|---|---|---|---|
| 1 | `[S001,S002]` | null | Từ chối vì không xác định duy nhất một câu |
| 2 | `[S001,S002]` và `[S001]` | Cả hai null | Từ chối vì nhiều refs và dùng chung S001 |
| 3 | `[S001,S002]` và `[S001]` | Need đầu có trích dẫn hợp lệ, need sau null | Từ chối vì S001 dùng chung, kể cả khi đảo thứ tự |

Lưu kết quả trước sửa. Đảm bảo lỗi đến từ quy tắc anchor, không phải JSON thiếu trường hoặc ID ngoài batch.

### 5.2. Sửa validator và xử lý tiếp

1. Trong `validate_needs_list`, kiểm tra mọi ref của mọi need, kể cả need nhiều refs. Chỉ cho phép `anc=null` khi đúng một ref là câu primary nguyên vẹn, duy nhất cho nhu cầu đó. Không áp chính sách mới cho contract khác. Không dùng sai số ±2 byte để quyết định bỏ anchor. Chỉ chấp nhận khác biệt khoảng trắng nếu mapping chuẩn chứng minh được và không nuốt ký tự nội dung.
2. Với anchor tường minh, kiểm tra khớp duy nhất trong nguồn được phép. Mọi ref dùng để xác nhận coverage phải có căn cứ tương ứng. Không mặc định mở rộng phần trích ngắn thành toàn câu. Giữ trường hợp nhiều nhu cầu có căn cứ tường minh chung hợp lệ. Nếu contract không biểu diễn được phần còn thiếu, để pending hoặc blocked.
3. Tại `validate_received_response` và trước `commit_or_recover`, đối chiếu cả quyết định đang chờ và đã nhận từ các lượt trước. Dùng danh tính nguồn, khoảng byte, ID gốc và revision phù hợp để nhận ra cùng câu qua split, continuation và resume. Không dựa riêng vào số lần ID xuất hiện trong response hiện tại.
4. Nếu lượt trước đã dùng anchor null và lượt sau phát hiện nhu cầu khác trên cùng câu, không được ghi thêm quyết định mâu thuẫn hoặc tự sửa evidence đã commit. Giữ lịch sử, chặn đóng survey và ghi lý do rõ ràng khi contract hiện tại không thể giải quyết an toàn. Với `same_unit` còn mở, không xác nhận toàn câu đã xong. Không tạo vòng repair vô hạn.
5. Response bị từ chối không được thêm accepted need, coverage, permit hoặc đánh dấu hoàn thành. Vẫn ghi attempt, usage, lý do và quan hệ request cha/con. Outcome unknown phải dừng, không gửi lại. Giữ nguyên checkpoint đã seal. Không dùng checkpoint vòng cũ để tiếp tục logic mới.

### 5.3. Kiểm thử bắt buộc

- Một câu, một need, toàn câu, null hợp lệ. Một câu nhiều need có trích dẫn rõ ràng hợp lệ. Anchor mơ hồ, refs trùng, nguồn chỉ đọc, sai hash, trích một phần và UTF-8 nhiều byte phải được kiểm đúng.
- Thử cả thứ tự null rồi explicit và explicit rồi null trên cùng câu qua hai response, cả khi restart giữa hai lượt. Thử tiếp tục hợp lệ với nhiều need có anchor rõ ràng. Đảm bảo không mất need, không nhân đôi và không đóng survey khi còn phần chờ.
- So sánh chạy liền và resume sau prepare, receive, validate, commit. Kiểm tra response cũ, trùng, bị cắt, không tiến triển, hết giới hạn. Kiểm tra batch thường sau split vẫn được đếm đúng. Không chấp nhận đủ ID như bằng chứng đủ byte.
- Chạy test mới và suite refinement. Chạy thêm các test cũ liên quan đến file dùng chung sau khi xác minh chúng không ghi vào cache lịch sử. Không sửa kỳ vọng cũ để che lỗi.

```powershell
.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.cm4_phase1_batch_prototype.tests.test_e1_anchor_contract -v
.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.cm4_phase1_batch_prototype.tests.test_refinement -v
```

### 5.4. Đối soát replay trước và sau bản sửa

Tạo test replay trong file test mới. Dùng `benchmark_v2.run_task11_end_to_end` làm tham chiếu cấu hình, chỉ chạy tổ hợp `E1_Compact_flat_hybrid` qua `studies_stage2._run_sim` với `checkpoint_dir=None` hoặc cache mới. Không gọi bộ tạo báo cáo vòng 2. Dùng `load_historical_decisions_for_case` và `make_historical_responder` ở mode `historical_decision`, giữ `strict_no_fake_negatives=True`. Riêng `006926.txt` bật `include_sqlite_survey_only=True` và báo tách riêng.

| Query case | Requests | Input | Output | Needs |
|---|---:|---:|---:|---:|
| 024310.txt | 1 | 1.560 | 365 | 4 |
| 053591.txt | 3 | 6.334 | 1.180 | 13 |
| 016438.txt | 3 | 6.015 | 739 | 6 |
| 038947.txt | 3 | 7.135 | 1.240 | 15 |
| 028250.txt | 4 | 10.073 | 1.348 | 13 |
| **5 workflow hoàn chỉnh** | **14** | **31.117** | **4.872** | **51** |
| 006926.txt, chỉ survey SQLite | 4 | 11.002 | 1.680 | 19 |
| **Tổng 6 survey** | **18** | **42.119** | **6.552** | **70** |

Đây là mốc replay trước sửa. Không ép số lượt hoặc token phải bằng bảng. Đối soát từng need bằng nguồn, evidence spans, attribution, revision và `rq`, không chỉ đếm số hàng. So sánh hợp khoảng byte negative với lịch sử, không gán phần bù thành negative. Báo riêng số request, attempts, split events, split children, retry, repair, continuation, unknown, input/output và thời gian local kể cả lỗi. Ghi rõ latency và chi phí provider của E1 chưa đo.

## 6. Điều kiện nghiệm thu và điểm dừng

- Các mẫu sai bị từ chối trước commit, mẫu hợp lệ qua kiểm tra, không mất trạng thái khi resume. Không có coverage giả hay negative tự tạo.
- Dùng adapter hiện có gọi `source_gate.fit_query_permits` và `survey_completion.readiness` thật trong context cô lập. Kiểm tra riêng permit hợp lệ và readiness. Đích là giữ đúng 51/51 needs trên 5 query case và 19/19 bổ sung, 0 byte chưa đánh giá, 5/5 và 6/6 readiness. Nếu thiếu căn cứ, ghi rõ ID, byte, nguyên nhân và kết luận chưa đạt. Không hạ điều kiện.
- Báo cáo thay đổi so với bảng, log test và lệnh tái lập. Không quy kết replay là khả năng model tự phát hiện nhu cầu hoặc chất lượng COLIEE. Ghi rõ grammar trên provider, recall, latency và chi phí thật chưa kiểm chứng.
- Review `git diff --check`, `git status --short` và diff từng file, kể cả file untracked. Chỉ stage thay đổi thuộc mốc. Nếu nguồn AG chưa được quản lý phiên bản, không gom cả thư mục hoặc đẩy tập file thiếu dependency. Giữ diff riêng so với bản đầu vào, báo blocker đóng gói. Khi có baseline Git đầy đủ, commit và push theo AGENTS.md, báo kết quả thực tế.
- **Dừng sau báo cáo offline.** Không tự cấp quyền cho AG chạy, không phát lệnh live, không mở sang tích hợp production hoặc Phase 2. Lượt thử model thật cần quyết định riêng và bàn giao theo [quy trình giám sát AG](../CM4_AG_MONITORING.md).
