# CM4 · Kế hoạch thử nghiệm chất lượng và tài nguyên

**16/12/2026 · PLAN_ONLY** · [Bản ngắn](CM4_QUALITY_EXPERIMENTS_OVERVIEW.md) · [Codex Q2.1](CM4_Q2_SOURCE_INDEX_CODEX.md) · [Codex R1](CM4_R1_SHORTLIST_CODEX.md) · [AG audit passage](CM4_PASSAGE_EVIDENCE_AG.md) · [Trạng thái CM4](../CM4_CURRENT.md)

## 1. Mục tiêu và ranh giới công việc

Tăng số candidate case gold đi đến Review và tăng tỷ lệ chọn đúng sau khi mở. Đo riêng các lỗi chọn nhầm, bỏ sót và tài nguyên phát sinh. Trước tiên kiểm tra hai giả thuyết độc lập.

| Hướng | Giả thuyết | Giữ cố định | Mốc tiếp theo |
|---|---|---|---|
| Review Quality | Prompt phù hợp, phân biệt nguồn và lấy đúng đoạn còn thiếu giúp giảm nhầm nguồn và bác sai | Đầu ra Survey, search query, passage, điểm, shortlist và cặp được giao Review | Q2.1 lập chỉ mục toàn nguồn |
| Retrieval Quality | Phân bổ số passage theo tín hiệu xếp hạng đưa thêm gold vào Review mà không phải tăng đồng loạt K | Survey, search query, tập đã chấm điểm, model và chính sách Review | Codex R1 và AG audit bằng chứng độc lập |

Đọc ba hướng dẫn ở đầu tài liệu từ main. Mỗi prompt là một nhiệm vụ độc lập. Codex chỉ làm Q2.1 hoặc R1 theo prompt nhận được. AG chỉ audit lịch sử. Mỗi nhánh ghi trạng thái trong checkout của mình. Không tạo hoặc hợp nhất nhánh kết hợp ở đợt này.

## 2. Base và dữ liệu

- Đọc tài liệu mới tại checkout main `E:/Git/coliee-case-retrieval`, cả khi nhánh thử chưa có tài liệu này. Kiểm tra `git rev-parse --show-toplevel`, `git worktree list`, HEAD, trạng thái, import path, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md trước sửa.
- Base chung cố định `f9c1ce48657b69310db10ee5475dcdac61e7fac2` trên `codex/review-efficiency-m2c2`. Khi được giao code, dùng worktree riêng dưới `C:/Users/ducva/.codex/worktrees/<name>/coliee-case-retrieval`. Review Quality tiếp tục nhánh có sẵn tại Q1. Retrieval Quality tạo nhánh riêng từ base chung. Kiểm tra checkout trùng trước khi tạo. AG không cần worktree mới để replay. Không merge main vào nhánh thử.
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

## 4. Q1 đã nghiệm thu offline và giới hạn còn lại

Checkpoint `56c0d8e906f92a05f77e60fc8b1dab6cd16864ae` trên `codex/review-quality`, cha là base chung. Đọc REPORT.md, ROUTING.csv và CAPABILITIES.csv trong `pipeline_v2/reviews/cm4_quality_q1/` tại worktree này. Q1 thêm `candidate_evidence` cho menu pending đủ điều kiện, giữ full được chọn rõ ràng, không thay gate, receipt hay verdict. 57/321 là số logical Review rơi về full ở E1 `053591.txt`, mẫu gồm 318 assessment và 3 identity. Không tính thành 57 request tiết kiệm. Q1 mới 9/9 PASS, bộ 201 tests có 3 lỗi fixture cũ và 7 skip.

Lỗi khôi phục request_key của release trên đường legacy khi input_policy=None đã tái hiện trước/sau Q1. Nhánh compact v2 khôi phục được. Chuyển lỗi legacy, kiểm continuation và truy cập sau pending sang Q4. Q2.1 chỉ làm cho vùng nguồn tra được bằng CPU. Việc có index không chứng minh model đọc được vùng đó.

