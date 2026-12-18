# R3.1 — CLI offline bàn giao AG

Đọc [STATE_AUDIT](STATE_AUDIT.md), [INPUT_SCHEMA](INPUT_SCHEMA.json), [metadata schema](PASSAGE_METADATA_SCHEMA.json), [output contract](OUTPUT_CONTRACT.md) và [quy trình giám sát](../../docs/CM4_AG_MONITORING.md). Quyết định main `0ff9bace404fae5b78e9872c1197044a628c144b`; base code `1078845b935eebf5109a22b2faf90c4aa3a5703e`. Codex chỉ kiểm fixture; AG chạy CLI trên dữ liệu đã khóa sau khi giữ audit độc lập. Không gọi provider, Qdrant, reranker, continuation hoặc chuẩn bị campaign. Không làm R3.2/Q3.

## 1. Chuẩn bị bản phân tích chỉ đọc

Dùng checkout tại commit R3.1 bàn giao và venv repo, không thay pins/môi trường của B2. Giữ gói B2, snapshot, bundle, child và lịch sử nguyên byte. Không gọi harness status/collect/evaluate/open_child hoặc mở SQLite gốc để tạo input. AG lấy selected mapping từ bản xuất đã khóa hoặc bản sao audit chỉ đọc theo quy trình riêng, không migrate/resume measurement. CLI R3.1 không có API database.

AG kiểm CHECKSUMS.sha256 gốc của `cm4_r27e1_b2_run_20261218/` trước khi tạo gói input offline. Đây là bước AG, Codex chưa chạy 17 checksum trên dữ liệu thật trong R3.1:

```powershell
$r31Sealed = '<SEALED_B2_PACKAGE>'
Get-Content -LiteralPath (Join-Path $r31Sealed 'CHECKSUMS.sha256') | Where-Object { $_.Trim() } | ForEach-Object {
    $parts = $_ -split '\s+', 2
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $r31Sealed $parts[1])).Hash.ToLowerInvariant()
    if ($actual -ne $parts[0].ToLowerInvariant()) { throw "Checksum mismatch: $($parts[1])" }
}
```

Tạo INPUT_ROOT mới ngoài measurement, chỉ chứa các JSON/artifact phân tích cần thiết: bundle nguyên byte, 124 raw receipt được chọn, results_lock nguyên byte, evaluation_output nguyên byte, replacement intent và metadata sidecar tùy chọn. Không bổ sung DB, corpus ngoài bundle, credential, verdict hoặc audit labels riêng vào root này. Evaluation_output giữ nguyên byte kể cả các trường gold có sẵn; tool chỉ chiếu binding/scope/refs, không dùng các trường gold trong selection hoặc delta. Không sửa/strip báo cáo lịch sử để vượt checksum. Không symlink/junction/path traversal. Mọi file trong root, kể cả hidden, phải nằm trong files map (đường tương đối dùng `/`, digest SHA256 chữ thường). File thừa/thiếu/sai hash bị từ chối.

Input manifest nằm ngoài INPUT_ROOT. Source root, manifest và output nên dùng đường tuyệt đối. Output phải mới và không nằm trong/bao source. Tạo metadata R3.1 chỉ là đóng gói phân tích offline, không phải pins/manifest campaign mới.

## 2. Liên kết bundle, receipt, alias và result lock

Manifest schema cm4-r31-v1 gồm profile, source_root, files, bundle, results_lock, parent_digest, selections; evaluation và passage_metadata tùy chọn. Profile b2 yêu cầu bundle mode real và đúng153 logical arms/51 scopes/124physical receipts/29aliases; synthetic chỉ mode mock với expected_counts tường minh, không dùng để hạ guard dữ liệu thật. PROPOSITION giữ đủ để kiểm toàn vẹn, không phát triển hay xuất như nhánh so sánh mới.

Mỗi selection có logical_id, receipt (relative path), origin, attempt_id và alias_of khi dùng lại. Origin phải là parent/child/recovered_parent theo canonical selected map, không dùng chữ alias làm origin. Alias trỏ trực tiếp physical source, dùng cùng receipt path/origin/attempt, cùng signature và lineage. Raw receipt giữ logical ID của physical source; không sửa JSON để gán target alias. Không ghép theo vị trí, tên án hoặc score giống nhau.

BASELINE logical bị gián đoạn phải chọn receipt replacement child và replacement_intent khớp replacement_for, signature, attempt/logical, decision commit và request ID đã sửa tại base1078845. Không lấy attempt101 gốc, không dùng bản về muộn và không chọn winner theo score.

Công thức binding (fingerprint là SHA256 canonical JSON của project):

- L = fingerprint(mapping mọi153 logical ID tới {receipt: raw source object, origin, attempt_id}). Alias vẫn dùng raw source receipt.
- results_lock.binding và evaluation.continuation_result_binding phải bằng L.
- evaluation.results_binding = fingerprint({continuation_result_binding:L, bundle:fingerprint(bundle), receipts:mapping153logicalID→rawreceipt}).
- parent_digest phải khớp result lock; đây là binding snapshot cha, không phải fingerprint file inventory của INPUT_ROOT mới.

Ví dụ selection là phần trích, chưa phải manifest chạy được:

