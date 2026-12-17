# Q2.3c — Compact Profile Operational Integration and Telemetry

Kiểm local ngày 17/12/2026, nhánh `codex/review-quality`, base `5bcc30c8adf4070f0f5e7729fdef32bb1af0dbb8`, tài liệu main `a4ef456`. Không merge main. Đây là nghiệm thu code bằng fixture/mock, chưa phải nghiệm thu vận hành hoặc chất lượng COLIEE.

## Thay đổi và cấu hình

Nguồn duy nhất là entry JSON qua CLI `pipeline_v2.run train --config`. Thiếu key hoặc object OFF hợp lệ tương đương OFF; CORE và CORE_WITH_JUDGES cần đúng version `cm4-compact-case-profile-v1`. Không tự bật từ environment, không thêm cờ ghi đè thứ hai. ON được lưu trong entry/options và đi tới Engine thực sự của local full-case runner. Status/inspect hiển thị policy hiệu lực. Null, kiểu sai, key thừa, mode/version sai, entry/options hoặc run/config mâu thuẫn bị từ chối. Survey-only và Modal worker chưa hỗ trợ ON bị chặn tường minh.

[Sơ đồ symbol và cấu hình](CONFIG_FLOW.md), [13 ca cấu hình](CONFIG_COMPATIBILITY.csv), [CLI parser mock](CLI_PROBES.json), [bàn giao CLI cho AG](AG_HANDOFF.md).

Named run dùng `cm4_local_runtime.plan` tự dựng PLAN, không dùng SPEC builder của Modal. Vì vậy thay đổi tối thiểu nằm ở local plan/runner/train_run/inspect và hai guard Modal. ON đi vào policy identity/fingerprint và kiểm restore; không sửa code digest, raw config pins, manifest đã seal hay cơ chế migration. OFF tương thích input cũ không cấp quyền resume run đã pin code cũ. Đổi bytes file config vẫn có thể đổi pin dù mode chuẩn hóa là OFF.

Engine/projection chỉ thêm observation host sau final fit; checkpoint ghi snapshot telemetry bằng atomic JSON helper hiện có, checksum nhúng trong cùng file. Giữ nguyên immutable sealed storage cho artifact lịch sử. Không thay extractor v3, source index, selector, field eligibility, representation, prompt, tools, Source Gate, conclude, fit, admission hoặc cost policy. CORE giữ neutral citation explicit và date uncertainty; judges chỉ ở mode bổ sung theo selector Q2.3b.

## Kiểm thử và đối chứng

Kết quả độc lập và lệnh cuối được lưu trong `TEST_RESULTS.json`. Tester sở hữu test mới, implementer sở hữu production; Main kiểm diff và chạy differential/benchmark riêng. Toàn bộ test dùng Python venv repo, mock transport/helper, không inference hoặc retrieval thật.

| Nhóm | Kết quả cuối |
|---|---|
| Batch regression độc lập | 104 PASS; gồm 9 test Q2.3c mới, 19 Q2.3b, 21 config/status/span và 55 Source Gate/lifecycle/continuity/compact input v2 |
| M2b.1 evidence dedup | 9/9 PASS, riêng batch trên |
| Recovery với temp root Windows ngắn | 17/18 PASS; một lỗi reviewed-host fixture tái hiện giống trên base |
| Compact input integration dùng Qwen cũ | setUpClass bị chặn: thiếu tokenizer đã pin ở cả hai checkout; 6 test methods chưa chạy, không đổi model/tokenizer để ép PASS |
| Bốn corpus checks | 3 PASS + 1 BASE ERROR, tách khỏi số wrapper unit tests |

Factory thật được kiểm ở MISSING/OFF/CORE/CORE_WITH_JUDGES: Review → admission → frozen mock provider body → checkpoint từ 0 lên nonempty, ghi lặp → restore; checksum bị sửa bị từ chối. [Kết quả tester](INDEPENDENT_TEST_RESULTS.json). Windows long-path errors ban đầu được xử lý bằng temp fixture root ngắn, không sửa old tests. Một lỗi còn lại ở `test_paused_fixed_host_after_prior_recovery_gets_distinct_once_authorization`: `Source runtime is not a reviewed affected response parser host`. [Kết quả đầy đủ](RECOVERY_FIXTURE_RESULTS.json) và [BASE reproduction](RECOVERY_BASE_COMPARISON.json). Giữ nguyên reviewed-host allowlist/protocol/pins; không mở rộng Q2.3c để sửa historical recovery fixture. Run 14/18 của harness ban đầu trỏ nhầm root dài được đánh dấu không dùng nghiệm thu.

`projection_regression_probe.py` tái dùng hai script Q2.3b qua output root mới, không sửa artifacts lịch sử: [8 recovery/pending frames](RECOVERY_TESTS.json) gồm hai mode ON, không có conclude khi pending và release là hành động tường minh; [2 shared-text cases](SHARED_TEXT_TESTS.json) mỗi ca có hai M2b.1 blocks thật, expansion/offsets/evidence/aliases không đổi. Sáu repair-feedback frames là mô phỏng; không diễn giải thành recovery campaign thật.

`operational_audit.py` nạp bốn module Q2.3b nguyên từ Git base trong subprocess cách ly, so với code cuối. Bốn mode MISSING/OFF/CORE/CORE_WITH_JUDGES có provider body, payload, frozen spec, schema, request ID, evidence, aliases và coverage hash giống API Q2.3b. Prepare lặp không admit; final admit đúng một lần, restore giữ counters. Fixture vật lý có ba attempt: HTTP 503, retry HTTP 200 và attempt ghi trước POST với submission UNKNOWN. Hai response quan sát được không tự thành ledger outcome thành công. Đây là fixture, không phải ba provider calls.

