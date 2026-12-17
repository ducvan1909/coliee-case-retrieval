# R2.7b — bàn giao builder offline cho AG

Base `169ecc595f6477f6cd31195a1e4bb096776864d2`; tài liệu main `8c1658e05afc89133a86c2ba2718faaa90ab6fcb`. Implementation là commit chứa gói này trên `codex/retrieval-quality`: ghi `git rev-parse HEAD` vào receipt bàn giao và đối chiếu hashes trong BINDING_CHECK/VALIDATION. Không merge Review Quality/main. Builder version `cm4-reranker-input-builder-v1`.

**Phạm vi được phép:** export history, build inputs, kiểm schema/binding và tokenize bằng asset local đúng phiên bản. Không rerank/inference, retrieval, deploy, prepare campaign, seal/pins, migrate/resume. Runnability chưa được xác nhận vì tokenizer reranker local đang thiếu. Theo [CM4_CURRENT](../../docs/CM4_CURRENT.md), [runbook](../../docs/CM4_AG_RUNBOOK.md) và [monitoring](../../docs/CM4_AG_MONITORING.md) khi có giao việc vận hành riêng; gói này không cấp quyền vận hành.

## 1. Kiểm checkout và tài sản

Chạy tại worktree Retrieval. Xác minh branch/commit sạch, `.venv` repo, corpus UTF-8 nguyên byte, original preparation và helper admission còn đúng SHA. Không cần credential hoặc kết nối mạng. Các artifact cũ dùng absolute locators của máy Windows này; chuyển máy phải phục hồi đúng asset/locator và kiểm hash, không sửa historical binding/pins để vượt gate.

```powershell
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short
$python = '<repo-venv>/Scripts/python.exe'
$audit = 'pipeline_v2/reviews/cm4_quality_r2_7b'
& $python -B -m pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs --help
```

## 2. Export history.jsonl từ lịch sử B0

`audit_history` chỉ dùng R2.5 để lấy locators actual admission và R2.6 RAW_CHANNEL_AUDIT/BASELINE_DIFF để lấy preparation B0 + external binding. Không xuất gold/verdict/scores, không đọc documents của các fusion variants. Mỗi output path phải mới; không xóa output cũ để ép ghi đè.

```powershell
& $python -B -m pipeline_v2.reviews.cm4_quality_r2_7b.audit_history --source-pack '<R25-evidence_pack.json>' --r26-dir '<R26-review-dir>' --output '<fresh-dir>/locators.jsonl'
& $python -B -m pipeline_v2.reviews.cm4_quality_r2_7b.adapter --locators '<fresh-dir>/locators.jsonl' --artifact-root '<artifact-repo-root>' --output '<fresh-dir>/history.jsonl'
```

Actual paths đã kiểm: R2.5 `RESULTS/final/RESULTS/evidence_pack.json`; R2.6 `RAW_CHANNEL_AUDIT.csv` và `BASELINE_DIFF.csv`. Các source packs lớn chỉ local/ignored. Locators có `run_id,query_case_id,search_query_id,need_id,prepared_path,prepared_binding,admission_path,admission_sha256,request_id,mapping_status`. Không tự dùng tập 55 mô tả của AG làm history.

Adapter kiểm external preparation binding lẫn fingerprint nội bộ, request/need/query-case IDs, actual admission query và ordered documents, query-case source/hash/span và candidate document bytes. `source_ref` lịch sử được ánh xạ sang `ref` host, không đổi giá trị. History bám INPUT_SCHEMA.json; fixture nhỏ không nhãn ở `fixtures/history.jsonl`. Legacy reranker query là source anchor, source-bound dùng canonical `source_gate.query_text`; legacy chỉ có fixture trong đợt này. Metadata thiếu giữ UNKNOWN; mâu thuẫn binding INVALID, không fallback thành baseline.

## 3. Build inputs theo contract 6.1

```powershell
& $python -B -m pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs --input '<fresh-dir>/history.jsonl' --output '<fresh-dir>/inputs.jsonl' --report '<fresh-dir>/validation.json'
```

Mỗi history record sinh4rows theo thứ tự BASELINE, PROPOSITION, CONTEXT, ATTRIBUTION, gồm các khóa bắt buộc `run_id,query_case_id,search_query_id,need_id,variant,status,reason,rerank_query,query_sha256,documents_sha256,document_count,source_refs,builder_version`. Host còn có `identical_to`, token status/reason/counts. Query SHA256 là UTF-8 nguyên văn; documents SHA256 là JSON array các strings đúng thứ tự, `ensure_ascii=False,separators=(',',':')`, không newline. Không normalize bytes trước hash.

