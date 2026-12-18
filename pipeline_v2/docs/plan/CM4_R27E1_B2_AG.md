# Prompt AG · R2.7e.1 · Hoàn tất B2 theo phương án B

> **Đã hoàn tất 18/12/2026.** Quyền thay thế đã dùng. Tài liệu này chỉ để tra cứu, không chạy lại.

**Sau blocker 8e2eef4** dùng checkout bản sửa kế tiếp. Giữ gói lỗi và phần A nguyên vẹn. Kiểm lại chưa có claim, child hoặc in-flight. Tạo gói đối soát mới theo schema đã sửa, dùng decision_commit và request_id mới. Không tái sử dụng timestamp hay config lỗi. Chạy lại audit và dry-run nguyên bản trước init. Không patch trong bộ nhớ để chạy thật. Nếu còn sai lệch thì dừng và bàn giao.

Đọc AGENTS.md, CM4_CURRENT.md, [kế hoạch mục 6.2–7](CM4_QUALITY_EXPERIMENTS_CODEX.md), [định danh và SHA-256](CM4_R27E1_REPLACEMENT_CODEX.md), [runbook](../CM4_AG_RUNBOOK.md) và [monitoring](../CM4_AG_MONITORING.md) trên main. Quyết định B ngày 18/12/2026 cho phép AG hoàn tất phần thiếu sau các kiểm tra dưới đây. Không cần xin lại trần USD hoặc quyền gửi thay thế trong phạm vi này.

## Có thể làm ngay, chỉ đọc

1. Từ pipeline_v2/reviews/ ở main, giữ nguyên cm4_r27d_b2_20261217/ và cm4_r27e_reconciliation_20261218/ gồm snapshot, CHECKPOINT_A, REPORT_A, ACCOUNTING và manifest. Kiểm lại 17 checksum gốc, 726 file, các SHA đã duyệt, writer, backend, lock, registry và dấu hiệu continuation khác. Chỉ mở DB trên bản sao riêng đủ WAL/SHM. Không gọi CLI cũ trên parent. Nếu Codex cần, cung cấp schema manifest đã lọc, không đưa score hay credential.
2. Tìm lại receipt, submission, call ID và admission của 101 trước khi quyết định. Có call ID thì chỉ collect theo contract đã xác minh. Có kết quả hợp lệ thì kế thừa, hủy phương án gửi thay thế. Có bằng chứng chưa gửi thì dùng đường proof R2.7e. Nếu có admission chưa giải quyết, dấu hiệu in-flight, sai hash hoặc mâu thuẫn thì dừng. Chỉ dùng B nếu vẫn đúng tình huống INTENT đơn độc phần A. Không tự ký proof.
3. Chờ commit R2.7e.1 đã nghiệm thu và pipeline_v2/reviews/cm4_quality_r2_7e1/AG_HANDOFF.md trên codex/retrieval-quality. Riêng c28e6b0 chưa hỗ trợ B. Thiếu công cụ thì báo WAITING_FOR_R27E1. Không chạy tạm CLI khác.

## Sau bàn giao

Dùng checkout cách ly và đúng lệnh của handoff mới. Ghi trước commit, digest, registry duy nhất, child, lệnh, guard, cách dừng, stdout/stderr và đường ledger. Kiểm 51 search query × 3, 100 SUCCESS và 23 alias theo cả hai signature. Giữ đúng 5 query case Production, BASELINE, PROPOSITION, CONTEXT, Qwen/Qwen3-Reranker-0.6B đúng revision, L4, batch 8, cap 8192, thứ tự và mapping gốc. Không deploy, đổi pins, fresh, chạy E1, partial hoặc mở rộng phạm vi.

Đối chiếu forecast độc lập từng arm với dry-run. Mỗi dòng là một trường hợp loại trừ nhau.

| Trạng thái 101 | Request mới | Alias mới | Cặp | Batches | Raw | Padded |
|---|---:|---:|---:|---:|---:|---:|
| B hoặc chứng minh chưa gửi | 24 (10/10/4) | 6 | 1.827 | 242 | 765.476 | 1.005.272 |
| Thu được kết quả gốc | 23 (9/10/4) | 6 | 1.738 | 230 | 740.257 | 965.537 |

Kiểm lại backend ngay trước gửi. Với B, chạy đúng một replacement qua CLI mới, đã nằm trong 24 request. Xác nhận fence và receipt đúng 89 cặp, 12 batches, 25.219 raw, 39.735 padded rồi mới chạy 23 request còn lại. Giữ 101 UNKNOWN và reservation riêng. Không retry, một in-flight. Không đổi root, xóa lock hoặc chạy lại khi crash. Theo dõi ngay từ request đầu. Dừng khi lỗi đầu tiên, UNKNOWN mới, sai binding, nghi lặp hoặc phát sinh dấu hiệu đang chạy song song. Nếu receipt cũ đến sau dispatch, lưu cả hai, hạch toán riêng, giữ replacement làm kết quả đã định. Nếu replacement lỗi thì dừng.

Chỉ mở gold sau khi khóa 153 lượt logic gồm 124 receipt được chọn và 29 alias. Đánh giá theo mục 6.2 và 7, báo drift, gold thêm/mất từng query case, phân biệt baseline mới với 7/12 lịch sử. Báo cả reservation, usage, latency, cost, lỗi, attempt/call ID, checkpoint, in-flight và UNKNOWN. Không tự bật production. Nếu bị chặn, giữ artifact và gửi evidence cho Codex. Kết thúc báo rõ còn quyết định nào cần người dùng chốt.
