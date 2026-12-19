# Q3.1.2 — CLI bàn giao AG

Base `4db58d3`, hướng dẫn main `787116c`; dùng commit bàn giao trên `codex/review-quality`, checkout cách ly. Đọc [REPORT.md](REPORT.md), [GRANT_TRACE.md](GRANT_TRACE.md), [schema](../../experiments/cm4_q312_review/SCHEMA.md). Gói này chỉ CPU offline; không tích hợp runtime/pilot, không chặn Retrieval. Các hướng bỏ trực tiếp12/đổi contract60/redesign303 đều không thực hiện.

Thay placeholder, chạy từ repo triển khai. `<Q311_EXPORT>` là frozen473episode export gốc (SHA9c300658…68780 ở báo cáo). `<Q311_RESULTS>` là kết quả Q3.1.1 đã khóa (SHA7def65c5…52569). `<SOURCE_CHECKOUT>` chứa năm ledger/manifests đúng `EXPORT_SUMMARY.json` và341casefiles đúng source hash. `<NEW_DATA>`/`<NEW_REPORTS>` là thư mục mới; không ghi lên các gói lịch sử hoặc nguồn. Absolute source paths khác máy làm inventory/export hash thay đổi hợp lệ; ghi hash mới và đối chiếu frozen source/projection, không vá artifact cũ.

```powershell
$q312Python = '<SOURCE_CHECKOUT>/.venv/Scripts/python.exe'
& $q312Python -B pipeline_v2/reviews/cm4_quality_q3_1_2/export_history.py --main-root '<SOURCE_CHECKOUT>' --baseline '<Q311_EXPORT>' --output '<NEW_DATA>' --report-dir '<NEW_REPORTS>'
& $q312Python -B -m pipeline_v2.experiments.cm4_q312_review --input '<NEW_DATA>/EPISODES.json' --sources '<NEW_DATA>/SOURCES.json' --output '<NEW_DATA>/QUALITY_RESULTS.json'
& $q312Python -B pipeline_v2/reviews/cm4_quality_q3_1_2/measure.py --data '<NEW_DATA>' --baseline-results '<Q311_RESULTS>' --report-dir '<NEW_REPORTS>'
& $q312Python -B pipeline_v2/reviews/cm4_quality_q3_1_2/delivery_audit.py --data '<NEW_DATA>' --report-dir '<NEW_REPORTS>'
```

`measure.py` tự chạy lại analysis để đo và ghi QUALITY_RESULTS deterministic; đối chiếu checksum CLI độc lập. Outputs: export/SOURCES/full advisory trong NEW_DATA; coverage từng stage/episode/candidate, grants, summary/benchmark/invariants/tests trong NEW_REPORTS. Không có ledger/checkpoint vận hành mới, không background helper. Dừng bằng Ctrl+C; bỏ output dở và chạy lại vào thư mục mới sau khi sửa nguồn đúng quy trình. WAL/SHM, hash sai, missing nguồn/cohort hoặc permission binding sai là blocker; giữ log/artifact, không hạ guard hoặc thay pins để vượt.

Mốc đối chiếu:473episode,2.911evidence,341sources,442boundedcandidateoffers trên327candidatecase,6.301queryoffers. Một role có thể đồng thời VERIFIED/UNEXPORTED/OTHER_TYPE; NO_PERMISSION chỉ nói về exported supported capabilities, không toàn runtime. Paragraph/focus route không được dùng như byte grant. Mọi proposal phải ở current span, khôngrequested_span; chưa phải delivery/evidence và không quyền conclude.

Khóa output trước khi nối nhãn. AG sau đó đánh giá4TP/7FP/3FN đã vào Review, kiểm subject và cảnh báo dư ở các ID theo promptAG;5FNngoàishortlist tách riêng. Không đưa nhãn vào adapter, không điều chỉnh theo case ID. Báo riêng protocol coverage, human fixture positives, semantic pinpoint accuracy và TP risk. Output lịch sử hiện tại0pinpointlocated,149fragments/111episodes,560groupedwarnings; không suy chất lượng từ warningcount hoặc grants tăng.

Không chạy provider/retrieval/inference để bổ sung evidence. Không xóa12thao tác, không cắt60/303. Runtime/pilot thuộc hướng dẫn AG riêng, không được gói này cấp quyền. Khi đánh giá xong, giữ checksum và provenance, dừng sau Q3.1.2.
