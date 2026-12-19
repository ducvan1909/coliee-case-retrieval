# R3.2a.1 · Bàn giao CLI offline

Base `4420be20f681fe87cdf7155ce6acfb8d06c10cad`, kế hoạch main `787116c9e6d4be86664d82e573d384377c03c1cd`. Dùng checkout nhánh Retrieval và venv repo. Không thay manifest/snapshot đã seal hoặc sửa schema lịch sử. Các file schema trong gói này chỉ mô tả export mới; validator quan hệ nằm trong module.

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool inspect --manifest "<adapter-manifest.json>" --output "<new-static-dir>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool.state --manifest "<adapter-manifest.json>" --state-manifest "<state-selectors-v2.json>" --output "<new-state-dir>"
```

Output phải mới, ngoài original_inventory và capture_inventory. Giữ nguyên original_manifest và result locks của R3.1.1/B2; copy export sang capture riêng có inventory raw SHA. Manifest adapter cm4-b2-pool-scored-v1 không đổi. [Contract R3.2a](../cm4_quality_r3_2a/CONTRACT.md) tiếp tục áp dụng cho hash/mapping/ordered refs/score-only rawdiff/consumer/giới hạn; phần bổ sung này thay hướng dẫn null ID, run mapping và boundary của bản trước.

## Static capture và null branch ID

- Capture giữ fullscope và original baseline_observation nguyên trường, thêm `provenance_path` relative tới sidecar nằm trong capture inventory. [CAPTURE schema](CAPTURE.schema.json). ID khác null phải tiếp tục đúng công thức; thiếu field action_id hoặc sai observed ID bị chặn. Không chèn ID tính lại vào observation.
- Sidecar [PROVENANCE](PROVENANCE.schema.json) có common fields schema/format/scope/ledger/producer/campaign_manifest/mapping/source_run/source_case_plan. Mỗi artifact ref có path relative + raw SHA256; không truy cập file ngoài inventory. `producer` là raw dual_search.py đúng pin trong ledger config hoặc case plan, không phải file tùy chọn chỉ chứa nhãn phiên bản.
- Đường `compute-cache-null-v1`: bổ sung original wave_plan, cache_result, code_producers và hybrids theo branch. code_producers chứa raw cloud_wave.py, compute/cache.py, compute/core.py đúng pin ở cả wave plan và ledger. `hybrids[name]` gồm result/binding artifact refs: original hybrid.json và hybrid.binding.json. Stage seal phải khớp policy/plan fingerprint/parent item/branch/query/stage/parent binding/content SHA. Không tạo branch hits/prepared mới để lấp artifact thiếu.
- Hidden cache item/plan/action binding phải khớp native parent action; chỉ phép thay m6_source_need theo cache.lookup hiện hành được kiểm. Hybrid request_id/query case/query SHA, wave branch text và anchor span phải khớp original record. ID host tính lại xuất riêng dưới RAW_DIFF.branch_provenance với `classification=DERIVED`, observed_action_id=null giữ nguyên.
- Đường `dual-search-branch-action-null-v1` dùng original M6 journal export array và independent search_admitted/search_returned operation/query/case/limit/request binding. Không chuyển một bản sao branch record thành journal chứng thực. Thiếu artifact hoặc không nhận diện được producer/source pin thì BLOCKED, không bỏ guard.

## Bảng mapping có nguồn

`mapping` giữ campaign_id (B2 run_id), query_case_id, ledger_run_id, per_case_id, query_source_hash, ledger_sha256 và toàn continuation_lineage (run_created.config.cm23.run_binding). Giữ nguyên cả hai ID; không rename hoặc suy từ basename/thứ tự/query case.

`campaign_manifest` là projection mới [CAMPAIGN_MAPPING](CAMPAIGN_MAPPING.schema.json) có campaign_id, source_run_name, case_run_relative, source_case_record và cases mapping. Nó phải chỉ tới raw original source_run (RUN.json cm4-local-train-run-v1) và source_case_plan (PLAN.json), qua sidecar refs đã khóa. Kiểm unique original RUN case row/hash, exact source_case_record, PLAN==ledger local_plan và validator native RUN↔PLAN/continuation. Projection không thay cho original authority. Campaign B2 label có thể khác RUN.name; mapping ghi riêng, đối soát với inventory campaign được khóa độc lập của AG.

## Prefix v2 · chỉ năm search query đầu

State selector [STATE_SELECTOR_V2](STATE_SELECTOR_V2.schema.json) dùng schema cm4-b2-pool-state-probe-v2, adapter_manifest_sha256 và prefixes[{scope,provenance_path}]. Không cung cấp seq cắt bằng tay. `ledger` sidecar phải là full ordered events JSONL, có parent firstsearch lifecycle thành công và complete_source_survey đã hoàn tất trước request của search. Không đọc trực tiếp SQLite qua CLI này; AG xuất chỉ đọc sang capture mới.

CLI tìm action_started có ID search query, xác minh fingerprint([request_id,'action']), ghép đúng admission/result/action_result, rồi lấy nguyên bytes các dòng trước request_admitted tương ứng. Báo source ledger SHA, prefix SHA/event binding, boundary seq/request/action IDs. Prefix phải replay ra idle, approved source gate và giữ Survey/evidence. Không cắt trước action_started, không xóa pending/in-flight/active state. Nhóm thứ hai trở đi giữ static-only.

Mỗi phía khởi tạo RunState từ list events deepcopy riêng để giữ validator response_schema_recovery và hash suffix. Không deepcopy RunState hoặc bỏ recovery fields. State probe vẫn dùng host RAM, không durable continuation. Selector v1 tiếp tục đọc prefix đã cung cấp nhưng chỉ nhãn OBSERVED_PREFIX_ONLY, không chứng minh boundary event-linked mới.

## Đọc kết quả và điểm dừng

Static exit0=RECONSTRUCTED, exit3=INCOMPLETE theo nhóm, exit2=INVALID global. Đọc SUMMARY/OBSERVATIONS/RAW_DIFF/READINESS; không chỉ nhìn exit. State exit0=DIAGNOSTIC_ONLY, xem từng STATE_READINESS row SIMULATED hoặc UNKNOWN và error_type/reason. permission_grants=[] và review_ready=false luôn giữ.

AG kiểm51BASELINE so original observations và510refs mỗi phía; kiểm5prefix đầu qua mapping mới, recovery/isolation hai nhánh. Codex chỉ kiểm fixture/mock, chưa đối soát artifact thật. Không dùng chẩn đoán bỏ guard cũ để duyệt pilot, không vá trong bộ nhớ hoặc sửa pins. Không dùng state lịch sử46nhóm sau làm CONTEXT.

Xem [PRODUCER_AUDIT](PRODUCER_AUDIT.md) và [RUNTIME_GAPS](RUNTIME_GAPS.md). Dù offline đạt, đường pilot hiện còn BLOCKED_RUNTIME: thiếu runner/bridge durable, actual admission/fitting/visibility receipt, one-search-query fence và crash/resume chống gửi trùng đã kiểm cho adapter. AG có quyền pilot có điều kiện theo main787116c; không cần xin lại khi đủ kỹ thuật, nhưng không tự viết runner hay dùng campaign tổng thay thế. Codex không prepare/inference trong lượt này. Dừng R3.2a.1.