```json
{
  "logical_id": "<TARGET_LOGICAL_ID>",
  "receipt": "receipts/<SOURCE_ATTEMPT>.json",
  "origin": "parent",
  "attempt_id": "<SOURCE_ATTEMPT>",
  "alias_of": "<PHYSICAL_SOURCE_LOGICAL_ID>"
}
```

evaluation phải được bind trong manifest để so toàn bộ baseline_refs/variant_refs theo thứ tự. Code chỉ chiếu CONTEXT + scope/refs từ per_search_query, không đọc gold/verdict/audit vào selector. Evaluation không có need_id; need được lấy từ bundle đã validate theo run/query case/search query duy nhất. Thiếu evaluation vẫn tính shortlist, nhưng ordered_refs_status=UNKNOWN_NO_EVALUATION.

Sidecar tùy chọn theo PASSAGE_METADATA_SCHEMA.json khóa logical_id + hit_ref + candidate_case_id + source_hash + span_bytes, mang attribution/origins/open_ref khi thực có. Hash sidecar phải trong files. Code không suy attribution từ văn bản, không dùng metadata để chọn hit; nguồn thiếu ghi UNKNOWN. Metadata chỉ được xác minh binding cấu trúc, không xác nhận ngữ nghĩa/gold. Các key gold/verdict/audit/label bị từ chối đệ quy.

## 3. Reconstruction đầy đủ và đối soát

Chạy từ root checkout bàn giao:

```powershell
$r31Python = '<REPO_ENV>/Scripts/python.exe'
$r31Module = 'pipeline_v2.experiments.cm4_r31_shortlist'
$r31Manifest = '<INPUT_MANIFEST_OUTSIDE_SOURCE.json>'
$r31Output = '<NEW_R31_RECONSTRUCTION_DIRECTORY>'
& $r31Python -X utf8 -B -m $r31Module reconstruct --manifest $r31Manifest --output $r31Output
```

Không truyền --evaluation cho reconstruct; file so sánh phải ở manifest để có digest. Giữ stdout/stderr cùng gói phân tích ngoài source. Nhận đủ HITS.csv, PAIR_DELTA.csv, REPLAY_READINESS.json, SUMMARY.json rồi kiểm exit code và từng mismatch. Không sửa dãy expected refs để ép MATCH.

Mốc thật AG phải đối soát:51 nhóm,510hits mỗi phía, tổng candidate case phân biệt theo search query473/457 và262BASELINE refs rời Top10. Chúng là mốc từ kế hoạch, không là số hardcode của thuật toán hoặc kết quả Codex đo trên gói thật. Đối chiếu từng ID/thứ tự, không chỉ tổng. Bốn mức đếm và run được giữ riêng; không coi473/457 là request. Gold chỉ đánh giá riêng sau khi khóa đầu ra.

## 4. Chế độ chỉ audit refs

Khi không có đủ vector/selected binding, chỉ dùng:

```powershell
& $r31Python -X utf8 -B -m $r31Module refs-audit --evaluation '<LOCKED_EVALUATION_OUTPUT.json>' --output '<NEW_REFS_AUDIT_DIRECTORY>'
```

Đây là REFS_AUDIT_ONLY, classification UNKNOWN, score_reproduced=false. Không replay score hoặc nhận dạng candidate case/need/span từ hit_ref. HITS lưu ordered refs, các trường không có nguồn ghi UNKNOWN; PAIR_DELTA chỉ có header. Exit0 chỉ xác nhận thao tác audit hoàn thành, không phải tái lập score hoặc đạt gate. Không truyền --manifest cho lệnh này.

## 5. Exit codes và giới hạn

- 0: reconstruction/audit hoàn tất. Kiểm mode, ordered_refs_status và readiness; không đồng nghĩa Review replay sẵn sàng.
- 2: INVALID input, hash/binding/vector/alias/profile/output hoặc schema lỗi. Dừng; không dùng output dở dang và không ghi đè thư mục đó để chạy lại.
- 3: đã tính từ score nhưng ordered expected refs không khớp. Output giữ mismatch theo scope/variant; giải trình trước bước tiếp.

CLI không gửi request hay retry. Có thể dừng tiến trình offline; source giữ nguyên, output dở bỏ khỏi nghiệm thu và dùng output mới nếu chạy lại. Không có state/cost Review mới; không diễn giải thiếu evidence là tiết kiệm.

REPLAY_READINESS phải giữ các lớp observation, quyền đọc, bytes sau fitting, Review receipt và state trước Review ở UNKNOWN khi thiếu artifact. Cùng shortlist chưa chứng minh cùng input/state; không tái dùng verdict. R3.2 chưa được cấp quyền. Bàn giao AG giữ audit độc lập/checksum rồi so hai chiều theo khóa mục6.5.

## 6. Rehearsal synthetic

```powershell
& $r31Python -X utf8 -B -m unittest pipeline_v2.experiments.cm4_r31_shortlist.tests.test_core -v
& $r31Python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_1.validate_cli --fresh-root '<NEW_SYNTHETIC_ROOT>'
```

Có thể kiểm riêng ties/multi-hit/shared-need/cross-run bằng: python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_1.validate_groups '<NEW_SYNTHETIC_GROUP_ROOT>'. Dùng cùng r31Python ở trên. Script chỉ tạo fixture mock, không nhận measurement thật. Mẫu nhỏ tại examples/ là synthetic, không là kết quả B2 hoặc gói vận hành. Dừng sau R3.1.
