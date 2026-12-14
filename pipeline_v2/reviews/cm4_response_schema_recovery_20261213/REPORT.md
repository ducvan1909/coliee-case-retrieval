# Parser pause và continuation sau host terminal

Triển khai theo [kế hoạch](../../docs/plan/CM4_RESPONSE_SCHEMA_RECOVERY.md). Codex chỉ kiểm/chuẩn bị offline; AG hoặc người dùng chạy inference theo handoff sau nghiệm thu. Chưa có quyền resume target cho đến khi các gate READY/reopen/audit cuối PASS.

## Audit nguồn trước sửa

Main kiểm dưới root/case/harness writer locks, 0 provider/helper calls. Baseline local đã seal tại `cache/cm4-response-schema-audit-20261213/BASELINE.json`, gồm source RUN hash, PLAN/RESULT/SQLite digests, usage và controller cost summaries. Không sửa source ledger hoặc pins.

| Query case | Events | Logical requests | Physical attempts | Outcome |
|---|---:|---:|---:|---|
| 024310.txt | 741 | 186 | 186 | COMPLETE |
| 053591.txt | 1709 | 427 | 428 | COMPLETE |
| 016438.txt | 1051 | 264 | 264 | COMPLETE |
| 038947.txt | 1464 | 366 | 367 | failure/response_rejected |

Request lỗi `1f32c61da575aefc30c3656a799206c340adfcba5ea759981163f0e113e7e64a`: admission 1462, malformed receipt 1463, host terminal 1464; không có action_started cho request này. Response HTTP200/finish_reason stop/output34 trên cap1024 khớp raw_model_reply. Parser bọc JSONDecodeError thành ResponseSchemaError/invalid_json; không có bằng chứng chạm token cap và chưa xác định nguyên nhân bên trong provider. Còn một search query và hai candidate pair pending.

Đối chiếu trước/sau phải tách source prefix nguyên vẹn với recovery head trong child; 367 physical attempts không được đổi thành 367 logical requests. Accounting_scope chỉ bao gồm selected named run receipts; chi phí lịch sử giữ riêng ngoài RUN vẫn phải báo theo handoff nguồn.

## Tiêu chí chốt

Pause durable qua actual Engine.reply/restart/prepare, không action hoặc admission mới. Adapter xác minh old-host contract và provenance, append event có proof thay vì xóa terminal; full/cached replay thống nhất. Authorization chỉ một request mới; lỗi sau đó pause lại. Kiểm âm, crash/retry/concurrency và descriptor legacy cần PASS. Target thật phải giữ ba query case COMPLETE, toàn prefix sau header, usage/cost/evidence, source hashes và request preview qua hai lần mở runtime; 0 inference trong chuẩn bị.

Kết quả implementation, tests, target/next request và handoff được cập nhật khi có evidence cuối; trang này hiện là checkpoint audit, không phải PASS vận hành.

## Checkpoint review trong triển khai

Review phát hiện và giao sửa: terminal ValidationError không thuộc omission ResponseSchemaError; recovery event phải có strict inert keyset để không thay cm_context qua cached replay; raw/call/token/model phải khớp receipt/admission/PLAN; authority kế thừa cần capsule canonical từ source đã xác minh để migration lần hai replay được mà không nhúng toàn descriptor lặp lại.

Lần prepare offline đầu đã kiểm lại artifact và đọc phân loại nguồn, sau đó Main dừng bằng Ctrl-C (exit 1) khi phát hiện gate còn thiếu trường hợp orphan action_result giữa admission và rejected receipt. Chưa tạo target `continue-*` hoặc source continuation fence; không có inference/deploy/new admission, source ledger và pins giữ nguyên. Không tính lượt bị dừng là PASS hoặc là tiết kiệm; CPU/I/O/wall time của lượt này là overhead kiểm offline, chưa instrument đầy đủ. Gate cần receipt.seq=admission.seq+1 trong cả inspect và pure replay; kiểm hồi quy sau sửa sẽ được ghi riêng với snapshot.

Reviewer độc lập chạy selected suite ở snapshot trước guard orphan/unconsumed cuối: **101 tests, 100 PASS/1 FAIL, 898,472 giây**. FAIL là `test_runtime_snapshot.test_prefix_hash_state_indexes_and_no_full_read_in_hot_getters`: so `RunState.__dict__` thấy hai đối tượng hashlib khác identity dù cùng nội dung. Không gọi lượt này là PASS. Nhóm latest adapter/runtime_snapshot phải chạy lại sau bản sửa liên quan; không lặp toàn bộ suite không bị ảnh hưởng. Impl riêng đã kiểm actual Engine authorization-once rồi response sai tiếp theo vẫn pause qua restart, cùng publication matrix và hai-process writer serialization; kết quả cuối còn chờ chốt snapshot.

## Freeze2 — nghiệm thu code độc lập

**28/28 tests PASS, 395,333 giây, 0 skip/failure/error**, do tester_advanced chạy read-only: 18 response_schema_recovery + 10 runtime_snapshot. Gồm actual Engine.reply với JSON lỗi thật → pause → restart/prepare; recovery authorization → admission mới → response lỗi tiếp → pause qua restart; checkpoint/cohort động; full prefix giữ terminal; cold/cached/warm-tail replay; orphan action; proof/event/host/raw/token/call/model tamper; crash publication/retry/concurrency; authority kế thừa qua migrate sau recovery, kể cả trước khi dùng authorization. Các nhóm legacy còn lại dùng bằng chứng run 101 trước đó; chỉ phần bị ảnh hưởng được kiểm lại.

