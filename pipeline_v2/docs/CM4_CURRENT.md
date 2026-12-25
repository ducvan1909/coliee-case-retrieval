# CM4 — điểm vào hiện hành

**25/12/2026 · 09:59 giờ Việt Nam · [Dự thảo R3.6c](plan/CM4_R36C_QUALITY_PILOT.md)**. B2 đạt parity offline qua e7a16f8 trên 42 cặp bước, 8/8 ca phục hồi, chưa chứng minh hoàn tất sáu workflow. Dùng cold làm mốc thiết kế trong khi chờ kết quả B3. P1.2d độc lập. Chỉ duyệt lập kế hoạch, chưa mở triển khai hoặc vận hành R3.6c.

**24/12/2026 · 21:32 giờ Việt Nam · [P1.2c–d đã duyệt](plan/CM4_P12_M1_PAIRED.md)**. Nghiệm thu giới hạn 25/31 điểm P1.2a–b. Codex tách bản sửa fixture Survey và M1. AG tự chạy đối chứng sau bàn giao. Tra [bảng cải tiến theo nhánh](plan/CM4_BRANCH_IMPROVEMENTS.md) trước khi đề xuất sửa. P1.2 không chặn đánh giá chất lượng. Chưa xác nhận nghiệm thu B2/B3 từ báo cáo P1.2.

**24/12/2026 · 18:09 giờ Việt Nam · [Đóng audit P1.1 và mở P1.2 offline](plan/CM4_P12_CONTROLLED_BENCHMARK.md)**. AG kiểm đủ 48 mẫu, chưa mẫu nào đủ bằng chứng để replay. Hoãn builder và adapter lịch sử. Codex làm công cụ P1.2 ngay, AG chạy benchmark sau bàn giao, ưu tiên tài nguyên B2/B3. P1.3 chỉ là định hướng. P1.2 không chặn thử nghiệm chất lượng sau B3.

**24/12/2026 · 17:30 giờ Việt Nam · [P1.1a.1 và P1.1b.1 đã duyệt](plan/CM4_P11_READINESS.md)**. Tại 20dd9da, công cụ P1.1a mới đạt trên fixture. Codex viết CLI kiểm đầu vào. AG tự kiểm 48 mẫu đã khóa sau bàn giao. Chấp nhận nguyên tắc replay có kiểm soát, chờ kết quả trước khi quyết định làm builder và adapter. Chưa đo lịch sử. P1.1 không chặn B2, B3 hoặc đánh giá chất lượng.

**24/12/2026 · 00:06 giờ Việt Nam · [Đã mở triển khai B3 song song](plan/CM4_R36B3_P1_OFFLINE.md)**. Thay điều kiện chờ B2 trước khi viết code. Codex làm B3 trên worktree riêng và test nhẹ ngay. Giữ validation B2 đang chạy. AG được chạy các phần kiểm offline chưa khởi chạy sau bàn giao rõ phạm vi. B2 phải đạt correctness trước benchmark nặng và nghiệm thu B3. Không đổi P1.1, không chạy thật.

**23/12/2026 · 23:39 giờ Việt Nam · [P1.1 offline đã duyệt](plan/CM4_P11_CONTEXT_PROFILING.md)**. P1 đủ để chọn hướng đo. Chưa xác nhận nguyên nhân hoặc savings. Codex riêng làm P1.1a, AG chuẩn bị P1.1b ngay và đo sau bàn giao. R3.6b.2 tại 169a04d đang kiểm bản sửa race, chưa mở R3.6b.3. Giữ nguyên lộ trình runner và giới hạn vận hành.

**23/12/2026 · 23:06 giờ Việt Nam · Đã duyệt [R3.6b.3 và P1](plan/CM4_R36B3_P1_OFFLINE.md)**. Codex hoàn tất kiểm đúng đắn R3.6b.2 trước khi triển khai một vòng tối ưu runner cuối. AG bắt đầu audit P1 offline trên đường production Review ngay. Chưa nghiệm thu R3.6b.2. Sau vòng này chọn đường đã kiểm chứng để quay lại đánh giá chất lượng. Chưa duyệt sửa production, R3.6c hoặc inference.

