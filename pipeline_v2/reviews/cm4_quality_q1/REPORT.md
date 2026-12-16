# Q1 — Review Prompt Routing và Evidence Access

**LOCAL ACCEPTED WITH ASSET LIMITS · 16/12/2026, 15:20 ICT.** Nhánh `codex/review-quality`, worktree `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval`, tạo trực tiếp từ base bắt buộc `f9c1ce48657b69310db10ee5475dcdac61e7fac2` (`codex/review-efficiency-m2c2`). Đọc kế hoạch mục 4 tại checkout tài liệu `E:/Git/coliee-case-retrieval`, commit `cff6087`, cùng AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md. Không merge main. Dừng sau Q1.

## Kết luận và phạm vi sửa

Tái hiện được lỗi chọn hướng dẫn trên runtime sau M2a: actual `Engine.prepare(admit=False)` → `_fit_review_evidence_payload` → `InputPolicy.prepare`, khi assessment còn pending bytes và menu không có hai action finalize, chọn `full` dù đang dùng `phase_instructions_v1`. Tên full tự nó không phải lỗi; lỗi ở đây được chứng minh bằng cùng trạng thái, policy phase và instructions cuối. Pending gate đúng và được giữ nguyên.

Chỉ production file `prompt_profiles.py` đổi: thêm template `candidate_evidence` cho citation_v2 và selector assessment + requested_evidence + release + tập tool đã biết. Template giữ nguyên quy tắc citation_v2, bỏ đúng câu bắt trả schema conclusion, thêm hướng dẫn đọc/release/return có điều kiện theo menu. Không đổi target, attribution, tiêu chí unresolved/cites_other/cites_B, source provenance, ref roles hoặc quyền conclude. Không áp candidate_review nguyên khối cho menu đang thiếu conclusion.

Registry citation_v2 có hậu tố mới `pending-review-routing-v1`; fingerprint/pin mới là bắt buộc cho runtime mới. Frozen registry cũ bị từ chối, frozen request đã admit vẫn giữ instructions/spec bất biến theo transport hiện hành. `full` do người vận hành chọn, legacy/citation_v1, unknown/custom contract, survey, navigation, identity và recovery giữ đường tương thích. Recovery supplement hiện hành được nối vào profile mới. M2c.2 vẫn `review_schema_compaction=False`; không sửa config hay model/chunk/reranker.

Không sửa `engine.py`, `action_contract.py`, `passage_review.py`, `citation_navigation.py`, `model_view.py` hoặc transport. Không prepare campaign thật, thay pins, migrate/resume, inference, deploy hay sửa artifact của AG. Các action/receipt tạo khi test chỉ thuộc fixture trong thư mục tạm.

## Dữ liệu lịch sử và cách đối chiếu

[ROUTING.csv](ROUTING.csv) gồm **1.318 physical attempts**, đọc `attempt.json` và frozen manifest gốc. Mỗi dòng giữ run/query case/candidate case, request ID, attempt, provider call ID khi có, mode, policy fingerprint, tập tool, profile thực, SHA-256 instructions cuối, pending keys, visible refs và đường nguồn. Instructions trong HTTP body phải bằng nguyên văn frozen spec trước khi ghi dòng. HTTP errors/retries được giữ; không nhân request ID lặp thành mẫu độc lập. Hash dùng UTF-8 của instructions; không hash tên profile để suy nội dung.

| Cohort | Logical requests | Physical attempts | Logical Review (assessment + identity) | Physical assessment | Full pending | Release actions |
|---|---:|---:|---:|---:|---:|---:|
| E1 query case 053591.txt | 535 | 538 | 321 | 320 | 57 | 57 |
| E1 query case 024310.txt | 166 | 166 | 83 | 81 | 7 | 7 |
| Production query case 053591.txt | 427 | 428 | 210 | 205 | 28 | 28 |
| Production query case 024310.txt | 186 | 186 | 118 | 117 | 20 | 18 |

**Đối chiếu 57/321:** 318 assessment logical + 3 identity-only = 321 logical Review. 320 physical assessment gồm 2 retry; retry thứ ba ở mode khác. Vì thế không gọi 321 là số lượt assessment thuần. 57 full được xác nhận. **64 release E1 = 57 + 7**, đúng bảng 64 scopes M2a. Con số 177 trong audit Production 053591 là physical assessment có profile candidate_review; có thêm 28 full, nên không dùng 177 làm mẫu số mọi assessment. Không sửa báo cáo lịch sử.

