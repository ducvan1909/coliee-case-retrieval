# R2.7e — Reconciliation & Continuation

**Nghiệm thu code trong phạm vi mock/local.** Tiếp tục codex/retrieval-quality từ6a34239be001264acfc57dfca293c33c4fb19384; tài liệu main99680dd, đặc biệt quality6.2–6.3. Implementer triển khai và tester_advanced kiểm độc lập. Không merge main, không inference/deploy hoặc thay worker/client gốc/model/policy/pins.

## Phạm vi dữ liệu và kết luận thực tế

Codex chỉ đọc REPORT.md và post_interrupt_status.json của R2.7d để lọc tóm tắt trạng thái/số đếm. Không mở bundle/journal/receipt/gold B2 thật hoặc phân tích thứ hạng/score thật. Bối cảnh được giao là100 SUCCESS +23 aliases +1 INTENT +29 pending; attempt4266aac9d0fc42a1aabe0a30dd512143 chỉ có intent theo báo cáo. Không kết luận attempt thật chưa gửi từ thông tin đó.

Công cụ mới chỉ được dùng với capture/proof hợp lệ do AG chuẩn bị. Mock PASS không là readiness B2 thật hoặc proof cho request101. Thiếu bằng chứng độc lập thì BLOCKED_UNKNOWN, giữ reservation và không gửi cả phần pending khác.

## Audit tại đúng commit gốc

[DISPATCH_AUDIT.json](DISPATCH_AUDIT.json) ghi SHA/line markers source Git015320c cho tám module harness và client/protocol/write_once/tracking. Adapter còn đối chiếu code/reused-source hashes với immutable Git objects015320c, không chỉ tin commit string hoặc policy tự khai. Các biến thể LF/CRLF được đối chiếu source đã audit, không thực thi code từ snapshot.

Thứ tự đã xác minh:

1. Engine tạo attempt directory, durable intent ghi exclusive/flush/fsync.
2. INSERT INTENT và SQLite commit synchronous=FULL/WAL trước tác động ngoài.
3. Client hydrate metadata và kiểm function ID trước admission. Hydrate không nhận query/documents để scoring; không suy chi phí metadata bằng0.
4. write_once admission file exclusive/flush/fsync trả về trước đường scoring spawn duy nhất.
5. Sau spawn mới có call ID, rồi ghi submission. Có cửa sổ đã gửi nhưng chưa lưu call ID.
6. Thu/kiểm server result, lưu client result, wrapper lưu raw receipt rồi mới commit SUCCESS trong DB. Có cửa sổ receipt đã lưu nhưng row còn INTENT.

File fsync không chứng minh directory metadata hoặc nhiều file bền vững qua mất điện/volume rollback. Thiếu admission sau restart vì vậy không đủ chứng minh chưa spawn. write_once dùng exclusive file write, không phải atomic rename. Xem [proof contract](PROOF_CONTRACT.md).

## Triển khai

- legacy_snapshot.py: inventory/file hashes bao gồm WAL/SHM/hidden, path containment, consistent temporary copy, SQLite read-only có WAL/integrity, exact51 nhóm ×3 arm, two-way DB/artifact checks, duplicate IDs/calls, protocol receipt và old signature → c1 lineage không-null. Không gọi connect/migrate hoặc ghi parent.
- reconciliation_proof.py: external policy/issuer, signed policy/capture/request/backend binding, before-spawn witness hoặc backend-negative có UTC/skew/retention/pagination/positive controls và exact auth scope; verified-call collect. HMAC chỉ mock; Ed25519 real thiếu verifier phải chặn. Không có signing CLI.
- continuation.py: external one-child claim và dispatch fences trước local intent; init/READY, immutable source/config/code binding, exact remaining allowance, separate resolution/usage ledger, collect có checksum độc lập, merged completeness gate. Không dùng root trống như fresh run.
- continuation_cli.py: audit,plan,dry-run,init,status,collect,execute,evaluate. Resume là execute lại cùng child, không dùng CLI cũ trên parent.
- evaluation.py: tách body metric thuần dùng chung; complete-merge helper kiểm coverage/receipt/call/lineage trước gold. Hành vi partial evaluator cũ giữ nguyên, regression PASS.

[AG_HANDOFF](AG_HANDOFF.md) có schema, lệnh chính xác, exit codes, paths và điều kiện dừng. [STATE_MACHINE](STATE_MACHINE.md) mô tả ownership, crash/resume và accounting.

## Kiểm thử và oracle

Implementer full suite trên bytes cuối **71/71 PASS,464,318s**. Tester_advanced độc lập **71/71 PASS,468,328s**, cộng các ca tái hiện/check độc lập. Regression ngoài harness **32/32 R2.7b +31/31 DualSearch/shortlist/evidence PASS**. [TESTS](TESTS.txt), [VALIDATION](VALIDATION.json), [FAULT_MATRIX](FAULT_MATRIX.csv).

