# CM4 · Kế hoạch thử nghiệm chất lượng và tài nguyên

**16/12/2026 · PLAN_ONLY** · [Bản ngắn](CM4_QUALITY_EXPERIMENTS_OVERVIEW.md) · [Prompt AG độc lập](CM4_ADAPTIVE_SHORTLIST_AG.md) · [Trạng thái CM4](../CM4_CURRENT.md)

## 1. Mục tiêu và ranh giới công việc

Tăng số candidate case gold đi đến Review và tăng tỷ lệ chọn đúng sau khi mở. Đo riêng các lỗi chọn nhầm, bỏ sót và tài nguyên phát sinh. Trước tiên kiểm tra hai giả thuyết độc lập.

| Hướng | Giả thuyết | Giữ cố định | Đầu ra đầu tiên |
|---|---|---|---|
| Review Quality | Prompt phù hợp, phân biệt nguồn và lấy đúng đoạn còn thiếu giúp giảm nhầm nguồn và bác sai | Đầu ra Survey, search query, passage, điểm, shortlist và cặp được giao Review | Q1 kiểm routing và quyền đọc trên fixture |
| Retrieval Quality | Phân bổ số passage theo tín hiệu xếp hạng đưa thêm gold vào Review mà không phải tăng đồng loạt K | Survey, search query, tập đã chấm điểm, model và chính sách Review | AG replay độc lập, chưa sửa runtime |

Hai việc đầu không phụ thuộc nhau. **Tài liệu này chưa khởi động triển khai.** Khi được giao Q1, Codex chỉ làm mục 4, tuân thủ các quy tắc chung và dừng. Khi nhận prompt AG, AG chỉ chạy prototype offline trong thư mục riêng. Mỗi mốc sau cần được giao riêng với danh sách file cụ thể. Không mở nhánh kết hợp trước khi đánh giá hai hướng.

## 2. Base và dữ liệu

- Đọc tài liệu mới tại checkout main `E:/Git/coliee-case-retrieval`, cả khi nhánh thử chưa có tài liệu này. Kiểm tra `git rev-parse --show-toplevel`, `git worktree list`, HEAD, trạng thái, import path, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md trước sửa.
- Base chung cố định `f9c1ce48657b69310db10ee5475dcdac61e7fac2` trên `codex/review-efficiency-m2c2`. Khi được giao code, dùng worktree riêng dưới `C:/Users/ducva/.codex/worktrees/<name>/coliee-case-retrieval`. Đề xuất nhánh `codex/review-quality` và `codex/retrieval-quality`. Kiểm tra checkout trùng trước khi tạo. AG không cần worktree mới để replay. Không merge main vào nhánh thử.
- Kế thừa M1, M2a, M2b.1 và M2c.1. M2b.2 chưa đủ provenance để cắt context. Giữ M2c.2 tắt mặc định vì chỉ giảm 67 input tokens trên 704 lượt khi bật thử. Hoãn M2c.3, batching và thay đổi model/chunk/reranker. Giữ guard, coverage, receipt, manifest, resume, source hash, offsets, snapshot và pin lịch sử.
- Đọc các audit local dưới `pipeline_v2/reviews/` tại main. `cm4_quality_funnel_audit_20261216` có GOLD_JOURNEY, QUALITY_FUNNEL, RANKING_SENSITIVITY, ORACLE_UPPER_BOUND và QUALITY_COST_FRONTIER. `cm4_citation_intelligence_audit_20261216` có NEED_TARGET_MATRIX, TOOL_CAPABILITIES và CONTEXT_RECALL_CORRECTED. `cm4_review_decision_audit_20261216` có REVIEW_DECISIONS, UNRESOLVED_BREAKDOWN, PROMPT_FINDINGS và RECHECK_BENCHMARK. Các thư mục này có thể không được theo dõi trong Git. Đối chiếu request gốc khi kết luận lỗi. Thiếu dữ liệu thì báo phần chưa xác minh.
- Trên Production hoàn chỉnh, 12 gold trong pool → 7 vào Review → 4 TP, 7 FP, 8 FN. Trên E1 ghép cặp, 6 gold → 5 trong pool → 4 vào Review → 2 TP, 1 FP, 4 FN. Không gán nguyên nhân cho Survey chỉ từ việc án xuất hiện trong pool của search query khác. Không gộp run dở, retry hoặc query case lặp thành mẫu độc lập.

