# Q3.1 — bàn giao CLI offline cho AG

Nhánh `codex/review-quality`, base `0fc8c7a`; xem REPORT_QUALITY.md và REPORT_EFFICIENCY.md riêng. Không runtime integration/inference/campaign, không sửa nguồn đã seal. Không dùng prototype cấp quyền đọc, conclude, release hay verdict reuse.

Schema đầy đủ: `pipeline_v2/experiments/cm4_q31_review/SCHEMA.md`. JSON input là array, đọc UTF-8/BOM, version `cm4-q31-offline-v1`. Quality input chỉ có declared observations và grants với provenance hợp lệ; không đưa gold/old verdicts vào input. Annotations/evaluation ở file riêng. Generic `read_source` chỉ là offline intent, không phải tool đã mở thêm quyền.

```powershell
$py = "<CHECKOUT>/.venv/Scripts/python.exe"
& $py -B -m pipeline_v2.experiments.cm4_q31_review quality --input "<EPISODES.json>" --output "<NEW_QUALITY.json>"
& $py -B -m pipeline_v2.experiments.cm4_q31_review efficiency --input "<PAIRED_TRACES.json>" --output "<NEW_EFFICIENCY.json>"
```

Output tách hai phân tích, per episode và operation request ID. Chưa biết grant/target thì để thiếu/UNKNOWN, không lấy hit_ref làm grant. Không lấy preview coverage hoặc CPU cues làm evidence receipt. Nếu phần omitted trace không có, để array rỗng; kết quả UNKNOWN là đúng. Body hash/danh sách key đổi không phải full model input hoặc semantic state equivalence.

Local fixture/audit tái hiện (chỉ đọc historical source):

```powershell
$audit = "pipeline_v2/reviews/cm4_quality_q3_1"
& $py -B "$audit/fixture_audit.py"
& $py -B "$audit/historical_audit.py" --main-root "<READ_ONLY_SOURCE_CHECKOUT>"
& $py -B "$audit/historical_trace_adapter.py"
& $py -B "$audit/delivery_audit.py"
```

historical_audit yêu cầu đúng checksum hai gói audit và 5 nguồn native không WAL/SHM đang được writer dùng. Không chạy prepare/migrate/resume/status có side effects để tìm dữ liệu. Thiếu lớp thì bàn giao UNKNOWN. Phí 72 turn là observed cost, không savings; 303 redesign turns ngoài phạm vi. 5 regression skips do asset lịch sử vẫn được báo riêng. Không đợi Retrieval và không sửa artifact của AG. Dừng sau Q3.1 offline.