[MOCK_RESULTS.csv](MOCK_RESULTS.csv), [proof/hash và counters](OPERATIONAL_PROOF.json). Audit này dùng config adapter với Engine thật; test độc lập bổ sung factory `runner.runtime` thực tế. Parser audit mock operation để tránh tạo campaign. Không diễn giải các phép kiểm riêng này thành một run thật.

Bốn test corpus trước đây skip được chạy qua alias đọc trực tiếp ba file đã đối chiếu hash manifest, không copy nguồn hoặc sửa test lịch sử. Ba PASS; Aqua-Gem lỗi `KeyError: text` vì assertion lịch sử đọc inline text trong payload M2b.1 dùng text_block. Lỗi giống trên base và code cuối: [CORPUS_TESTS.json](CORPUS_TESTS.json). Giữ nguyên test cũ; đây là hạn chế đã xác minh, không báo bốn PASS.

## Token, CPU, wall và RAM

Mỗi dòng benchmark có năm samples, CPU process và wall đo riêng; Windows CPU tick thô nên không suy 0 CPU từ sample nhỏ. RAM là working set/peak toàn process, chưa cô lập allocation riêng profile. Số liệu không chứng minh latency/cost/F1 live.

| Mode | Prepare base p50/p95 ms | Prepare hiện tại p50/p95 ms | Collect + persist hiện tại p50/p95 ms |
|---|---:|---:|---:|
| Thiếu key | 41.496 / 43.926 | 54.186 / 66.821 | 12.396 / 14.990 |
| OFF | 59.018 / 62.459 | 33.924 / 34.246 | 11.919 / 12.878 |
| CORE | 80.792 / 82.234 | 81.313 / 83.009 | 11.506 / 12.146 |
| CORE_WITH_JUDGES | 83.003 / 84.567 | 88.168 / 88.671 | 14.063 / 14.713 |

Working set hiện tại khoảng 170–174 MiB, process peak khoảng 242–243 MiB; xem giá trị byte chính xác trong [PERFORMANCE.csv](PERFORMANCE.csv). Dòng collector/persist gắn BASE là **utility mới đọc dữ liệu API cũ**, không có nghĩa base đã trả chi phí đó. Chi phí snapshot bổ sung là toàn bộ collect + persist hiện tại; không lấy CURRENT trừ BASE collector để gọi overhead bằng không. Phần checkpoint native cũ không nằm trong phép đo snapshot này. Hai mode OFF/thiếu key tương đương nhưng wall dao động đáng kể giữa subprocess; năm samples chưa đủ tách nhiễu tải máy khỏi overhead nhỏ. Không suy speedup từ bảng này.

Số lần tokenize toàn request mỗi prepare giữ nguyên base: thiếu key/OFF 2, ON 4; collector thêm **0**. Fixture Review chèn CORE +70 input tokens, CORE_WITH_JUDGES +79, đúng Q2.3b; phần tích hợp Q2.3c thêm 0 token vào model. Đây là overhead local, không phải savings hoặc bill vật lý; không nhân delta logic thành token đã gửi ở attempt UNKNOWN.

Collector hiện đọc lại O(N) history mỗi checkpoint. [Scaling tổng hợp](PERFORMANCE_SCALING.csv): 1/10/100 rows p50 wall 1.266/12.710/127.660 ms; p95 1.408/12.837/128.114 ms. Chưa có cache hoặc nghiệm thu lịch sử dài/live. Cần đo vận hành trước khi coi chi phí này phù hợp campaign lớn; không thêm tối ưu ngoài phạm vi trong đợt này.

## Telemetry và giới hạn

[Schema và mẫu số](TELEMETRY_SCHEMA.md) phân biệt unique admitted requests, eligibility, included fields, duplicate/ineligible observations, fallback/reason, delta token, CPU/wall lần prepare cuối, receipts và physical retries. Không có raw text, profile values, tên người, credentials hoặc payload trong telemetry; không có telemetry trong model body/schema/feedback. Collector kiểm binding attempt/response; file attempt đơn lẻ được ghi trước POST không chứng minh đã gửi.

Observation cũ/OFF chưa có dữ liệu giữ UNKNOWN/N/A; `included_requests=0` là số đã quan sát, phải đọc cùng unobserved count. Không suy index reuse thành 0; hiện UNKNOWN. Preview CPU tổng không tích lũy bền vững. Snapshot host best effort có thể stale nếu ghi lỗi; báo `HOST_TELEMETRY_UNAVAILABLE`, đối chiếu admissions và checkpoint log. Usage/cost journal hiện hành vẫn là authority cho lỗi/retry/unknown. Không dùng snapshot telemetry làm evidence, receipt hoặc grant conclude.

[Delivery audit](DELIVERY_AUDIT.json) kiểm phạm vi, 12 module được bảo toàn, Q2.3a/Q2.3b artifacts và AST các selector/decision predicates, cùng hash code đo với code bàn giao. Không sửa frozen spec hoặc pins lịch sử. Các lỗi test/fixture gặp trong quá trình hoàn thiện được tách trong `INITIAL_FINDINGS.json`.

## Phạm vi bàn giao

Hoàn thành code nền và hướng dẫn cấu hình; AG giữ lựa chọn query case, campaign, pins và mọi vận hành. Không tạo/prepare campaign thật, không inference, retrieval mới, deploy, seal, migrate hoặc resume thật. Không triển khai mốc kế tiếp. **Dừng sau Q2.3c.**
