# CM4 evidence packet: local acceptance — 26/11/2026

Đã triển khai đúng ba phần giữ evidence theo role, kiểm trước khóa và exact fit. **82/82 kiểm local PASS**, source binding ổn định; không inference/deploy/commit/push. [Validation và binding](validation.json), [log](validation.log), [diff riêng của công việc](CURRENT_CHANGE.patch).

## Hành vi mới

- Optional `retain_evidence={a_refs,b_identity_refs,b_rule_refs}` đi cùng action đọc/chuyển vùng hiện có; đây là snapshot thay selection. Omit giữ nguyên, [] bỏ role refs có chủ đích. Không thêm lượt pin/verifier bắt buộc.
- Draft chỉ chứa canonical refs, pair/source binding và nghĩa vụ đọc. Caps cố định 8/role,16 unique refs,8 active scopes; resolved request history không append vô hạn. Reopen tiêu thụ saved draft, final dọn working draft.
- Packet cuối hợp interval overlap/containment/tiếp giáp của cùng case/hash, không lấp gap, không khử text giống nhau ở source/offset khác. Một display ref có thể phục vụ nhiều role; host lineage giữ original refs, fingerprints và provenance. Original raw/hash/offset không đổi.
- Bytes chỉ được tính received sau receipt xác nhận; admission/pending/unknown không hoàn tất scope. Một derived union ref chỉ được dùng kết luận sau response của packet thực chứa nó. Đọc còn thiếu phải tiếp tục hoặc release có lý do; thiếu fact sau đọc không bị giả thành khác quyết định.
- `request_identity_check` giữ selection và trả draft feedback `packet_unfit` nếu quá cap; không bỏ citation/pin để fit. Frozen packet không fit do feedback/profile mới được trả về draft bằng admission transition durable `cm_review_packet_reset`; preview không đổi context/ledger.
- Direct `not_select` trong identity mode có disposition rõ. `different_decision` đòi current A và B self-identity refs; không dùng A hoặc body quote giả làm B identity. Lượt cuối vẫn chỉ `conclude_candidate`, final union model-select giữ nguyên.

## Encoding thay đổi và giữ nguyên

| Thành phần | Thay đổi |
|---|---|
| `passage_session.review_evidence` mới | Version/binding/revision, ba role arrays, bounded read requests/readiness; không raw text/payload/history |
| `identity_packet` | Thay bản sao `rows` trong context bằng selected originals + display intervals/lineage/packet fingerprint. Manifest/admission vẫn có excerpts đầy đủ để audit |
| Action đọc/chuyển vùng | Optional retention/readiness/release. Mô tả dùng chung một lần trong prompt; response schema vẫn kiểm đủ |
| Direct negative | Thêm explicit disposition trong identity-enabled review; nhánh legacy không identity giữ contract cũ |
| Runtime projection | `received_coverage` là exact union gồm whitespace; giữ raw delivered history cũ để tương thích. Không tuyên bố toàn history memory đã bounded |
| Không đổi | Corpus bytes/hashes/offsets, parser/prefix900/attribution±1200, model/reranker/shortlist, input/output caps, survey, semantic authority judgment, final selection policy |

Production files: `context_manager_v2/evidence_packet.py` mới; `passage_review.py`, `engine.py`, `model_view.py`, `runtime_snapshot.py`. Versions: engine v32, passage review v5, evidence packet v1. Không sửa transport/deployment trong công việc này; các dirty edits có trước được giữ.

## Token và host performance

Đường fit chung project payload/schema bằng cùng alias mapping, compact bằng profile thực và freeze/count instructions/header/chat template bằng tokenizer Qwen pin local. Input phải <= cap đang cấu hình; production InputPolicy còn kiểm input+output với model context cap. Counter-only legacy fixture không tự chứng minh cap model không được cung cấp.

Final fixture thực: **1118 input tokens**, profile `identity_only`, 10 prepare. Mỗi prepare chỉ **1 projection + 1 exact count**; transport integrity recheck tách riêng và giữ nguyên. Test cap−1/đúng cap/cap+1, stale profile/schema/feedback/counter, unfit cache và pure prepare đều được kiểm. [Stage profile](final_packet_profile.json).

