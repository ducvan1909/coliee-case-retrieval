# Q4.3b — CLI tái hiện offline

Chạy từ root checkout `codex/review-quality`. Chỉ dùng dữ liệu đã dừng, native code views/assets đúng hash và tokenizer pin. Giữ output trong hai thư mục Q4.3b; raw fixture/code view/ledger sao chép nằm ở `local/` bị ignore. Không sử dụng output như campaign, không gọi prepare/resume/inference/deploy. `Engine.prepare` bên dưới chỉ chạy trong fixture cách ly để kiểm fitter.

## Tạo input đã đối chiếu

Nếu thiếu bộ input Q4.3 local, tạo lại theo CLI của `../cm4_q43_targeted_read/AG_HANDOFF.md`; giữ nguyên prototype và đầu ra đã khóa. Dùng Python `.venv/Scripts/python.exe` của repo.

```powershell
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43b_native_read/build_inputs.py --pilot-root <READ_ONLY_PILOT> --q43-input-dir <Q43_LOCAL_BENCHMARK> --tokenizer-dir <PINNED_TOKENIZER> --runtime-code-root <CODE_VIEW_1> <CODE_VIEW_2> --assets-root <ASSETS_VIEW_1> <ASSETS_VIEW_2> --output pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_INPUT_BATCH>
```

Script kiểm checksum Q4.3, locked evaluation `0d1d5b4`, sources, code bindings, sealed input files và immutable read-only ledger. Từng prefix trước admission và admission phải khớp ledger đã khóa; không dùng chỉ sự giống nhau của payload để chứng minh cùng trạng thái. Code/assets view được chọn bằng hash của từng snapshot, không bằng case ID. Không có view khớp thì dừng.

Máy phát triển có pilot `E:/r3b/p`, code views `E:/r3b/ex638`, `E:/r3b/exfcd`, assets tương ứng `E:/r3b/as638`, `E:/r3b/asfcd`, tokenizer `E:/Git/coliee-case-retrieval/cache/tokenizers/qwen38_27b_fp8`. Các đường này là tài sản local, không được tải xuống hoặc tự tạo thay thế khi thiếu. Giữ UNKNOWN/blocker ở lớp thiếu bằng chứng.

## Chạy harness

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q43b_native_read probe --spec <CASE_SPEC_JSON> --output <NEW_Q43B_PROBE_JSON>
& <REPO>/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q43b_native_read run --spec <CASE_SPEC_JSON> --output <NEW_Q43B_RESULT_JSON>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43b_native_read/benchmark.py --specs pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_INPUT_BATCH>/SPECS.json --output pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_BENCHMARK>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43b_native_read/analyze.py --specs pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_INPUT_BATCH>/SPECS.json --results pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_BENCHMARK> --output pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_ANALYSIS_JSON>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43b_native_read/verify.py --specs pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_INPUT_BATCH>/SPECS.json --results pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_BENCHMARK> --output pipeline_v2/reviews/cm4_q43b_native_read/local/<NEW_VERIFICATION_JSON>
```

Mỗi spec có fixture root mới, tên hash ngắn dưới `experiments/cm4_q43b_native_read/local/` để tránh Windows MAX_PATH. Không chạy lại cùng fixture root. Output cũng phải mới. Probe chỉ đối chiếu tài sản. Run có thể đọc/hash toàn corpus/index theo native factory; đây là chi phí kiểm tài sản local, không phải retrieval mới. Socket bị chặn; HTTP response là fixture mô phỏng tại biên transport. Không dùng `.env` hoặc credential thật. Fixture cuối trên máy phát triển dùng `local/final_inputs/SPECS.json` và `local/final_benchmark/` trong thư mục báo cáo; clone khác cần tạo lại.

## Kiểm local

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/cm4_q43b_native_read/tests -t . -v
& <REPO>/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/cm4_q43_targeted_read/tests -t . -v
& <REPO>/.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_whole_case_source_index -v
```

Kỳ vọng **57 PASS: 22 + 22 + 13**. Đọc `REPORT.md`, bảng benchmark và trạng thái từng lớp trước khi kết luận. Native local token là ước lượng bằng renderer/tokenizer pin, không phải usage provider thực; model response, latency mạng và verdict mới không được đo. Việc nhìn thấy text không tự tạo quyền cite. Ca 064454 mất 437 byte context cũ; chưa integration-ready. Output checksums khóa bytes code/báo cáo, không tự chứa hash chính file checksum. Kết thúc tại Q4.3b; quyết định tích hợp và thử thật thuộc bước được duyệt riêng.