Các lịch sử trên có runtime khác base mới. Dùng để tái hiện và so sánh trong cùng lịch sử. Chưa có baseline live tương đương cho mọi thay đổi từ M1 đến M2c.2.

## 3. Quy ước dữ liệu chung

Trước khi viết module dùng chung, lập bảng ánh xạ các trường hiện có và phần thực sự còn thiếu. Ưu tiên adapter trong fixture. Không bắt hai nhánh thay cùng một schema hoặc sửa checkpoint chỉ để phục vụ benchmark.

| Đối tượng | Định danh và ràng buộc |
|---|---|
| Sự kiện viện dẫn | Vị trí trong query case, phiên bản nguồn, hash, khoảng byte UTF-8 và ref. Phân biệt câu dẫn, trích dẫn và người phát biểu |
| Need và search query | Giữ ID gốc, quan hệ nguồn, writer request và snapshot. Không coi need ID hoặc search query ID là target ID |
| Citation target | ID trong query case, các need liên quan, quan hệ trực tiếp/lồng/chưa rõ, nguồn chứng minh, trạng thái và revision. Cho phép quan hệ nhiều–nhiều và chưa xác định |
| Case Profile | Case ID, phiên bản, hash, giá trị gốc, khoảng byte, cách trích và độ chắc chắn. Trường bị che giữ nguyên. Không lưu verdict chung |
| Passage và shortlist | Run, query case, search query, candidate case, ref passage, rank, score nếu có, lý do chọn, thứ tự và cấu hình. Thiếu điểm không được coi là điểm 0 |
| Quyết định Review | Giữ canonical pair gốc, target đang kiểm nếu có, refs thực đã nhận, contradiction, verdict, trạng thái host, request/call ID và attempt. Đánh giá gold ở cấp query case–candidate case |

Đường giữ nguyên target chưa rõ phải hoạt động. Không lan truyền negative sang target khác, không tự chuyển unresolved thành negative. Candidate case chỉ bổ sung giả thuyết có nguồn, không được âm thầm thay mục tiêu ban đầu. Chỉ dùng dữ liệu có tại thời điểm quyết định, tách gold khỏi prompt, selector, feature, cache và điều kiện dừng.

## 4. Q1 · Chọn prompt và quyền đọc bằng chứng

### Câu hỏi cần chứng minh

Audit nêu 57/321 lượt assessment của E1 trên `053591.txt` có dấu hiệu rơi vào profile `full`. Tại base, `phase_for` dùng cả mode và tên tool. Khi pending làm mất hai thao tác kết luận/kiểm định danh, profile có thể rơi về `full`. Phải đọc hướng dẫn cuối đã gửi để phân biệt fallback đúng chủ đích, cấu hình full bắt buộc, recovery và lỗi routing. Tên profile không chứng minh model đã nhận prompt Survey.

### Phân công và phạm vi nếu giao Q1

Trong `pipeline_v2/experiments/context_manager_v2/`, Main đọc `prompt_profiles.py`, `action_contract.py`, `passage_review.py`, `citation_navigation.py`, `engine.py` và consumer liên quan. Giao implementer chỉ sửa `prompt_profiles.py` ở `phase_for`, lựa chọn hướng dẫn và version/fingerprint liên quan nếu test chứng minh lỗi. Tester hoặc tester_advanced chỉ thêm `tests/test_quality_review_routing.py`. Main ghi `pipeline_v2/reviews/cm4_quality_q1/REPORT.md`, `ROUTING.csv`, script fixture tái hiện nhỏ nếu cần và cập nhật `pipeline_v2/docs/CM4_CURRENT.md` trên nhánh triển khai. Tối đa hai subagent. Tester kiểm lại bản code cuối.

Chỉ đọc các file ngoài phạm vi. Nếu vấn đề nằm ở menu hoặc khả năng truy cập nguồn, bàn giao ca tái hiện, consumer và đề xuất riêng cho Q4. Không mở quyền đọc chéo, bỏ pending gate, tự release, thay tiêu chí verdict hoặc sửa transport ở Q1.

### Trình tự và tiêu chí

