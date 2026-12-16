# Prompt AG · Passage Evidence Preservation Audit

Chạy ngay audit offline này song song với Q2.1 và R1. Không chờ code mới. Trả lời liệu có thể giảm số cặp hoặc đưa thêm candidate case gold vào Review mà vẫn cung cấp được những passage quan trọng của các cặp giữ lại.

## 1. Phạm vi, dữ liệu, giới hạn

Checkout `E:/Git/coliee-case-retrieval`. Đọc AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md và [kế hoạch hai hướng](CM4_QUALITY_EXPERIMENTS_CODEX.md). Base kỹ thuật `f9c1ce48657b69310db10ee5475dcdac61e7fac2`. Đối chiếu từng lịch sử với đúng phiên bản, không coi replay là run mới trên base này.

Đọc dưới `pipeline_v2/reviews/` tại main

- `cm4_adaptive_shortlist_offline_20261216/` gồm REPORT, POLICY_CONFIG, BASELINE_DIFF, POLICY_SELECTIONS, GOLD_DELTA, PER_QUERY_CASE, QUALITY_COST_FRONTIER, SCRIPTS/shortlist_policies.py và script đánh giá.
- `cm4_quality_funnel_audit_20261216/` gồm RUN_INVENTORY, GOLD_JOURNEY, RESULTS/extracted_runs.json.
- `cm4_review_decision_audit_20261216/REVIEW_DECISIONS.csv` và `cm4_review_token_audit_20261215/REQUEST_LEDGER.csv`. Dùng trace, admission, manifest, evidence, payload cuối, receipt và action gốc để xác minh. Đọc `DualSearch.finish`, consumer hits và cách khôi phục alias. Dữ liệu của audit cũ chỉ là chỉ mục để tra cứu.

Chỉ ghi trong `E:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_passage_evidence_audit_20261216/`. Dùng `.venv/Scripts/python.exe -B`. Không sửa audit cũ, code production, nhánh Codex, snapshot, gold, campaign hay Qdrant. Không gọi retrieval, reranker, provider, inference hoặc deploy. Không chuẩn bị run, đổi pin, commit hoặc push. Không ghi credential. Nếu thiếu dữ liệu, đánh dấu UNKNOWN, nêu ảnh hưởng và tiếp tục phần độc lập.

## 2. Tái dựng và cố định lựa chọn trước khi chấm

Tách Production 5 query case hoàn chỉnh, E1 2 query case ghép cặp và `006926` partial. Không cộng thành 8 query case độc lập. Đơn vị so sánh là run × query case × search query × candidate case, giữ liên kết need, canonical pair và target thực nếu có. Chấm gold riêng ở cấp query case × candidate case.

Dựng lại từ passage đã chấm, không chạy tìm kiếm. Kiểm thứ tự `(-score, case_rank, hit_ref)`, trường hợp ties, giới hạn pool và version.

| Policy | Quy tắc đối chứng theo audit | Số cặp Production / E1 / partial |
|---|---|---|
| B0_runtime_top10 | Top 10 passage rồi lấy candidate case theo lần xuất hiện đầu | 473 / 203 / 124 |
| B4a_shrink_pass_0985_min3_max10 | Tối thiểu 3 passage nếu đủ, giữ tiếp score ≥ 0,985, tối đa 10 | 375 / 160 / 87 |
| B4d_uniq_0995_min5_max18 | Candidate case duy nhất theo passage tốt nhất, tối thiểu 5 nếu đủ, tiếp tục score ≥ 0,995, tối đa 18 | 440 / 238 / 95 |

Không hiệu chỉnh ngưỡng. Tái hiện đúng fallback của prototype và báo riêng chỗ khác runtime. Input sai khiến runtime từ chối phải được ghi là lỗi. Không gán score 0. Đối chiếu từng search query, ghi mismatch trước khi so chi phí.

Tách code chọn và code chấm. Chỉ cho selector đọc input có trước Review theo danh sách trường cho phép. POLICY_SELECTIONS và extracted_runs chứa trường liên quan gold. Không truyền cả record vào selector. Không dùng gold, verdict, passage model đã chọn, annotation, thống kê tương lai hoặc ID ghi nhớ đáp án. Đóng băng hash lựa chọn trước khi join evidence lịch sử. Test xóa hoặc tráo nhãn không đổi selection. Không dùng digest rút gọn trong GOLD_DELTA làm khóa duy nhất.

## 3. Tách chọn candidate case và chọn evidence

Với B4a và B4d, giữ nguyên tập và thứ tự candidate case của từng policy rồi so bốn cách cung cấp passage. Luôn có B0 nguyên trạng làm đối chứng.

- P0 dùng đúng passage do policy cũ trả về.
- P1 giữ các passage P0 và thêm toàn bộ passage B0 của cùng candidate case trong cùng search query nếu còn được chọn. Không đưa lại candidate case bị loại. Candidate case mới giữ P0. Khử trùng theo ID thật, giữ ref, nguồn, span, vai trò và thứ tự xác định được. Báo riêng phương án vượt giới hạn hiện hành.
- P2 trong cùng giới hạn số passage của B0, ưu tiên một passage tốt nhất cho mỗi candidate case rồi phân bổ chỗ còn lại cho các passage B0 theo rank gốc. Nếu số candidate case đã vượt giới hạn, đánh dấu INFEASIBLE. Không tự giảm K hoặc bỏ cặp để làm đẹp kết quả.
- P3 giữ P0 ban đầu và lập danh mục passage B0 chưa gửi, chỉ mô phỏng đọc thêm nếu có tín hiệu quan sát được và tool thực sự tiếp cận được. Đo phí danh mục, số lượt đọc bù và hòa vốn. Không coi truy xuất được đồng nghĩa với đã thấy hoặc model sẽ biết cần đọc.

