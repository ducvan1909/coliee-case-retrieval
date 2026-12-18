# R2.7e.1 — bàn giao AG

**Đính chính 18/12/2026 sau audit 8e2eef4.** Dùng decision_commit ada4de121ace11b1b5adeb8991e060ab46b1de0d và request_id 0486319e32f70c94f05f87754a383b752b8d8c52321f51dfa0be7d01af255d49 theo bundle và timeline 101. Mốc 6e27bef bên dưới chỉ dùng tra cứu lịch sử. AG giữ gói lỗi, tạo đối soát và config mới, chạy lại audit và dry-run trước init. Chưa có request mới tại thời điểm phát hiện lỗi.

Chỉ AG vận hành measurement thật. Codex kiểm synthetic/mock; không thực thi lệnh gửi dưới đây. Quyết định B: main `6e27bef41056691b3b36f9559cc7b04dd6cc82be`. Đọc [REPORT](REPORT.md), [RECONCILIATION schema](RECONCILIATION.schema.json), [LATE_ORIGINAL schema](LATE_ORIGINAL.schema.json), [monitoring](../../docs/CM4_AG_MONITORING.md). Không gọi CLI cũ trên parent.

## Đầu vào bất biến và registry

Dùng checkout cách ly tại commit bàn giao R2.7e.1, venv riêng có dependency/tokenizer đúng revision. Không sửa môi trường AG đang chạy hoặc parent. B chỉ dành parent015320c, attempt4266aac9d0fc42a1aabe0a30dd512143 và các ID/SHA trong `replacement.APPROVED`. Không có --force hoặc allowlist từ config. Đường proof R2.7e vẫn dùng verifier; không giả lập proof hoặc FAILED_SAFE.

Giữ SNAPSHOT_MANIFEST.json, CHECKPOINT_A.json và snapshot phần A nguyên byte. Manifest `files` là array726 phần tử; adapter tự kiểm từng size/hash, duplicate/path traversal, missing/extra file, tổng457368030bytes, bundle/INTENT, source commit/code, inventory, SQLite/WAL trên bản sao, signature cũ/c1, lineage, receipts và counters. Không dùng `working_measurement` thay snapshot. Các trường HEAD/handoff_present của checkpoint là lịch sử, không chỉnh lại.

Registry real duy nhất: `<USER_PROFILE>/.codex/cm4-b2-continuation-registry`, được code tính từ Path.home(), không nhận root tùy ý từ config. Tất cả người vận hành phải dùng cùng OS user, máy và authority này; không đổi profile/máy để cấp lại quyền. Nếu đã có registry từ rehearsal/phiên bản trước, không xóa hay chuyển root; đối soát claim rồi dừng nếu drift. Trước lần claim đầu, không tự tạo registry root trống. Sau đó registry.sqlite3, parent claim, dispatch_fences và process.lock phải được giữ cùng child; không sửa SQLite/lock/fence bằng tay. Rollback toàn bộ authority+child vẫn là giới hạn cần kiểm bên ngoài.

## Lấy inventory và parent digest — metadata

Nguồn độc lập: `cm4_r27b_evaluation_preparation_20261217/INVENTORY.csv`; chỉ lấy bốn trường ID, hai run PROD_SELECTED10_EVFIX và PROD_CONTINUE_C74BFD. Không lấy inventory từ bundle. Lệnh chỉ xuất metadata và inventory mới, không prepare campaign hoặc mở DB:

```powershell
$r27e1Python = '<ISOLATED_ENV>/Scripts/python.exe'
$r27e1Module = 'pipeline_v2.experiments.cm4_controlled_rerank.continuation_cli'
$r27e1Manifest = '<UNCHANGED_PART_A>/SNAPSHOT_MANIFEST.json'
$r27e1Checkpoint = '<UNCHANGED_PART_A>/CHECKPOINT_A.json'
$r27e1Inventory = '<NEW_METADATA_DIRECTORY>/inventory.json'
& $r27e1Python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r2_7e1.inspect_metadata --snapshot-manifest $r27e1Manifest --inventory-csv '<INDEPENDENT_PREPARATION>/INVENTORY.csv' --inventory-output $r27e1Inventory
```

Parent digest được in ra chỉ là fingerprint inventory file, không là bằng chứng chưa gửi. Inventory51scopes có fingerprint canonical `2554255173f3bafddd47558c88e9d2f1132f6cdd07111dbee4adca3918159f61`. Output exclusive, không ghi đè file cũ. Không lấy placeholder hoặc packet mock để mở đường real.

## Fresh reconciliation do AG thu thập

