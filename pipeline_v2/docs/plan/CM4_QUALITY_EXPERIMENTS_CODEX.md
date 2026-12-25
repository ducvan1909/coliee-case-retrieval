# CM4 · Kế hoạch thử nghiệm chất lượng và tài nguyên

**25/12/2026 · [Dự thảo R3.6c](CM4_R36C_QUALITY_PILOT.md)**. Đã soạn phạm vi, điều kiện, prompt dự kiến và cách chấm. Chưa giao code, prepare hoặc inference. P1.2d không phải điều kiện chuyển mốc.

**24/12/2026 · [Prompt P1.2c và P1.2d](CM4_P12_M1_PAIRED.md)**. Đọc [bảng cải tiến](CM4_BRANCH_IMPROVEMENTS.md) trước khi triển khai. Phạm vi chỉ gồm fixture Survey và M1 cách ly. Không mở tối ưu resume hoặc telemetry.

**24/12/2026 · [P1.2 đã duyệt](CM4_P12_CONTROLLED_BENCHMARK.md)**. Dừng P1.1 ở audit. Codex triển khai công cụ fixture từ 06a79f0, AG chạy benchmark độc lập. Hoãn replay lịch sử và chưa tích hợp P1.3.

**24/12/2026 · [P1.1 kiểm đầu vào](CM4_P11_READINESS.md)**. Codex chỉ triển khai checker từ 20dd9da, AG kiểm 48 mẫu sau bàn giao. Chưa mở builder, adapter hoặc profiling lịch sử.

**23/12/2026 · [P1.1a và P1.1b](CM4_P11_CONTEXT_PROFILING.md)**. Tách nhánh công cụ từ 7464f84. AG chuẩn bị dữ liệu ngay. Chỉ đo offline, chưa sửa production. Không phụ thuộc tiến độ runner.

**24/12/2026 · [Chỉ dẫn cho Codex Runtime và AG](CM4_R36B3_P1_OFFLINE.md)**. Codex triển khai B3 ngay trên worktree riêng và test nhẹ song song với B2. AG có thể nhận phần chạy offline chưa được khởi chạy. Chờ B2 đạt correctness trước benchmark nặng và nghiệm thu B3. Không mở vòng tối ưu runner thứ hai hoặc sửa production.

