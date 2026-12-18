# R2.7e — bàn giao đối soát và continuation cho AG

Codex chỉ kiểm fixture/mock. Measurement thật ở commit015320c, SQLite/WAL/pins/receipts/INTENT gốc giữ nguyên; Codex chưa phân loại attempt101 thật và không đọc bundle, journal, receipt hoặc gold B2 thật.

Đọc [PROOF_CONTRACT](PROOF_CONTRACT.md), [STATE_MACHINE](STATE_MACHINE.md), [REPORT](REPORT.md), [DRY_RUN_EXAMPLES](DRY_RUN_EXAMPLES.json), [monitoring](../../docs/CM4_AG_MONITORING.md). Quyền vận hành theo main99680dd CM4_R27E_RECONCILIATION_AG.md và quality6.2–6.3; không chạy lại R2.7d từ đầu.

## 1. Chuẩn bị từ gói A đã chụp

AG dùng checkout/môi trường mới cho commit bàn giao, giữ nguyên checkout và môi trường parent. Git objects của015320c phải có sẵn để kiểm source audit; không sửa source/pins hoặc giả lập safe_failure. Cần dependency cũ để validate/tokenizer/client và Ed25519 verifier cho proof real; thiếu capability phải dừng, không dùng mock issuer.

AG lấy snapshot nhất quán đã xác minh writer dừng, gồm toàn cây file/hidden/WAL/SHM và independent inventory51 nhóm đủ ba arm. Không gọi CLI cũ status/collect/execute/resume trên parent. Công cụ mới chỉ mở DB của bản làm việc tạm đủ WAL; không mở ghi hay migrate DB cha.

Tạo các đầu vào metadata theo contract, giữ hash và provenance từ gói A; không thay dữ liệu nguồn để ép PASS:

- Capture JSON: parent_commit, files (relative path → SHA256 tất cả files), parent_digest=fingerprint(files), bundle (đường dẫn tương đối), measurement (đường dẫn tương đối), inventory_sha256. Capture ở ngoài snapshot.
- Inventory JSON: scopes51 phần tử, mỗi phần tử đúng run_id/query_case_id/search_query_id/need_id. Giữ hai run và IDs nguyên gốc; không chỉ đếm153 dòng.
- Policy JSON ở ngoài snapshot: capture_sha256/inventory_sha256/bundle_sha256, parent_commit015320c, mode=real, scorer exact bundle, legacy_code tám file package và legacy_reused_sources mười file theo source audit, expected_counts={success:100,aliases:23,unresolved:1,pending:29}; backend/workspace/function/revision đã xác minh; backend_auth_scope; dispatch_window gồm start_utc/end_utc/max_clock_skew_seconds có căn cứ; dispatch_audit_sha256; registry_root; issuers.
- Issuer real: algorithm=Ed25519, key_path trỏ public key raw32bytes ngoài parent/child/registry, key_sha256, mode=real và kinds được phép. Proof ký policy SHA và đầy đủ request/capture/backend/time/coverage. Không có issuer/evidence độc lập thì BLOCKED_UNKNOWN; không tự tạo key rồi ký một nhận định chưa được chứng minh.
- Proof packet: capture CAPTURE_INTEGRITY và resolution BEFORE_SPAWN/BACKEND_NEGATIVE/COLLECT_CALL. Xem contract cho từng record. Signed/captured SHA bắt buộc khi nhập receipt local.

Config JSON chỉ liên kết các đầu vào đó:

```json
{
  "snapshot": "<READ_ONLY_CAPTURE_ROOT>",
  "capture": "<CAPTURE_MANIFEST.json>",
  "inventory": "<INDEPENDENT_INVENTORY.json>",
  "policy": "<PINNED_EXTERNAL_POLICY.json>",
  "proof": "<SIGNED_RECONCILIATION_PACKET.json>"
}
```

Không có proof thì đặt null để audit/plan báo BLOCKED_UNKNOWN. Không dùng bộ fixture hoặc HMAC mock để điền config real.

## 2. Audit và lập kế hoạch — chưa gửi

Chạy từ root checkout bàn giao. Các giá trị dưới là placeholder, không là pins hoặc đường measurement mới đã chuẩn bị sẵn.