Sau kiểm writer/runner/backend/registry hiện tại, AG tạo report theo RECONCILIATION.schema.json. Bắt buộc có checked_utc (UTC Z, không tương lai và sau capture), full decision commit, manifest/checkpoint SHA, parent_digest, attempt/logical/request ID, registry_root và các boolean đúng kiểu JSON.

writer_stopped và runner_stopped nói về parent/runner cạnh tranh, không phải chính continuation được claim. writer_stopped, runner_stopped, registry_checked, backend_checked phải true. active, admission_found, submission_found, receipt_found, call_id_found phải false. Nếu tìm được call/receipt thì ưu tiên R2.7e thu hồi; admission chưa giải quyết, active hoặc mâu thuẫn thì dừng. `conclusion` phải INTENT_ONLY_UNKNOWN_ACCEPTED_B, không ghi CONFIRMED_NOT_SENT nếu thiếu proof.

`evidence_refs` là mapping đường tuyệt đối đến SHA256 từng tệp evidence bất biến; code tính lại trước dispatch. Ghi references đủ để AG kiểm writer, runner, registry, attempts và backend; bản tóm tắt không thay cho evidence. `coverage_limitations` là array string không rỗng: nêu rõ giới hạn liệt kê backend và các bất định còn lại. Thiếu khả năng liệt kê mọi call không tự động vô hiệu B đã duyệt; dấu hiệu in-flight hoặc mâu thuẫn thì phải chặn. Hash và các boolean không tự chứng minh backend chưa nhận request. AG chịu trách nhiệm tính đúng/fresh của đối soát; không có TTL hay hard deadline tự động. Không sửa report/evidence sau khi init; thay đổi sẽ làm binding drift.

Config real tối thiểu (đường dẫn tuyệt đối):

```json
{
  "snapshot": "<UNCHANGED_PART_A>/snapshot",
  "inventory": "<NEW_METADATA_DIRECTORY>/inventory.json",
  "replacement_b": {
    "mode": "real",
    "snapshot_manifest": "<UNCHANGED_PART_A>/SNAPSHOT_MANIFEST.json",
    "checkpoint": "<UNCHANGED_PART_A>/CHECKPOINT_A.json",
    "reconciliation": "<NEW_EVIDENCE_DIRECTORY>/fresh_reconciliation.json"
  }
}
```

Không dùng `proof` đồng thời với B. Adapter tạo metadata tạm xác định, không sửa hay mở ghi DB gốc. B không phụ thuộc issuer Ed25519.

## Audit, dry-run, init và status

```powershell
$r27e1Config = '<FROZEN_REPLACEMENT_CONFIG.json>'
$r27e1Child = '<FIXED_SHORT_CHILD_DIRECTORY>'
& $r27e1Python -X utf8 -B -m $r27e1Module audit --config $r27e1Config
& $r27e1Python -X utf8 -B -m $r27e1Module dry-run --config $r27e1Config
& $r27e1Python -X utf8 -B -m $r27e1Module init --config $r27e1Config --child $r27e1Child
& $r27e1Python -X utf8 -B -m $r27e1Module status --config $r27e1Config --child $r27e1Child
```

Audit/dry-run chỉ đọc parent, không claim/gửi. AUDITED chưa có nghĩa được gửi. Forecast phải khớp từng `per_arm`, không chỉ tổng:24 physical (10/10/4),6alias,1827pairs,242batches,765476raw,1005272padded; parent100SUCCESS+23alias+1INTENT+29pending. Riêng replacement89pairs/12batches/25219raw/39735padded. Shared registry khóa cùng parent/attempt giữa proof và B, child/config/root drift bị chặn. Init không cấp lại124requests.

## Execute và resume — chỉ AG

Kiểm lại backend ngay trước execute; có evidence mới mâu thuẫn thì dừng, không đổi config để vượt claim. Lưu stdout/stderr/monitor log ở child operation package. Lệnh gửi duy nhất:

```powershell
& $r27e1Python -X utf8 -B -m $r27e1Module execute --config $r27e1Config --child $r27e1Child --allow-real
& $r27e1Python -X utf8 -B -m $r27e1Module status --config $r27e1Config --child $r27e1Child
```

Execute gửi replacement trước, commit fence/intent có replacement_for và signature trước network, xác thực raw receipt rồi mới gửi23physical còn lại theo thứ tự. Tối đa1in-flight, retries0. Replacement đã nằm trong24; UNKNOWN gốc giữ riêng, không charge alias/inherited receipt lần hai. Bất kỳ lỗi/UNKNOWN mới đều dừng toàn bộ. Sau fence, crash dù chưa có submission cũng không tự gửi lại. Execute cùng child là resume; không dùng child/root mới. COMPLETE lặp không gửi thêm.

