# Q2.3b — Compact Case Profile Integration

**17/12/2026 · Tích hợp nền đã kiểm offline, mặc định OFF.** Nhánh `codex/review-quality`, base `c8ee13725e8323381e3830f68d7b6c4e5db3caa1`; hướng dẫn main `8c1658e`, không merge main/nhánh khác. [Authorization](AUTHORIZATION.json), [cấu hình và lệnh local](CONFIG_EXAMPLES.md), [ánh xạ contract host/model](HOST_MODEL_MAPPING.csv).

Đã kiểm luồng **Engine.prepare → baseline final fitting → projection có chọn lọc → final freeze/verify → serialized provider body** bằng nguồn tổng hợp, fixed mock search và tokenizer local thật. Không inference, retrieval mới, deploy, prepare campaign thật, sửa pins/frozen spec lịch sử hoặc resume run thật. M2c.2 giữ tắt mặc định. **Dừng sau Q2.3b.**

## Kết quả nghiệm thu

| Gate | Bằng chứng | Kết quả |
|---|---|---|
| OFF tương đương base | [OFF_DIFFERENTIAL.json](OFF_DIFFERENTIAL.json), base engine/model_view/prompt_profiles lấy trực tiếp Git trong process cách ly | 6 tình huống × BASE/DEFAULT/OFF: provider bytes, payload, schema, spec, request ID, routing, aliases, evidence, coverage giống nhau; 0 lần dựng profile |
| Chọn trường theo need | [FIELD_SELECTION.csv](FIELD_SELECTION.csv) | Cùng candidate case/hash, need citation/date/judges/no-signal chọn khác nhau; CORE không gửi judges |
| Bảo toàn evidence | [EVIDENCE_PRESERVATION.csv](EVIDENCE_PRESERVATION.csv) | 36/36 tình huống giữ baseline payload sau bỏ hint; schema/menu/aliases/evidence/coverage không đổi, prepare không ghi receipt/admission |
| Không rò metadata | [LEAKAGE_TESTS.json](LEAKAGE_TESTS.json) | 12 poison cases, kiểm key và value lồng trên full provider surfaces; 0 leak; source literal control giữ nguyên |
| M2b.1 | [SHARED_TEXT_TESTS.json](SHARED_TEXT_TESTS.json) | Cả 2 mode ON có 2 shared blocks thật; expansion/evidence/aliases/byte offsets chính xác, không expand rồi gửi lặp |
| Pending/release/recovery | [RECOVERY_TESTS.json](RECOVERY_TESTS.json) | ON vẫn không có conclude lúc pending; release tường minh được xác minh, không tạo verdict. 6 repair feedback frames giữ instructions/evidence |
| Admission/retry/restore | [TEST_RESULTS.json](TEST_RESULTS.json) | Local admission đúng một lần; cùng frozen body serialize lại giống nhau; policy khác không restore cùng ledger |
| Stale version | Test refinement được cấp quyền sửa | Profile/ref v3 hợp lệ; ref thực sự tạo theo v1/v2 khác ref v3 và đều bị từ chối |

OFF equivalence là tương đương request/provider/protocol trên các fixture đã đo. Code-binding host thay đổi khi triển khai code mới, kể cả file projection mới; **không** khẳng định checksum manifest/config của run cũ vẫn tương thích. Không sửa pins để vượt guard. Base modules được load từ đúng commit trong process riêng, dùng vị trí checkout cho dependency/asset resolution; không sửa file base hoặc frozen records.

## Thiết kế và phạm vi production

Implementer chỉ sửa bốn file trong `experiments/context_manager_v2`, tester sở hữu test riêng; Main kiểm kiến trúc, diff và artifacts:

| File | Lý do thay đổi |
|---|---|
| `case_profile_projection.py` mới | Policy versioned, allowlist DTO mới, eligibility khác selection, whole-field exclusion, source/ref validation, request/revision binding, dedup theo actual visible full line, fallback có enum |
| `engine.py` | Keyword opt-in và config binding; hook sau baseline fit, trước body/manifest/admission; code binding gồm module mới |
| `model_view.py` | Helper single-line có giới hạn; không dump host profile hoặc phát ref mới |
| `prompt_profiles.py` | Guidance ngắn, observation không thay evidence/identity/conclude; không đổi registry hoặc đường mặc định |