Sidecar tự động là `<inputs.jsonl>.sidecar.jsonl`: mỗi row giữ cùng scope/variant, ordered `document_mapping` (index trong list → hit_ref/case_id/source_hash/span), documents, original preparation binding và historical mapping status. Cùng text khác ref không khử trùng. Giữ13 historical mapping UNKNOWN dù content/doc arrays xác minh được. So SHA input/output/sidecar trong validation trước và sau copy. Nếu history tự chỉnh sửa, CLI không thay thế audit với original admission: chạy `inventory` để đối chiếu lại, không tin mỗi `export_status` tự khai.

Scorer tương lai chỉ được nhận object **`{'query': row['rerank_query'], 'documents': history['documents']}`**, hoặc đúng `sidecar['scorer_payload']` đã kiểm. Không serialize cả row/sidecar/refs/hash/status/version vào model. Đây là mô tả schema, **không phải lệnh gọi scorer**.

## 4. Status và exit codes

| Giá trị | Cách dùng |
|---|---|
| READY | Nội dung dựng được và binding đủ; không xác nhận token fit hoặc inference được phép |
| IDENTICAL | Trùng biến thể trước đó sau whitespace comparison; xem `identical_to`, không tạo phép thử/call riêng |
| UNKNOWN | Thiếu admission/approved query/source hoặc vượt CPU builder guard; không thay bằng baseline |
| INVALID | Sai schema, hash/span, identity hoặc conflicting refs; giữ reason và các dòng khác |

Builder CLI exit0 = đã xuất rows, vẫn có thể token UNKNOWN/content UNKNOWN; exit2 = xuất được rows nhưng có content INVALID hoặc pair vượt cap; exit3 = input/JSON/key/path/asset configuration error, cần sửa nguyên nhân trước; argparse usage error exit2 có help/usage. Hai export utilities trả0 khi hoàn tất, lỗi exception nonzero (thường1), argparse usage2. Unknown/missing tokenizer không làm mất344rows. Output/report/sidecar/input path collisions, duplicate JSON keys, duplicate `(run_id,query_case_id,search_query_id)` đều bị từ chối; đổi need_id không tạo scope mới. Dừng nếu nonzero, INVALID, scope/hash/order lệch; giữ file và receipt, không retry vô hạn hoặc ghi đè.

## 5. Tokenizer local và giới hạn

Model **Qwen/Qwen3-Reranker-0.6B**, revision **e61197ed45024b0ed8a2d74b80b4d909f1255473**, cap **8192 tokens/pair** từ reranker_protocol. Chỉ snapshot local đúng model/revision; không tải model/tokenizer và không thay bằng tokenizer chat/embedding. Ví dụ sau chỉ tokenize CPU khi asset đã được cung cấp hợp lệ:

```powershell
& $python -B -m pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs --input '<fresh-dir>/history.jsonl' --output '<another-fresh-dir>/inputs.jsonl' --report '<another-fresh-dir>/validation.json' --tokenizer-dir '<HF-cache>/models--Qwen--Qwen3-Reranker-0.6B/snapshots/e61197ed45024b0ed8a2d74b80b4d909f1255473'
```

Checker dùng đúng worker prefix + instruction/query/document template + suffix, `add_special_tokens=False`, không truncation. Vượt cap ghi index/count, không cắt passage hoặc bỏ cặp. Không có tokenizer/dependency local thì token UNKNOWN, không ước lượng chars/4. CPU guards query12000chars/additions4000chars khác model token cap; không xem content READY là token READY. Không có authorization inference kể cả khi token READY.

## 6. Kết quả và phần được ưu tiên

Final86SQ/344rows:216READY,128IDENTICAL,0UNKNOWN/INVALID về **content**; token UNKNOWN cả25.416 pair slots,0verified pairs. BASELINE exact86;6354documents đúng thứ tự,24duplicate-text instances giữ nguyên. PROPOSITION có85đầu vào mới; CONTEXT thêm45 so với các variants trước; ATTRIBUTION trùng CONTEXT86/86, không là thí nghiệm riêng. Ưu tiên **chỉ PROPOSITION** nếu được giao bước đo riêng sau này: coverage/binding đầy đủ và tăng trung bình khoảng152chars, ít hơn CONTEXT khoảng548chars. Đây là lựa chọn input có kiểm soát, không tuyên bố ranking/Recall@10/F1 hoặc chi phí live tốt hơn.

32tests mới PASS; regression84PASS/1ERROR vì thiếu chat tokenizer fixture `cache/tokenizers/qwen36_27b_fp8/tokenizer.json`, không phải reranker asset. Không sửa test để che lỗi, không tải asset. `REPORT.md`, `VARIANT_DIFF.csv`, `BINDING_CHECK.json`, `TOKEN_LIMITS.csv` và `VALIDATION.json` giữ chi tiết. Dừng ở builder offline, không nối DualSearch và không chạy campaign.
