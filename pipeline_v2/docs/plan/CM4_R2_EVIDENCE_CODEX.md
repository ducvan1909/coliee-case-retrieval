# Prompt Codex · Retrieval Quality · R2.1 và R2.2

Tiếp tục worktree `C:/Users/ducva/.codex/worktrees/retrieval-quality/coliee-case-retrieval`, nhánh `codex/retrieval-quality`, từ R1 `b7d58c0653981006087ccc216fa2fabde19df9c4`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–3, 6–8 tại main `E:/Git/coliee-case-retrieval`. Kiểm tra Git root, HEAD, trạng thái, đường dẫn import, AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md. Không merge main hoặc nhánh Review Quality. Không chờ Q2.2 hay AG.

Thực hiện hai checkpoint liên tiếp. R2.1 phải đạt trước khi tiếp tục R2.2. Giữ B0 là đường chạy mặc định và duy nhất của campaign. R2.2 chỉ bật bằng đối số tường minh ở API thử nghiệm offline. R3 mới xem xét nối cấu hình vận hành, CLI, version và pins.

## Phạm vi

Đọc `pipeline_v2/reviews/cm4_quality_r1/REPORT.md` cùng `shortlist_policy.py`, `DualSearch.finish`, consumer, source closure và kiểm tra serialization. Đọc ở main hai thư mục `pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/` và `pipeline_v2/reviews/cm4_passage_evidence_audit_20261216/`, nhất là SELECTIONS, BASELINE_DIFF, GOLD_AND_TP_RISK, POLICY_COMPARISON và script tạo chúng. Không chạy script cũ ghi đè artifact.

Trong `pipeline_v2/experiments/context_manager_v2/`, implementer chỉ sửa `shortlist_policy.py`. Giữ nguyên hàm B0 và contract `BaselineShortlist` đã nghiệm thu. Tester độc lập chỉ thêm `tests/test_shortlist_evidence.py`. Main thêm bộ replay, báo cáo và CSV nhỏ tại `pipeline_v2/reviews/cm4_quality_r2/`, cập nhật CM4_CURRENT.md trên nhánh này. Tối đa hai subagent. Không sửa DualSearch, model_view, prompt, bộ chấm điểm, persistence hoặc nhánh khác. Nếu thiếu dữ liệu cần thiết ở interface R1, bàn giao bằng chứng trước khi mở rộng phạm vi.

## Checkpoint R2.1 · Chọn bằng chứng P1

1. Nhận kết quả B0 của một search query và danh sách candidate case được giữ thuộc chính B0. Tách rõ quyết định chọn án khỏi quyết định lấy passage. P1 giữ mọi hit B0 của những candidate case còn lại trong cùng search query. Không dùng hit ngoài Top 10, không lấy từ search query khác, không khử trùng theo text hay case ID làm mất passage.
2. Lọc theo thứ tự B0, giữ ref, source, span, điểm, preview, trường kỹ thuật và quan hệ từng hit. Đảm bảo thứ tự candidate case theo lần xuất hiện đầu, từ chối input mâu thuẫn, ID lạ, dữ liệu sai binding. Giữ rank nguồn cho đối chiếu phía host. Nếu consumer cần rank hiển thị liên tục, tách rõ khỏi rank nguồn và kiểm lại alias. Không thay metadata trong observation mặc định.
3. Khi giữ toàn bộ candidate case, P1 phải khớp B0 về output, thứ tự và fingerprint hiện hành. Không làm biến đổi input. Kiểm tra danh sách con, nguồn trùng chữ khác ref, hit trùng hoặc sai query, K nhỏ, nguồn rỗng và lỗi. Dùng fixture và replay selection đã khóa của AG chỉ để kiểm phần cấp passage, không đưa gold hay verdict cho policy.
4. Giữ **mọi metadata phục vụ xếp hạng và chứng minh P1 ở host**. Không thêm score nội bộ, lý do chọn, bảng ref, source_hash, offsets, phiên bản hoặc dữ liệu cache vào prompt/schema. Không xóa offsets hiện có cần cho M2b.1. Không gắn debug vào ToolResult hoặc output gửi model. Thay đổi selection thử nghiệm chỉ đổi tập hit được cấp theo contract.
5. Tái kiểm B0 trên 86 search query như R1, so ID, thứ tự, điểm và observation trên phần tái dựng được. Nếu không khớp, giải thích và dừng trước R2.2 khi còn sai khác chưa giải quyết. Tester kiểm code cuối checkpoint. Main ghi báo cáo và commit R2.1 riêng.

## Checkpoint R2.2 · B4a + P1 chỉ cho offline

1. Trên passage đã kiểm hợp lệ, sắp thứ tự như R1 theo `(-score, case_rank, hit_ref)`. Dùng tối đa 10 passage B0. Giữ 3 passage đầu nếu đủ, sau đó dừng ở điểm đầu tiên nhỏ hơn 0,985. Điểm bằng ngưỡng được giữ. Lấy candidate case duy nhất theo thứ tự xuất hiện. Áp dụng P1 trên B0 gốc, kể cả passage sau điểm dừng của candidate case còn giữ.
2. Không lọc âm thầm NaN, inf, bool, None hoặc score sai chiều. Giữ validation gốc và kiểm API độc lập không bypass. Khi toàn bộ điểm hợp lệ suy biến bằng nhau hoặc cấu hình ngoài phạm vi Top 10, giữ B0. Không nâng K, pool hoặc cap. Chỉ dùng thông tin trước Review. Không tối ưu lại ngưỡng trên mẫu này.
3. Đối chiếu từng search query và cohort. Từ 473/203/124 cặp B0, B4a + P1 dự kiến 375/160/87 cặp ở Production hoàn chỉnh, E1 ghép cặp và partial 006926. Production 410 passage, E1 166. Không quá 10 hits mỗi search query. Không ép khớp tổng nếu dữ liệu khác. Ghi path sai khác và nguyên nhân. Chấm gold sau khi khóa selection. So từng candidate case và đường search query, đặc biệt `024310.txt` với `064454.txt` và `092108.txt`.
4. Kiểm bảo toàn passage B0 của cặp giữ lại. Tách hit được cấp, byte thực sự thấy sau fit và ref từng dùng để kết luận. Nếu không tái hiện được downstream, ghi UNKNOWN. Không suy ra rằng mọi TP sẽ giữ nguyên.
5. Báo chi phí đã biết theo từng cặp được giữ và bị loại khi gán được bằng ID, tách navigation chung, retry, repair, unknown và chi phí chưa phân bổ. Không tính trùng. Đối chiếu với ước lượng theo số cặp của AG, nêu giả định và thời điểm phân kỳ. Không báo khoản tiết kiệm live.
6. Chạy test mới, test_shortlist_policy, test_dual_search, test_candidate_navigation, test_query_review_acceptance và regression liên quan trên code cuối. Kiểm ties, ngưỡng sát biên, duplicate passage, lỗi score, determinism, resume, cap, quyền truy cập evidence và không rò dữ liệu. Báo riêng lỗi archive, cache bridge và skip nếu gặp.

Main kiểm diff và commit R2.2 riêng khi đạt. Push các checkpoint hợp lệ lên `codex/retrieval-quality`, ghi hash, lệnh chạy, kết quả, giới hạn. Không làm B4d, R2.3, R3, inference, retrieval mới, deploy hoặc thay campaign. **Dừng sau R2.2 hoặc khi R2.1 chưa đạt.**