Không sửa `input_compaction.py`, extractor v3/rules, source index/store, Survey, retrieval, fit algorithm, admission, receipt, gate, verifier, provider transport hoặc cache production. [Delivery audit](DELIVERY_AUDIT.json) kiểm scope, protected modules, Q2.3a và hash benchmark. Test cũ chỉ đổi đúng `test_version_bump_makes_pre_refinement_profile_and_ref_stale`; kiểm AST phần còn lại không đổi.

Mode thiếu key/None/OFF cùng bỏ hook, không dựng profile và không thêm key vào config. ON ghi `cm23.compact_case_profile` với version `cm4-compact-case-profile-v1`; guard config/code hiện hành kiểm restoration. Chưa mở rộng campaign CLI; đây là API nền Engine để caller được ủy quyền dùng sau. Không đổi mode bằng tay trên run đã pin.

CORE chỉ cho neutral citation **explicit** và decision date **explicit/inferred**. Inferred giữ lời cảnh báo decision versus hearing uncertain. CORE_WITH_JUDGES thêm judges **explicit**, không khẳng định panel đầy đủ, không dùng tên thiếu/khác để loại án. Case name, court, reporter citations, decision year và P1 giữ ở host. Trường bị che, thiếu căn cứ hoặc conflict bị loại nguyên trường; không chọn một phía conflict để làm chắc chắn hơn.

Selector dùng lexical cues có giới hạn trong need hiện hành, không dùng gold, verdict hoặc so giá trị profile để ưu tiên match. Không có tín hiệu thì bỏ. Facts đối nghịch vẫn được giữ nếu eligible/needed; khác biệt giá trị không tạo quyết định. Chỉ dùng query case và candidate case hiện hành với nguồn host đã được phép. Không đọc corpus hay án khác. Chưa triển khai Citation Target Q3.

Host kiểm ID/role/hash/source version/bytes/ref trước và sau fit. Snapshot còn gắn request ID, runtime prefix, context revision/mode, current need/query/candidate/hits và policy. Source version nội bộ tách riêng với index version. Field explicit chỉ dedup khi **full original source line** đã visible theo `action_contract.visible_refs` + canonical rows + aliases; bare value hoặc text của án khác không đủ. Inferred date không bị bỏ chỉ vì raw date đã hiện mà chưa có uncertainty.

Baseline fit là chuẩn: hook chỉ thêm `case_profile_hint` một dòng vào phần trống, tính cả guidance bằng tokenizer hiện hành. Bỏ hint phải khôi phục chính xác baseline payload. Frozen instructions, policy/profile/version, schema, output cap, tokenizer/transport bindings phải giữ invariant; dùng verifier hiện hành và kiểm count/context cap. Không gọi fit lại với byte window nhỏ hơn để nhường chỗ cho profile. Lỗi baseline vẫn propagate; lỗi projection/cap/binding chỉ bỏ profile. Không serialize exception strings. Không ghi delivery lúc prepare; không thêm ref, receipt, coverage, Source Gate, relation hoặc quyền conclude.

## Token và field selection

[PAYLOAD_DIFF.csv](PAYLOAD_DIFF.csv): **12 fixture scenarios × 3 modes = 36 request counterfactuals**, không phải 36 provider requests. **11** có profile; **25** không có profile. Tổng input delta local trên 36 logical cases **+676 tokens**, không phải savings. OFF **12/12 delta 0**. 13 lần bỏ profile ở 24 ON cases được ghi theo reason, không coi là tiết kiệm nhờ thiếu evidence.

