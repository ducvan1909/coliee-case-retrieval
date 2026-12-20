# Q3.1.3 — CLI offline cho AG

Base `a6235f4`, tài liệu main `56235d5`, nhánh `codex/review-quality`; dùng commit bàn giao, checkout cách ly. Đọc [REPORT.md](REPORT.md), [CASE_DIAGNOSIS.md](CASE_DIAGNOSIS.md), [SCHEMA](../../experiments/cm4_q313_review/SCHEMA.md). Không thay Review/pilot/runtime. Không cần chờ Retrieval. Advisory OFF cho pilot; không bỏ12/60/303thao tác.

Các input `<Q312_INPUT>`/`<Q312_OUTPUT>` là export/output Q3.1.2 đóng băng, raw SHA tương ứng `f4ad6b5d…be23619c`/`084247a0…3282083`. Nếu thiếu raw cache, tái tạo bằng CLI của [Q3.1.2](../cm4_quality_q3_1_2/AG_HANDOFF.md), output mới và đối chiếu SHA/source/projection. Không sửa các gói cũ. `<SOURCE_CHECKOUT>` chứa đúng native ledgers/manifests đã biết,5ledger SHA trong DELIVERY_EXPORT_SUMMARY. `<NEW_DATA>`/`<NEW_REPORTS>` phải mới, tránh overwrite locks hoặc artifact đã seal.

```powershell
$q313Python = '<SOURCE_CHECKOUT>/.venv/Scripts/python.exe'
& $q313Python -B pipeline_v2/reviews/cm4_quality_q3_1_3/export_delivery.py --input '<Q312_INPUT>' --main-root '<SOURCE_CHECKOUT>' --output '<NEW_DATA>/DELIVERY.json' --report-dir '<NEW_REPORTS>'
& $q313Python -B -m pipeline_v2.experiments.cm4_q313_review analyze --input '<Q312_INPUT>' --q312-output '<Q312_OUTPUT>' --delivery '<NEW_DATA>/DELIVERY.json' --output '<NEW_DATA>/LOCKED.json'
& $q313Python -B pipeline_v2/reviews/cm4_quality_q3_1_3/summarize.py --locked '<NEW_DATA>/LOCKED.json' --input '<Q312_INPUT>' --report-dir '<NEW_REPORTS>'
```

Nếu không có delivery proof, bỏ `--delivery`; kết quả phải giữ UNKNOWN_PRIOR_DELIVERY, không bịa flags. Có proof thì false chỉ “chưa fully delivered”, không toàn bộ bytes mới. Không lấy trace/receipt sau cutoff. Phân biệt current visibility, delivered history và retained evidence.

Sau khi khóa output và lưu checksum mới được nối nhãn đánh giá. Tạo `<ANNOTATIONS.json>` theo SCHEMA, reviewer/provenance/evidence refs độc lập; không thêm nhãn vào analyze input. Script host post-lock bên dưới chỉ đọc nhãn AG được phép và trả locator metadata, không tạo signal hoặc đọc text ngoài quyền vào advisory.

```powershell
& $q313Python -B pipeline_v2/reviews/cm4_quality_q3_1_3/post_lock_review.py --locked '<NEW_DATA>/LOCKED.json' --input '<Q312_INPUT>' --q312-output '<Q312_OUTPUT>' --labels '<AG_Q312_LABEL_JOIN_EVALUATION.json>' --sources-root '<SOURCE_CHECKOUT>/data/task1_train_files_2026/cases' --report-dir '<NEW_REPORTS>'
& $q313Python -B -m pipeline_v2.experiments.cm4_q313_review evaluate --locked '<NEW_DATA>/LOCKED.json' --annotations '<ANNOTATIONS.json>' --output '<NEW_DATA>/EVALUATED.json'
& $q313Python -B -m unittest discover -s pipeline_v2/experiments/cm4_q313_review/tests
```

`post_lock_review.py` cần OUTPUT_LOCK.json từ summarize và AG label checksum khớp Q312 output. UNKNOWN_REVIEW_TEMPLATE là mẫu chưa chấm, không giả làm independent gold. Hiện45candidate suggestions chưa có needed-span reference nên USEFUL0/EXCESS0/UNKNOWN45;0không phải precision0. Không phân loại EXCESS chỉ từ TP hoặc revisit. External reviewed-span evidence inventory chưa được evaluate API hỗ trợ; xem [MINIMUM_CONTRACT.md](MINIMUM_CONTRACT.md). Không mở bảng lịch sử `Q31_GOLD_FP_FN_COVERAGE.csv` trong quy trình này.

Mốc tái hiện:473episode,2.058first-stop rows (1.912AMBIGUOUS_SUBJECT +146NO_SIGNAL),149contextfragments (104query/45candidate),61queryrevisitflags. Ba Review FN:033345(1episode),064454(4),030760(1), đều0suggestion. FiveFNngoàiReview tách riêng. Kiểm034675/064698 về subject;040685/063754 về warning noise sau khi có reviewer labels. Metadata human paragraph23/24 của030760 nằm ngoài covering context grant; reference AG offsets lệch, không tự sửa. Giữ source/hash/offset/annotation uncertainty.

Để kiểm lại bản sửa fixture mà bảo toàn lock cũ, chạy analyze sang một output file khác rồi `delivery_audit.py --locked '<OLD_LOCKED>' --final-locked '<NEW_LOCKED>' --report-dir '<NEW_REPORTS>'`. Công cụ yêu cầu lock object tương đương; đổi absolute input path làm `file_bindings` khác, khi đó phải đối chiếu riêng canonical source bindings và diagnostic rows, không vá lock để ép equality. Các flag “before labels” mô tả luồng dữ liệu của các bước CLI, không chứng minh reviewer chưa từng biết corpus lịch sử.

Không background helper, network request, vận hành ledger/checkpoint mới hoặc quota inference. Dừng Ctrl+C nếu lỗi; giữ output/log dở và chạy lại vào thư mục mới sau khi xử lý nguồn đúng quy trình. WAL/SHM/hash/cohort/binding lệch phải chặn, không hạ guard. Bàn giao vận hành khác theo [CM4_AG_MONITORING.md](../../docs/CM4_AG_MONITORING.md); gói này không cấp quyền pilot. Dừng sau Q3.1.3.
