# Prompt Codex · R3.1 · Tái dựng shortlist offline

Triển khai đúng R3.1 trên codex/retrieval-quality, base 1078845b935eebf5109a22b2faf90c4aa3a5703e. Đọc AGENTS.md, CM4_CURRENT.md, [kế hoạch mục 6.4–7](CM4_QUALITY_EXPERIMENTS_CODEX.md) và [quy ước](../CASE_TERMINOLOGY.md) từ main. Kiểm checkout, HEAD, import path và trạng thái trước sửa. Làm ngay, không đợi AG.

## Phạm vi

- Main giao implementer phụ trách module mới trong pipeline_v2/experiments/cm4_r31_shortlist/ và tester độc lập phụ trách tests/ trong module, kiểm lại bản cuối. Báo cáo, mẫu xuất nhỏ và AG_HANDOFF.md tại pipeline_v2/reviews/cm4_quality_r3_1/. Cập nhật CM4_CURRENT.md trên nhánh. Dùng .venv/Scripts/python.exe.
- Đọc evaluation.py, contracts.py, continuation.py trong cm4_controlled_rerank và context_manager_v2/shortlist_policy.py. Lần đường tạo observation, quyền đọc và lịch điều phối. Chỉ dùng hàm thuần và fixture. Không sửa runtime, policy, pins, harness B2 hoặc báo cáo cũ. Không mở DB thật, chạy continuation, gọi provider, Qdrant, reranker hay chuẩn bị campaign. AG chạy CLI trên dữ liệu đã khóa.
- Từ checkout main, tham khảo schema đã lọc của cm4_r27e1_b2_run_20261218/evaluation_output.json, CHECKSUMS.sha256 và cấu trúc results_lock. Không đưa gold, nhãn audit hoặc verdict vào đường dựng shortlist.

## Sản phẩm và nghiệm thu

1. Viết CLI read-only nhận đường input tường minh và output mới ngoài nguồn. Mô tả cách liên kết snapshot, bundle, receipt, alias và khóa kết quả. Kiểm digest, binding, tập logical ID và vector. Giữ 153 lượt để kiểm toàn vẹn, 124 receipt được chọn và 29 alias. Không lấy intent 101 gốc thay replacement. Nếu không đủ vector, chỉ cho phép audit refs từ evaluation_output ở chế độ giới hạn ghi rõ, không tuyên bố tái lập score.
2. So 51 nhóm BASELINE và CONTEXT cùng run, query case, search query, need, documents, passage mapping và scorer. Không tự ghép theo vị trí giữa hai nhóm. Dùng select_baseline_shortlist với review_limit=10 và quy tắc tie của phiên bản gốc. So toàn bộ thứ tự refs với baseline_refs và variant_refs từng nhóm. Không dùng danh sách kỳ vọng để tự tạo đầu ra rồi báo khớp.
3. Xuất HITS.csv, PAIR_DELTA.csv, REPLAY_READINESS.json và SUMMARY.json. Theo khóa mục 6.5, lưu rank, hit_ref, gốc nguồn, span, attribution khi có, phân biệt thêm/mất cặp với giữ cặp nhưng thay refs, chỉ đảo thứ tự, chỉ thay score hoặc giống nguyên trạng. Giữ nhiều hit cùng candidate case. Báo theo từng query case và tổng, tách số duy nhất theo need. Bảng delta không dùng gold.
4. Ghi trạng thái từng lớp từ shortlist → observation → quyền đọc → bytes sau fitting → receipt → trạng thái trước Review. Phân tích phụ thuộc khi thay shortlist ảnh hưởng request sau. Dữ liệu không có ghi UNKNOWN cùng lý do. Không tái dùng verdict. Bàn giao schema và khả năng kiểm chứng từng lớp cho AG.
5. Tester dùng oracle độc lập, kiểm trùng ID khác run, nhiều search query cùng need, tie, đảo ref, khác span, alias sai, thiếu arm, hash sai, vector sai độ dài hoặc NaN, thêm file ngoài nguồn, sai winner, thiếu state và rò gold. Kiểm deterministic, không ghi nguồn và không network. Báo rõ test synthetic và regression liên quan.
6. Mốc đối chiếu thật cho AG gồm 510 hits mỗi phía, 473/457 candidate case cộng theo search query, 262 refs BASELINE rời Top 10 trên 51 nhóm. Báo mismatch theo ID, không hardcode để đạt mốc. Tách kiểm gold sau khi cố định đầu ra.

Bàn giao lệnh PowerShell có placeholder, schema, đường xuất, exit codes và giới hạn. Review diff, commit và push nhánh, báo SHA và test. Dừng tại R3.1. Không làm R3.2, Q3 hay phát triển PROPOSITION.