Phân bố đầy đủ ở [HISTORICAL_SUMMARY.json](HISTORICAL_SUMMARY.json): normal/pending, survey/permit, candidate list và identity riêng. Không thấy feedback repair trong các attempt này; các nhánh recovery được kiểm bằng fixture. Có 4 physical retry và 4 HTTP lỗi (E1: 502, 503, 502; Production: 502); 4 attempts không có usage, không gán bằng 0. Tổng usage biết được 5.580.157 input / 111.636 output tokens; latency từng attempt ở CSV, tổng HTTP elapsed theo cohort trong JSON. Không cộng tổng HTTP elapsed thành wall time run. Phí USD/Modal và usage phía provider ở 4 attempts lỗi chưa biết, không suy chi phí từ số token này.

Tất cả assessment trong mỗi cohort dùng cùng policy fingerprint `5a3803b53633c2c66858be920535ad23cb812337cbd05229ea94b200c2d901fe`, có cả phase review và full pending. Điều này cùng menu/instructions hỗ trợ giải thích fallback do routing, khác với một run được cấu hình full toàn bộ. Cột fallback_reason trong CSV ghi điều kiện quan sát, không tự coi mỗi full là bug. Lịch sử này trước M2a; không chuyển 112 full pending lịch sử thành 112 lỗi còn tồn tại trên base.

Chạy router mới trên **historical wire giữ nguyên** đổi 112 rows sang candidate_evidence; 1.206 rows khác không đổi routing. Đây không phải replay toàn Engine sau M2a. Đo instruction-only bằng tokenizer Qwen local đã kiểm SHA-256: 84 rows −150 tokens, 28 rows −243 tokens; tổng −19.404 instruction tokens giả định trên các wire đó. Chưa gồm chat template/payload/schema/recovery và không phải input/cost tiết kiệm live.

## Sau M2a: coverage và lifecycle

M2a fit menu thận trọng trước, đối chiếu literal bytes còn trong final wire, rồi thử menu mở rộng một lần; nếu mất grant hoặc vượt cap, giữ menu an toàn đã fit. Q1 không thay thuật toán đó. Base vẫn tái hiện routing full ở nhánh safe; khi current wire đủ evidence, M2a đã có thể mở finalize và chọn candidate_review, không cần release giả.

Test historical coverage đã chạy lại đủ **64 scopes: 44 current + 3 union đủ; 17 thiếu vẫn bị chặn**. Dữ liệu nguồn/manifest lịch sử giữ nguyên. Test này dùng coverage/menu fixture có kiểm wire gốc, không replay quyết định ngữ nghĩa của model. 47 coverage opportunities không phải 47 request đã bỏ được.

Test mới dùng actual prepare với real InputPolicy/frozen spec; preview lặp không đổi context, seq hoặc usage; schema giữ gate khi pending. Admission, valid receipt, reopen và commit một lần được tester kiểm độc lập. Các lifecycle tests kế thừa kiểm retry/error/unknown, proof/source/hash/span mismatch, frozen identity fallback, hidden/truncated record, duplicate/stale receipt và commit. Không mở conclude bằng một receipt giả trong dữ liệu thật.

[FIXTURE_RESULTS.json](FIXTURE_RESULTS.json) so base/final bằng cùng fixture, cùng full instructions lấy từ frozen manifest lịch sử, tokenizer Qwen local hash `0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3`, ba repeats mỗi cell. Base được nạp từ đúng Git object; không checkout/chỉnh base. Synthetic chat template và harness byte counter vẫn là fixture, không phải toàn prompt production.

| Fixture | Profile base → Q1 | Input tokens base → Q1 | CPU median ms | Wall median ms |
|---|---|---|---|---|
| Pending còn thiếu | full → candidate_evidence | 1972 → 1822 | 31,250 → 15,625 | 23,985 → 23,258 |
| Final wire đủ scope | candidate_review → candidate_review | 2484 → 2484 | 46,875 → 46,875 | 45,544 → 46,393 |
| Explicit full, còn pending | full → full | 1972 → 1972 | 31,250 → 15,625 | 23,622 → 24,000 |

Payload, action menu, enforcing schema, visible refs, covered keys và pending state khớp trước/sau ở cả ba fixture. Policy fingerprint đổi theo registry mới là thay đổi đã giải thích. CPU Windows có độ phân giải ~15,625 ms; cả forced-full đối chứng cũng dao động, không kết luận tăng tốc CPU. 18 preview preparations không admit request và 0 provider calls; số logical request thực tiết kiệm = 0.

