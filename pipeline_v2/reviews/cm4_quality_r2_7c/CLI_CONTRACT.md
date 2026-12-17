# R2.7c — CLI và schema

Chỉ công cụ thí nghiệm cô lập; mặc định không gửi. Python từ venv repo. Những đường dẫn trong ví dụ là placeholder, không là lệnh vận hành đã được cấp phép.

```powershell
$py = '<REPO>/.venv/Scripts/python.exe'
$pkg = 'pipeline_v2.experiments.cm4_controlled_rerank'
& $py -B -m $pkg validate --bundle '<BUNDLE.json>'
& $py -B -m $pkg dry-run --bundle '<BUNDLE.json>'
& $py -B -m $pkg status --bundle '<BUNDLE.json>' --run-dir '<MEASUREMENT_DIR>'
& $py -B -m $pkg execute --bundle '<MOCK_BUNDLE.json>' --run-dir '<FRESH_MOCK_DIR>'
& $py -B -m $pkg collect --bundle '<MOCK_BUNDLE.json>' --run-dir '<MOCK_DIR>'
& $py -B -m $pkg resume --bundle '<MOCK_BUNDLE.json>' --run-dir '<MOCK_DIR>'
& $py -B -m $pkg evaluate --bundle '<MOCK_BUNDLE.json>' --run-dir '<MOCK_DIR>' --gold '<GOLD.json>'
```

JSON stdout; exit0 cho thao tác hoàn tất, exit2 cùng status STOP/reason khi bị chặn. Process crash fixture dùng exit91/92/93, không phải receipt thành công. validate/dry-run không tạo measurement hoặc khởi tạo client thật. Status đọc journal cục bộ. Resume có cùng admission và UNKNOWN barrier như execute; `--retry-safe` chỉ mở lại attempt có proof FAILED_SAFE. Collect chỉ đọc receipt/call ID đã lưu; không gọi lại scorer. CLI có `--allow-real` cho adapter tương lai, nhưng không được dùng trong đợt R2.7c.

## Import R2.7b

```powershell
& $py -B -m $pkg import-inputs --bundle '<IMPORT_CONFIG.json>' --history '<HISTORY.jsonl>' --inputs '<INPUTS.jsonl>' --sidecar '<SIDECAR.jsonl>' --bindings '<ORIGINAL_BINDINGS.jsonl>' --source-root '<SOURCE_ROOT>' --output '<NEW_BUNDLE.json>'
```

Import config là bundle chưa có arms, thêm `cohort_by_run` (run_id → cohort) và `censored_by_run` (run_id → bool); mock thêm `mock_pair_tokens`. File mới phải chưa tồn tại. Không đọc gold/verdict/score. Import thất bại toàn bộ nếu một arm được chọn thiếu binding/tokenizer; không âm thầm bỏ slot để làm phép đo nhỏ hơn. ATTRIBUTION loại khỏi thí nghiệm, CONTEXT chỉ khi bật tường minh.

Mỗi binding JSONL gồm run_id, query_case_id, search_query_id, need_id, prepared_path, prepared_binding, admission_path, admission_sha256, request_id. Các locator là artifact gốc được operator xác minh; original preparation phải có binding đúng, query, ordered documents và passages gồm case_rank. Admission payload phải khớp query/documents. Sidecar/history phải khớp mapping gốc trước rerank. Thứ tự observation sau rerank không là nguồn mapping.

## Execution bundle v1

Xem [fixture nhỏ](fixtures/bundle.json) và `contracts.validate` cho schema cưỡng chế.

- Top level: version, mode (mock/real), scorer, budget, arms; context_enabled=false, reuse_identical=false, operator_authorized=false; mock_plan chỉ dành mock, tokenizer_dir cho asset local.
- Scorer: app_name/model/revision/instruction/max_tokens8192/batch_size8/padding_side=left/dtype=bfloat16/template_sha256/protocol_sha256; function_id explicit.
- Budget: requests, pairs, batches, tokens, attempts, retries, inflight; các hard limit không hỗ trợ phải null và nằm trong unsupported_ack. Không có default ngân sách.
- Arm: run/query case/search query/need IDs, variant, query và hash, ordered documents và digest, ordered passages, sources, pair_tokens/token_status, cohort/cohort_censored, preparation projection/binding. Import thêm original_preparation_binding/admission_sha256/new_mapping_status; real mode bắt buộc hai SHA-256 hợp lệ và VERIFIED_PRE_SEND. historical_mapping_status vẫn độc lập.
- Passage: document_index0-based, case_id, case_rank, hit_ref, source_hash, span_bytes. Case rank1..50; một candidate case có thể có nhiều passages; hai candidate case có text giống vẫn giữ riêng. Không truncation hoặc dedup documents.
- Real tokenizer phải local đúng revision, không download; execute tính lại từng pair. validate/dry-run chỉ kiểm cấu trúc và token khai báo, không cấp quyền execute thật.

## Artifacts và output

Measurement directory chứa journal.sqlite3, process.lock, attempts/<attempt_id>/{intent,submission,raw_receipt}.json, proof lỗi an toàn khi có, collection journals, và evaluations/results-<binding>.json. Adapter thật giữ thêm client admission/submission/result và raw server receipt; tất cả là dữ liệu local ngoài Git. Bundle chứa source text cần thiết để kiểm hash/span, vì vậy không commit bundle thật hoặc upload log nguồn.

Status tách reservation hoàn tất/chưa rõ, attempts/retries, in-flight, logical comparisons/cache hits, submitted và known tokens. Evaluate khóa snapshot trước khi đọc gold; trả cohort riêng, paired deltas, Review refs/pairs, recall/MRR, gold gain/loss và accounting. Thiếu arm là UNPAIRED, partial là CENSORED, F1 mới UNKNOWN. Không tuyên bố winner từ fixture.

Immutable identity gồm bundle, code package, 10 direct modules tái sử dụng, version, branch và HEAD. Commit/code/config đổi làm measurement cũ bị từ chối; không sửa manifest để vượt gate. Không di chuyển hoặc resume run thật trong đợt này.