Benchmark paired dùng cùng immutable state/SQLite prefix, captured baseline Engine.prepare/_pack_payload/passage_review/model_view, pinned preliminary+final counters. Assert cùng byte spans/text ở mỗi mẫu. Cold prefix copy/replay ngoài timed prepare, có ghi riêng; không gọi GPU. Baseline standalone và paired khớp token từng mẫu. Không dùng thời gian này để hứa end-to-end/GPU speedup.

| State | Mẫu | Median host ms cũ → mới | p95 ms cũ → mới | Chênh input token |
|---|---:|---:|---:|---:|
| minimal | 10 | 32.30 → 25.52 | 34.02 → 26.39 | +34 |
| early | 40 | 113.25 → 105.05 | 315.63 → 117.20 | +44 |
| middle | 10 | 150.24 → 141.52 | 256.44 → 214.12 | +33 |
| late | 10 | 207.62 → 181.33 | 240.63 → 193.03 | +40 |

Ngưỡng trước đo: median/p95 không tăng quá max(10% baseline,5ms); metadata tăng <=128 exact input tokens với cùng evidence; không overflow/eviction/truncation. Các gate đạt trên bộ mẫu này. [Summary và mọi samples](benchmark_summary.json).

Giữ cả các phép đo ban đầu: `baseline_benchmark.json`/`current_benchmark.json` có preliminary synthetic fixture counter nên chỉ là diagnostic, không dùng nghiệm thu production host path. `baseline_exact_benchmark.json` sửa cả hai counter thật. Paired pass đầu có một current-early330.363ms làm p95 trên10 mẫu fail; đo xác nhận40 mẫu, đảo thứ tự mỗi cặp, không loại sample, không đổi threshold. Kết quả early trong bảng là confirmation; kết quả pass đầu vẫn trong `current_paired_benchmark.json`, confirmation trong `current_paired_confirm.json`. Các phép đo trước có chạy cùng test khác nên không trình bày là isolated hardware guarantee.

Runtime incremental coverage đối chiếu độc lập **833 admissions/833 receipts**, 147 sources: raw 2203 intervals → 429 union intervals, parity sau mỗi receipt. Test unknown riêng và whitespace/random intervals/10000 repeated spans/coverage fetch một lần-source. [Coverage validation](received_coverage_validation.json).

## Kiểm thử và giới hạn

Final scope gồm draft retention/caps, >3 extras qua restart, gap UTF-8/CRLF/provenance, source tamper, received-vs-admitted, derived-ref delivery, initial/frozen unfit, atomic thaw/replay/action, direct negative wrong-side, exact pinned boundary, cache, runtime isolation, progress guard và bốn integration native replay. Q22/Q49/Q47 dùng nguồn thật để kiểm union/hash/provenance; supplemental offline không được ghi thành delivery trong run lịch sử. Không tự tìm Reed/headnote trong ba phần này.

Baseline captured sources kiểm33/33 PASS; final **82/82 PASS**. Reviewer độc lập read-only tìm và giúp tái hiện alias/purpose-role/direct-negative/thaw/coverage bugs trước nghiệm thu; Main đã đưa các đường này thành regression. [Review và giới hạn](independent_review.json).

0 provider calls mới. Scripted controller actions/token fixtures không phải inference hoặc chi phí provider; telemetry lịch sử giữ riêng, không cộng nhầm. Không biết mức giảm lỗi semantic/F1 sau sửa. Xgrammar deployment chưa kiểm remote, nên không gọi local JSONschema PASS là remote grammar PASS; empty identity menu dùng items:string/maxItems0 tránh empty enum không cần thiết.

Code binding đã đổi. Lần chạy model tiếp cần prepare namespace mới từ import gốc hợp lệ; không resume hoặc sửa namespace seal cũ. AG/người dùng vẫn chịu phần inference/deploy. Không tự thay model hoặc cap để làm packet quá lớn thành fit.

## Tái hiện

```powershell
.\.venv\Scripts\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/run_validation.py
.\.venv\Scripts\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/validate_received_coverage.py
.\.venv\Scripts\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/profile_final_packet.py
.\.venv\Scripts\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/benchmark_packet.py --variant current --labels minimal early middle late --repeats 40 --paired --tag rerun
```

Historical source DB chỉ mở read-only; prefix DB benchmark ở temp mới. Không overwrite snapshot/sealed report cũ. Full tests và cold replay có thể mất vài phút; không phải provider queue.