**Phân công từ 23/12/2026.** Khi soạn nhiệm vụ mới, giao AG chạy audit và benchmark độc lập. Giao Codex triển khai công cụ, sửa code, kiểm thử local và bàn giao CLI. Áp dụng [quy tắc điều phối](../../../AGENTS.md#điều-phối) khi tham khảo các mốc cũ.

**23/12/2026 · Đã duyệt [R3.6b.2 offline](CM4_R36B2_OFFLINE.md)** · [Bản ngắn](CM4_QUALITY_EXPERIMENTS_OVERVIEW.md) · [Kết quả vòng trước](CM4_R36B1_OFFLINE.md)

AG đo riêng chi phí khởi tạo, xử lý và giám sát. Codex Runtime thử giữ worker theo phiên, cập nhật state theo event mới và đọc status nhanh. AG kiểm bản cuối sau bàn giao, chỉ dùng fixture HTTP giả. Dừng trước vận hành thật.

## 1. Mục tiêu và ranh giới công việc

Tăng số candidate case gold đi đến Review và tăng tỷ lệ chọn đúng sau khi mở. Đo riêng các lỗi chọn nhầm, bỏ sót và tài nguyên phát sinh. Trước tiên kiểm tra hai giả thuyết độc lập.

| Hướng | Giả thuyết | Giữ cố định | Mốc tiếp theo |
|---|---|---|---|
| Review Quality | Prompt phù hợp, phân biệt nguồn và lấy đúng đoạn còn thiếu giúp giảm nhầm nguồn và bác sai | Đầu ra Survey, search query, passage, điểm, shortlist và cặp được giao Review | Đã chấm mù, tiếp tục dừng advisory |
| Retrieval Quality | Ngữ cảnh gắn đúng chủ thể có thể giúp reranker phân biệt passage | Retrieval, fusion, pool, thứ tự documents, model và quy tắc Top 10 | R3.2b.5 → R3.2b.3b có điều kiện theo mục 6.13 |

**B2 đóng tại 1078845.** Quyền B đã dùng. Mục 6.2–6.3 là lịch sử, không dùng lại để chạy. Chưa cấp quyền inference mới.

## 2. Base và dữ liệu

- Đọc tài liệu mới tại checkout main `E:/Git/coliee-case-retrieval`, cả khi nhánh thử chưa có tài liệu này. Kiểm tra `git rev-parse --show-toplevel`, `git worktree list`, HEAD, trạng thái, import path, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md trước sửa.
- R3.1 dùng `codex/retrieval-quality` tại `1078845` làm base. Parent B2 tại `015320c` chỉ để truy vết. Review dừng tại `0fc8c7a`. Không merge, đổi pins hay mở lại continuation.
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

### Ranh giới dữ liệu host và model

Các bảng dữ liệu trên mô tả trạng thái host. **P0 của host không mặc nhiên là trường gửi model.** Áp dụng cho Case Profile và mọi metadata bổ sung từ hai nhánh. Giữ nguyên văn án và các contract hiện có, kể cả offsets phục vụ khôi phục evidence M2b.1. Không xóa metadata hàng loạt.

| Dữ liệu | Quy tắc |
|---|---|
| `source_hash`, version, byte offsets, bản ghi nguyên văn, phương pháp trích, trạng thái kiểm tra, confidence kỹ thuật, cache, timestamp, mapping ID, log và điểm debug | Giữ nội bộ. Host bắt buộc kiểm hash, nguồn và span trước khi dùng lại. Không gửi các trường này qua profile, tool hoặc lỗi |
| Q2.3b được phép thử | Neutral citation explicit và decision date giữ trạng thái suy luận. Judges explicit chỉ trong chế độ thử riêng. Chọn theo need, không lặp dữ kiện đã thấy |
| Q2.3b chỉ giữ ở host | Case name, court, reporter citations, năm dẫn xuất và mọi trường P1. Không thêm ID kỹ thuật vào dòng profile |
| Thiếu, bị che hoặc xung đột | Loại trọn trường không đáng tin. Không lược bỏ một phía xung đột để biến phía kia thành chắc chắn. Giữ thông tin bất lợi nếu đủ điều kiện |
| Ref | Q2.3b không phát ref mới. Host xác minh binding. Profile không tạo receipt, coverage hay quyền kết luận |

**Q2.3a chỉ là prototype. Q2.3b tích hợp thử nghiệm mặc định tắt.** Dựng object mới bằng danh sách trường cho phép theo need và mục tiêu đối chiếu hiện có, chưa phụ thuộc Q3. Không serialize object host rồi xóa vài khóa. Bỏ toàn bộ mục nếu trống hoặc không xác minh lại được sau final fitting. Giữ đường chạy không profile.

Kiểm payload thực sau serialize, kể cả instructions, tool arguments/results, schema, feedback, retry, recovery và fallback. Cài giá trị đánh dấu riêng vào cả trường lồng và trường lạ, kiểm cả khóa lẫn giá trị không lọt ra ngoài. Phân biệt với chuỗi có thật trong nguyên văn bằng fixture đối chứng. Kiểm ref sau khi fit, nguồn đổi hash, nhầm vai trò và lỗi validator. Đo tokenizer thực trên toàn request gồm schema, ref và alias so với không profile. Chỉ giữ trường có ích cho đối chiếu, báo chi phí và lỗi thêm theo từng nhóm trường.

## 4. Q1 đã nghiệm thu offline và giới hạn còn lại

Checkpoint `56c0d8e906f92a05f77e60fc8b1dab6cd16864ae` trên `codex/review-quality`, cha là base chung. Đọc REPORT.md, ROUTING.csv và CAPABILITIES.csv trong `pipeline_v2/reviews/cm4_quality_q1/` tại worktree này. Q1 thêm `candidate_evidence` cho menu pending đủ điều kiện, giữ full được chọn rõ ràng, không thay gate, receipt hay verdict. 57/321 là số logical Review rơi về full ở E1 `053591.txt`, mẫu gồm 318 assessment và 3 identity. Không tính thành 57 request tiết kiệm. Q1 mới 9/9 PASS, bộ 201 tests có 3 lỗi fixture cũ và 7 skip.

Lỗi khôi phục request_key của release trên đường legacy khi input_policy=None đã tái hiện trước/sau Q1. Nhánh compact v2 khôi phục được. Chuyển lỗi legacy, kiểm continuation và truy cập sau pending sang Q4. Q2.1 chỉ làm cho vùng nguồn tra được bằng CPU. Việc có index không chứng minh model đọc được vùng đó.

## 5. Review Quality · Tối ưu telemetry độc lập với B2

[Q2.1](CM4_Q2_SOURCE_INDEX_CODEX.md) đã bảo toàn 96.919/96.919 byte trên 7 nguồn. Nhận diện vùng đạt 14/14 tín hiệu thường và 5/10 thử thách tiếng Pháp. Bản serialize index trên hai nguồn lịch sử lớn khoảng 7–10 lần nguồn. Dùng index để tra cứu ở host. Không suy ra trường vắng mặt chỉ vì parser bỏ sót vùng.

| Mốc | Thử nghiệm | Điều kiện qua mốc |
|---|---|---|
| Q2.1 · Đã kiểm offline | Chỉ mục CPU cho toàn nguồn | Giữ tra cứu header, footnote và đoạn đánh số theo hash |
| Q2.2 · [Đã kiểm kỹ thuật](CM4_Q2_2_CASE_PROFILE_CODEX.md) | `f03d4a1` đạt 67/67 test, benchmark 15 nguồn. P0 kiểm một phần, P1 chưa kiểm | Cố định extractor và validator ở host. Đã chấm trên tập tham chiếu cũ |
| [AG đã chấm](CM4_Q22_EVALUATION_AG.md) | Xem `cm4_profile_eval_f03d4a1/` tại main. 50 đại diện và 40 thử thách có 35 ngày đúng, đều inferred. Court explicit đúng 27/32 và 11/12. Không có hội đồng nhiều thẩm phán trong 120 án | 0/28 bẫy P0 bị gán nhầm nhưng 11 ca bỏ sót. P1 chưa hỗ trợ. Đo lại từng nhóm riêng |
| [Audit `0aa5d67`](CM4_Q22_EXTENSION_AUDIT_CODEX.md) | Đoạn đầu thêm 6 span đúng chủ thể với 242 byte ở nhóm marker chuẩn. Body mở thêm 8 bẫy. Chưa chứng minh trích đúng giá trị | Giới hạn vùng, giữ footnote và suy luận court cho đợt khác |
| [Q2.2b](CM4_Q22B_REFINEMENT_CODEX.md) · `a89a952` | 93/93 test, lỗi trường trên tập cũ giảm 175 → 146 | [Tập mới](CM4_Q22B_REFERENCE_AG.md) gồm 60 đại diện và 60 thử thách phát hiện 24 regression reporter citations. Xem `cm4_profile_eval_q22b_20261217/` ở main |
| Q2.3a · `e21ea84` | Single-line explicit tăng 25.365 token trên 704 attempts, uncertainty tăng 35.345. Selective chỉ chạy fallback explicit trong replay này | 704/704 strict replay UNKNOWN ở `transport_fingerprint`. Không sửa frozen spec, pins hoặc verifier để ép PASS |
| [Q2.2c](CM4_Q22C_FIX_CODEX.md) · `c8ee137` | Sửa 24/24 regression, giữ 702/702 spans. 117/118 test đạt, assertion v2 cần cập nhật | Giữ số liệu gốc cho bốn xung đột tên án và HN-027. Hai tập nay chỉ là hồi quy |
| [Q2.3b](CM4_Q23B_INTEGRATION_CODEX.md) · `5bcc30c` | 188 PASS, 4 skip thiếu corpus pilot. OFF khớp base trên 6 tình huống. Khi có profile tăng 46–79 token trong benchmark | Engine đã nhận compact_case_profile. Chưa có CLI vận hành hoặc bằng chứng F1 |
| [Q2.3c](CM4_Q23C_OPERATIONS_CODEX.md) · `a667941` | CLI/config và restore đã tích hợp, OFF mặc định. Collector vẫn đọc O(N) mỗi checkpoint | Sáu test bị chặn vì tokenizer chat, hai lỗi cũ tái hiện trên base. Không dùng tokenizer reranker thay thế |
| [Q2.3d](CM4_Q23D_TELEMETRY_CODEX.md) · `0fc8c7a` | 64/64 test, 548 checkpoint và 128 đối chiếu benchmark khớp oracle | Metadata scan và persist còn O(N). Tạm dừng, không chặn B2 |
| Q3 · Citation target | Tạo giả thuyết sau Survey từ query case. Tách trực tiếp/lồng, liên kết nhiều need, không tự hợp nhất chỉ vì giống tên. Trong nhánh này chỉ gắn thông tin cho Review, không đổi search query hoặc mở cặp mới | Đo target bị gộp, tách sai, thiếu, trùng và chưa rõ. Selector không được xem annotation chấm điểm. Tách kết quả fixture khỏi target do model thực sự nhận diện |
| Q4 · Context enrichment | Thử T8 giữ writer snapshot, thêm có chọn lọc câu dẫn, attribution, header và đoạn ngoài batch. Tận dụng tool sẵn có trước khi thêm action. Khi vượt cap, giữ nguồn gốc và mở rộng theo yêu cầu | Đo riêng phần giữ được trong batch, phần bổ sung ngoài batch, số đọc lại và truncation. Không đánh dấu phần chưa hiển thị là delivered. Không dùng ±300 byte làm bằng chứng loại đoạn |
| Q5 · Đối chiếu | Đánh giá target, identity, attribution, mâu thuẫn và nguồn thứ ba trong một lượt khi đủ evidence. Giữ đường kiểm định danh và unresolved khi chưa đủ, không giả định xóa mọi release | Kiểm ref đúng án và target, không nhận shared quotation làm bằng chứng duy nhất. Báo chi phí, FP/FN mới và cũ sau đối chứng thật |
| Q6 · Kiểm tra lại | Thử riêng sau Q5. Chỉ kích hoạt nếu có evidence mới hoặc giả thuyết khác kiểm tra được. Đề xuất tối đa 1 lần mỗi cặp và target, chống lặp qua resume, vẫn chịu budget chung | Đo số kích hoạt, số đổi đúng/sai, chi phí tăng, số cặp không có tiến triển. Trigger trúng gold không phải TP phục hồi |

Dùng ca hồi quy `053591.txt` với `030760.txt` (nguồn 2008 và viện dẫn lồng 2007), `086229.txt` (chung quotation), `045501.txt` (đọc lặp), `024310.txt` với `064454.txt` (thông tin bị che) và `028250.txt` với `063754.txt` (trích lại nguồn). Không sửa gold vì nghi ngờ trùng corpus.

Audit ghi 15/21 need liên quan header và 5/21 có phụ thuộc thân văn bản xuyên batch, có thể giao nhau. T5–T7 giữ 114/123 đơn vị bắt buộc trong batch khi bổ sung 27 đơn vị ngoài batch. Vì vậy thử bổ sung trước khi cắt. Các số 14/14 target, hiệu quả R6, chi phí T7 và lợi ích recheck vẫn cần xác minh. Không coi 124/126 unresolved chưa gắn target là lý do hạ chuẩn verdict.

## 6. Retrieval Quality · Khôi phục B2 sau gián đoạn

[R1](CM4_R1_SHORTLIST_CODEX.md) đạt 36/36 test và khớp 86/86 search query khi tái dựng preparation. Còn giới hạn asset archive và cache bridge. [AG audit passage](CM4_PASSAGE_EVIDENCE_AG.md) đã có kết quả local tại `pipeline_v2/reviews/cm4_passage_evidence_audit_20261216/`. Giữ B0 Top 10 passage, pool 50 trong runtime.

| Mốc | Phạm vi | Tiêu chí và điểm dừng |
|---|---|---|
| R2.1 · `8be3ccc` | P1 giữ toàn bộ hit B0 của candidate case được giữ trong cùng search query | 44/44 test, 86/86 replay |
| R2.2 · `33bf8df` | [B4a + P1](CM4_R2_EVIDENCE_CODEX.md) chỉ bật tường minh offline | 49/49 test, 86/86 replay. 410/166/99 hit, tối đa 10 mỗi search query |
| [R2.3 · `4e028aa`](CM4_R23_EXPANSION_CODEX.md) | 9/9 test, 31/31 regression, 86/86 replay. Hai biến thể không thêm gold duy nhất trên nhóm hoàn chỉnh. Partial `006926` tăng 3/7 → 4/7 khi điền hết | Không đạt gate. Giữ B0. Một số đường đến gold bị mất dù số gold duy nhất không đổi |
| [R2.4](CM4_R24_BUDGET_CODEX.md) · `38ea65c` | Sáu biến thể không tăng gold ở nhóm hoàn chỉnh. Thử thay nhóm làm mất `030760.txt` ở E1 | Dừng tối ưu ngân sách, giữ B0 |
| R2.5 · `1832777` | Replay 86/86. E1 có `036378.txt` ở source hybrid hạng 37, dual union hạng 61, rớt cap 50. Còn 13 ánh xạ helper chưa rõ | Khác biệt passage, thứ hạng và quyền đọc cần kiểm riêng |
| [R2.6](CM4_R26_FUSION_CODEX.md) · `169ecc5` | 86/86 baseline khớp, ba biến thể không tăng gold. 601 document mới chưa có score | Giữ B0. Không dùng pool của các biến thể này |
| [R2.7a](CM4_R27A_BLIND_PASSAGE_AG.md) | 381 cặp mù. Trong các đường gold ngoài Top 10, agent chấm passage phù hợp nhưng rank thấp ở 14/24 Production và 10/10 E1 | Đây là chẩn đoán theo đường, không phải số án phục hồi. 55 mô tả do agent viết không làm đầu vào tự động |
| [R2.7b](CM4_R27B_INPUT_CODEX.md) · `a5fa871` | BASELINE khớp 86/86, 6.354 documents đúng thứ tự. 344 dòng gồm 216 READY và 128 IDENTICAL | 25.416 lượt cặp của bốn biến thể chưa kiểm token bằng đúng tokenizer. Lỗi hồi quy do thiếu tokenizer chat là asset khác |
| [AG phần A](CM4_R27B_PREPARATION_AG.md) | Inventory, evaluator và 8 test đã hoàn tất. 13 search query có 31 slot mơ hồ, 4 slot thuộc Top 10 | Giữ nguyên checkpoint và báo cáo cũ. Không suy ánh xạ từ text hoặc điểm trùng |
| [R2.7c](CM4_R27C_HARNESS_CODEX.md) · `015320c` | 26/26 test mock. Hai lỗi regression thiếu asset. Adapter thật chưa kiểm live | [R2.7c.1](CM4_R27C1_COMPAT_CODEX.md) kiểm tương thích, không thêm trần USD |
| [AG phần B](CM4_R27B_PART_B_AG.md) | Khớp 344/344 dòng. Thiếu tokenizer và transformers ở môi trường cũ. Giữ 13 mapping lịch sử UNKNOWN | Kế thừa artifact đã kiểm, không chạy lại phần A/B từ đầu |
| [R2.7c.1](CM4_R27C1_COMPAT_CODEX.md) · `6a34239` | 43/43 test và 63/63 regression. Siết đủ nhóm, CONTEXT và lineage alias | Kiểm lại dữ liệu B2 cũ ngoại tuyến. Không mở journal cũ bằng runtime mới |
| [R2.7d](CM4_R27D_B2_AG.md) · Đã chạy một phần | Tokenizer đúng revision, 25.416 cặp đã đo, max 1.170. Đủ 153 binding trước gửi | 100 SUCCESS, 23 alias, 1 INTENT và 29 pending. Không chạy lại hướng dẫn khởi tạo |
| [R2.7e](CM4_R27E_CONTINUATION_CODEX.md) · `c28e6b0` | 71/71 mock và 63/63 regression đạt. Hai đường phục hồi khớp oracle. Chưa kiểm Ed25519 thật. Phần A của AG chỉ xác định PRE_SEND_EVIDENCE |
| [Codex R2.7e.1](CM4_R27E1_REPLACEMENT_CODEX.md) và [AG B2](CM4_R27E1_B2_AG.md) | COMPLETE tại `1078845`, đã dùng replacement. Xem mục 6.4 |
| R4 | Phân tích trường hợp ngoài pool, cơ chế mở rộng có điều kiện | Không bịa điểm cho passage chưa chấm. Nếu cần retrieval/rerank mới, ghi yêu cầu thử nghiệm riêng cho AG |
| R5 | Thử search query theo target sau khi Q3 có contract ổn định | Là thí nghiệm mới vì thay đổi upstream. Không gộp vào so sánh R1–R3 |

Production hoàn chỉnh, E1 ghép cặp và partial `006926` có 473/203/124 cặp B0, còn 375/160/87 với B4a + P1. Hai nhóm hoàn chỉnh giữ 7/12 và 4/6 gold ở shortlist. P1 tăng số passage từ 405 lên 410 và 163 lên 166 so với B4a + P0. Kiểm riêng `064454.txt` và `092108.txt`. Bảo toàn passage cho cặp giữ lại chưa chứng minh model thấy cùng byte sau fit hoặc giữ nguyên kết luận.

B4d + P1 đạt 9/12 gold với 440 cặp và 4/6 với 238 cặp. Vượt 10 passage ở 16/51 và 11/21 search query. Các cực đại 20 và 19 chỉ là quan sát. Ước lượng theo số cặp chưa phản ánh chi phí thực. R2.2 đã phân bổ chi phí lịch sử theo request ID, còn bốn retry thiếu usage. Chi phí cặp mới, byte thực thấy sau fit và verdict mới vẫn chưa biết.

### 6.1. Giao diện chung cho Codex và AG

CLI R2.7b tại commit `a5fa871`, chạy từ root checkout Retrieval bằng venv repo. Xem `pipeline_v2/reviews/cm4_quality_r2_7b/AG_HANDOFF.md` cho lệnh xuất dữ liệu và `--tokenizer-dir`.

```powershell
& $python -B -m pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs --input <history.jsonl> --output <inputs.jsonl> --report <validation.json>
```

Các đường dẫn là placeholder. Dùng schema, adapter và sidecar ở commit builder. Mỗi dòng đầu ra ứng với một run × query case × search query × biến thể. Dùng các khóa `run_id`, `query_case_id`, `search_query_id`, `need_id`, `variant`, `status`, `reason`, `rerank_query`, `query_sha256`, `documents_sha256`, `document_count`, `source_refs`, `builder_version`. Phát hiện khóa trùng, không ghi đè. SHA-256 query tính trên UTF-8 nguyên văn. Digest danh sách documents dùng SHA-256 trên JSON array các chuỗi theo đúng thứ tự, UTF-8, ensure_ascii=False, separators=(',', ':') và không thêm newline. Giữ mapping thứ tự → hit_ref, nguồn, span ở sidecar host. Không đổi fingerprint lịch sử.

| Variant | Nội dung |
|---|---|
| BASELINE | Chuỗi reranker thực trong admission lịch sử, phải khớp hash khi có |
| PROPOSITION | Search query đã duyệt và proposition có căn cứ, bỏ phần lặp |
| CONTEXT | PROPOSITION cộng ngữ cảnh pháp lý liên quan trong nguồn query case |
| ATTRIBUTION | CONTEXT cộng căn cứ xác định chủ thể và phân biệt viện dẫn lồng khi có |

Status gồm READY, IDENTICAL, UNKNOWN và INVALID. READY chỉ xác nhận dựng được chuỗi offline. IDENTICAL ghi biến thể trùng và không tính thành phép thử mới. UNKNOWN giữ phần thiếu bằng chứng, INVALID ghi sai ràng buộc. Không hợp thức hóa dữ liệu thiếu bằng baseline. Đầu vào scorer chỉ gồm query và documents. Mọi hash, refs, trạng thái và phiên bản ở host.

### 6.2. B2 · Quyền vận hành và tiêu chí quyết định

- Cả hai bên dùng đầu ra R2.7b mục 6.1 và admission order. Định danh logic gồm run, query case, search query, need, variant, hash query, digest documents và cấu hình scorer. Tách ID attempt vật lý, mapping theo index và kết quả. Không gửi gold, hash, metadata tổ chức thử nghiệm vào nội dung model.
- Chỉ Production_complete, giữ nguyên hai run PROD_SELECTED10_EVFIX (23 search query) và PROD_CONTINUE_C74BFD (28 search query) theo inventory, không gộp ID. Gồm 016438.txt (6), 024310.txt (4), 028250.txt (13), 038947.txt (15), 053591.txt (13). Tổng 51 search query, 3.847 documents mỗi biến thể. Chạy BASELINE mới, PROPOSITION chính và CONTEXT bổ sung, cùng pool tối đa 50, passage, model 0.6B, GPU L4, batch 8, cap 8192, Top 10. Không chạy ATTRIBUTION, E1, partial, retrieval mới, Survey hay Review.
- 153 lượt logic, 11.541 cặp trước khử trùng. Dự kiến 51 + 50 + 23 = 124 request vật lý, 9.437 cặp khi 29 lượt trùng đủ điều kiện dùng lại. Chỉ tái sử dụng receipt SUCCESS cùng phép đo, mapping và signature. Không máy móc dùng tổng dry-run làm số gửi. Không dùng score lịch sử thay BASELINE. Tính trước counters kỹ thuật theo signature thực, gồm padded tokens và batches. Không có trần USD hay yêu cầu duyệt giá, không triển khai hard deadline mới. Theo dõi chi phí và thời gian kể cả lỗi.
- Giữ nguyên checkout, môi trường, bundle, pins, journal và mọi receipt B2 tại commit gốc. Chỉ dùng code mới trong thư mục continuation được liên kết một-một với phép đo gốc.
- Không retry tự động, một request in-flight. Dừng khi lỗi đầu tiên, UNKNOWN mới, sai binding, receipt bất thường hoặc nguy cơ trùng. Giữ journal và đối soát bằng call ID. Ngoài ngoại lệ B tại mục 6.3, không gửi lại, không fresh lại để vượt lỗi. Ghi riêng 13 mapping cũ chưa xác định, chỉ cần chứng minh mapping mới cho Production.
- So baseline mới với lịch sử 7/12, báo drift. Chỉ cân nhắc áp dụng nếu tăng gold duy nhất so với baseline mới, không mất gold theo từng query case, không sai binding. Khi baseline khớp, mục tiêu ít nhất 8/12. Báo riêng cả hai so sánh. Không suy F1 cuối hoặc tự bật runtime.

### 6.3. Điều kiện phục hồi B2

Dữ liệu chuẩn tại `pipeline_v2/reviews/cm4_r27d_b2_20261217/` ở main. Attempt `4266aac9d0fc42a1aabe0a30dd512143`, run `PROD_CONTINUE_C74BFD`, query case `028250.txt`, search query `aeb75026889a1d6d75c788b09a098269aa71995e70d6378765725768057b3cf2`, BASELINE. Reservation 89 pairs, 12 batches, 39.735 padded tokens đã nằm trong INTENT, chưa tính vào SUCCESS.

1. AG xác minh đã dừng writer, lưu bản sao nhất quán cả SQLite/WAL và sidecar, đối soát backend. Không gọi status/collect/resume có thể ghi vào gốc. Codex mô phỏng độc lập. Dùng đúng commit gốc để đọc thuật toán admission và fingerprint.
2. Xác minh đủ 51 nhóm × 3 biến thể, 100 receipt và 23 alias theo cả hai phiên bản signature. Đủ 41 BASELINE, 40 PROPOSITION, 19 CONTEXT vật lý. Giữ riêng 7.610 cặp, 998 batches, 2.824.552 raw và 3.891.263 padded tokens đã hoàn thành. Không xóa reservation hoặc ghi phí UNKNOWN bằng 0.
3. Phân loại 101 theo bảng. Không suy chưa gửi chỉ từ thiếu file, restart hay backend không còn task.

| Bằng chứng | Xử lý |
|---|---|
| Receipt hợp lệ, đúng request và ánh xạ | Kế thừa vào continuation, không gửi lại |
| Có submission hoặc call ID đã xác minh | Chỉ collect theo call ID. Chưa có kết quả hợp lệ thì dừng |
| Chứng minh dừng trước gửi | Giữ INTENT gốc, ghi quyết định riêng, thực hiện lần gửi đầu tiên trong continuation. Không tăng retry budget |
| Chỉ INTENT đúng dấu vết phần A, thiếu proof chưa gửi, đủ kiểm tra B bên dưới | Cho phép AG dùng duy nhất một lượt thay thế qua R2.7e.1 |
| Có admission thiếu call ID, nghi còn in-flight, mâu thuẫn hoặc thiếu kiểm tra khác | BLOCKED_UNKNOWN, dừng toàn bộ |

4. Chỉ AG dùng công cụ mới đã qua test trên bản sao cách ly. Phải có liên kết tới snapshot cha, khóa chống chạy hai lần, journal con bền vững và dry-run độc lập khớp. Nếu dùng B hoặc xác nhận chưa gửi, dự kiến còn 24 request, 6 alias, 1.827 cặp, 242 batches và 1.005.272 padded tokens. Nếu 101 có receipt hợp lệ, còn 23 request, 6 alias, 1.738 cặp, 230 batches và 965.537 padded tokens. Tính lại từ từng arm và signature. Không dùng con số dự kiến thay proof.
5. Giữ riêng số intent, số lần thực sự gửi, reservation, receipt và unknown. Không cấp lại 124 lượt cho thư mục con. Đóng băng kết quả hợp nhất đủ 153 lượt, 124 receipt vật lý và 29 alias đã xác minh trước khi evaluate và đọc gold. Mọi sai lệch phải được giải thích trước khi kết luận.
#### Quyết định B ngày 18/12/2026

Người dùng chấp nhận nguy cơ tính trùng đúng một request. R2.7e.1 phải xác minh [định danh và SHA-256 đã duyệt](CM4_R27E1_REPLACEMENT_CODEX.md), đối soát lại trạng thái và loại trừ dấu hiệu gửi mới trước khi cấp quyền. Thiếu chứng minh chưa gửi không đồng nghĩa với FAILED_SAFE. Giữ nguyên INTENT cha, hạch toán riêng UNKNOWN của 101 cùng reservation 25.219 raw và 39.735 padded. Không yêu cầu issuer xác nhận điều chưa biết. Giữ nguyên kiểm proof cho đường R2.7e.

Tiêu quyền bền vững trước network. Gửi thay thế trước, chờ receipt hợp lệ rồi mới đi tiếp. Sau khi gửi thay thế, dùng kết quả thay thế cho lượt logic này. Nếu kết quả gốc về muộn, lưu cả hai và đối soát chi phí, không chọn theo score. Khi có bất thường thì dừng. Tổng tối đa kể cả 101 có thể đã gửi là 125 request, 9.526 cặp, 1.252 batches, 3.615.247 raw và 4.936.270 padded tokens. Đây là giới hạn rủi ro, không phải usage đo được.



### 6.4. Nghiệm thu B2 ngày 18/12 và đề xuất tiếp theo

Gói local `pipeline_v2/reviews/cm4_r27e1_b2_run_20261218/`, kiểm 17/17 checksum. 124 receipt được chọn và 29 alias. Không còn UNKNOWN mới. Attempt 101 gốc vẫn UNKNOWN, không cộng reservation vào usage đã biết. Tổng đo theo cửa sổ Modal hai đợt là 0,31872130 USD, chưa phân bổ từng call.

| Biến thể | Recall@10 micro | Macro | MRR | Cặp Review dự kiến |
|---|---:|---:|---:|---:|
| BASELINE | 7/12 | 0,75 | 0,252159 | 473 |
| PROPOSITION | 7/12 | 0,75 | 0,243788 | 467 |
| CONTEXT | 8/12 | 0,80 | 0,242008 | 457 |

BASELINE khớp 12 best rank lịch sử. CONTEXT đạt gate shortlist nhờ 053591.txt thêm 036378.txt (17 → 10). Bốn gold giữ Top 10 nhưng tụt hạng gồm 064454.txt, 030760.txt, 038147.txt và 033345.txt. Theo per_search_query trong evaluation_output.json, đếm từng baseline_refs vắng trong variant_refs cùng search query cho CONTEXT được 262/510, trải trên 51/51 search query. Không có identical control cho CONTEXT so với BASELINE.

### 6.5. R3.1 đã duyệt ngày 18/12 · Đối chiếu shortlist và Review lịch sử

Chọn CONTEXT để kiểm tiếp với BASELINE. Dừng phát triển PROPOSITION riêng, giữ dữ liệu của nó khi kiểm toàn vẹn B2. Hai nhiệm vụ dưới đây bắt đầu độc lập. Phạm vi chỉ gồm năm query case Production và hai run ở mục 6.2. Không inference, retrieval/rerank mới, chuẩn bị campaign, deploy, sửa production hoặc tiếp tục B2.

| Bên | Câu hỏi | Sản phẩm |
|---|---|---|
| [Codex](CM4_R31_SHORTLIST_CODEX.md) | Có thể tái dựng đúng shortlist, evidence và thứ tự giao Review từ B2 tới đâu? | CLI offline, test, báo cáo và contract xuất bảng |
| [AG](CM4_R31_REVIEW_AG.md) | Vì sao Review cũ mất TP, thêm FP, đọc lặp hoặc tốn tài nguyên? | Audit độc lập gồm hành trình 12 gold, từng FP, ledger chi phí và bản đồ evidence thực nhận |

**Khóa chung.** Ghép theo run_id, query_case_id, search_query_id, need_id, candidate_case_id, giữ riêng variant. Bổ sung hit_ref, thứ tự, hash và offsets cho từng passage khi có nguồn. Giữ ánh xạ nhiều dòng tới target, request và attempt. Thiếu khóa ghi UNKNOWN, không nối theo tên án hoặc thứ hạng. Báo riêng bốn mức gồm hit, candidate case theo search query, cặp need–candidate case duy nhất và cặp query case–candidate case để chấm gold. 473 và 457 là tổng số candidate case phân biệt trong từng search query. Không dùng chúng làm số request.

**Đối chiếu sau khi cả hai hoàn tất.** AG giữ bản audit độc lập kèm checksum trước khi dùng CLI Codex trên bản sao chỉ đọc. So theo từng khóa, báo cả hai chiều không ghép được. Kiểm trước BASELINE B2 với lịch sử, sau đó đo delta CONTEXT. Lần riêng 053591.txt → 036378.txt, bốn gold tụt hạng, 016438.txt → 026334.txt và mọi TP/FP lịch sử. Tách thay đổi cơ hội đọc, evidence thật và tác động chưa biết. Không chuyển verdict hoặc usage lịch sử sang CONTEXT.

**Điều kiện đề xuất R3.2.** Cả 51 nhóm khớp refs theo thứ tự, không mất provenance, giải trình mọi chênh lệch với lịch sử, xác định được đầu vào và trạng thái Review chung trước điểm phân kỳ. Nếu chỉ khôi phục được shortlist, báo rõ lớp thiếu và đề xuất phép thử cô lập. Nếu thiếu bằng chứng về input hoặc state, dừng trước inference. Giữ các phần audit đã hoàn thành.

**R3.2 chưa được cấp quyền.** Khi đủ bằng chứng, thiết kế hai lượt Review độc lập có cùng phiên bản, Case Profile OFF, cùng Survey và thứ tự search query cố định. Chỉ đổi đầu vào reranker qua kết quả đã khóa. Tách replay cố định khỏi chạy toàn pipeline vì Review có thể tác động search query tiếp theo. Đo theo mục 7, so từng TP, FP, FN và phí. Chỉ xét Q3 và thử kết hợp sau khi tách được tác động. Mẫu này đã dùng để chọn CONTEXT, cần xác nhận trên tập độc lập trước khi khái quát.

### 6.6. Kết quả Phần B và kế hoạch đã duyệt ngày 19/12

Bắt đầu đồng thời R3.1.1, Q3.1 và phần kiểm độc lập của AG. Sau commit R3.1.1, nhánh Retrieval tiếp tục R3.1.2. AG kiểm từng CLI khi có bàn giao. Giữ riêng hai nhánh, không tích hợp runtime hoặc mở campaign.

Nguồn local tại pipeline_v2/reviews/cm4_r31_reconciliation_20261219/ gồm REPORT_FINAL.md, RECONCILIATION.csv và 19 checksum đã kiểm. CLI b52f366 tái dựng 153 lượt, 124 receipt và 29 alias khi bỏ đầu vào evaluation tùy chọn. So độc lập khớp 102/102 shortlist, BASELINE khớp 510/510 hit lịch sử. Bản chẩn đoán bỏ BOM cho hai CSV giống từng byte. Lệnh đầy đủ trên file gốc vẫn INVALID. Sáu mapping lịch sử UNKNOWN do trùng văn bản và điểm giữ nguyên nhãn lịch sử.

- 693 dòng delta gồm 236 mất, 220 thêm và 237 chung. RECONCILIATION.csv thêm 4 dòng ngoài Top 10 cả hai phía. Không dùng 697 làm mẫu số delta. Cả 693 dòng thiếu metadata evidence đầy đủ. Không lấy hit_ref làm quyền đọc.
- CONTEXT còn đủ 4 TP và 7 FP lịch sử trong shortlist. 053591.txt → 038147.txt mất search query từng dẫn tới TP. 036378.txt mới có cơ hội vào Review. F1 mới UNKNOWN.
- 125/125 episode lặp đổi need, 89 đổi span và 3/4 TP chỉ xuất hiện ở lượt sau. Không cache verdict theo cặp query case và candidate case. 52 lượt sau một kết luận dương và 20 lượt không thêm byte là nhóm cần kiểm, tổng phí quan sát 0,023922 USD. Chưa gọi đây là mức tiết kiệm.
- Giữ gold theo ID chính thức. Ba FP nghi trùng bản thể 050745.txt, 003821.txt, 004608.txt vẫn là FP khi chấm chính. Báo riêng phân tích độ nhạy sau kiểm độc lập, không đổi nhãn, gộp ID hoặc dùng kết quả phụ để chọn policy.

| Mốc offline đã duyệt | Phụ thuộc | Điều kiện bàn giao |
|---|---|---|
| [R3.1.1](CM4_R31_FOLLOWUP_RETRIEVAL.md) | b52f366 | Chỉ sửa reader evaluation, AG kiểm file nguyên byte |
| R3.1.2 | Sau commit R3.1.1 | Kiểm nguồn để dựng phiên Review, báo rõ lớp nào còn thiếu |
| [Q3.1 offline](CM4_Q31_REVIEW_OFFLINE.md) | 0fc8c7a, độc lập Retrieval | Prototype kiểm evidence và kiểm tác động 72 lượt, không chỉnh runtime |
| [AG](CM4_R31_FOLLOWUP_AG.md) | Audit độc lập bắt đầu trước, xác minh CLI sau bàn giao | Đối chiếu đúng nguồn, lỗi và chi phí. Không tự mở R3.2 |

**Đã chốt thứ tự đo, chưa duyệt inference.** Giữ năm query case để so trong mẫu. Nếu tái dựng được cùng đầu vào trước phân kỳ, chạy mới cả BASELINE và CONTEXT với cùng Review gốc và Case Profile OFF sau khi được giao. So riêng Review cải tiến trên BASELINE trước khi kết hợp. Không thay hai biến cùng lúc hoặc tăng Top 10. Nếu không tái dựng được, trình phương án đo cô lập cùng giới hạn trước khi xin chạy. Không dùng lịch sử thay đối chứng mới. Không đặt trần USD. Chưa cấp quyền vận hành.

#### Cập nhật sau bàn giao ngày 19/12 · Chờ kiểm dữ liệu thật

[AG kiểm ba CLI](CM4_R31_FOLLOWUP_AG.md). R3.1.1 đã sửa BOM trong nhánh Retrieval, R3.1.2 kiểm replay observation bằng fixture, Q3.1 đã kiểm trace lịch sử và prototype. Không coi test mock là kiểm chứng B2 thật.

- Nguồn scored_passages trong events.sqlite3 có open_ref và origins cho 3.847/3.847 passage. Đây là phát hiện bổ sung cho bảng delta cũ. Chưa chứng minh đủ producer hoặc quyền mở. Năm nhóm đầu có snapshot sạch, 46 nhóm sau chịu ảnh hưởng Review trước. Tách kiểm observation từng nhóm khỏi khả năng tái hiện chuỗi state.
- 72 lượt đều đổi context, 32 đổi vòng đời yêu cầu đọc. Bỏ thẳng 52 lượt sau kết luận dương vi phạm contract kết thúc search query. Tác động khi thiết kế lại vẫn UNKNOWN. Không cắt lượt hoặc ghi tiết kiệm. Phân biệt 110 episode khác span trong pool với số 89 từng báo trước đó.
- Đính chính kết luận trùng bản thể theo audit độc lập. 050745.txt có bằng chứng mạnh cùng quyết định với 030760.txt. 003821.txt và 004608.txt trùng nhau, khác 063754.txt. Cả ba vẫn là FP theo ID chính thức. Không dùng nhãn này làm đầu vào prototype.

### 6.7. Nghiệm thu kiểm chứng AG ngày 19/12

Gói local `pipeline_v2/reviews/cm4_r31_ag_checkpoint_verification_20261219/` đã kiểm 30/30 checksum. R3.1.1 đạt. R3.1.2 chưa có capture đủ điều kiện. Q3.1 khớp fixture và 72 trace hiệu suất, chưa đo gợi ý trên 473 episode thật. [Phân công offline đã duyệt](CM4_R32_OFFLINE_PROPOSAL.md). Chưa giao chạy mới. Các dòng chờ kiểm trong mục 6.6 ghi trạng thái trước đợt này.

**Bốn quyết định đã chốt ngày 19/12**

1. R3.2a dùng cm4-b2-pool-scored-v1 với pool và điểm B2 đã khóa. Không chạy lại Retrieval.
2. Pilot kỹ thuật 5 search query đầu, mỗi query case một nhóm, rồi mở rộng tới tổng 51 nhóm nếu đủ điều kiện. Chỉ chốt thứ tự. Cả hai lượt chạy thật đều chưa được cấp quyền.
3. Q3.1.1 chạy song song R3.2a, giữ ADVISORY_ONLY. Đối chứng Retrieval sau này giữ advisory OFF và Case Profile OFF.
4. Chỉ kiểm 12 thao tác bằng replay offline. Hoãn 60 lượt cần đổi contract và 303 lượt cần thiết kế lại. Không xóa request hoặc ghi nhận tiết kiệm khi thiếu bằng chứng.

### 6.8. Kết quả AG và bốn quyết định đã duyệt ngày 19/12

Kiểm 7 checksum tại cm4_r32a_ag_verification_20261219/ và 15 tại cm4_q311_ag_verification_20261219/ trong pipeline_v2/reviews/. [Phạm vi đã duyệt R3.2a.1, Q3.1.2 và kiểm chứng AG](CM4_R32A1_Q312_FOLLOWUP.md).

- Retrieval chính thức INCOMPLETE, 0/51 nhóm. State CLI trả DIAGNOSTIC_ONLY, 5 UNKNOWN do bước tĩnh bị chặn. Kết quả chẩn đoán bỏ kiểm ID khớp 51 BASELINE, không dùng để duyệt pilot.
- Review trên 473 episode có 2.911 evidence rows, 925 grant, 0 candidate bounded grant, 1.041 tín hiệu và 978 trường hợp thiếu target. 52 episode có đề xuất đọc, nhưng 0/3 FN đã vào Review có đề xuất. Không suy rằng không có quyền đọc trong runtime chỉ từ dữ liệu export. Không đổi nhãn FP hoặc tích hợp advisory.
- 12 lượt lịch sử thiếu đối chứng, fixture bỏ trực tiếp khác state cả 12. Đóng hướng bỏ thẳng thao tác. Giữ hoãn 60 và 303 lượt. Chưa chứng minh khoản tiết kiệm nào.

1. Codex Retrieval sửa bốn vấn đề tương thích R3.2a.1, kiểm độc lập bằng fixture, không hạ guard.
2. Codex Review triển khai Q3.1.2 song song, chỉ offline và ADVISORY_ONLY. Không tích hợp vào pilot, không chặn pilot.
3. Dừng hướng bỏ trực tiếp 12 thao tác, giữ hoãn 60 và 303 lượt.
4. Người dùng cấp riêng cho AG quyền prepare và chạy inference [pilot kỹ thuật R3.2b](CM4_R32B_PILOT_AG.md) khi đạt điều kiện kỹ thuật và runtime. Không cần xin lại quyền trong phạm vi này. Không trần USD, giữ model và production. Chỉ 5 nhóm đầu × 2 biến thể. Dừng trước nhóm thứ hai của mọi query case. Mở rộng đủ 51 nhóm cần quyết định riêng.

Quyền này thay trạng thái chưa duyệt trong tài liệu trước chỉ cho pilot trên. B2 đã đóng. Quyền chạy không xác nhận công cụ đã sẵn sàng.

### 6.9. Đối chiếu R3.2a.1 và Q3.1.2 ngày 19/12

Đã kiểm 6/6 checksum của cm4_r32a1_ag_verification_20261219 và 11/11 của cm4_q312_ag_verification_20261219 dưới pipeline_v2/reviews/. [Phân công đã duyệt](CM4_R32A2_RUNNER_Q313.md). Quyền AG ở mục 6.8 giữ nguyên.

1. Codex Retrieval triển khai liên tục R3.2a.2, R3.2b.1 và R3.2b.2 theo thứ tự. Kiểm độc lập, commit, push và bàn giao riêng từng mốc. Không chờ người dùng xác nhận giữa các mốc. Nếu có lỗi ảnh hưởng mốc sau, xử lý lỗi trước khi tiếp tục phần phụ thuộc.
2. Codex Review triển khai Q3.1.3 offline song song. Không dùng kết quả nhánh này để thay đổi pilot. Giữ Review gốc, Case Profile OFF và advisory OFF.

AG kiểm từng checkpoint khi nhận được. Chỉ AG được prepare và chạy sau khi đủ điều kiện mục 6.8. Giới hạn 5 nhóm đầu × 2 biến thể. Không tự mở rộng 46 nhóm sau.

- Retrieval còn lỗi chọn bảng code pin ở cả hai đường compat.py. Kết quả 51 nhóm và 10 phiên mô phỏng trong chẩn đoán chưa đủ để nghiệm thu CLI. Còn thiếu runner, import prefix bền vững, kiểm phạm vi trước network, admission, quyền đọc và receipt theo payload cuối. Chưa prepare hoặc inference.
- Q3.1.2 đã kiểm 473 episode. 442 grant read_passage_attribution trên 327 candidate case không suy ra quyền đọc paragraph tùy ý. Trong 149 gợi ý có 104 ở query case và 45 ở candidate case. Không định vị được pinpoint lịch sử, không đề xuất đọc cho 3 FN đã vào Review. Tiếp tục tách kiểm chất lượng khỏi pilot. Không bỏ 12 thao tác. Hoãn 60 và 303 lượt.

### 6.10. Kiểm chứng 20/12 · Pilot chưa qua prepare

Đã đối chiếu 18 checksum thuộc bốn gói AG ngày 20261220. R3.2a.2 tại 95c9141 khớp 51/51 nhóm, 510 refs mỗi phía và 5 prefix cho 10 phiên mô phỏng. R3.2b.1 tại b108ce4 đạt kiểm mock. R3.2b.2 tại 2e852b4 bị chặn do code pin, chưa preflight thành công, chưa seal, chưa gọi provider. [Điều tra và phạm vi đã duyệt](CM4_R32B3_RUNTIME_PINS.md). Quyền AG tại mục 6.8 giữ nguyên.

**Ba quyết định ngày 20/12**

1. Dùng nhánh codex/r32b-runtime-compat từ 56235d5, không nhập toàn bộ nhánh Retrieval thử nghiệm.
2. Kiểm tương thích R3.2b.3a trước. Khi cả ba phiên bản đạt yêu cầu, tiếp tục ngay R3.2b.3b với ba worker cách ly. Mỗi mốc có commit, kiểm độc lập và bàn giao riêng. Không cần xin lại xác nhận giữa hai mốc. Nếu chưa chứng minh được tương thích, báo blocker và không hạ guard.
3. Tạm dừng phát triển advisory. AG kiểm độc lập reference offsets và đánh giá mù 45 gợi ý song song. Không dùng kết quả audit làm điều kiện chạy pilot khi advisory OFF.

Q3.1.3 tại c039e3c kiểm 473 episode. 033345 và 064454 dừng ở NO_SIGNAL. 030760 có tham chiếu đoạn nhưng thiếu liên kết chủ thể và quyền tương ứng. Trong 104 gợi ý phía query case, 61 từng được giao, chưa chứng minh còn hiển thị hoặc có thể bỏ. Cả 45 gợi ý phía candidate case thiếu nhãn usefulness độc lập. Không dùng nhãn suy luận làm gold, giữ đóng hướng cắt 12 lượt và hoãn 60/303.

### 6.11. R3.2b.3a dừng tại POST_FIT_LITERAL_DELIVERY

Đã kiểm 2 checksum của cm4_r32b3a_ag_verification_20261220 và 7 của cm4_q313_ag_blind_audit_20261220. CLI tại 21be012 trả exit 2. Cả ba phiên bản khớp pin nhưng lỗi khi fitter thử nghiệm loại cả bốn excerpt và nhận receipt thành công. state.delivered từ 1 lên 5. Đây là phản ví dụ tổng hợp. Chưa kết luận run thật có lỗi tương tự. Điều kiện 3b thất bại, không prepare hoặc gọi provider. [Phân công đã duyệt](CM4_R32B4_DELIVERY_GATE.md).

1. Codex thử guard bên ngoài ba runtime, chỉ fixture/mock, giữ nguyên mã nguồn và pin lịch sử.
2. AG đồng thời kiểm toàn bộ lịch sử delivery trên năm ledger, gồm prefix Survey, Review, TP/FP/FN và 61 đoạn từng được host ghi đã giao. Không đợi CLI mới để lập kết quả độc lập.
3. Tiếp tục dừng advisory và R3.2b.3b. Quyền pilot có điều kiện vẫn giữ nguyên nhưng chưa đủ điều kiện prepare. Không tự chuyển sang migration hoặc mở pilot sau khi riêng một bên kiểm đạt.

AG chấm mù 2 hữu ích (1 TP, 1 TN hoặc ngoài danh sách), 43 dư, 0 chưa rõ. Không có gợi ý cho ba FN đã vào Review. 31/45 đoạn bắt đầu và 30/45 kết thúc giữa từ. 43 mảnh query case chưa xác định trước đó chỉ gồm 308 byte định dạng hoặc tiêu đề. 61 đoạn được host ghi từng giao chưa chứng minh đã xuất hiện trên wire. Không tự xóa request. Giữ advisory OFF.

Đính chính 030760.txt theo AUDIT_SUMMARY.json. Khoảng [21620,22059) thuộc đoạn [43]. Đoạn [23] là [9686,10139), đoạn [24] là [10139,10853) trên nguồn đã kiểm. Cả hai vẫn ngoài grant [1874,2346). Không sửa artifact đã khóa.

### 6.12. Kết quả R3.2b.4 và audit delivery ngày 21/12

Đối chiếu 6/6 checksum của cm4_r32b4_ag_delivery_audit_20261221. Hai CSV thô chứa cả 366 request cha của 038947.txt. Sau loại trùng theo query case và request ID, còn 1.733 request logic, 1.735 attempt và 5.650 lượt ref. Không phát hiện ref thiếu hoặc thay đổi so với body lưu trong attempt.json. 224 request và 340 ref trong năm prefix đều khớp. Sáu response malformed vẫn có evidence trên body khớp theo audit, trong đó một request không ghi ref. Phân biệt nhận response với chấp nhận action. 61/61 đoạn query case từng giao có trong lịch sử nhưng không còn hiển thị tại cutoff. Không dùng kết quả này để cắt đọc lại hoặc khẳng định model sử dụng đoạn đó.

Guard b7305b0 đạt 66/66 probe và 9/9 regression trên ba runtime trong fixture. Đường ModalQwenTransport khác durable_api_transport của runner 2e852b4.

### 6.13. Quyết định ngày 21/12 sau audit

1. Bắt đầu [R3.2b.5](CM4_R32B5_OPENROUTER_GUARD.md) offline. Codex kiểm bằng mock tại biên HTTP. AG đối chiếu trên dữ liệu đã khóa và tokenizer đã pin.
2. Khi hai báo cáo cùng xác nhận đủ điều kiện trên cả ba runtime cho cùng bản code, Codex tiếp tục R3.2b.3b, giữ guard trong từng worker. Không cần xin lại quyền giữa các mốc. Thiếu bằng chứng hoặc kiểm tra thất bại thì dừng phần phụ thuộc.
3. Sau nghiệm thu runner tích hợp, AG được prepare gói mới và chỉ execute khi preflight, verify và seal đạt theo [phạm vi đã duyệt](CM4_R32B_PILOT_AG.md). Giới hạn 5 nhóm đầu × 2 biến thể, không tự mở rộng 46 nhóm sau.
4. Giữ advisory OFF và không migration. Trả bằng chứng để sửa lỗi trong phạm vi đã duyệt. Nếu có blocker kiến trúc cần đổi phương án, trình quyết định trước khi đổi. Các điều kiện dừng khi vận hành vẫn có hiệu lực.

## 7. Đối chứng, cách tính và quyết định

Dùng tên cấu hình sau để tránh nhầm với E1-Compact Survey. Cả bốn cấu hình giữ cùng Survey, model, corpus, chunk, reranker và giới hạn vận hành trừ biến đang thử.

| Cấu hình | Shortlist | Review | Câu hỏi |
|---|---|---|---|
| Đối chứng | Base | Base | Chất lượng và tài nguyên của base hiện hành là bao nhiêu? |
| Chỉ Review | Base | Phiên bản Q đã chọn | Trên cùng cơ hội đọc, có giảm FP và phục hồi FN không? |
| Chỉ shortlist | Phiên bản R đã chọn | Base | Thêm candidate case có dẫn đến TP thật hay thêm FP? |
| Kết hợp | Phiên bản R đã chọn | Phiên bản Q đã chọn | Có lợi ích tăng thêm so với từng hướng và chi phí chấp nhận được không? |

1. Chốt trước biến can thiệp, phiên bản, điều kiện dừng, tiêu chí chất lượng, giới hạn kỹ thuật và kế hoạch phân tích. Chạy hai hướng riêng trước. Chỉ thử kết hợp khi kết quả riêng đủ căn cứ. Nếu dùng chung bằng chứng frozen thì xác minh hash, ID và điểm phân kỳ đầu tiên. Không giả định kết quả downstream cũ sau phân kỳ.
2. Tách phát triển và đánh giá theo query case, giữ mọi run cùng ID trong cùng nhóm. Tập lịch sử đã được xem nhiều lần chỉ dùng phát triển. Dữ liệu mới độc lập do AG chọn khi được giao vận hành. Không dùng lại campaign/pins cũ để áp code mới, không fresh lại query case đã có inference chỉ để thử bản sửa. Dùng lại artifact tương thích theo quy trình được phép, nếu không tương đương ghi rõ thiếu đối chứng.
3. Báo theo query case, tổng micro và macro, mẫu số, run dở riêng. Đếm gold duy nhất trong pool, shortlist, opened, TP cuối. Review conditional recall = TP trên gold đã mở khi cùng tập hợp chấm. F1 micro = 2TP/(2TP+FP+FN). Báo FP mới, FN mới, TP phục hồi và TP mất theo ID. Tách target coverage, attribution và context recall theo annotation khỏi gold COLIEE.
4. Tính attempts vật lý, retry, repair, unknown, input/output, CPU, wall time, thời gian transport, cache, phí OpenRouter và Modal riêng. Không cộng latency song song thành wall time. Dùng cùng cơ sở giá cho hai vế. Phí/TP chỉ khi TP > 0. Báo chênh phí trên mỗi TP tăng thêm nếu số TP tăng. Không tính dừng sớm hay thiếu evidence là tiết kiệm.
5. Loại phương án vi phạm provenance, mất cặp do lỗi, rò gold, vượt guard hoặc không tái hiện được. Ưu tiên F1 và recall cuối, kiểm precision cùng lỗi nghiêm trọng. Nếu có đánh đổi, báo rõ số án đúng tăng/mất, FP, mức tăng phí và thời gian. Không tự đặt ngưỡng chấp nhận thay người dùng. Nếu chất lượng tương đương, ưu tiên ít tài nguyên và đơn giản hơn. Không chọn mặc định từ mẫu nhỏ hoặc chỉ từ oracle.

## 8. Bàn giao

Mỗi mốc ghi rõ base, file thay đổi, script/lệnh chạy thực tế, kết quả, evidence theo request, lỗi còn lại và bước được phép tiếp theo. Phân loại MEASURED, REPLAYED, SIMULATED, MANUALLY_VERIFIED, INFERRED, UNKNOWN. Không gửi credential, corpus hoặc ledger lớn vào Git.

Codex chỉ triển khai nền và kiểm local bằng fixture/mock. AG chịu trách nhiệm [vận hành](../CM4_AG_RUNBOOK.md) và [giám sát](../CM4_AG_MONITORING.md) khi được giao chạy thật. Quyền pilot hiện hành theo mục 6.8. Xem thêm [kế hoạch hiệu năng cũ](CM4_REVIEW_EFFICIENCY_CODEX.md) và [Citation Review](CM4_CITATION_REVIEW_CODEX.md) để tra cứu. Không tự nhập các thay đổi từ hai kế hoạch cũ.