**23/12/2026 · 21:58 giờ Việt Nam · [Phân công mặc định](../../AGENTS.md#điều-phối)**. AG chạy audit, profiling và đối soát độc lập. Codex viết, sửa và kiểm thử code, gồm cả công cụ audit. Với [R3.6b.2](plan/CM4_R36B2_OFFLINE.md), AG có thể đọc bằng chứng sẵn có trong khi Codex hoàn tất suite local. Chưa nghiệm thu hoặc mở chạy thật.

**23/12/2026 · 10:25 giờ Việt Nam · Đã duyệt [R3.6b.2 offline](plan/CM4_R36B2_OFFLINE.md).** Codex Runtime đo và tối ưu worker, state và status từ b49f4c1. AG kiểm độc lập bản cuối đến terminal hoặc blocker có bằng chứng. Giữ Review gốc. Hoãn R3.6c, prepare campaign thật, seal vận hành và inference.

**22/12/2026 · 16:13 giờ Việt Nam · Đã nghiệm thu [R3.6a và mở R3.6b offline](plan/CM4_R36AB_OFFLINE.md).** Codex và AG xác minh cùng commit `d46ad3d`. Triển khai runner thử nghiệm sáu phiên và dừng sau bàn giao. Giữ Review gốc, Case Profile và Advisory OFF. Tạm dừng Q4.3c và Q4.4b. Chưa duyệt R3.6c, prepare, mở rộng pilot hay inference.

**21/12/2026 · 20:05 giờ Việt Nam · Pilot đã dừng. Chỉ thực hiện [ba audit offline song song](plan/CM4_POST_PILOT_AUDITS.md).** Kết quả đã khóa tại `0d1d5b4`, tổng hợp tại `c9bbb0f` trên `codex/r32b3b-pilot-evaluation`. 270 attempt SUCCESS, 7/10 phiên hoàn tất. Hoãn 46 nhóm còn lại và mọi chạy lại hoặc resume ba phiên dở. Giữ Case Profile và Advisory OFF. Các chỉ dẫn vận hành bên dưới là lịch sử.

**21/12/2026 · 10:30 giờ Việt Nam · R3.2b.3b đã bàn giao offline tại `a4544ef`.** [AG kiểm độc lập runner và pilot](plan/CM4_R32B_PILOT_AG.md) trên đúng commit. Pilot vẫn BLOCKED_NOT_CERTIFIED. Chờ AG nghiệm thu runner trước prepare, kiểm manifest với nguồn gốc trước seal. Dừng sau 5 nhóm. Giữ advisory OFF, chưa duyệt migration.

**Hiệu năng review · lịch sử nhánh thử.** [Bản ngắn](plan/CM4_REVIEW_EFFICIENCY_OVERVIEW.md) và [kế hoạch cũ](plan/CM4_REVIEW_EFFICIENCY_CODEX.md) dùng tra cứu. Sau M1 và M2a, M2b.1 và M2c.1 đã kiểm offline, M2b.2 còn BLOCKED_PROVENANCE. M2c.2 tại `f9c1ce4` tắt mặc định, bộ 173 tests còn 3 lỗi fixture lịch sử và 6 skip. Hoãn M2c.3. Main chỉ cập nhật tài liệu.

**Citation Review · PLAN_ONLY · 15/12/2026.** [Bản ngắn](plan/CM4_CITATION_REVIEW_OVERVIEW.md) và [kế hoạch cho Codex](plan/CM4_CITATION_REVIEW_CODEX.md) tách hồ sơ bản án dùng lại khỏi bằng chứng đối chiếu từng viện dẫn. Đề xuất độc lập với E1-Compact. Chưa đổi runtime, campaign hay phân công vận hành.

## Phân công cho lần giao việc tiếp theo — 14/12/2026

Người dùng giao **Codex chuẩn bị code nền/phần cơ bản và kiểm local; AG phụ trách toàn bộ chuẩn bị và vận hành run thật**. Codex bàn giao commit, kiểm fixture/mock, cách dùng CLI và hạn chế; không chọn query case, tạo/prepare campaign thật, khóa cấu hình/pins hay seal READY, kể cả offline. AG chọn query case trong phạm vi được giao, chốt campaign/continuation, kiểm tài sản/trạng thái, khóa pins, prepare/preflight/verify/seal và deploy/chạy/giám sát/đánh giá. Xem [phân công chi tiết](../../AGENTS.md), [runbook](CM4_AG_RUNBOOK.md) và [giám sát AG](CM4_AG_MONITORING.md).

Đây là thay đổi hướng dẫn, không phải nghiệm thu runtime: chưa chạy, tạo, seal hoặc đổi campaign trong đợt này. Các snapshot, pins và evidence bên dưới giữ nguyên. Các yêu cầu cũ giao Codex chuẩn bị/khóa run thật được thay bằng phân công trên; gate kỹ thuật và giới hạn đã được giao vẫn áp dụng cho AG.

**E1-Compact · PLAN_ONLY · 14/12/2026.** [Bản ngắn](plan/CM4_E1_OVERVIEW.md) và [chỉ dẫn triển khai cho Codex](plan/CM4_E1_CODEX.md) quy định tạo worktree cho nhánh `compact-survey`, kế thừa `pipeline_v2/` và chỉ thay Phase 1 cùng các điểm nối tối thiểu. `main` giữ vai trò đối chứng. Chưa tạo nhánh triển khai, chưa đổi campaign hoặc bàn giao vận hành bên dưới.

## Parser pause/recovery: AG tiếp quản phần vận hành còn lại

[Kế hoạch](plan/CM4_RESPONSE_SCHEMA_RECOVERY.md), [checkpoint nghiệm thu](../reviews/cm4_response_schema_recovery_20261213/REPORT.md). Đã sửa nhận diện ResponseSchemaError để pause bền; adapter migrate giữ toàn prefix terminal rồi append recovery/authorization event có proof, quyền chỉ một admission mới, capsule authority hỗ trợ continuation tiếp theo. Reviewer độc lập latest adapter/RuntimeSnapshot **28/28 PASS**; sau actual header mismatch đã bổ sung derived assessment fingerprint rule hẹp, **18/18 targeted PASS**. Không đổi model/chunk/reranker/caps hoặc chạy inference/deploy.

Nguồn `selected10-evidencefix-20261213`, active `038947.txt`: 1.464 events, 366 logical requests/367 physical attempts, ba query case trước COMPLETE. Failed target `continue-4d5619d4b80f4730e8c2a985` giữ nguyên unready, không import/fence; lỗi header do derived fingerprint của ledger đã được xác định và review. Code freeze3 đã push `fcd2e0f`; target mới đang prepare là `continue-c74bfd5566f396690c56a784`.

Người dùng ngày 14/12 giao phần còn lại cho AG. Dùng [gói tiếp quản AG](../reviews/cm4_response_schema_recovery_20261213/AG_RUN.md): theo dõi prepare hiện có, không tạo lượt chạy trùng; nghiệm thu offline bằng verify; chỉ resume khi READY/PREPARED/ACCEPTANCE và status gates đều PASS, rồi giám sát theo workload đã pin. Lần kiểm bàn giao 00:25 giờ Việt Nam: phase append_recovery, 1.901 files/378.824.841 bytes đã copy, **READY và PREPARED chưa có**. Đây là snapshot bàn giao, không phải PASS vận hành. Không resume source terminal hoặc failed target. AG lưu next request ID và evidence cuối từ artifact thật, không đoán ID hoặc sửa pins.

**Cập nhật:** prepare đã ghi ready lúc 00:50:57 ngày 14/12 giờ Việt Nam. Sealed READY/PREPARED PASS, source prefix 1.464 → recovered head 1.465, hai preview cùng request `7ffa1b4cf662056550c9cbb137b079ac6f15a7a36e05e887f2f9e6520f49cd5a`, 0 provider/helper calls. ACCEPTANCE chưa có; AG chạy bước 2 trong gói bàn giao, không chạy lại prepare và chưa resume trước verify/status PASS.

## Generic migration offline — 13/12/2026

Đợt sửa theo [kế hoạch continuation](plan/CM4_CONTINUATION_SIMPLIFICATION.md) thêm CLI `migrate --run`, compatibility theo cặp runtime digest, descriptor checkpoint động, journal locator, chế độ tham chiếu query case terminal và xác minh trong phiên giữ writer lock. Xem [hướng dẫn](CM4_GENERIC_MIGRATION.md) và [nghiệm thu](../reviews/cm4_generic_migration_20261213/REPORT.md) cho phạm vi và kết quả cuối. Không sửa pins hoặc fence run vận hành; Codex không chạy inference/deploy.

Rehearsal copy đầu đã PASS trên event 27: request 9 giữ ID `73d9cf4ccebf23e4dcb1989f1e092eef1e4d26fad905aa14d4939f268f268548`, 8 requests/3 retries/5 actions, 44.299 input/1.897 output tokens; target `migration-offline-event27-20261213` thiếu READY và không được vận hành. Hai agent đã triển khai/review đợt đầu và unit contracts đợt hai, sau đó dừng do provider usage limit; Main tiếp tục nghiệm thu integration, không đổi model thay thế.

Paired rehearsal ở snapshot `ce70b99` cũng PASS cả copy/reference và reopen: target 1.323.412.375 → 15.359.881 bytes, wall time quan sát 2.029,756 → 753,760 giây, 0 provider/helper calls. Write I/O giảm nhưng read I/O và hash calls không giảm; mỗi mode một mẫu, copy chạy trước và có ảnh hưởng OS cache. Main đã kiểm 81 tests + 2 audit negatives; sau đó sửa thêm việc tạo khóa tại query case chưa bắt đầu, 22 tests liên quan + 6 targeted PASS. Bản vá `e83af75` không thay materialize/reader/verification của phép đo. [Đối chiếu độc lập](../reviews/cm4_generic_migration_20261213/PAIRED_VALIDATION.json) PASS: evaluation rows bằng nguồn, gold chấm 2/10 query case terminal, usage/cost trong cùng phạm vi audit giữ nguyên. CLI nêu scope receipts của selected named run; các chi phí lịch sử giữ riêng tiếp tục theo handoff nguồn. Target paired thiếu READY, không chạy inference.

Runtime thật đã tiến xa hơn checkpoint này: raw STATUS kiểm ngày 13/12 ghi `selected10-evidencefix-20261213` BLOCKED tại query case `038947.txt` vì terminal incomplete/response_rejected, ba query case đầu COMPLETE. CLI mới không cấp quyền fresh/resume vượt lỗi đó. Cần điều tra riêng trước bàn giao inference; các mục evidence continuation bên dưới là snapshot lịch sử.

## Reranker diagnostic 016438 đã hoàn tất — 13/12/2026

[Nghiệm thu local](../reviews/cm4_reranker_targeted_acceptance_20261213/REPORT.md) xác nhận evaluation COMPLETE,8distinctcalls/2inspect+6score, giữ3calls kế thừa và chỉ5calls mới,0resubmission. Exact3searchqueries/232passages mỗi model/top10: union gold recall0.6B1/4,4B2/4,8B3/4. 4B đưa `097343.txt` [7]14→2;8B lại26. 8B thêm `026334.txt` [9]16→7 và `073772.txt` [11]23→3, nhưng mất `033345.txt` ở[9] và lấy lại[11]. Có gain thật ở shortlist, chưa chứng minh finalcitationF1 hoặc đủ căn cứ promote production. Tổng116788inputtokens/464pairs,scoretime4B17,591s/8B30,848s;costUSDunknown. Codex0remote calls trong nghiệm thu; không chạy lại handoff nguồn/continuation đã hoàn tất. Các mục bên dưới là snapshot chuẩn bị/lỗi lịch sử.

## Reranker diagnostic 016438: continuation sau lỗi client — 13/12/2026

AG đã chạy hai inspect calls hợp lệ và submit scoring4B đầu `fc-01M9PWZ5XAGJS6XVJQ3Z1618FE`, rồi client thoát do SDK1.5.3 ném built-in TimeoutError. Saved log ghi worker success3,912s, chưa có scoring receipt local tại lần kiểm Codex. Dùng [handoff timeoutfix continuation](../reviews/cm4_reranker_targeted_timeoutfix_20261213/AG_RUN.md) và [report](../reviews/cm4_reranker_targeted_timeoutfix_20261213/REPORT.md): collect cùng saved ID, reuse hai inspectors, chỉ submit5cells chưa admit,0retry. Module/manifest riêng giữ source pins và owner cũ; không chạy lại lệnh run nguồn. Codex kiểm local/chuẩn bị,0remote inference/deploy/collect; chưa có quality4B/8B cho diagnostic này. Runtime campaign case retrieval độc lập với gói diagnostic.

## Diagnostic shortlist 016438 — 13/12/2026

Đối soát local `RESULT.json` và evaluate của `selected10-evidencefix-20261213`, query case `016438.txt`: workflow COMPLETE, prediction rỗng, 58 citation decisions (45 unresolved/13 cites_other), shortlist 52 có 1/4 gold. Cả 4 gold có passages trước rerank trong hợp ba search queries [7]/[9]/[11]; chỉ `033345.txt` vào shortlist và được review theo context [9]. Chuẩn bị [replay 4B/8B độc lập](../reviews/cm4_reranker_targeted_016438_20261213/REPORT.md) và [handoff AG](../reviews/cm4_reranker_targeted_016438_20261213/AG_RUN.md): exact3 inputs/232passages mỗi model, top10 giữ nguyên, reuse baseline0.6B, 2inspect+6score/0retry. Codex chỉ prepare/check local, chưa có quality4B/8B hoặc live deployment PASS. Đây là diagnostic riêng, không chuyển campaign vận hành và không thay worker/runtime đã pin. Trạng thái runtime ở các mục lịch sử bên dưới là snapshot trước lần review này; không dùng để suy run hiện tại chưa đi tiếp.

## Continuation sẵn sàng ngày 13/12/2026 sau request 8

Run hiện hành đã chuẩn bị là `selected10-evidencefix-20261213`, nguồn `selected10-contextfix-v3-20261212`. Query case `016438.txt` giữ 8 requests / 5 actions / 27 events, hai query case đầu COMPLETE. Import, non-admitting prepare request 9 và reopen runtime thật PASS, drift/artifact_errors rỗng, 0 inference mới. Request 9 là `73d9cf4ccebf23e4dcb1989f1e092eef1e4d26fad905aa14d4939f268f268548`. AG dùng [bàn giao evidence continuation](CM4_AG_EVIDENCE_CONTINUATION.md). Nguồn đã fence sang target. Xem [lịch sử lỗi và bản sửa](CM4_CONTEXT_RECOVERY.md). Các hướng dẫn releasefix và resume contextfix trước request 8 bên dưới thuộc lịch sử.

Cập nhật ngày 12/12/2026 từ artifact local. Mục tiêu của trang này là tìm đúng run, điểm dừng và bằng chứng trước khi sửa hoặc vận hành. Đối chiếu lại trạng thái thực tế trước mỗi hành động.

## Workload hiện hành sau bản vá request 74

Commit `638ebda` bổ sung bản vá reason và [bàn giao release continuation](CM4_AG_RELEASE_CONTINUATION.md). Run hiện hành là `cache/cm4-runs/selected10-releasefix-20261212/`, nguồn `selected10-schemafix-20261211`. Lần kiểm local trong đợt đo Pha 1 ngày 12/12 trả RUNNING, drift/artifact_errors rỗng, ledger kế thừa 74 requests/72 actions và chưa có request/action in-flight tại thời điểm đọc. Trạng thái có thể tiếp tục đổi trong khi AG vận hành. Dùng status và runbook mới để kiểm thực tế.

`SCHEMA_REHEARSAL.json` của run mới seal PASS_OFFLINE_READY, request 75 là `5d29c838ff21d69e6414be4daf1bb977f691de2aff25f2555d13445e8f3c4d6b`, 0 provider/Modal calls trong rehearsal.

## Điểm dừng nguồn đã kiểm trước bản vá

- Luồng hiện hành dùng `cm4_local_runtime`, OpenRouter/Chutes, Qdrant local và Modal embedding/reranker helpers. Entry cấu hình là `pipeline_v2/configs/runtime/openrouter-local-full-case-recovery.json`.
- Run cha là `cache/cm4-runs/selected10-fresh-20261211/`. Run con là `cache/cm4-runs/selected10-schemafix-20261211/`, manifest `RUN.json`. Query case ở điểm dừng là `024310.txt`, thư mục `cases/0001-024310/`. Tập 10 query case được ghi trong RUN đã seal.
- Runtime ghi PAUSED lúc `2026-12-12T08:28:20Z` (15 giờ 28 phút 20 giây Việt Nam), lý do `action_contract:schema_rejected`. Request cuối là `5332b56970e1214d95f5de229b37f5ceaccb126eb4d770f87522b437a6c845dc`.
- Status local trả 74 requests, 72 actions, 325.419 input tokens, 6.339 output tokens, 0 retries, 0 unknown receipts, request/action in-flight đều false. Drift và artifact_errors rỗng tại lần kiểm trước bản vá. Sau commit `638ebda`, source run có drift ở grammar_compat.py và schema_recovery.py. Provider latency còn unknown cho 74 requests. Các trường này thuộc query case đang mở, cần đối soát lineage riêng khi báo tổng chi phí.
- `SCHEMA_REHEARSAL.json` ghi PASS_OFFLINE_READY với 0 provider/Modal calls trong lần rehearsal. Mốc 43 requests/42 actions trong bàn giao receipt 171 là trước lần resume đã dẫn tới điểm dừng mới.

## Hành động tiếp theo và tài liệu hiệu lực

AG vận hành và giám sát run releasefix theo [bàn giao sau request 74](CM4_AG_RELEASE_CONTINUATION.md), đối chiếu điều kiện và artifact trước hành động. Điểm dừng schemafix bên trên là nguồn kế thừa. Khi có lỗi mới, chuyển evidence cho Codex theo quy trình giám sát.

- [Bàn giao schema continuation](CM4_AG_SCHEMA_CONTINUATION.md) mô tả giao dịch chuẩn bị, baseline lineage, lệnh status/pause/evaluate và các đường evidence. Gate 43/42 và ordinal 44 thuộc lần resume trước điểm dừng hiện tại.
- [Runbook môi trường](CM4_AG_RUNBOOK.md) dùng để đối chiếu PLAN/PREFLIGHT, provider credentials và Qdrant.
- [Quy trình giám sát AG](CM4_AG_MONITORING.md) quy định đối chiếu canonical need–candidate case, ngưỡng lặp, unknown và xử lý in-flight.
- Ngưỡng của bàn giao trước là guard stop, cycle 3, no-progress 6, tối đa hai lượt kiểm sau ngưỡng. Controller request tối đa 8.500 input/1.024 output tokens. Tổng requests/tokens/cost và helper allowances theo profile là unlimited. Khi có bàn giao mới, đối chiếu lại cấu hình đã seal và ngưỡng của chính workload.
- Codex chuẩn bị code nền và kiểm local; AG chọn query case, chuẩn bị/khóa campaign và chạy theo phân công ngày 14/12 ở đầu trang.

## Kiểm local với output gọn

Lệnh sau đọc status và chọn trường tại máy. Exit code khác 0 của status có thể đi cùng trạng thái PAUSED, cần đọc cả artifact_errors và drift.

```powershell
$run = 'selected10-releasefix-20261212'
$status = ./.venv/Scripts/python.exe -B -m pipeline_v2.run status --run $run | ConvertFrom-Json
$status | Select-Object status, name, drift, artifact_errors, inherited_history | ConvertTo-Json -Depth 6
$status.cases | Select-Object query_id, status, native_usage, request_in_flight, action_in_flight, runtime_status | ConvertTo-Json -Depth 6
```

Trong run con, đối chiếu `STATUS.json`, `SCHEMA_IMPORTED.json`, `SCHEMA_REHEARSAL.json` và sidecar SHA-256. Trong thư mục query case, đọc `work/checkpoints.jsonl`, `work/native/trace.jsonl`, `work/native/session/events.sqlite3`, `work/native/openrouter_requests/` và `work/helper-rpc/`. Trace cho thời điểm stage. Ledger và receipt xác định kết quả action và usage. Khi cần kiểm helper còn in-flight, đối soát helper receipts riêng.

## Lịch sử và tìm code

- [Bàn giao chuyển máy và phục hồi tài sản](../../CODEX_HANDOFF.md).
- [Tiến độ theo mốc](PROGRESS.md), [kế hoạch](plan/README.md) và [thuật ngữ query case/candidate case](CASE_TERMINOLOGY.md).
- Các mốc cloud-only cũ vẫn truy được qua Git history của trang này và các báo cáo được liên kết từ handoff. Khi cần nguyên trang trước chỉnh lý, dùng `git show 5813939:pipeline_v2/docs/CM4_CURRENT.md`.
- Khi lần dependency, mở rộng tìm kiếm sang toàn bộ tracked source. Bao đóng import của train run có 200 file ở checkout đã kiểm, gồm cả `context_manager_v1`, `cm4_citation_probe`, `uncapped_probe` và `compatibility`.
- Cập nhật trang này cùng đợt thay đổi run hoặc bước bàn giao, ghi thời điểm và bằng chứng mới. Runbook và monitoring giữ chi tiết quy trình vận hành.


## Kiểm chứng thay đổi tài liệu ngày 12/12/2026

- Từ README mở trang này và tìm đúng parent/child, query case, bàn giao receipt 171 và blocker mới. Các đường file liên kết đã kiểm tồn tại.
- Bao đóng import train run và RUN source_pins cùng 200 file, có dependency trong context_manager_v1. Tìm kiếm toàn tracked source vẫn truy được các file này.
- Lệnh status đã chạy local và đối chiếu trace/request ID tại điểm PAUSED. Output JSON được lọc tại máy từ 56.714 xuống 1.538 bytes trong phép đo cùng một serializer. Phần rút gọn phục vụ tra trạng thái, cần mở receipt/helper ledger gốc khi đối soát chi phí hay kết luận helper in-flight.
- Trang hiện hành giảm từ 13.288 bytes trước chỉnh lý xuống khoảng 6 KB. Chưa đo token thực hoặc số lượt đọc của một phiên Codex/AG mới. Kết quả này đủ để dùng hướng dẫn và CLI có sẵn cho đợt đầu. AST, skill và công cụ tra receipt sẽ xét khi có tác vụ cụ thể còn phải dò thủ công.


## Công cụ điều hướng Pha 2

[Đo hiệu quả và nghiệm thu](CM4_CONTEXT_MEASUREMENT.md) ghi baseline, giới hạn phép đo và kết quả local. Dùng AST trên checkout hiện tại để tìm symbol và đọc source gồm decorator.

```powershell
./.venv/Scripts/python.exe -B tools/cm4_symbols.py pipeline_v2/experiments/context_manager_v2/engine.py
./.venv/Scripts/python.exe -B tools/cm4_symbols.py pipeline_v2/experiments/context_manager_v2/engine.py --symbol Engine.reply
```
