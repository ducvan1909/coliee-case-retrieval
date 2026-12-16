# CM4 — điểm vào hiện hành

**Retrieval Quality R2.2 · LOCAL ACCEPTED / OFFLINE ONLY · 16/12/2026, 21:48 giờ Việt Nam.** R2.1 đã nghiệm thu và push riêng `8be3ccc`; sau gate mới bổ sung API `select_offline_shortlist(..., policy='b0')`, B4a + P1 chỉ bật tường minh bằng `policy='b4a_p1'`. [Báo cáo R2.2](../reviews/cm4_quality_r2/R22_REPORT.md) và [R2.1](../reviews/cm4_quality_r2/R21_REPORT.md): tester final **49/49 PASS**, replay **86/86** khớp AG và B0 raw events, **375/160/87** cặp, **410/166/99** hits, tối đa 10/search query. Giữ toàn hit B0 của paths còn lại; `064454.txt` mất một path mỗi cohort nhưng union vẫn giữ, `092108.txt` giữ mọi path/hit. Gold union **7/12**, **4/6**, partial **3/7** không đổi; chưa biết TP/F1 hoặc bytes sau fit. Phân bổ **2529 requests/2533 attempts** lịch sử theo cặp và navigation, giữ 4 retry thiếu usage là UNKNOWN, không claim tiết kiệm live. B0/runtime/DualSearch/model_view/prompt/schema/persistence/caps không đổi; không B4d/R3, inference, retrieval mới, deploy hoặc campaign/pins. Giới hạn source attestation, reconstructed preparation, archive/cache bridge ghi rõ tại report. **Dừng sau R2.2.** Các mục dưới là checkpoint lịch sử, không phải authorization vận hành.

**Retrieval Quality R2.1 · LOCAL ACCEPTED · 16/12/2026, 21:42 giờ Việt Nam.** Tiếp tục `codex/retrieval-quality` từ `b7d58c0`, hướng dẫn main `9604695`. [Báo cáo R2.1](../reviews/cm4_quality_r2/R21_REPORT.md): P1 host-only giữ mọi hit B0 của candidate case được giữ, original ranks và toàn provenance; scope/fingerprint xác nhận input cùng search query, không thêm metadata vào model. B0 function/contract giữ nguyên byte; DualSearch/payload/CLI/campaign không đổi. Tester final **44/44 PASS**; replay B0/all-kept P1 **86/86** khớp observation/thứ tự/fingerprint trong phạm vi tái dựng, Production/E1/partial **473/203/124** cặp. P1 trên AG subset đã khóa giữ **410/166/99** hits. Giới hạn raw source/original preparation, asset archive/cache bridge và chi phí local ghi tại report. Commit checkpoint riêng trước R2.2; chỉ sau nghiệm thu này mới mở B4a + P1 offline. Không inference/retrieval/deploy hoặc thay pins/run thật.

**Retrieval Quality R1 · LOCAL ACCEPTED · 16/12/2026, 19:47 giờ Việt Nam.** Nhánh độc lập `codex/retrieval-quality` từ đúng `f9c1ce48657b69310db10ee5475dcdac61e7fac2`, theo tài liệu giao việc tại main `fb9ce12`; không lấy code Review Quality hoặc merge main. [Báo cáo và lệnh tái hiện](../reviews/cm4_quality_r1/REPORT.md): tách baseline thành policy thuần, đầu ra candidate case và evidence hit refs riêng; giữ Top 10 passage trước dedup, pool 50, ties, validation và ToolResult. Replay reconstructed finish đối chiếu raw events **86/86 search query khớp toàn observation và thứ tự candidate case**, Production **473**, E1 **203**, `006926` partial trong scope audit **124** cặp; không sai khác. Prototype AG lọc score sai còn runtime từ chối: giữ runtime. Thiếu original preparation/query/documents và pre-score order, không tuyên bố tái lập toàn bộ retrieval/production. Fixture/regression **36/36 PASS**; 2 kiểm closure PASS, 1 archive ERROR thiếu asset và cache bridge skip được ghi rõ tại report. Module mới thuộc source closure tự động; không sửa pins/run/campaign, không inference/retrieval/deploy. Kết quả là kiểm offline, không phải trạng thái vận hành; **dừng sau R1**, chưa adaptive/B4a/B4d, chưa mở R2. Các mục dưới là lịch sử kế thừa base.

