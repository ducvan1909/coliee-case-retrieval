# Q2.3c — bàn giao cấu hình và số liệu host

Đây là bàn giao code/CLI và mock acceptance, **không phải authorization vận hành**. Codex không tạo/prepare campaign thật, không chọn tập query case, khóa pins, seal, migrate/resume thật, inference hoặc deploy. Trước vận hành đọc CM4_CURRENT.md, CM4_AG_RUNBOOK.md và CM4_AG_MONITORING.md; chỉ dùng lệnh khi có nhiệm vụ riêng cho AG. Không merge nhánh đối chứng.

## Cấu hình mới

Nguồn duy nhất là entry JSON được truyền qua `pipeline_v2.run train --config`. Không có cờ mode độc lập và không tự đọc mode từ environment. Giữ nguyên toàn bộ entry full-case hợp lệ; khi được phép tạo cấu hình **mới**, thêm đúng object:

```json
"compact_case_profile": {
  "version": "cm4-compact-case-profile-v1",
  "mode": "CORE"
}
```

Mode cho phép: OFF (mặc định khi thiếu key), CORE, CORE_WITH_JUDGES. OFF object hợp lệ được chuẩn hóa bỏ key trong entry/options. `null`, string, thiếu version, extra key, mode/version sai bị từ chối. ON chỉ trên full-case local path; survey-only và Modal worker cũ không hỗ trợ ON sẽ bị chặn. CORE chỉ neutral explicit và date có uncertainty; mode judges chỉ thêm explicit judges theo need. Không thay model/chunk/reranker/selector/field eligibility.

Ví dụ CLI **placeholder, chưa thực thi**:

```powershell
$python = "<CHECKOUT>/.venv/Scripts/python.exe"
# Chỉ dùng cho run mới khi AG đã được giao vận hành/chốt phạm vi.
& $python -B -m pipeline_v2.run train --root "<CHECKOUT>" --name "<NEW_RUN_NAME>" --query "<QUERY_CASE_ID>" --config "<NEW_ENTRY_JSON>"
# Read-only: kiểm mode hiệu lực của named run / case plan.
& $python -B -m pipeline_v2.run status --root "<CHECKOUT>" --run "<RUN_NAME>"
& $python -B -m pipeline_v2.experiments.cm4_local_runtime inspect --root "<CHECKOUT>" --run-dir "<CASE_DIR>"
```

`status` và case `inspect` xuất `compact_case_profile` với mode/version hiệu lực. Không đưa option này vào biến môi trường, runtime kwargs tự sửa, entry/pins cũ hoặc spec Modal. CLI vẫn dùng parser hiện hành; không cần `--compact-case-profile` để tạo nguồn cấu hình thứ hai.

## Guard trước resume

- ON nằm trong entry/options/plan/config identity và Engine config. Đổi mode/version giữa chừng bị chặn; entry/options hoặc RUN/config lệch cũng bị từ chối trước helper.
- Giữ nguyên code/source/config digests và mọi pin/seal lịch sử. OFF tương thích cấu hình thiếu key, không có nghĩa code mới được tự resume một campaign đã pin code cũ.
- Không chỉnh RUN/PLAN, thêm key OFF, đổi entry file hoặc cập nhật checksum bằng tay để vượt guard. Raw entry file thay bytes vẫn thay input pin, dù OFF được chuẩn hóa về cùng mode.
- Khi có drift/outcome unknown, giữ artifacts, báo request/call/attempt IDs và checkpoint; không reset/fresh query case đã chạy. Continuation cần cơ chế/ủy quyền đã kiểm riêng, không tự migrate trong đợt này.

## Đọc telemetry

Artifact mỗi case: `<CASE_DIR>/COMPACT_PROFILE_TELEMETRY.json`, ghi atomic với checksum nhúng `snapshot_sha256` và snapshot version. Dùng `compact_profile_telemetry.read_snapshot(path)` để kiểm checksum trước khi đọc counters; không dùng sealed `compute.storage.read`. Không ghi đè snapshot nếu đã có external seal lịch sử. Xem TELEMETRY_SCHEMA.md. Đọc `admitted_requests` cùng eligible/included/unobserved/unknown counts, field enums, omission/failure reasons và delta token đã quan sát. Preview không phải request mới. Index reuse và phần không quan sát được vẫn UNKNOWN.

Phân biệt HTTP response, ledger outcome và trạng thái đã gửi. Attempt file được ghi trước POST: không có response/receipt đủ binding thì submission UNKNOWN. Có response mà chưa reconcile native receipt vẫn logical UNKNOWN. Retry vật lý giữ request root và chi phí của từng attempt; delta token logic không phải physical bill. Dùng cost/usage journal hiện hành làm nguồn chi phí, gồm lỗi/retry/unknown.

Collector không thêm tokenize nhưng hiện O(N) history mỗi checkpoint. Mock 1/10/100 rows đo riêng trong PERFORMANCE_SCALING.csv; chưa có nghiệm thu latency campaign thật. Khi artifact thiếu/stale hoặc có `HOST_TELEMETRY_UNAVAILABLE`, giữ N/A, so admissions/IDs với ledger và checkpoint log; không dùng 0 thay UNKNOWN. Telemetry không cấp quyền conclude, evidence receipt hay coverage.

## Kiểm local có thể tái hiện

Các lệnh dưới chỉ dùng synthetic fixtures/mock, asset corpus được hash và đọc trực tiếp cho bốn test lịch sử; không chạy named campaign:

```powershell
$py = "<CHECKOUT>/.venv/Scripts/python.exe"
$audit = "pipeline_v2/reviews/cm4_quality_q2_3c"
& $py -B "$audit/configuration_probe.py"
& $py -B "$audit/operational_audit.py" --main-root "<ASSET_CHECKOUT>" --repeats 5
& $py -B "$audit/corpus_probe.py" --main-root "<ASSET_CHECKOUT>"
& $py -B "$audit/scaling_probe.py" --main-root "<ASSET_CHECKOUT>"
& $py -B "$audit/projection_regression_probe.py" --main-root "<ASSET_CHECKOUT>"
& $py -B "$audit/recovery_fixture_probe.py" --temp-root "<EMPTY_SHORT_SYNTHETIC_TEMP_DIR>"
& $py -B "$audit/delivery_audit.py"
```

Lỗi Aqua-Gem `KeyError: text` của test lịch sử được giữ trong CORPUS_TESTS.json, tái hiện đúng cả base. Không sửa old test hoặc tắt M2b.1 để ép PASS. Test `test_compact_input_integration` cần tokenizer Qwen đã pin tại `cache/tokenizers/qwen36_27b_fp8`; hiện thiếu ở cả hai checkout, không tải hoặc thay tokenizer. Recovery fixture cần temp root ngắn trên Windows; kết quả và guard refusal được phân loại trong REPORT/TEST_RESULTS, không thay reviewed-host list để ép PASS. Không có quality/F1 hoặc savings live được chứng minh; 704 historical attempts vẫn UNKNOWN transport_fingerprint. **Dừng sau Q2.3c.**