Token thay đổi có thể tác động window ở sát cap. Test riêng với fake character counter chứng minh expanded proposal vượt context cap giữ safe candidate_evidence; cùng fixture có context cap đủ chọn candidate_review. Không khẳng định menu/window bằng nhau với mọi cap hoặc token counter. Không nới cap production để đạt kết quả; cap lớn chỉ thuộc fixture phân lập routing. M2c.2 không được bật để giảm token.

## Ma trận quyền đọc và tín hiệu

[CAPABILITIES.csv](CAPABILITIES.csv) tách query case/candidate case, normal/pending, đường tool, tín hiệu, fitting/delivery và mức bằng chứng. Phân biệt **actual fixture** với **static source review**; không gắn nhãn runtime PASS cho mọi vùng ngữ nghĩa.

- Candidate case header/preamble: `read_candidate_identity` và opening packet, literal `[0,900]` đã thấy thật trong fixture. Header không tự chứng minh identity. Pending attribution hiện `[1120,2320]` và `[2320,3180]` cùng source hash; canonical metadata không tính delivery.
- Query case header/footer: `read_query_citation_context` có bounded window và trang 12 query_paragraphs, preview 80 ký tự. query_paragraphs là các targets có unit_kind=paragraph trong sealed navigation (`m6.py`), không đồng nhất với literal bracket-marker index của candidate case. Header/footer có đường đọc nếu sealed navigation gồm span đó như paragraph hoặc bounded window hiện hành overlap; không có arbitrary byte-span action. Không khẳng định mọi header/footer có đường đọc.
- Footnote, citation introduction và antecedent: query case có anchor/support neighborhood và paged paragraph; candidate case có attribution ±1200 bytes, focus search và literal paragraph_number. Không có semantic footnote index hoặc backward antecedent resolver. Block cuối có thể chứa footer/footnote; preview hay literal marker không chứng minh đã nhận đúng phần cần đọc.
- Ngoài writer batch: query case paragraph index và context quanh anchor/support không bị giới hạn chỉ trong writer batch; candidate case focus/literal paragraph đọc raw candidate case. Không thay writer snapshot, search query hoặc target khi đọc thêm.
- Khi pending: action_contract chỉ giữ reads giao missing bytes đúng case/hash; unrelated reads bị ẩn, finalize bị khóa. Đây là gate an toàn. `continue_raw_evidence` dùng context_ref nhưng bộ lọc pending tìm target_ref/passage_ref; page target query case thiếu span_bytes cũng bị lọc. Ghi riêng cho Q4, không mở quyền đọc chéo trong Q1.

Với `compact_catalog_v2`, fixture actual explicit release đúng key/reason được commit, giữ resolution_reason; prepare tiếp theo khôi phục các reads và conclude hợp lệ theo readiness. Không tự release và không coi release là evidence. [ACCESS_V2.json](ACCESS_V2.json) giữ kết quả.

**Lỗi ngoài Q1 đã tái hiện cả base/final:** projection legacy/default (input_policy=None) hiển thị request_key alias `r1ac1717e3c`, nhưng canonical pending key `d7beb4948f69f2f7faf8`. Tool schema chấp nhận alias; consumer báo `Evidence release requires a current pending request key`, pending giữ nguyên qua hai lượt. `model_view.restore_action` nhánh legacy thiếu restore request_key top-level; engine dispatch chọn compact_v2 từ policy. Nhánh v2 đã decode đúng. Xem [ACCESS_BASE.json](ACCESS_BASE.json), [ACCESS_FINAL.json](ACCESS_FINAL.json), script [reproduce_access.py](reproduce_access.py). **Không sửa consumer ở Q1.** Đây là blocker của release trên nhánh projection đó, không phải bằng chứng mọi runtime hiện hành bị chặn vĩnh viễn. Đề nghị Q4 xử lý alias consumer và continuation/page filtering trong phạm vi riêng được giao.

Model có tín hiệu pending keys/scopes, offered menu và guidance của action_contract; profile mới nói đúng trạng thái đó. Tín hiệu để model tìm distant citation/antecedent vẫn hạn chế bởi preview/locator; đổi routing không giải quyết thiếu tool/tín hiệu và chưa chứng minh quality COLIEE. Không đưa gold vào prompt/selector/feature. Các ca 030760/086229/045501/064454/063754 được xem như lịch sử development, không suy TP phục hồi từ audit này.

## Kiểm thử, nghiệm thu và giới hạn

