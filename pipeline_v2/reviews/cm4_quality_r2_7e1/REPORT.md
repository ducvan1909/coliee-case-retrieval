# R2.7e.1 — One-shot replacement B

## Quyết định và phạm vi

Base `c28e6b0fe091fecb0b18bec188e2eeb48ce2cf11`; nhánh `codex/retrieval-quality`. Quyết định B từ main **`6e27bef41056691b3b36f9559cc7b04dd6cc82be`**, tài liệu `CM4_R27E1_REPLACEMENT_CODEX.md`, `CM4_R27E1_B2_AG.md` và quality mục 6.2–6.3. Không merge main.

B là quyền chấp nhận rủi ro tính trùng đúng một request; không phải bằng chứng chưa gửi. Giữ nguyên INTENT, reservation và usage UNKNOWN của request gốc. Không đổi UNKNOWN thành FAILED_SAFE. Đường proof R2.7e vẫn yêu cầu verifier như trước.

## Metadata được phép đọc

Sau yêu cầu schema, người dùng cho phép đọc metadata/schema đã lọc tại gói phần A trên main và bốn trường định danh của inventory độc lập. Codex chỉ đọc SNAPSHOT_MANIFEST.json, CHECKPOINT_A.json và lọc `run_id`, `query_case`, `search_query_id`, `need_id` từ INVENTORY.csv cho đúng hai run. Không mở bundle, history, journal, receipt, score hoặc gold thật.

Manifest thực có `files` dạng array gồm `relpath`, `size`, `mtime_utc`, `sha256`; 726 files, 457.368.030 bytes. Snapshot root chứa `b2_bundle.json` và `measurement/`; `working_measurement` là bản sao lịch sử riêng, không phải root adapter. Checkpoint lịch sử không bị sửa HEAD hoặc handoff_present để khớp code mới. Các chuỗi PASS không thay cho tính lại digest/size/file inventory, kiểm SQLite/WAL và binding.

Inventory được sort theo `(run_id, query_case_id, search_query_id, need_id)`, có 51 scopes duy nhất. Fingerprint canonical JSON của `{"scopes": [...]}` là `2554255173f3bafddd47558c88e9d2f1132f6cdd07111dbee4adca3918159f61`. Không dùng bundle làm inventory độc lập.

## Accounting bắt buộc của quyết định

| Chỉ tiêu | B / chứng minh chưa gửi | Thu hồi receipt gốc |
|---|---:|---:|
| Request mới | 24 (10/10/4) | 23 (9/10/4) |
| Alias mới | 6 | 6 |
| Pairs | 1.827 | 1.738 |
| Batches | 242 | 230 |
| Raw | 765.476 | 740.257 |
| Padded | 1.005.272 | 965.537 |

Replacement nằm trong 24 request: 89 pairs, 12 batches, 25.219 raw và 39.735 padded. Parent đã hoàn thành 100 physical receipts (41 BASELINE/40 PROPOSITION/19 CONTEXT), 23 alias, 7.610 pairs, 998 batches, 2.824.552 raw, 3.891.263 padded.

Trần rủi ro kể cả request gốc UNKNOWN: 125 requests, 9.526 pairs, 1.252 batches, 3.615.247 raw, 4.936.270 padded. Đây là reservation/risk envelope, không phải usage đã đo hay chi phí USD. Receipt gốc về muộn phải lưu riêng; không chọn winner theo score.

## Giới hạn

Chỉ synthetic/mock, không gọi GPU/Modal/provider, không đọc gold thật, bundle/journal/receipt thật hoặc sửa measurement/pins. Không thay B0, Review, model, chunk, reranker hay Top 10. Mất/rollback đồng thời trusted registry và child vẫn cần đối soát bên ngoài; không có cam kết backend exactly-once.

## Thiết kế và nghiệm thu

Thêm replacement.py cho decision B và adapter manifest thực; continuation.py dùng chung claim/fence với proof, replacement intent có replacement_for + signature, cùng logical ID và đúng input. CLI thêm collect-late-original và --evidence. Không sửa worker/client/model/production. Registry real cố định Path.home()/.codex/cm4-b2-continuation-registry; parent key chuẩn hóa trước cả proof và B. Đổi inventory serialization, config, child hoặc root không cấp lại quyền trong cùng authority. Đổi OS user/máy hoặc rollback toàn bộ authority vẫn là giới hạn vận hành phải kiểm bên ngoài.