1. Tái tạo phân bố từng mode/profile từ lịch sử, tách normal, pending, fallback, retry, repair, identity-only, survey và navigation. Ghi run, request/call ID, mode, policy, tập tool, profile thực tế, hash instructions cuối, bằng chứng hiển thị và lý do fallback. Đối chiếu con số 57 và 64 lượt release. Không chuyển số lịch sử thành số lỗi trên base mới.
2. Dùng fixture dựng cùng trạng thái trên base qua `Engine.prepare` → `_fit_review_evidence_payload` → `InputPolicy.prepare`. So menu thận trọng, menu sau fit, normal/frozen, payload và hướng dẫn cuối. Phân biệt M2a đã sửa được gì. Test cả `admit=False`, admission, receipt hợp lệ, retry, reopen và commit. Không ghi receipt giả vào dữ liệu thật.
3. Lập ma trận capability cho header, footnote, đoạn trước quotation, ngoài writer batch và pending của từng phía. Ghi tool được hiển thị, có thể gọi, có trả đúng vùng sau fitting, có thể xử lý pending rồi đọc tiếp hay bị chặn vĩnh viễn. Kiểm tra tách biệt lỗi thiếu tín hiệu, thiếu tool và gate an toàn.
4. Chỉ sửa routing khi có test đỏ trên base và chứng minh hướng dẫn thay thế phù hợp với các action còn lại. Không dùng template yêu cầu conclusion khi menu không cho phép. Giữ nguyên profile full do người vận hành chọn, custom, survey, navigation, recovery và nhánh chưa rõ. Nếu template mới cần thiết, gắn version, kiểm registry và frozen spec, không tái dùng pin cũ. Nếu không tái hiện lỗi, bàn giao bằng chứng và test, không đổi runtime.
5. So trước/sau trên cùng fixture. Tập action, schema cưỡng chế, visible refs, pending, attribution, budget và quyết định host với cùng action hợp lệ phải khớp. Kiểm cửa sổ thay đổi do token và fallback đúng giới hạn. Tái kiểm 44 current + 3 union đủ, 17 thiếu vẫn bị chặn khi có artifact. Không cho phép thay đổi chưa giải thích.
6. Chạy test mới, `test_prompt_profiles`, `test_model_survey_prompts`, `test_review_instructions`, `test_review_schema`, `test_review_evidence_lifecycle`, `test_review_evidence_dedup`, `test_review_query_context`, `test_candidate_navigation` và test liên quan bằng Python venv repo. Báo số chạy, skip, thiếu asset và lỗi mới riêng. Base có 3 lỗi fixture lịch sử và 6 skip trong bộ 173 tests, phải đối chiếu khi gặp, không mặc định lỗi nào cũng cũ.
7. Main kiểm diff, báo số request đổi profile, chênh input, CPU, độ trễ fixture, trường hợp không đổi, rủi ro và lệnh tái hiện. Commit/push riêng theo AGENTS.md. **Dừng sau Q1**, kể cả khi chỉ ra được thiếu khả năng đọc ngoài batch.

## 5. Các mốc Review Quality tiếp theo

| Mốc | Thử nghiệm | Điều kiện qua mốc |
|---|---|---|
| Q2 · Chỉ mục nguồn và CPU Profile | Tái dùng map hiện có. Đánh chỉ mục toàn query case gồm header, footnote, chữ ký, câu dẫn và trích dẫn. Định danh candidate case theo nguồn. Ban đầu chỉ đo, chưa chèn đại trà | Kiểm byte, hash, UTF-8, nhiều ngày/thẩm phán, bản án được trích lại, thiếu và xung đột. Báo precision, recall trên tham chiếu thủ công, thời gian, bộ nhớ và chi phí chèn |
| Q3 · Citation target | Tạo giả thuyết sau Survey từ query case. Tách trực tiếp/lồng, liên kết nhiều need, không tự hợp nhất chỉ vì giống tên. Trong nhánh này chỉ gắn thông tin cho Review, không đổi search query hoặc mở cặp mới | Đo target bị gộp, tách sai, thiếu, trùng và chưa rõ. Selector không được xem annotation chấm điểm. Tách kết quả fixture khỏi target do model thực sự nhận diện |
| Q4 · Context enrichment | Thử T8 giữ writer snapshot, thêm có chọn lọc câu dẫn, attribution, header và đoạn ngoài batch. Tận dụng tool sẵn có trước khi thêm action. Khi vượt cap, giữ nguồn gốc và mở rộng theo yêu cầu | Đo riêng phần giữ được trong batch, phần bổ sung ngoài batch, số đọc lại và truncation. Không đánh dấu phần chưa hiển thị là delivered. Không dùng ±300 byte làm bằng chứng loại đoạn |
| Q5 · Đối chiếu | Đánh giá target, identity, attribution, mâu thuẫn và nguồn thứ ba trong một lượt khi đủ evidence. Giữ đường kiểm định danh và unresolved khi chưa đủ, không giả định xóa mọi release | Kiểm ref đúng án và target, không nhận shared quotation làm bằng chứng duy nhất. Báo chi phí, FP/FN mới và cũ sau đối chứng thật |
| Q6 · Kiểm tra lại | Thử riêng sau Q5. Chỉ kích hoạt nếu có evidence mới hoặc giả thuyết khác kiểm tra được. Đề xuất tối đa 1 lần mỗi cặp và target, chống lặp qua resume, vẫn chịu budget chung | Đo số kích hoạt, số đổi đúng/sai, chi phí tăng, số cặp không có tiến triển. Trigger trúng gold không phải TP phục hồi |

