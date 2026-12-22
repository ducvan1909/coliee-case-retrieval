# Q4.3 CLI handoff — offline only

Đọc `REPORT.md` và `../../experiments/cm4_q43_targeted_read/SCHEMA.md` trước. Chạy từ root checkout của `codex/review-quality`. Cần Python trong `.venv`, package `tokenizers`, tokenizer pin và pilot capture đúng phiên bản. Không chạy prepare/resume/controller/provider.

## Tạo benchmark tại thư mục mới

PowerShell, thay placeholders bằng đường local đã kiểm. Output benchmark phải là thư mục chưa tồn tại bên trong `pipeline_v2/reviews/cm4_q43_targeted_read/`; nên đặt trong `local/`. Output verification cũng phải mới, trong thư mục báo cáo Q4.3 và nằm ngoài thư mục input. Không dùng thư mục pilot làm output.

```powershell
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43_targeted_read/benchmark.py --pilot-root <READ_ONLY_PILOT_ROOT> --tokenizer-dir <PINNED_TOKENIZER_DIR> --output <NEW_LOCAL_OUTPUT_DIR>
& <REPO>/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q43_targeted_read/verify.py --input-dir <NEW_LOCAL_OUTPUT_DIR> --output <NEW_VERIFICATION_JSON_OUTSIDE_INPUT_DIR>
```

Máy nghiệm thu: pilot `E:/r3b/p`, tokenizer `E:/Git/coliee-case-retrieval/cache/tokenizers/qwen38_27b_fp8`. Gói kiểm local nằm tại `pipeline_v2/reviews/cm4_q43_targeted_read/local/final_benchmark/`, bị ignore vì có text nguồn. Clone khác cần tạo lại bằng CLI. Không commit raw sources hoặc nguyên payload lịch sử.

Benchmark chọn đúng các focus case đã được duyệt, kiểm locked manifest/source/admission hashes, frozen need container và tool enum/menu. Labels/expected literal body chỉ dùng khi chấm, không vào `execute`. Không cần có campaign mới.

## Chạy riêng một request mock

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q43_targeted_read --input <REQUEST_JSON> --sources <SOURCES_INVENTORY_JSON> --output <NEW_RESULT_JSON>
```

Mỗi subdirectory benchmark có REQUEST/SOURCES/PROVENANCE/RESULT để tái hiện. Inventory format `{root,files:[{case_id,path,sha256}]}`. Có thể dùng fixture độc lập từ tests để chạy API mà không cần corpus. Output phải mới, tách inputs/sources. Chỉ `result.model_payload` là DTO mô phỏng; không gửi toàn artifact host cho model. `grants`/EXPLICIT need là attestation, không công cụ cấp quyền runtime.

## Kiểm local

```powershell
& <REPO>/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/cm4_q43_targeted_read/tests -t . -v
& <REPO>/.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_whole_case_source_index -v
```

Kỳ vọng 22 + 13 PASS. `OUTPUT_CHECKSUMS.sha256` khóa bytes của code và báo cáo; file checksum không tự chứa hash của chính nó. Dùng `Get-FileHash -Algorithm SHA256` đối chiếu khi nhận gói.

## Giới hạn vận hành

Không tích hợp runtime. Exact fitter, full-provider tokens, quyền cite thật và ảnh hưởng verdict đều UNKNOWN. Footnote primary là known revisit: +213 byte trong payload hiện tại, +92 token DTO, không evidence lần đầu. Tìm thấy prefix nhóm028250 không tự tạo quyền. Own footnote có quotation có thể bị bỏ sót bảo thủ. Chưa đủ căn cứ chọn query case chạy thật hoặc suy tăng TP. Mọi integration/pilot tiếp cần quyết định riêng; bàn giao này kết thúc Q4.3.