## 5. Review Quality · Q2.1 trước, chưa mở các mốc sau

[Prompt Q2.1 có phạm vi file và test](CM4_Q2_SOURCE_INDEX_CODEX.md). Chạy ngay khi được giao, không chờ audit passage. Không tạo worktree mới. Sau Q2.1, Main đọc kết quả rồi mới giao mốc tiếp.

| Mốc | Thử nghiệm | Điều kiện qua mốc |
|---|---|---|
| Q2.1 · Chỉ mục toàn nguồn | Tái dùng map và parser sẵn có. Phân vùng byte đầy đủ, riêng lớp tín hiệu header, footnote, chữ ký, trích dẫn, attribution và phần bị che | Khôi phục chính xác nguồn, không mất byte. Đo khả năng tìm đúng vùng riêng với tốc độ và bộ nhớ. Chưa tích hợp vào tool |
| Q2.2 · CPU Case Profile | Dùng chung query case và candidate case. Tách ngày quyết định, tòa, thẩm phán, tên và citation của chính án khỏi các nguồn được nhắc đến. Gắn ref, hash, span, phương pháp và trạng thái. Chỉ lưu trong phạm vi thử | Đối chiếu reference thủ công sau khi khóa extractor. Đo từng field, false attribution, unknown, suppressed và conflicting. Không phục hồi tên bị che, cache verdict hay dùng profile để loại án |
| Q2.3 · Biểu diễn profile | So không chèn, chèn toàn bộ trường có căn cứ và chỉ chèn thông tin liên quan. Thử qua serializer và fitting offline trước khi gắn runtime | Đếm chi phí ròng và đọc bù sau M2b.1. Giữ ref hợp lệ, không thay thế nguyên văn, không ép thông tin mơ hồ thành explicit. Nếu thiếu nguồn giữ đường cũ |
| Q3 · Citation target | Tạo giả thuyết sau Survey từ query case. Tách trực tiếp/lồng, liên kết nhiều need, không tự hợp nhất chỉ vì giống tên. Trong nhánh này chỉ gắn thông tin cho Review, không đổi search query hoặc mở cặp mới | Đo target bị gộp, tách sai, thiếu, trùng và chưa rõ. Selector không được xem annotation chấm điểm. Tách kết quả fixture khỏi target do model thực sự nhận diện |
| Q4 · Context enrichment | Thử T8 giữ writer snapshot, thêm có chọn lọc câu dẫn, attribution, header và đoạn ngoài batch. Tận dụng tool sẵn có trước khi thêm action. Khi vượt cap, giữ nguồn gốc và mở rộng theo yêu cầu | Đo riêng phần giữ được trong batch, phần bổ sung ngoài batch, số đọc lại và truncation. Không đánh dấu phần chưa hiển thị là delivered. Không dùng ±300 byte làm bằng chứng loại đoạn |
| Q5 · Đối chiếu | Đánh giá target, identity, attribution, mâu thuẫn và nguồn thứ ba trong một lượt khi đủ evidence. Giữ đường kiểm định danh và unresolved khi chưa đủ, không giả định xóa mọi release | Kiểm ref đúng án và target, không nhận shared quotation làm bằng chứng duy nhất. Báo chi phí, FP/FN mới và cũ sau đối chứng thật |
| Q6 · Kiểm tra lại | Thử riêng sau Q5. Chỉ kích hoạt nếu có evidence mới hoặc giả thuyết khác kiểm tra được. Đề xuất tối đa 1 lần mỗi cặp và target, chống lặp qua resume, vẫn chịu budget chung | Đo số kích hoạt, số đổi đúng/sai, chi phí tăng, số cặp không có tiến triển. Trigger trúng gold không phải TP phục hồi |

Dùng ca hồi quy `053591.txt` với `030760.txt` (nguồn 2008 và viện dẫn lồng 2007), `086229.txt` (chung quotation), `045501.txt` (đọc lặp), `024310.txt` với `064454.txt` (thông tin bị che) và `028250.txt` với `063754.txt` (trích lại nguồn). Không sửa gold vì nghi ngờ trùng corpus.