Artifacts: manifest.json, resolution.json, continuation.sqlite3/WAL, attempts/<id>/{intent,submission,raw_receipt,...}, results_lock.json; registry.sqlite3 và claim/fence ngoài child. Thiếu/mất/rollback phát hiện được thì dừng, không recreate. Exit2 sau mutation không là0chi phí; kiểm journal và UNKNOWN_SEE_CHILD_JOURNAL.

Pause trước boundary gửi tiếp bằng điều phối AG; kill khi in-flight có thể tạo UNKNOWN và không hủy remote call. Khi lỗi, giữ state, request/call IDs, usage/cost/time gồm lỗi và UNKNOWN; theo monitoring rồi bàn giao Codex, không tự retry.

## Collect và receipt gốc đến muộn

Nếu child còn UNKNOWN và có saved submission/receipt hợp lệ, chỉ collect đúng attempt/call đã lưu:

```powershell
& $r27e1Python -X utf8 -B -m $r27e1Module collect --config $r27e1Config --child $r27e1Child --allow-real
& $r27e1Python -X utf8 -B -m $r27e1Module status --config $r27e1Config --child $r27e1Child
```

Không có saved call hoặc receipt hợp lệ thì giữ UNKNOWN, không submit lại. Original receipt có trước replacement: dùng đường proof/collect R2.7e, còn23requests, không dùng B. Sau replacement dispatch, winner cố định replacement; receipt gốc về muộn được lưu riêng bằng raw export và attestation theo LATE_ORIGINAL.schema.json:

```powershell
& $r27e1Python -X utf8 -B -m $r27e1Module collect-late-original --config $r27e1Config --child $r27e1Child --receipt '<UNCHANGED_VERIFIED_ORIGINAL_RAW_RECEIPT.json>' --evidence '<AG_LATE_ORIGINAL_ATTESTATION.json>'
```

Attestation gồm parent/attempt/logical/request/call, SHA raw receipt, source AG_VERIFIED_BACKEND_EXPORT và evidence_refs. Đây là xác nhận provenance do AG kiểm, không là proof chưa gửi. Tool giữ bytes receipt/evidence và checksum DB, không chọn theo score, không xóa reservation/historical intent. Orphan/corrupt archive chặn; late receipt không che lỗi replacement hoặc tự mở execute khi replacement chưa thành công. Báo riêng original actual usage và reservation UNKNOWN; không cộng vào selected153 hoặc charge thành request mới của child.

## Evaluate

Chỉ khi153logical đầy đủ,124receipt được chọn và29alias, trạng thái COMPLETE và results lock hợp lệ:

```powershell
& $r27e1Python -X utf8 -B -m $r27e1Module evaluate --config $r27e1Config --child $r27e1Child --gold '<AUTHORIZED_GOLD.json>'
```

Khóa153 trước đọc gold, giữ Top10 và mapping. Trần rủi ro125requests/9526pairs/1252batches/3615247raw/4936270padded gồm original có thể đã gửi; không diễn giải là usage đã đo. USD thiếu bằng chứng giữ UNKNOWN, không có trần USD mới. AG đánh giá baseline mới so lịch sử và paired variants theo main6.2–7; Codex không đọc gold thật hay tự bật production.

## Rehearsal local

```powershell
& '<LOCAL_TEST_PYTHON>' -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_controlled_rerank/tests -v
& '<LOCAL_TEST_PYTHON>' -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r2_7e1.validate_replacement --fresh-root '<SHORT_FRESH_MOCK_ORACLE_ROOT>'
& '<LOCAL_TEST_PYTHON>' -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r2_7e1.validate_adapter --fresh-root '<SHORT_FRESH_SYNTHETIC_ROOT>'
```

validate_adapter tạo726file synthetic, gồm padding đến457MB; chỉ patch bốn SHA expected và identity anchor của đúng inventory synthetic trong tiến trình kiểm thử, giữ size/hash/source/SQLite/WAL/receipt validation hoạt động và cấm RealTransport. Không dùng script/fixture để vận hành real. Dừng sau R2.7e.1.

Mất toàn bộ registry directory về trước lần claim đầu có thể giống lần đầu chưa có authority nếu chọn child mới, kể cả child cũ còn ở đường khác. AG phải kiểm operation package ngoài registry và dừng khi authority đã mất; không recreate hoặc đổi OS user/máy để cấp lại quyền.