```powershell
$r27ePython = '<NEW_ISOLATED_ENV>/Scripts/python.exe'
$r27eModule = 'pipeline_v2.experiments.cm4_controlled_rerank.continuation_cli'
$r27eConfig = '<PINNED_RECONCILIATION_CONFIG.json>'
$r27eChild = '<FIXED_SHORT_CONTINUATION_DIRECTORY>'
& $r27ePython -X utf8 -B -m $r27eModule audit --config $r27eConfig
& $r27ePython -X utf8 -B -m $r27eModule plan --config $r27eConfig
& $r27ePython -X utf8 -B -m $r27eModule dry-run --config $r27eConfig
```

Audit exit0/AUDITED chỉ xác nhận snapshot, không phải quyền gửi; xem resolution. BLOCKED_UNKNOWN hoặc lỗi exit2 phải dừng, kể cả29 pending khác. Thiếu admission/call ID/tasks=0/last log trước spawn riêng lẻ không mở gate.

PRE_SEND_PROVEN phải tính lại đúng24requests/1827pairs/242batches/1005272padded và6aliases. COLLECT_ONLY cho phép bước thu hồi, chưa cho execute. Sau receipt hợp lệ, status child phải cho allowance23/1738/230/965537 và6aliases. Đối chiếu từng arm/signature, không dùng số kỳ vọng thay proof.

## 3. Khởi tạo một child duy nhất

```powershell
& $r27ePython -X utf8 -B -m $r27eModule init --config $r27eConfig --child $r27eChild
& $r27ePython -X utf8 -B -m $r27eModule status --config $r27eConfig --child $r27eChild
```

registry_root cố định trong policy, nằm ngoài parent và child; thư mục cha có thể có sẵn nhưng không tự tạo registry_root trống trước lần claim đầu tiên. Sau claim không xóa/recreate registry hoặc chuyển root để chạy lại. Dùng đường child chuẩn hóa cố định, nên ngắn hơn100 ký tự trên Windows để tránh MAX_PATH trong nested client/hash. Nếu init gián đoạn, chỉ quay lại cùng config/child; authority hoặc READY journal bị mất thì dừng, không repair bằng tay.

Init lưu resolution riêng và claim/fence ngoài parent. Giữ original INTENT; đây không phải thay parent thành FAILED_SAFE. Không cấp lại124requests hoặc tăng retry budget.

## 4. Chỉ collect khi COLLECT_ONLY

Nếu có raw receipt local được độc lập pin SHA:

```powershell
& $r27ePython -X utf8 -B -m $r27eModule collect --config $r27eConfig --child $r27eChild --receipt '<UNCHANGED_ATTESTED_RAW_RECEIPT.json>'
```

Hoặc AG collect trực tiếp đúng call ID trong proof đã xác minh:

```powershell
& $r27ePython -X utf8 -B -m $r27eModule collect --config $r27eConfig --child $r27eChild --allow-real
& $r27ePython -X utf8 -B -m $r27eModule status --config $r27eConfig --child $r27eChild
```

Không truyền call ID tùy ý hoặc gọi scorer để tìm receipt. Collect chỉ saved/verified call và không submit. Chưa có kết quả hợp lệ, lỗi hash/request/vector/call hoặc collect lỗi thì giữ artifacts và dừng. Không tự retry vòng lặp. Status sau collect thể hiện initial_child_allowance23 và current_child_remaining; dry-run chưa có child chỉ thể hiện COLLECT_ONLY.

Local input phải đúng raw receipt schema harness gốc, giữ nguyên bytes. Không tự thêm metadata/re-encode JSON để vượt SHA. Orphan recovered receipt chỉ được nhận lại khi khớp digest độc lập; nếu direct backend collect crash sau file nhưng trước meta mà chưa có digest như vậy, tool chặn để đối soát thêm.

## 5. Execute đúng phần thiếu đã được xác minh — chỉ AG

Chỉ khi proof/receipt hợp lệ, không UNKNOWN, registry/source hash không drift, worker/tokenizer/scorer/mapping đã kiểm lại và allowance đúng:

```powershell
& $r27ePython -X utf8 -B -m $r27eModule execute --config $r27eConfig --child $r27eChild --allow-real
& $r27ePython -X utf8 -B -m $r27eModule status --config $r27eConfig --child $r27eChild
```

Execute lặp trên cùng child là đường resume, không dùng lệnh resume cũ hoặc root mới. Một in-flight, retries0; source inputs/scorer/phase/order và counters giữ nguyên. Không trần USD/hard deadline mới. Cost/time thiếu bằng chứng giữ UNKNOWN; không gọi dừng sớm là tiết kiệm.