Audit ghi 15/21 need liên quan header và 5/21 có phụ thuộc thân văn bản xuyên batch, có thể giao nhau. T5–T7 giữ 114/123 đơn vị bắt buộc trong batch khi bổ sung 27 đơn vị ngoài batch. Vì vậy thử bổ sung trước khi cắt. Các số 14/14 target, hiệu quả R6, chi phí T7 và lợi ích recheck vẫn cần xác minh. Không coi 124/126 unresolved chưa gắn target là lý do hạ chuẩn verdict.

## 6. Retrieval Quality và điều kiện giao code

AG đã hoàn tất [prototype shortlist đầu tiên](CM4_ADAPTIVE_SHORTLIST_AG.md). Đọc tại main `pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/`. Đợt mới dùng [prompt R1](CM4_R1_SHORTLIST_CODEX.md) và [audit bảo toàn passage](CM4_PASSAGE_EVIDENCE_AG.md) song song. Không đưa thay đổi Q1 vào nhánh này.

B0 → B4a → B4d trên Production hoàn chỉnh lần lượt là 473 → 375 → 440 cặp và 7 → 7 → 9 gold trong 12. Trên E1, 203 → 160 → 238 cặp và cùng 4/6 gold. B4d đổi passage của cả bốn TP lịch sử Production. Với E1, `053591.txt` riêng lẻ tăng 147 → 208 cặp. Hai bộ score lịch sử không đủ để chốt ngưỡng chung. Đo theo từng query case và từng đường search query.

| Mốc | Phạm vi | Tiêu chí và điểm dừng |
|---|---|---|
| R1 | Dựng thứ tự passage và shortlist từ điểm thật. Tách case_order, pool có passage, có điểm, Top K, được mở và verdict | Khớp ID, thứ tự và membership từng search query trên phần đủ dữ liệu. Nếu khác, giải thích ties, filter, thiếu điểm, resume hoặc version |
| R2 | Sau R1 và AG, tách chọn candidate case với cấp passage. So P0 nguyên trạng, P1 giữ thêm hits B0 của án còn lại, P2 phân bổ trong giới hạn và P3 đọc bù | Không thay ref/span, nguồn hoặc vai trò. Không đếm passage lấy lại được là đã giao. Loại biến thể không khả thi trong cap. Nếu mất evidence bắt buộc chưa có đường khôi phục, giữ B0 |
| R3 | Thử riêng B4a (3–10 passage, ngưỡng 0,985) và B4d (5–18 candidate case duy nhất, ngưỡng 0,995) cùng phương án evidence đã nghiệm thu. Cấu hình phải có version và fingerprint. Baseline luôn mặc định | Kiểm giới hạn, fallback trên phân phối suy biến hợp lệ, từ chối score sai theo base, deterministic replay, resume và chi phí cực đại. Không tự nâng review_limit. Nếu cần thay contract hoặc cap thì báo riêng, không tự bật |
| R4 | Phân tích trường hợp ngoài pool, cơ chế mở rộng có điều kiện | Không bịa điểm cho passage chưa chấm. Nếu cần retrieval/rerank mới, ghi yêu cầu thử nghiệm riêng cho AG |
| R5 | Thử search query theo target sau khi Q3 có contract ổn định | Là thí nghiệm mới vì thay đổi upstream. Không gộp vào so sánh R1–R3 |

R1 chỉ tách baseline. Main chỉ mở R2 khi có diff R1 và báo cáo AG theo từng cặp, gồm cả passage quan trọng bị mất, trường hợp thiếu bằng chứng và chi phí giữ lại. Chỉ mở R3 sau khi chốt R2 và phạm vi file. Nếu không có lợi ích ổn định, giữ B0. Mở rộng theo phản hồi Review cần target và tín hiệu tiến triển sau Q3–Q5, không mô phỏng bằng verdict tương lai.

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