B re-audit trước dispatch, gửi replacement trước; chỉ receipt hợp lệ mới mở23request còn lại. Fence và intent commit trước network; sau fence không tự resend dù thiếu submission. UNKNOWN mới dừng toàn bộ. Original UNKNOWN vẫn được giữ sau COMPLETE của selected153; COMPLETE không khẳng định mọi historical attempt đã xác định outcome.

Receipt gốc về muộn giữ bytes/provenance và hash DB riêng; winner luôn replacement, không chọn theo score. Nếu replacement lỗi, original về muộn không che lỗi hoặc mở evaluate. Real fresh report có schema versioned, strict booleans, timestamp sau capture/không tương lai, evidence_refs được tính lại, coverage_limitations và conclusion INTENT_ONLY_UNKNOWN_ACCEPTED_B. Không yêu cầu issuer Ed25519 cho B; old proof verifier giữ nguyên. Không áp hard deadline/TTL mới; AG chịu trách nhiệm đối soát fresh và giám sát.

## Bằng chứng đã chạy trên source cuối

- Regression builder32/32 và DualSearch/shortlist/evidence31/31 PASS.
- B rehearsal: toàn153 logical IDs và từng score vector khớp oracle legacy015320c chạy liền mạch;124receipts/29aliases,24childrequests, replacement1, historicalintents125. Parent file inventory giữ nguyên. Raw selected3590028/padded4896535 là vectors synthetic được engineer theo bảng, không telemetry B2 thật.
- Public CLI audit/dry-run/init/status/execute lặp/evaluate fake gold:6/6 exit0. Gold giả chỉ mở sau complete lock. Không provider/network.
- Adapter rehearsal:726files/457368030bytes synthetic, real_audit positive và extra-file rejection PASS, parent immutable. Chỉ bốn expected SHA và đúng independentinventory identity synthetic được patch trong tiến trình test; legacy source, SQLite/WAL, signatures/lineage và receipt validators không bị mock. Đây là test normalization, không là đối soát actual capture.
- Metadata CLI chạy riêng theo quyền đọc mới: chỉ manifest/checkpoint metadata và bốn cột ID inventory,51scopes; không mở snapshot bundle/DB/receipt/gold. Parent digest c39667c4acbb902b9934371419d21124ba2386b456c6b5649bf85cd29b1ec975.
- Tester độc lập probe allowance0 và từng counter, latearchive tamper:PASS. Xem INDEPENDENT_REVIEW.md.

Full-suite implementer/tester cuối: implementer **86/86 PASS (1271.295s)**; tester_advanced độc lập **86/86 PASS (1276.504s)**. Không skip, source hashes giữ nguyên trong cả hai lượt..

Reproduce: lệnh trong AG_HANDOFF.md; validate_replacement.py so oracle và CLI; validate_adapter.py so normalization. TESTS.txt, INDEPENDENT_TESTS.txt, VALIDATION.json và FAULT_MATRIX.csv ghi kết quả cuối. Không trích kết quả draft sau thay source làm nghiệm thu.

## Giới hạn kỹ thuật

Codex không chạy real_audit/execute/collect/evaluate trên B2 thật. Không đọc bundle/journal/receipt, score/gold/credential thật. Chỉ các metadata/schema đã được người dùng cho phép mới được đọc. AG phải tạo fresh report thực, chạy dry-run và kiểm môi trường/tokenizer/backend trước execute. Crypto Ed25519 optional của đường proof chưa kiểm live; B không phụ thuộc nó. Không đo chất lượng COLIEE mới hoặc F1 cuối trong đợt này.

Các intent/reservation/receipt và known usage được tách riêng; không coi thiếu usage USD/latency của UNKNOWN bằng0. Capture hash không chứng minh backend chưa nhận request. Code không bảo vệ được rollback đồng thời mọi trusted authority và child hoặc cấp lại quyền bằng OS profile/máy khác; không có backend exactly-once. Không xóa/recreate registry/pins để vượt guard.

Dừng sau R2.7e.1; quyền chạy thật thuộc AG theo quyết định đã duyệt.

Nếu mất hoặc rollback toàn bộ registry directory về trước lần claim đầu, tool không thể tự phân biệt với lần đầu chưa có authority khi chọn child mới, kể cả child cũ còn ở đường khác. AG phải đối soát operation package bên ngoài, không xóa/recreate root hoặc đổi OS profile/máy để cấp lại. Missing DB trong root còn tồn tại và child rollback so với fence được chặn tự động. Tester độc lập đã đối chiếu giới hạn này.
