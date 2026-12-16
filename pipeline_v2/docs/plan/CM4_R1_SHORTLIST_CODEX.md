# Prompt Codex · Retrieval Quality · R1

Triển khai **chỉ R1** theo [kế hoạch kỹ thuật](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–3, 6 và 8. Đọc tài liệu mới ở `E:/Git/coliee-case-retrieval/pipeline_v2/docs/plan/`. Tuân thủ AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md. Kiểm tra Git root, worktrees, trạng thái và import path.

Tạo nhánh `codex/retrieval-quality` tại `C:/Users/ducva/.codex/worktrees/retrieval-quality/coliee-case-retrieval` bằng git worktree add từ đúng `f9c1ce48657b69310db10ee5475dcdac61e7fac2`. Nếu đã tồn tại, kiểm tra ancestry và tiếp tục công việc hợp lệ. Không ghi đè. Gắn worktree vào chat theo hướng dẫn Desktop nếu có công cụ. Không merge main hay lấy Q1 từ nhánh Review Quality. AG đang audit passage riêng, R1 không chờ kết quả.

## Mục tiêu và quyền sửa

Tách phép chọn Top K hiện hành trong `DualSearch.finish` thành hàm thuần có thể kiểm đối chứng cho các policy sau. Chỉ có policy baseline được dùng ở R1. Không thêm cờ CLI, không bật B4a/B4d, không thay mặc định Top 10, pool 50 hoặc giới hạn được truyền khi khởi tạo.

Trong `pipeline_v2/experiments/context_manager_v2/`, implementer được thêm `shortlist_policy.py` và sửa tối thiểu `dual_search.py` tại bước materialize hits và candidates trong finish. Tester hoặc tester_advanced chỉ thêm `tests/test_shortlist_policy.py`. Main phụ trách `pipeline_v2/reviews/cm4_quality_r1/` gồm REPORT.md, script replay offline và BASELINE_DIFF.csv nhỏ cùng CM4_CURRENT.md trên nhánh này. Tối đa hai subagent. Tất cả file khác chỉ đọc.

## Kiểm tra trước khi refactor

- Trace prepare → finish → consumer shortlist → evidence của candidate case. Kiểm tra version, fingerprint/binding và cách đóng gói module mới trong source closure của runtime. Nếu thêm file mới làm thiếu dependency trong gói, dùng helper nội bộ trong dual_search.py ở R1 và ghi lý do. Không sửa manifest hay pins.
- Đọc tại main `pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/` gồm REPORT, BASELINE_DIFF, POLICY_SELECTIONS, GOLD_DELTA, SCRIPTS/shortlist_policies.py và `cm4_quality_funnel_audit_20261216/RESULTS/extracted_runs.json`. Xác minh dữ liệu đầu vào với artifact gốc. Không dùng output benchmark làm oracle duy nhất. Đo hành vi base trước khi sửa.

## Contract và kiểm thử

1. Giữ nguyên kiểm tra preparation binding, version, review_limit, pool_limit, số score, kiểu số hữu hạn và thứ tự exception. Điểm thiếu, NaN, inf, bool hoặc sai chiều phải bị từ chối theo đúng base. Không fallback để hợp thức hóa input sai. Trường hợp mọi điểm bằng nhau vẫn phải giữ đúng tie-break gốc.
2. Giữ thứ tự `(-score, case_rank, hit_ref)`. Lấy `review_limit` **passage** rồi mới khử trùng candidate case theo lần xuất hiện đầu. Rank của hits bắt đầu từ 1. Giữ mọi trường của hits kể cả preview, ref, score, offsets, provenance. Giữ toàn bộ scored_passages theo đúng thứ tự và quy tắc loại preview của base. Không đổi ToolResult, case_union, rerank_pool, missing_passage, diagnostics hay thứ tự candidates.
3. Thiết kế nội bộ tách danh sách candidate case theo thứ tự khỏi danh sách hit refs làm bằng chứng cho từng candidate case. Hai đầu ra phải truy nguyên được đến passage đã chấm trong cùng search query. Không lưu metadata thử nghiệm vào runtime, không nhận gold, verdict, annotation hoặc tín hiệu tương lai. Không sửa prepared hay input tại chỗ.
4. Tester so kết quả với bản gốc cố định từ Git trên fixture trước/sau. Test rỗng, ít hơn K, K tùy chỉnh hợp lệ, ties, nhiều passage trùng candidate case trong và ngoài cutoff, nhiều search query có chung candidate case, điểm lỗi, thay binding, gọi lại cùng prepared, determinism, serialization và resume cách ly. So sâu toàn bộ output, lỗi, thứ tự, counters. Xác nhận không gọi reranker/helper thật.
5. Replay B0 trên dữ liệu có sẵn, tách Production hoàn chỉnh, E1 ghép cặp và partial. So từng search query với lịch sử về ordered hit refs, thứ tự candidate case và điểm. Kỳ vọng Production 473 cặp, E1 203 cặp, partial `006926` 124 cặp trong phạm vi audit. Khi thiếu prepared gốc, chỉ so các trường có chứng cứ và ghi rõ phần tái dựng, không tuyên bố khớp toàn bộ production. Lưu diff cho từng sai khác, không sửa dữ liệu để khớp.
6. Chạy test mới, test_dual_search, test_candidate_navigation, test_query_review_acceptance và regression bị ảnh hưởng bằng Python venv repo. Báo lỗi cũ, skip, missing data, CPU, thời gian và memory. Nghiệm thu chỉ khi fixture tương đương, không còn sai khác không giải thích được trên lịch sử đủ dữ liệu và không đổi mặc định. Nếu có blocker, báo ca tái hiện, giữ base an toàn.

Không triển khai R2–R5, không gọi retrieval, reranker, provider, deploy, chuẩn bị hay chuyển campaign. Main kiểm diff, commit/push đúng nhánh theo AGENTS.md, báo lệnh tái hiện, kết quả và commit. **Dừng sau R1.**
