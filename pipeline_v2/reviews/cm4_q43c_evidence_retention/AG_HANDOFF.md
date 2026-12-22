# Q4.3c — tái hiện offline

Chạy từ root `codex/review-quality` bằng `.venv/Scripts/python.exe`. Chỉ dùng nguồn đã dừng và code/assets/tokenizer đúng pins. `Engine.prepare` trong harness là fixture compile/admission, không phải prepare campaign. Không dùng CLI vận hành, inference, retrieval, resume hoặc deploy.

## Input và benchmark

Tái tạo Q4.3b local inputs theo handoff Q4.3b nếu chưa có; giữ nguyên code và checksum đối chứng. Cần native code views và assets tương ứng, pilot read-only cùng tokenizer pin đã mô tả trong Q4.3b.

```powershell
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43c_evidence_retention/build_inputs.py --q43b-specs <Q43B_LOCAL_INPUT_DIR>/SPECS.json --output pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_INPUT_BATCH>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43c_evidence_retention/benchmark.py --specs pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_INPUT_BATCH>/SPECS.json --output pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_BENCHMARK>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43c_evidence_retention/analyze.py --specs pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_INPUT_BATCH>/SPECS.json --results pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_BENCHMARK> --output pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_ANALYSIS>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43c_evidence_retention/verify.py --specs pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_INPUT_BATCH>/SPECS.json --results pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_BENCHMARK> --output pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_VERIFICATION_JSON>
```

Input builder kiểm checksum Q4.3b và sources, native snapshot code/PLAN pins, frozen DB/prefix/admission. Tạo 26 hàng: hai snapshot ưu tiên × bốn phương án A/B/C/D, ba ca 028250 thiếu offer và 15 fixture đối chứng. Fixture root ngắn trong `experiments/cm4_q43c_evidence_retention/local/` tránh MAX_PATH; không chạy lại root đã có. Mọi output phải mới, trong hai thư mục Q4.3c. Raw code view, source text, cloned ledger và HTTP bodies đều nằm ở `local/` bị ignore.

## Chạy từng phương án

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q43c_evidence_retention probe --spec <SPEC_JSON> --output <NEW_Q43C_PROBE_JSON>
& <REPO>/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q43c_evidence_retention run --spec <SPEC_JSON> --output <NEW_Q43C_RESULT_JSON>
```

Spec kế thừa fields Q4.3b, thêm `arm`: `A_ORIGINAL`, `B_Q43B`, `C_RETAIN`, `D_REUSE`. C là prototype trước freeze, có policy/digest riêng, không phải runtime native nguyên trạng. C dùng optional retention mà schema cho phép và adapter selection đã được kiểm; không sửa payload đã freeze hay tự cấp quyền. D chỉ khả dụng nếu evidence/contract thực sự đã đáp ứng tại request gốc; không tính unavailable thành request tiết kiệm.

Worker chặn socket/DNS, chỉ mock đúng HTTP provider body do native serializer tạo. Không dùng key thật hoặc `.env`. Factory có thể đọc/hash corpus/index local để kiểm seal, không thực hiện tìm kiếm mới. Pressure fixtures chỉ chạy preflight trên feedback hợp lệ, không gọi provider hoặc đổi cap lịch sử của phép so chính.

## Forced native partial-window fixture

Chỉ chạy sau khi B tương ứng đã hoàn tất. Prefix lấy đúng bốn events sau admission đầu (read đã commit), không dùng request tiếp theo làm input trạng thái.

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q43c_evidence_retention.edge --spec <COMPLETED_B_SPEC_JSON> --output pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_EDGE_RESULT_JSON>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43c_evidence_retention/analyze_edge.py --edge-result pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_EDGE_RESULT_JSON> --output pipeline_v2/reviews/cm4_q43c_evidence_retention/local/<NEW_EDGE_WIRE_CHECK_JSON>
```

Đây là native compile proposal mức 5000/180 byte, không phải nhánh adaptive do Engine chọn. Không admission/HTTP/receipt. Wire-check xác minh raw hash, literal UTF-8 và coverage sau fit; coverage diagnostic không phải executed C guard. Không sửa tên/path edge output trước khi analyze vì fixture locator bind vào đường output ban đầu.

## Test và bàn giao

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/cm4_q43c_evidence_retention/tests -t . -v
& <REPO>/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/cm4_q43b_native_read/tests -t . -v
& <REPO>/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/cm4_q43_targeted_read/tests -t . -v
& <REPO>/.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_whole_case_source_index -v
```

Đọc REPORT.md, trace từng lớp và benchmark trước khi đề nghị tích hợp. Local tokenizer/HTTP mock không phải provider usage hoặc model verdict. Reference eligibility không đồng nghĩa Source Gate hay identity đã đạt. Không cộng lặp request chung khi so C với B. Checksum output khóa bytes code/báo cáo, không tự hash chính file checksum. Dừng sau Q4.3c.

Kỳ vọng suite cuối **77 PASS: 20 + 22 + 22 + 13**. Gói local nghiệm thu: `local/final_benchmark/` giữ nguyên first pass có C064454 access violation; `local/C_RETRY1_SPEC.json`/`C_RETRY1_RESULT.json` giữ một retry cùng mã, root mới; `local/ACCEPTED_SPECS.json` và `local/accepted_results/` tham chiếu tập phân tích sau retry, không ghi đè lỗi cũ. `RETRY_SELECTION.json` giải thích lineage. Khi verify trên first pass lỗi, phải dừng ở lớp native thiếu bằng chứng; không tự retry/resume pilot hoặc sửa pins. Lỗi process fixture vẫn là blocker ổn định trước integration.