Fixture dùng old engine015320c được đọc từ Git, identity/transport giả và dữ liệu synthetic từ blueprint cardinality đã commit; không chạy client/worker thật. Token vectors được dựng để khớp counters trong kế hoạch, không phải tokenizer hoặc telemetry B2 thật. Model inputs/scores/gold của fixture đều giả; network và RealTransport được chặn trong rehearsal.

| Chỉ tiêu | Parent mô phỏng | Chưa gửi được chứng minh | Receipt101 thu hồi |
|---|---:|---:|---:|
| SUCCESS ban đầu | 100 | Kế thừa100 | Kế thừa100 + receipt101 |
| Aliases ban đầu | 23 | Kế thừa23 | Kế thừa23 |
| Child physical requests | — | 24 | 23 |
| Child pairs | — | 1.827 | 1.738 |
| Child batches | — | 242 | 230 |
| Child padded allowance | — | 1.005.272 | 965.537 |
| Child aliases | — | 6 | 6 |
| Tổng intent events | 101 lúc gián đoạn | 125 | 124 |
| Kết quả hợp nhất | 123 logical hợp lệ | 153 logical/124 receipts/29aliases | Tương tự |

Cả hai nhánh hợp nhất khớp **toàn bộ153 logical IDs và từng vector score** với oracle mock chạy liền mạch; không chỉ so tổng. Accounted padded total4896535 khớp oracle. Raw total3449552 là giá trị engineered của fixture, không phải kết quả B2 thật. Resume/collect lặp không gửi lại, không charge alias/inherited receipt lần hai. Parent file inventory giữ nguyên byte trước/sau mọi nhánh đã chạy.

Public CLI smoke audit/dry-run/init/status/collect/execute/evaluate PASS trên fixture; execute lặp không tạo thêm dispatch. Các ca snapshot/ownership bổ sung từ validate_snapshot_faults.py cũng PASS: mất WAL/receipt, forged receipt dù re-anchor file manifest, null lineage dù re-anchor bundle, second child/path alias.

Các subprocess os._exit mock đã chèn tại trước admission, sau admission, sau spawn trước lưu call ID, sau submission và sau receipt trước SUCCESS DB. Unit/fault injection bổ sung ở registry claim/child manifest, fence/local intent trước DB, SUCCESS và alias commit, orphan recovery. Case không đủ proof có0 mock submit; admission/call ID thiếu riêng lẻ vẫn chặn. Mất WAL/artifact, receipt giả/wrong request, null lineage, hai root/process và child-only rollback được kiểm. FAULT_MATRIX chỉ đánh PASS cho ca đã thực thi; full coordinated storage rollback không được tuyên bố đã giải quyết.

## Các lỗi draft đã phát hiện và sửa trước release

Review độc lập đã tái hiện và chặn: signed negative với thời gian/positive-control sai; child READY mất DB nhưng bị recreate; registry mất authority nhưng claim lại; child-only rollback; receipt sai request; policy/registry proof replay; local receipt chỉ đúng protocol nhưng thiếu provenance; orphan recovered receipt tự nhận self-hash. Có regression cho các đường liên quan.

Các lượt test trước guard cuối bị thay source/identity chỉ là draft; không dùng làm nghiệm thu. Kết quả71/71 và canonical rehearsal cuối chạy lại sau khi source được freeze. Không có code draft nào được dùng để vận hành parent B2 thật.

## Giới hạn bàn giao

- Chưa đối soát hoặc phân loại actual101, không gọi backend/GPU/Modal/provider thật.
- Real tokenizer/client/worker và Ed25519 issuer thực chưa kiểm live; crypto optional hiện thiếu trong venv Codex, gate phải fail closed.
- Authenticity của issuer không tự chứng minh sự thật/độ đầy đủ backend hoặc không rollback. Thiếu nguồn độc lập đáng tin thì BLOCKED_UNKNOWN.
- Không có exactly-once từ backend; rollback đồng bộ cả child và trusted registry/authority ngoài khả năng tự chứng minh của local ledger. Không được xóa/recreate authority để vượt gate.
- Orphan sau collect backend nhưng trước meta, chưa có SHA độc lập, sẽ bị chặn thay vì tự tin file của chính nó.
- CLI local receipt yêu cầu raw schema harness đã được attested và giữ bytes; không tự sửa JSON. Các provider export format khác cần collect đúng verified call theo adapter, không tự hợp thức hóa.
- Token/latency/chi phí test không được diễn giải là hiệu năng, giá hay chất lượng B2 thật. Cost thiếu evidence giữ UNKNOWN; không trần USD/hard deadline mới, retries0/inflight1 và technical guards giữ nguyên.

Bản mới chỉ chạy trong continuation gắn một-một với capture cha; không nâng cấp hoặc resume parent qua commit mới. Code/HEAD đổi làm child identity drift đúng thiết kế; không chỉnh manifest/pins để tiếp tục run cũ. **Dừng sau R2.7e, bàn giao AG thực hiện phần B khi validator và proof thực đạt.**