| Scenario | CORE delta tokens | CORE_WITH_JUDGES delta tokens | Ghi chú |
|---|---:|---:|---|
| all_fields | +70 | +79 | Query case: neutral/date; thêm judges ở mode riêng. Candidate facts đã visible nên không gửi lặp |
| citation_only | +53 | +53 | Neutral citation explicit |
| date_only | +54 | +54 | Date explicit |
| judges_only | 0 | +46 | CORE no_signal sau lọc mode |
| no_signal | 0 | 0 | Không đoán field cần dùng |
| inferred_date | +59 | +59 | Giữ uncertainty |
| suppressed / conflicting / already_visible | 0 | 0 | Loại toàn field hoặc dedup đầy đủ |
| tight_budget | +70 | +79 | Baseline được tính lại dưới cùng cap; vẫn còn đủ chỗ sau fit |
| profile_budget_reservation_mock | 0 | 0 | SIMULATED reservation, tokenizer thật; profile bị bỏ trước |
| model_context_boundary_mock | 0 | 0 | Đặt context cap fixture đúng input baseline + output; profile bị bỏ |

[FALLBACK.csv](FALLBACK.csv): CORE gồm included5, no_signal2, empty3, budget2; CORE_WITH_JUDGES gồm included6, no_signal1, empty3, budget2. Không có fallback lỗi bất ngờ trong 36 case cuối. Các failure enums `binding`, `preservation`, `projection_unavailable` còn được thử riêng trong tests/leakage. Render examples ở [RENDER_EXAMPLES.json](RENDER_EXAMPLES.json); không có model readability/quality score.

Input token count là local pinned Qwen estimate trên prompt thực, bao gồm instructions, source context, aliases và tool descriptions/parameter schemas trong rendered payload. External response-format schema nằm ngoài prompt counter hiện hành. CSV đồng thời đo lexical token count của **toàn bộ JSON provider body**, gồm external schema và envelope, để không bỏ bề mặt này khỏi audit; con số đó **không** phải provider billing usage hoặc chat-template input estimate. External schema hash giữ nguyên giữa baseline/ON; cách provider tính grammar tokens vẫn UNKNOWN, không cộng chồng các counter để giả lập billing. 36 frozen bodies đều serialize lại hai lần giống nhau ở mock; đây là retry simulation, không phải retry inference.

## CPU, wall và RAM

[PERFORMANCE.csv](PERFORMANCE.csv): 144 cells (36 × 4 operations), mỗi cell 5 timing samples + warmup + memory pass riêng. CPU Windows coarse, p50 bằng 0 ở helper không nghĩa là miễn phí. Timing không bật tracemalloc. Bảng dưới chỉ là fixture `all_fields`, không phải thống kê corpus hay SLA:

| Mode | Engine.prepare wall p50/p95 ms | Prepare→freeze→provider serialization wall p50/p95 ms | Prepare Python peak KiB |
|---|---:|---:|---:|
| OFF | 35.259 / 35.528 | 39.915 / 40.445 | 526.1 |
| CORE | 85.506 / 147.861 | 91.106 / 92.067 | 937.0 |
| CORE_WITH_JUDGES | 84.028 / 84.710 | 90.343 / 164.328 | 936.7 |

Query-profile helper fresh build+projection p50 ở cùng fixture: CORE **1.209ms**, CORE_WITH_JUDGES **1.214ms**; reuse validated host projection **0.111 / 0.134ms**. Đây là microbench helper, **Engine chưa cache/reuse host profile**: ON xây nguồn hiện hành mỗi preparation có need; không có cache xuyên run. Engine measurement bao gồm cả query case và candidate case, source checks và final freeze/verify; helper benchmark chỉ dùng query profile nhỏ, không đại diện chi phí toàn request.

Ma trận dài khởi tạo nhiều tokenizer/transport; process lifetime peak tới **745.39 MiB** không được dùng làm RAM riêng của mode/call. [MEMORY_ISOLATED.json](MEMORY_ISOLATED.json) đo thêm **process mới, một Engine và một tokenizer mỗi mode**: peak working set OFF/CORE/CORE_WITH_JUDGES khoảng **239.40 / 240.04 / 239.32 MiB**. Prepare Python peak trong lượt cách ly **541.150 / 964.920 / 964.625 bytes**. Native peak chịu ảnh hưởng load tokenizer/allocator; không tuyên bố cải thiện RAM. Cả CPU, token và Python allocation đều có overhead khi ON. Thứ tự cố định, số mẫu nhỏ và nhiễu OS/cache chưa kiểm soát; không suy latency live hoặc savings.