Dùng ca hồi quy `053591.txt` với `030760.txt` (nguồn 2008 và viện dẫn lồng 2007), `086229.txt` (chung quotation), `045501.txt` (đọc lặp), `024310.txt` với `064454.txt` (thông tin bị che) và `028250.txt` với `063754.txt` (trích lại nguồn). Không sửa gold vì nghi ngờ trùng corpus.

Audit ghi 15/21 need liên quan header và 5/21 có phụ thuộc thân văn bản xuyên batch, có thể giao nhau. T5–T7 giữ 114/123 đơn vị bắt buộc trong batch khi bổ sung 27 đơn vị ngoài batch. Vì vậy thử bổ sung trước khi cắt. Các số 14/14 target, hiệu quả R6, chi phí T7 và lợi ích recheck vẫn cần xác minh. Không coi 124/126 unresolved chưa gắn target là lý do hạ chuẩn verdict.

## 6. Retrieval Quality và điều kiện giao code

AG chạy [prompt này](CM4_ADAPTIVE_SHORTLIST_AG.md) độc lập trên dữ liệu lịch sử, chỉ ghi audit mới. Main xem kết quả theo từng query case, kiểm đường mất gold và phạm vi dữ liệu trước khi chọn phương án. Không cần Q1 để chạy replay. Nếu Top 10 không khớp lịch sử, sửa phép dựng baseline trước khi xếp hạng phương án.

| Mốc | Phạm vi | Tiêu chí và điểm dừng |
|---|---|---|
| R1 | Dựng thứ tự passage và shortlist từ điểm thật. Tách case_order, pool có passage, có điểm, Top K, được mở và verdict | Khớp ID, thứ tự và membership từng search query trên phần đủ dữ liệu. Nếu khác, giải thích ties, filter, thiếu điểm, resume hoặc version |
| R2 | So Top K passage với chọn candidate case duy nhất theo passage tốt nhất và tổng hợp nhiều passage cùng search query | Giữ ref passage chứng minh điểm. Tách hiệu ứng tăng số án khỏi tăng chất lượng xếp hạng. Không hợp nhất target khác nhau |
| R3 | Chọn K theo tín hiệu có trước Review. Tách nhánh động dùng phản hồi sau Review thành mô phỏng riêng | Ưu tiên giữ tập gold hiện có với ít cặp hơn hoặc tăng gold trong cùng ngân sách. Kiểm thêm ổn định theo query case, fallback và chi phí cực đại |
| R4 | Phân tích trường hợp ngoài pool, cơ chế mở rộng có điều kiện | Không bịa điểm cho passage chưa chấm. Nếu cần retrieval/rerank mới, ghi yêu cầu thử nghiệm riêng cho AG |
| R5 | Thử search query theo target sau khi Q3 có contract ổn định | Là thí nghiệm mới vì thay đổi upstream. Không gộp vào so sánh R1–R3 |

Sau bàn giao AG, chỉ mở triển khai R1–R3 khi có kết quả tái hiện được, phương án khả thi, base thống nhất và phạm vi file được giao. Khi đó Codex viết policy độc lập có đối chứng Top 10, test ties, ID trùng, missing score, deterministic ordering, budget và resume bằng fixture. Giữ ranking gốc khi policy không đủ dữ liệu. Không thay reranker. Nếu không có lợi ích ổn định, giữ Top 10 và báo kết quả âm.

## 7. Đối chứng, cách tính và quyết định

