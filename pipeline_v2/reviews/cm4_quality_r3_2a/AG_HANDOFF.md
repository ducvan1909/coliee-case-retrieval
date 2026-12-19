# Bàn giao R3.2a offline cho AG

Base `69b83f7`, kế hoạch main `3f54b9f7abb6695480970693d40a172d8ba3344e`. Chạy từ root checkout Retrieval; dùng venv repo. Mọi `<...>` bên dưới là placeholder, không phải lệnh vận hành B2/Review.

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool inspect --manifest "<adapter-manifest.json>" --output "<new-static-diagnostic-dir>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool.state --manifest "<adapter-manifest.json>" --state-manifest "<state-selectors.json>" --output "<new-state-diagnostic-dir>"
```

Đọc [CONTRACT](CONTRACT.md), [adapter schema](ADAPTER.schema.json), [capture schema](CAPTURE.schema.json), [state selector schema](STATE_SELECTOR.schema.json) và [audit/readiness](SOURCE_AND_STATE_AUDIT.md). Output phải mới và ngoài cả hai source root. Giữ snapshot, R31 manifest và inventory gốc nguyên bytes; export sang root mới, không sửa manifest gốc để trỏ root mới.

1. AG giữ checksum của R31 manifest nguyên bản; khai đúng original_inventory.root/files từ manifest. CLI tái kiểm raw SHA, bundle, logical arms, winner replacement, alias/signature và result lock theo R3.1.1. Không copy hoặc normalize BOM/newline để làm hash khớp.
2. Export observation BASELINE gốc và full scored_passages theo mỗi scope từ artifact đã audit sang JSON riêng; giữ original branch records, origins/open_ref và case_union/RRF. Không cần raw execute_branch hoặc prepared vì đây là adapter mới đã duyệt, không phải strict replay. Mỗi packet kèm sources raw đã hash, query_order và nhãn session provenance. Không chọn/ghép bằng text hoặc score, không nhập verdict/gold.
3. Giữ evaluation B2 độc lập nguyên raw bytes và seal; chỉ định path/hash trong capture root. Nếu manifest R31 gốc khóa evaluation thì capture raw hash phải trùng. Khóa export/inventory trước khi xem output. CLI không thu trực tiếp SQLite/M3/corpus và không tự chọn tập query case.
4. Kiểm 51 nhóm bằng inspect; dự kiến có tối đa102 observation và510hit mỗi phía nếu nguồn đủ và baseline gate đạt. Đây là số đối soát từ kế hoạch, không hardcode tổng vào selector. Đọc BLOCKED từng nhóm và RAW_DIFF kể cả khác score; không chỉ nhìn tổng. Không nới whitelist để ép pass.
5. Tách năm nhóm query_order=1: export full JSONL prefix trước search đầu, có run_created + Survey/accepted source decision/received evidence hợp lệ. Prefix phải thuộc capture inventory và selector khóa SHA cùng fullscope. State probe chỉ dựng bản sao RAM, chạy host transition/session rồi xuất readiness. Tên run trong identity phải khớp scope; không nối alias run bằng suy đoán. Thiếu provenance/export phù hợp thì UNKNOWN.
6. Với 46 nhóm sau, chỉ đánh giá input tĩnh; không đưa state BASELINE sau Review cho CONTEXT hoặc xóa lịch sử để coi là state đầu. Giữ quy trình riêng của hai nhánh và báo sai lệch đầu tiên; mọi pilot/inference/prepare/pins vẫn chưa được cấp quyền.

Exit static: 0=RECONSTRUCTED, 3=INCOMPLETE với output diagnostic, 2=INVALID stdout. State CLI exit0=DIAGNOSTIC_ONLY kể cả các dòng UNKNOWN; luôn đọc STATE_READINESS.json, không dùng exit0 làm run gate. Exit2 là manifest/inventory/contract không hợp lệ. Không resume hoặc seal READY từ các output này.

Codex chỉ thử fixture/mock; chưa kiểm đủ51nhóm thật hoặc năm prefix thật, không mở DB/artifact B2 thật, không retrieval/rerank/provider/inference/deploy. Không sửa production/model/chunk/caps/pins, không tích hợp Q3/advisory. Dừng R3.2a.
