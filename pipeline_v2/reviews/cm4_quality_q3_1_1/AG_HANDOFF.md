# CLI Q3.1.1 cho AG — CPU offline, ADVISORY_ONLY

Base triển khai `8c23ea3`, tài liệu main `3f54b9f`; dùng commit bàn giao trên `codex/review-quality`. Không merge/chờ Retrieval. Đọc [REPORT.md](REPORT.md) và [schema](../../experiments/cm4_q311_history/SCHEMA.md). Chỉ xử lý nguồn lịch sử đã biết, không tạo campaign, prepare/pins, inference hoặc service.

Chạy từ repo triển khai. Thay placeholder bằng đường local; `<FRESH_DATA>` và `<FRESH_REPORTS>` phải là thư mục output mới, tránh ghi lên gói lịch sử hoặc kết quả đã khóa. `<SOURCE_CHECKOUT>` chứa đúng năm ledger/473 manifest theo `EXPORT_SUMMARY.json`; giữ nguyên relative cache paths. Các script từ chối cohort thiếu hoặc nguồn SQLite chưa có snapshot nhất quán. Không chỉnh manifest/pins để vượt kiểm.

```powershell
$q311Python = '<SOURCE_CHECKOUT>/.venv/Scripts/python.exe'
& $q311Python -B pipeline_v2/reviews/cm4_quality_q3_1_1/export_history.py --main-root '<SOURCE_CHECKOUT>' --output '<FRESH_DATA>' --report-dir '<FRESH_REPORTS>'
& $q311Python -B -m pipeline_v2.experiments.cm4_q311_history adapt --input '<FRESH_DATA>/EPISODES.json' --output '<FRESH_DATA>/QUALITY_RESULTS.json'
& $q311Python -B pipeline_v2/reviews/cm4_quality_q3_1_1/replay_audit.py --data '<FRESH_DATA>' --report-dir '<FRESH_REPORTS>'
& $q311Python -B pipeline_v2/reviews/cm4_quality_q3_1_1/measure.py --data '<FRESH_DATA>' --report-dir '<FRESH_REPORTS>'
& $q311Python -B -m unittest pipeline_v2.experiments.cm4_q311_history.tests.test_offline_history pipeline_v2.experiments.cm4_q31_review.tests.test_offline_review
```

Replay CLI cho export đối chứng đã có:

```powershell
& $q311Python -B -m pipeline_v2.experiments.cm4_q311_history replay --input '<LOCKED_12_OPERATIONS.json>' --output '<FRESH_REPLAY_RESULTS.json>'
```

Không thêm request ID ngoài allowlist. `source_inventory_sha256` trong replay envelope là hash **CSV reconciliation chọn thao tác**; trong adapt envelope là hash **canonical inventory năm ledger/473 manifest**. Hai inventory khác nhau được ghi rõ trong artifact. `replay_audit.py` sử dụng reconciliation allowlist đóng băng và metadata Q3.1 `TURNS_72.csv`, không dùng bảng gold coverage. Historical branch thiếu omitted trace cố ý giữ UNKNOWN; simulated fixture branch không phải historical Engine replay. Không thay UNKNOWN bằng dữ liệu từ future trace.

Khóa output/checksum trước khi AG ghép nhãn. Kết quả gốc: 473 episode, 2.911 evidence rows, 925 query grants, 1.041 lexical cues, 105 đề xuất span/52 episode. Check SHA export/result trong `QUALITY_SUMMARY.json`; absolute path trong provenance làm export hash thay đổi hợp lệ khi chuyển máy, phải ghi inventory/hash mới và đối chiếu source SHA cùng projection thay vì sửa path bằng tay trong artifact đã khóa.

AG đánh giá riêng 4 TP, 7 FP, 3 FN đã vào Review sau khi khóa output; năm FN ngoài shortlist tách riêng. Tín hiệu cần human declaration không được ghi thành tự động phát hiện. Cue identity/quote/adoption/pinpoint chưa xác minh có thể cảnh báo sai hoặc bỏ sót; permission UNKNOWN không phải runtime denial. Không dùng advisory làm evidence, identity verdict, quyền conclude hoặc chính sách loại candidate case.

Mẫu kết quả 12 thao tác: 3 candidate reads +9 query-context reads; historical UNKNOWN12, direct omission fixture DIFFERENT12. Dừng tại sai khác đầu, không dùng historical continuation sau phân kỳ để khẳng định equivalent. 60 lượt đổi contract và303 redesign vẫn hoãn; không công bố live savings.

Raw source text và full advisory để ngoài Git trong cache; commit chỉ metadata/fixture/report. Khi thiếu asset, hash lệch, nguồn còn WAL hoặc quyền chưa chứng minh, giữ artifact/log và báo blocker. Không chạy model để bổ sung trace. Dừng sau đánh giá offline Q3.1.1.