**M2c.2 · Nền codec kiểm offline, mặc định OFF · 16/12/2026, 10:35 giờ Việt Nam.** Nhánh `codex/review-efficiency-m2c2` từ đúng `6d65d1b`, theo giao việc mới. [Báo cáo, phép đo và lệnh tái hiện](../reviews/cm4_review_efficiency_m2c2/REPORT.md): descriptor object/array khôi phục chính xác; schema cưỡng chế OpenRouter/Modal/host, refs/enum/semantic/source evidence giữ nguyên. Constructor `review_schema_compaction=False`; chỉ bật trong fixture/API opt-in nghiêm ngặt, chưa có CLI/config vận hành. Default giữ fingerprint/payload/spec và số freeze/count của nền. Replay thử bật **704 attempts: 3.091.734 → 3.091.667 tokens local (−67; chỉ11/605 lượt chọn)**, 594 lượt không lợi giữ cũ; chi phí count tăng, chưa đủ căn cứ bật tự động. Mặc định tiết kiệm M2c.2 = 0 và không thử projection. Main **12/12 PASS**, reviewer bộ cuối **173 tests, 3 lỗi fixture cũ, 6 skip**, không lỗi mới. Helper mới được code binding/operational closure bảo vệ; không sửa pins/run cũ, không campaign/inference/deploy. Agents đã resume checkpoint sau giới hạn usage và kiểm bản cuối. **Dừng M2c.2 foundation, chưa promote; chưa mở M2c.3/M3.** M2b.2 vẫn BLOCKED_PROVENANCE; các mục dưới giữ lịch sử nghiệm thu.

**M2c.1 · LOCAL ACCEPTED, thiếu asset lịch sử giữ riêng · 16/12/2026, 09:55 giờ Việt Nam.** Nhánh `codex/review-efficiency-m2c1` từ đúng `ac2bca2`, theo giao việc mới. [Nghiệm thu, replay và lệnh tái hiện](../reviews/cm4_review_efficiency_m2c1/REPORT.md): chỉ xóa câu controller lặp chính xác trong hai template citation_v2 review, guidance trùng toàn trường với instructions/tool description còn giữ, và label RETRIEVAL PHASE trùng phase rõ ràng. Giữ semantic/source cues, coverage/pending, schema/refs/menu và writer snapshot; M2b.2 vẫn BLOCKED_PROVENANCE. Module mới **6/6 PASS**; hồi quy **152 tests, 3 lỗi fixture cũ, 6 skip**, targeted cuối 16 PASS; supplemental alias test thiếu qwen36 đã tái hiện trên base. Replay **704 attempts: 3.101.238 → 3.091.734 token local (−9.504; −0,306%)**, 605 lượt thay đổi, M2b.1 vẫn 231 lượt gộp; không chứng minh tiết kiệm/quality live. Fits/tokenize/admission giữ nguyên trên fixture, 0 deepcopy payload lịch sử; fingerprint/registry version cập nhật, không chỉnh pins/run cũ. Codex không campaign/inference/deploy; AG giữ vận hành. **Dừng sau M2c.1**, chưa mở M2c.2/M2c.3/M3.

**M2b.2 · BLOCKED_PROVENANCE · 16/12/2026, 09:40 giờ Việt Nam.** Người dùng giao M2b.2; nhánh `codex/review-efficiency-m2b2` kế thừa đúng M2b.1 `def38da`. [Audit, blocker và lệnh tái hiện](../reviews/cm4_review_efficiency_m2b2/REPORT.md): 704 attempts/406 review, 21 writer snapshots/324 rows; producer đóng băng toàn bộ writer-visible rows cho từng need, không có dependency closure chứng minh row thuộc riêng need khác. Anchor/support/source-unit ID hoặc label không đủ làm bằng chứng loại context. **Chưa triển khai runtime pruning; loại 0 writer rows, tiết kiệm M2b.2 = 0.** Chỉ thêm audit chỉ đọc và 4 tests giữ nguyên context; Main/reviewer 4/4 PASS, hồi quy 132 tests còn 3 lỗi fixture cũ/6 skip, không lỗi mới. Writer snapshots, pending/delivery/commit và code production giữ nguyên; không campaign/inference/deploy. Muốn triển khai tiếp cần thiết kế producer và validation quan hệ nguồn đủ bằng chứng; không tự chuyển sang heuristic M2b.3 hoặc M2c. **Dừng tại blocker M2b.2**; các mục dưới là nghiệm thu/trạng thái kế thừa.