Theo dõi stdout và các artifacts từ request đầu. Child lưu manifest.json, resolution.json, continuation.sqlite3/WAL, attempts/<id>/{intent,submission,raw_receipt}, collection journals/recovered_receipt.json, results_lock.json; registry có registry.sqlite3, claim và dispatch fences ngoài child. Lưu full stdout/stderr/monitor log ở gói continuation ngoài parent, không commit dữ liệu vận hành.

Dừng ở lỗi/UNKNOWN/binding mismatch/nghi trùng hoặc mất tiến triển đã xác nhận. Không xóa lock/DB/fence, không clear rows, không đổi policy/proof/code/pins giữa child. Nếu cần pause, dừng tại boundary trước gửi tiếp bằng cơ chế điều phối của AG; kill khi đang gửi tạo UNKNOWN, không đồng nghĩa hủy GPU call. Giữ call IDs và xác minh backend theo monitoring, không hủy workload khác.

## 6. Evaluate chỉ sau COMPLETE

Chỉ khi hợp nhất đủ153 arm/124 physical receipts/29aliases, đã khóa kết quả:

```powershell
& $r27ePython -X utf8 -B -m $r27eModule evaluate --config $r27eConfig --child $r27eChild --gold '<AUTHORIZED_GOLD.json>'
```

Không mở gold hay xem rank thật để quyết định recovery trước gate này. So baseline mới với lịch sử riêng, báo drift và usage/cost cả hai giai đoạn không cộng trùng. Gói Codex không thực hiện bước này trên B2 thật.

## Rehearsal local có thể lặp — chỉ dữ liệu giả

Tất cả output phải mới, đường root ngắn, không nằm trong measurement AG. Script dùng ba folder u2/c2/s2 cho các nhánh fixture; tên này chỉ là quy ước test.

```powershell
& '<LOCAL_TEST_PYTHON>' -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_controlled_rerank/tests -v
& '<LOCAL_TEST_PYTHON>' -X utf8 -B pipeline_v2/reviews/cm4_quality_r2_7e/make_fixture.py --output-dir '<SHORT_FRESH_MOCK_ROOT>/u2' --phase before-admission
& '<LOCAL_TEST_PYTHON>' -X utf8 -B pipeline_v2/reviews/cm4_quality_r2_7e/make_fixture.py --output-dir '<SHORT_FRESH_MOCK_ROOT>/c2' --phase after-receipt
& '<LOCAL_TEST_PYTHON>' -X utf8 -B pipeline_v2/reviews/cm4_quality_r2_7e/make_fixture.py --output-dir '<SHORT_FRESH_MOCK_ROOT>/s2' --phase after-spawn
& '<LOCAL_TEST_PYTHON>' -X utf8 -B pipeline_v2/reviews/cm4_quality_r2_7e/validate_recovery.py --fixtures-root '<SHORT_FRESH_MOCK_ROOT>' --output-dir '<FRESH_LOCAL_REPORT_DIR>'
& '<LOCAL_TEST_PYTHON>' -X utf8 -B pipeline_v2/reviews/cm4_quality_r2_7e/validate_snapshot_faults.py --source-mock '<SHORT_FRESH_MOCK_ROOT>/u2' --output '<NEW_LOCAL_FAULT_REPORT.json>'
```

make_fixture có thêm phase after-admission và after-submission cho subprocess crash tương ứng. Mọi query/source/score/gold/token trong rehearsal đều synthetic; HMAC signer/clone helper chỉ dành mock và không là công cụ tạo proof real. Không lấy token giả hoặc policy giả để vận hành B2.

## Giới hạn và trạng thái chặn

Model/request/schema PASS không chứng minh nội dung receipt nếu thiếu provenance. Chữ ký xác thực issuer nhưng độ đầy đủ backend/rollback là trách nhiệm nguồn độc lập. Full rollback đồng bộ cả trusted registry và child không thể được local ledger tự chứng minh; không hứa exactly-once backend.

Real provider, tokenizer và Ed25519 issuer thực chưa được Codex kiểm live. Nếu không đủ chứng cứ cho actual101 thì giữ BLOCKED_UNKNOWN và reservation; không gửi cả phần pending khác. Mọi state/error có thể ghi thêm child bookkeeping nhưng không sửa parent. Exit2 sau thao tác mutation không được diễn giải là0 chi phí; xem child journal và trạng thái UNKNOWN_SEE_CHILD_JOURNAL.

Codex dừng sau bàn giao R2.7e. AG chỉ thực hiện phần B theo quyền đã giao và sau khi validator thật trên capture A đạt.