Tách giới hạn số hits, số candidate case, token từng request và tổng chi phí. Nếu thay đổi nào cần sửa contract, chỉ mô phỏng và ghi rõ. Không tự mở cap. Không gộp passage từ search query khác dù trùng candidate case.

## 4. Truy nguyên bằng chứng

1. Với từng cặp, lập chuỗi scored passage → hit → handle → đoạn mở ban đầu → đọc bổ sung → bằng chứng thực sự hiển thị sau fitting → receipt → refs trong action được host chấp nhận. Kiểm case ID, hash, phiên bản nguồn, byte offsets nửa mở, nguyên văn và alias. Không mặc định hit_ref là evidence ref.
2. Tách mất cả cặp, mất một đường search query, mất passage nhưng còn cặp, mất một phần span, đổi thứ tự, trùng byte khác vai trò, được cung cấp qua nguồn khác, chỉ có thể đọc lại, không thể lấy lại và UNKNOWN. Tách query case khỏi candidate case. Chỉ hợp khoảng cùng nguồn đúng vai trò. Báo riêng ref còn nguyên và nội dung được phủ bởi ref khác. Không dùng evidence của một lượt tương lai để chứng minh lượt đầu đủ.
3. Đo ba cấp độc lập là có trong shortlist, thực sự hiện trong payload ban đầu và đủ bằng chứng sau các action hợp lệ. Replay tới điểm phân kỳ đầu tiên. Nếu action không còn hợp lệ, đánh dấu phần sau là mô phỏng hoặc UNKNOWN. Không gán verdict lịch sử cho cặp mới. Không kết luận mất TP chỉ vì một passage mất.
4. Kiểm tra toàn bộ TP lịch sử, gold đã mở nhưng bị bác, FP và mọi gold đổi passage. Tối thiểu kiểm tra E1 `024310.txt` với `064454.txt` (2 refs còn 1), `092108.txt` (5 còn 4 với B4a, 5 còn 3 với B4d). Đối chiếu Production `092108.txt`, `038147.txt`, `040685.txt`, `063754.txt` và hai án mới vào shortlist `036378.txt`, `097343.txt`. Tìm passage có pinpoint, định danh, câu dẫn, quotation, attribution hoặc mâu thuẫn bị mất. Giữ phán đoán thủ công riêng khỏi gold.
5. Với `053591.txt` phân biệt `036378.txt` ở Production với đường E1 xếp 61 ngoài pool 50. Không giả lập score chưa chấm. Làm rõ B4d tăng 61 cặp E1 trên query case này có thêm evidence hữu ích nào và phần nào chưa thể biết.

## 5. Chỉ số, kiểm thử và đầu ra

Báo theo từng policy × phương án × cohort × query case. Đếm cặp giữ/thêm/mất, số hits, số gold giữ/thêm/mất, số TP lịch sử có passage thay đổi, tỷ lệ giữ refs được viện dẫn và tỷ lệ phủ byte đúng vai trò trên mẫu xác minh được. Báo số cặp có đủ toàn bộ refs bắt buộc, số mất sau fit, số recoverable, unknown và mẫu số. Báo cả P0 so B0 và P1–P3 so P0. Không xem cặp không có evidence được viện dẫn là bảo toàn 100%.

Đo input bằng tokenizer và template khớp runtime trên payload đầy đủ nếu tái dựng được. Tách local, billing lịch sử, chi phí mô phỏng cặp mới, retry, repair, latency và Modal chưa biết. Không nhân trực tiếp phần trăm giảm cặp thành phần trăm giảm phí. Với P3 thử tỷ lệ đọc thêm 0/10/25/50/100%, một và hai lượt. Tính chi phí tăng trên mỗi cặp phục hồi đủ evidence, ghi undefined khi mẫu số 0. Giá trị chất lượng cuối chưa có inference phải là UNKNOWN.

Chạy test baseline, ties, cùng span khác hash/role, alias collision, ref trùng, UTF-8, coverage thiếu một byte, overlap, truncation, sai search query, leakage, partial và giới hạn không khả thi. Kiểm độc lập tổng số cặp và từng gold delta. Lưu lệnh tái hiện, cấu hình, hash, test và hạn chế.

Tạo REPORT.md, EXECUTIVE_SUMMARY.md, BASELINE_DIFF.csv, SELECTIONS.csv, PASSAGE_DELTA.csv, EVIDENCE_TRACE.csv, GOLD_AND_TP_RISK.csv, POLICY_COMPARISON.csv, COST_SENSITIVITY.csv, SEMANTIC_CASE_STUDIES.md, RECOMMENDATION.md, SCRIPTS/, TESTS/ và RESULTS/. Ghi MEASURED, REPLAYED, SIMULATED, MANUALLY_VERIFIED, INFERRED hoặc UNKNOWN theo từng chỉ số.

Chốt riêng B4a và B4d. Phương án nào bảo toàn được evidence quan trọng, còn giảm workload hay tăng gold, và cần sửa consumer nào? Nếu không đủ bằng chứng thì đề xuất giữ B0. Báo vấn đề phải giải quyết trước R2, nêu tối đa hai cấu hình đáng thử. Báo cáo tiếng Việt rồi dừng.