Dùng tên cấu hình sau để tránh nhầm với E1-Compact Survey. Cả bốn cấu hình giữ cùng Survey, model, corpus, chunk, reranker và giới hạn vận hành trừ biến đang thử.

| Cấu hình | Shortlist | Review | Câu hỏi |
|---|---|---|---|
| Đối chứng | Base | Base | Chất lượng và tài nguyên của base hiện hành là bao nhiêu? |
| Chỉ Review | Base | Phiên bản Q đã chọn | Trên cùng cơ hội đọc, có giảm FP và phục hồi FN không? |
| Chỉ shortlist | Phiên bản R đã chọn | Base | Thêm candidate case có dẫn đến TP thật hay thêm FP? |
| Kết hợp | Phiên bản R đã chọn | Phiên bản Q đã chọn | Có lợi ích tăng thêm so với từng hướng và chi phí chấp nhận được không? |

1. Chốt trước biến can thiệp, phiên bản, điều kiện dừng, tiêu chí chất lượng, ngân sách và kế hoạch phân tích. Chạy hai hướng riêng trước. Chỉ thử kết hợp khi kết quả riêng đủ căn cứ. Nếu dùng chung bằng chứng frozen thì xác minh hash, ID và điểm phân kỳ đầu tiên. Không giả định kết quả downstream cũ sau phân kỳ.
2. Tách phát triển và đánh giá theo query case, giữ mọi run cùng ID trong cùng nhóm. Tập lịch sử đã được xem nhiều lần chỉ dùng phát triển. Dữ liệu mới độc lập do AG chọn khi được giao vận hành. Không dùng lại campaign/pins cũ để áp code mới, không fresh lại query case đã có inference chỉ để thử bản sửa. Dùng lại artifact tương thích theo quy trình được phép, nếu không tương đương ghi rõ thiếu đối chứng.
3. Báo theo query case, tổng micro và macro, mẫu số, run dở riêng. Đếm gold duy nhất trong pool, shortlist, opened, TP cuối. Review conditional recall = TP trên gold đã mở khi cùng tập hợp chấm. F1 micro = 2TP/(2TP+FP+FN). Báo FP mới, FN mới, TP phục hồi và TP mất theo ID. Tách target coverage, attribution và context recall theo annotation khỏi gold COLIEE.
4. Tính attempts vật lý, retry, repair, unknown, input/output, CPU, wall time, thời gian transport, cache, phí OpenRouter và Modal riêng. Không cộng latency song song thành wall time. Dùng cùng cơ sở giá cho hai vế. Phí/TP chỉ khi TP > 0. Báo chênh phí trên mỗi TP tăng thêm nếu số TP tăng. Không tính dừng sớm hay thiếu evidence là tiết kiệm.
5. Loại phương án vi phạm provenance, mất cặp do lỗi, rò gold, vượt guard hoặc không tái hiện được. Ưu tiên F1 và recall cuối, kiểm precision cùng lỗi nghiêm trọng. Nếu có đánh đổi, báo rõ số án đúng tăng/mất, FP, mức tăng phí và thời gian. Không tự đặt ngưỡng chấp nhận thay người dùng. Nếu chất lượng tương đương, ưu tiên ít tài nguyên và đơn giản hơn. Không chọn mặc định từ mẫu nhỏ hoặc chỉ từ oracle.

## 8. Bàn giao

Mỗi mốc ghi rõ base, file thay đổi, script/lệnh chạy thực tế, kết quả, evidence theo request, lỗi còn lại và bước được phép tiếp theo. Phân loại MEASURED, REPLAYED, SIMULATED, MANUALLY_VERIFIED, INFERRED, UNKNOWN. Không gửi credential, corpus hoặc ledger lớn vào Git.

Codex chỉ triển khai nền và kiểm local bằng fixture/mock. AG chịu trách nhiệm [vận hành](../CM4_AG_RUNBOOK.md) và [giám sát](../CM4_AG_MONITORING.md) khi được giao riêng. Chưa cho phép chọn tập chạy thật, prepare, khóa pins, seal, migrate/resume, inference hoặc deploy. Xem thêm [kế hoạch hiệu năng cũ](CM4_REVIEW_EFFICIENCY_CODEX.md) và [Citation Review](CM4_CITATION_REVIEW_CODEX.md) để tra cứu. Không tự nhập các thay đổi từ hai kế hoạch cũ.