Không còn blocker đã xác nhận ở freeze2. Hasher legacy chỉ khởi tạo khi cần recovery, không thêm overhead hash toàn ledger cho đường legacy thường. Recovery event có strict inert keyset; capsule authority gọn, canonical từ source đã full-validate. Source prefix và recovered head được bind riêng trong marker/READY/verification; authorization tiêu thụ khi request mới được admit. AST 8 production/review modules và diff check (`cr-at-eol`) PASS. Chưa suy ra READY target thật từ test synthetic; Main còn nghiệm thu prepare/artifact.

## Lần prepare thật ở freeze2 chưa đạt

Target `continue-4d5619d4b80f4730e8c2a985` đã tạo RUN/PLAN/PREFLIGHT và copy 1.901 file work/378.824.841 bytes của active query case, ba query case COMPLETE dùng reference. Sau đó prepare exit 1 tại `compatible_header`, thông báo `Continuation native header changes identity or semantics`, trước import ledger nguồn. Source fence, MIGRATION_IMPORTED và MIGRATION_READY đều chưa tồn tại ở lần kiểm sau dừng. Không provider/helper inference hoặc admission mới. Giữ nguyên failed target/journal; không sửa pins/artifact của target để áp code mới. Cần xác định normalized header difference và nghiệm thu compatibility cụ thể trước chuẩn bị target thay thế. Test synthetic PASS không thay thế được gate actual header này.

## Freeze3 — transition fingerprint dẫn xuất

Đọc riêng SQL seq 1 của source/failed target: normalized header chỉ khác `config.assessment_validator_fingerprint`, `9cc0d1f4d148d9c21fdee898f06a77a2c0ee8c889e0cda5809b68977e68c524a` → `053acdd44a8c8f34dc52968d08eed594873e44e142eec88b3272f4974a6eaf01`. Recipe hiện hành fingerprint validator version/jsonschema version và LF-normalized digests của assessment/evidence/contracts/schema/harness/ledger. Năm file không đổi; ledger thay đúng cặp runtime digest đã review. Không có model/schema/identity semantic khác.

Không bỏ field khỏi gate vô điều kiện. Policy thêm `cm4-assessment-validator-header-v1` với sáu cặp raw/normalized digests, validator `m4-assessment-validator-v2`, jsonschema `4.26.0`. `review_policy.py` lấy old bytes tại commit `e1418d0`, bắt buộc raw hashes khớp PLAN nguồn; current raw/normalized được tính từ checkout. Gate kiểm raw pins trong cả PLAN/header, recompute hai fingerprint và chỉ normalize verified field. Current-target validation còn kiểm executing bytes; historical ancestor mode kiểm pair đã pin để không buộc ancestor dùng revision mới nhất. Jsonschema upgrade chưa được hỗ trợ bằng rule này.

Reviewer độc lập **18/18 tests PASS, 14,365 giây**, 0 skip/error: sáu header transition tests, source-context/schema boundaries và generic chain. Positive actual SQL-header pair PASS; negative fake fingerprint, dependency/version/model/budget changes bị chặn. Các code khác của freeze2 giữ nguyên. Bắt đầu target mới sau review/policy này; target failed cũ vẫn unready và source history không bị rewrite.

## Bàn giao AG theo yêu cầu ngày 14/12/2026

Code/tests/checkpoint report đã commit/push `fcd2e0f`. Người dùng giao AG hoàn tất phần vận hành còn lại. [AG_RUN.md](AG_RUN.md) ghi tiến trình hiện có, không chạy trùng, nghiệm thu offline và resume/monitoring có điều kiện. Lúc bàn giao 00:25 giờ Việt Nam, target mới `continue-c74bfd5566f396690c56a784` ở phase append_recovery sau copy 1.901 files/378.824.841 bytes; READY/PREPARED chưa có. Python worker PID27920/launcher27432 bắt đầu khoảng00:04:59; AG phải xác minh PID/module/CreationDate thực tế trước thao tác.

Codex chưa công bố PASS actual recovery hoặc chạy inference. Prepare vẫn hoạt động khi bàn giao; stdout ban đầu thuộc phiên Codex, progress/journal/markers là evidence AG có thể đọc. AG chỉ chạy verify sau khi prepare kết thúc/nhả khóa, chỉ resume sau tất cả READY/PREPARED/ACCEPTANCE/status gates PASS và kiểm môi trường. Lỗi bất kỳ phải giữ artifact/báo Codex, không tự sửa code hoặc rerun để vượt gate. Chat Codex không có connector gửi trực tiếp sang Antigravity; gói file được chuẩn bị để người dùng chuyển sang phiên AG.

### Cập nhật prepare đã hoàn tất

Progress ghi phase ready lúc `2026-12-14T00:50:57.315133+07:00`. Codex đọc READY/PREPARED qua sealed storage: `PASS_OFFLINE_READY`/`PREPARED_CONTINUATION`; source prefix 1.464, recovered head 1.465; hai preview/reopen cùng request ID `7ffa1b4cf662056550c9cbb137b079ac6f15a7a36e05e887f2f9e6520f49cd5a`, 0 provider/helper calls. Guard thực stop/cycle3/no-progress6, caps8.500input/1.024output, tổng profile unlimited. Không sửa code hoặc source artifacts sau prepare. Chưa có ACCEPTANCE.json tại lần kiểm; AG tiếp quản verify/status rồi chỉ inference khi toàn bộ gates PASS. Không gọi đây là nghiệm thu độc lập artifact cuối đã hoàn tất.