**M2b.1 · LOCAL ACCEPTED, lỗi fixture lịch sử giữ riêng · 15/12/2026, 19:30 giờ Việt Nam.** Nhánh cách ly `codex/review-efficiency-m2b1` từ đúng M2a `e6a5a15`; chỉ gộp nguyên văn candidate case trùng trong cùng review request, giữ từng ref/span/role/attribution và kiểm lại từ payload cuối tại prepare/commit. Fit dạng cũ trước; chỉ chọn gộp khi token giảm và khôi phục đúng payload cũ, không mở rộng cửa sổ/menu. [Nghiệm thu và lệnh tái hiện](../reviews/cm4_review_efficiency_m2b1/REPORT.md): module mới **9/9 PASS**, hồi quy **123 tests, 3 lỗi fixture cũ, 5 skip**, không lỗi mới; replay64 giữ **44 + 3 đủ / 17 thiếu**. Replay704 attempts **3.124.668 → 3.101.238 token local (−0,75%)**, 231 lượt chọn gộp/80 lượt không có lợi giữ dạng cũ; không phải tiết kiệm live. Actual prepare fixture giữ fits1/2, tokenize có overlap2→4, admission một lần,0 deepcopy payload lịch sử; chi phí CPU tăng được báo riêng. Codex không chuẩn bị campaign, inference/deploy hay đổi pins. AG giữ toàn bộ vận hành. **Dừng sau M2b.1**; các mục bên dưới là nghiệm thu/trạng thái kế thừa.

**M2a · LOCAL ACCEPTED, thiếu fixture regression lịch sử · 15/12/2026, 17:59 giờ Việt Nam.** Tiếp tục nhánh `codex/review-efficiency-m2a` từ checkpoint `9010e29`, base M1 `53761fc`, theo authorization mới mở tối thiểu `Engine.prepare`. [Báo cáo, 64 historical scopes và CPU](../reviews/cm4_review_efficiency_m2a/REPORT.md): bounded final-fit projection tối đa 2 fit mỗi payload window; proof gắn request/revision/pair/manifest/receipt; admission chỉ ghi delivery refs còn trong final wire. Lifecycle **27/27 PASS**; cả 7 module **114 tests, 3 lỗi thiếu historical case.json đã tái hiện trên M1, 5 skip**, không regression mới. Coverage replay giữ **44 current + 3 union đủ, 17 thiếu vẫn bị chặn**; không coi 47 là request đã tiết kiệm. Fixture 535 history entries: 0 deepcopy payload lịch sử, admission budget checks giữ 2; chi phí fit/tokenize/CPU bổ sung ghi riêng. Không inference/deploy hoặc thay campaign/pins; legacy manifests giữ tương thích, chưa có nghiệm thu live. **Dừng sau M2a**, chưa mở M2b/M2c/M3.

**Review efficiency M1 · LOCAL PASS · 15/12/2026, 12:52 ICT.** Isolated branch `codex/review-efficiency-m1` from compact-survey `34dd508`: generation-valid detached request budget counters, unchanged payload and budget policy. [Report and reproducible measurements](../reviews/cm4_review_efficiency_m1/REPORT.md): 32 related tests PASS, independent test rerun and 10,000 frozen-base differential cases PASS; 0 provider/helper calls. Synthetic boundary benchmark (3 repeats per size/temperature) removes full historical payload copies; this does not establish live Engine latency or quality. No campaign/pins/operational state changed. M2/M3 are not implemented; AG keeps operational ownership.


**E1-Compact · TRIỂN KHAI RIÊNG / KIỂM OFFLINE · 14/12/2026.** Nhánh `compact-survey`, worktree `C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval`, base `856a4147e1eed6cb080213b371e444f38f4e2a28`. E1 chỉ bật qua cấu hình thử nghiệm, kế thừa pipeline hiện có. Người dùng đã cho phép mở tối thiểu `cm4_local_runtime/plan.py` để seal/kiểm tùy chọn E1. Xem [nghiệm thu](../reviews/compact_survey/REPORT.md), [replay](../reviews/compact_survey/REPLAY.json) và [bàn giao AG](../reviews/compact_survey/AG_RUN.md).

Replay qua Engine/ledger kế thừa với transport giả và policy context production: H5 giữ 51/51 needs, 006926 survey SQLite giữ riêng 19/19; readiness 6/6, 0 byte chưa đánh giá. Hợp khoảng negative và từng need (nguồn/refs, evidence spans, attribution, reason, search query) khớp replay đối chứng; revision gốc và revision mới lưu riêng. Tổng 18 requests, 44.611 input/6.552 output tokens local. Lượt lỗi đầu giữ tại `REPLAY_INITIAL_FAILURES.json`. Chưa đo latency/cost provider hay chất lượng live COLIEE; Codex 0 provider/0 helper calls, chưa tạo run thật.

**Chưa cấp lệnh inference.** Worktree thiếu corpus/M2/M3/tokenizer/helper bindings để preflight độc lập. Không chạy campaign đối chứng hoặc resume checkpoint cũ bằng code E1. Các mục vận hành bên dưới là trạng thái/lịch sử đối chứng kế thừa từ base, không phải campaign E1. [Kế hoạch](plan/CM4_E1_CODEX.md) và [monitoring AG](CM4_AG_MONITORING.md) vẫn ràng buộc phạm vi.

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
- Codex chuẩn bị code và kiểm local. Người dùng hoặc AG chạy inference/deploy theo bàn giao.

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