Main chạy lại **173 tests trên base nguyên trạng** trong worktree review-efficiency-m2c2: 39,127 s, đúng 3 FileNotFoundError subtests và 6 skip. Tester_advanced kiểm độc lập **code cuối: 201 tests / 21 modules** (150 tests/45,437 s + 51 tests/4,969 s), đúng 3 lỗi asset lịch sử và 7 skip; không lỗi mới. Q1 mới **9/9 PASS**. Không gọi cả bộ là PASS tuyệt đối.

Ba lỗi cùng `test_real_source_examples_preserve_union_hashes_and_original_provenance`: thiếu `pipeline_v2/reviews/cm4_decision_diagnostic_20261126/cases/{Q22_032817,Q49_087624,Q47_018712}/case.json` ở cả base/final. Sáu skip base là dependency tokenizer/pilot/corpus/shared-history đã có; skip thứ bảy từ test citation_contract thêm vào phạm vi này. Không phục dựng asset bằng dữ liệu khác provenance. Không chạy hai integration modules đòi qwen36 assets đã thiếu ở base (`test_compact_input_integration`, `test_shared_catalog_aliasing`).

Test mới và tất cả tám modules bắt buộc trong kế hoạch đã chạy, gồm prompt_profiles, model_survey_prompts, review_instructions, review_schema, review_evidence_lifecycle, review_evidence_dedup, review_query_context và candidate_navigation. Các modules bổ sung ở lệnh bên dưới. Tester độc lập review production diff và báo không thấy nới semantic constraints/evidence lifecycle/guard. Main review diff với base và chỉ stage phạm vi Q1.

Trong quá trình xây fixture có hai lỗi test setup (thiếu output cap và synthetic context cap), cùng lỗi script đọc request_id của preview; đã sửa và chạy lại bản cuối. Không tính chúng thành bug runtime hay loại khỏi chi phí provider: toàn bộ công việc có **0 inference/helper/deploy calls**, remote input/output/cost mới bằng 0. Historical failures/retries/usage unknown vẫn được giữ trong CSV/JSON.

Giới hạn: chưa inference trên runtime Q1, chưa gold evaluation, chưa đánh giá causal FP/FN hay savings live; matrix semantic footer/footnote/introduction/antecedent chỉ có source reachability, không có semantic-content end-to-end fixture riêng. Full-state post-M2a replay toàn lịch sử chưa thực hiện; chỉ coverage64 và true Engine fixture. Q1 không promote, seal/migrate hay authorize AG chạy campaign. AG đang làm Adaptive Shortlist độc lập; không chờ hoặc sửa artifact của AG. Dừng Q1, không Q2–Q6/Retrieval Quality/M2c.3. Skip bổ sung của citation_contract là `test_actual_terminal_partial_keeps_all41_pairs_queued_without_rejudging188_final`, thiếu `cm4_clean_partial_20261201/inputs/clean_tail302.json`.

## Lệnh tái hiện local

Chạy từ worktree Q1, dùng venv repo hiện có. Trên máy khác thay các root bằng tài sản đúng provenance; thiếu asset phải báo, không tải tokenizer sai phiên bản.

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B pipeline_v2/reviews/cm4_quality_q1/audit_routing.py --main-root <MAIN_CHECKOUT> --compact-root <HISTORICAL_COMPACT_CHECKOUT>
& $python -B pipeline_v2/reviews/cm4_quality_q1/fixture_routing.py
& $python -B pipeline_v2/reviews/cm4_quality_q1/reproduce_access.py
& $python -B pipeline_v2/reviews/cm4_quality_q1/reproduce_access.py --compact-v2
& $python -B -m unittest -q pipeline_v2.experiments.context_manager_v2.tests.test_quality_review_routing
$modules = @(
  'test_review_schema','test_compact_input_v2','test_review_instructions','test_prompt_profiles',
  'test_catalog_descriptor','test_model_view','test_current_catalog','test_review_query_context',
  'test_shared_query_source_context','test_review_evidence_dedup','test_review_evidence_lifecycle',
  'test_evidence_packet','test_evidence_continuity','test_passage_review','test_merged_hardening',
  'test_recovery_contract_regressions','test_review_budget_view','test_model_survey_prompts',
  'test_candidate_navigation','test_citation_contract','test_quality_review_routing'
) | ForEach-Object { 'pipeline_v2.experiments.context_manager_v2.tests.' + $_ }
& $python -B -m unittest -q @modules
```

Các lệnh trên chỉ audit/fixture/test, không phải lệnh vận hành campaign. Commit/push thực tế của đợt Q1 được báo trong bàn giao chat; không dùng pin lịch sử để chạy code mới.