## Kiểm thử độc lập và lỗi đã xử lý

Tester kiểm code cuối, **192 test: 188 PASS, 4 SKIP**, không failure/error; module Q2.3b **19/19 PASS**. [TEST_RESULTS.json](TEST_RESULTS.json) giữ exact command/hashes và bốn skip cần nguồn corpus pilot chưa có trong worktree. Bao gồm Q2.2c, profile/refinement/index, routing/lifecycle, Engine/passage review, prompt/model view và Q2.3a. Không sao chép corpus vào worktree chỉ để bỏ skip.

Test stale version không chỉ đổi literal v2→v3: dựng ref bằng version v1/v2, chứng minh khác current ref, gắn vào stale profile; cả stale profile+ref và old ref trên current v3 đều bị từ chối. Giữ positive validate/resolve v3. Không đổi extractor hoặc nới validator.

Các phát hiện phát triển được giữ ở [INITIAL_FINDINGS.json](INITIAL_FINDINGS.json): frozen instructions mutation đã từng được chấp nhận; generic “cited” từng chọn thêm neutral cho judge-only need; context-cap accessor của OpenRouter cần dùng `_context_tokens`. Đã sửa trong phạm vi consumer, không sửa verifier. Fixture một-candidate từng gọi navigation tool không được offer; benchmark tight-cap từng so với baseline cap cũ. Đây là lỗi fixture/control đã sửa, không dùng lần đo đó làm kết quả cuối. [Draft measurements](draft_measurements/BENCHMARK_META.json) giữ lượt 33 cells phát triển; final benchmark ràng buộc SHA và từ chối nếu production đổi giữa lúc chạy. Không có provider request ở lượt lỗi hoặc retry; CPU/wall của một số lần lỗi fixture ban đầu không được giữ, ghi NOT_RETAINED thay vì tính là tiết kiệm.

## Giới hạn và bàn giao

- **MEASURED/SIMULATED:** Token/CPU/RAM/mock provider body; lựa chọn field và preservation trên nguồn tổng hợp. Pending/release có scripted action thật trong Engine local; tool/batch/generation repair là feedback frames mô phỏng qua renderer thật. Không resume/migrate campaign thật, không kiểm mọi tổ hợp continuation/recovery vận hành.
- **UNKNOWN:** Lợi ích precision/F1/recall Review, utility từ model và cost/latency live. Hai bộ 120 án Q2.2c không được chấm lại vì extractor giữ nguyên. **704 attempts lịch sử vẫn UNKNOWN ở transport_fingerprint**; không có bằng chứng mới để đổi trạng thái và không sửa frozen spec/pins.
- Selector lexical tiếng Anh còn bảo thủ; trường hợp không có cue hoặc không đủ visibility proof được bỏ. Chưa có Citation Target Q3, caching production hoặc CLI campaign opt-in. Cần nhiệm vụ riêng để đánh giá chất lượng/operational integration; không tự bật CORE làm mặc định.
- Các ràng buộc nhãn case_name/HN-027 Q2.2c giữ nguyên trong báo cáo cũ; các field đó không được mở vào profile. Existing evidence metadata/offset contract M2b.1 được giữ; “không metadata kỹ thuật” ở đây là không thêm chúng qua dòng profile, không xóa byte/provenance contract cũ để vượt scan.

Lệnh kiểm và ví dụ kwargs nằm trong CONFIG_EXAMPLES.md. Audit bổ sung có CLI `leakage_audit.py`, `shared_text_audit.py`, `recovery_audit.py`, `memory_benchmark.py`, đều nhận `--main-root E:/Git/coliee-case-retrieval`; `delivery_audit.py` kiểm scope/hash sau cùng. Không cần API key, không đọc `.env`, remote/session đều chặn. **Provider/helper requests0, inference input/output tokens0/0, campaign prepares0.** Workspace credit từng làm gián đoạn tool/agent; đã resume checkpoint, không thay model âm thầm hoặc bỏ kiểm độc lập. Dừng sau Q2.3b.
