# Prompt Codex · R2.7e.1 · Một lượt thay thế cho B2

Triển khai và dừng sau R2.7e.1 trên codex/retrieval-quality, base c28e6b0fe091fecb0b18bec188e2eeb48ce2cf11. Đọc AGENTS.md, CM4_CURRENT.md, [mục 6.2–6.3](CM4_QUALITY_EXPERIMENTS_CODEX.md), [prompt AG](CM4_R27E1_B2_AG.md) từ main và REPORT, STATE_MACHINE, PROOF_CONTRACT, AG_HANDOFF trong pipeline_v2/reviews/cm4_quality_r2_7e/ trên nhánh code. Ghi SHA commit main đưa quyết định này vào Git. Không merge main.

Main giao implementer sửa trong pipeline_v2/experiments/cm4_controlled_rerank/ và tester độc lập phụ trách tests riêng, kiểm lại code cuối. Báo cáo và fixture nhỏ trong pipeline_v2/reviews/cm4_quality_r2_7e1/. Chỉ mock synthetic. Không truy cập measurement thật, GPU, provider, gold thật, không chuẩn bị campaign hay sửa B0, Review, pins hoặc lịch sử.

## Phạm vi duyệt cố định trên đường real

- Parent 015320c97da5db8afffd6f503ea78fed656d6b94. Run PROD_CONTINUE_C74BFD, query case 028250.txt, BASELINE.
- search query aeb75026889a1d6d75c788b09a098269aa71995e70d6378765725768057b3cf2
- logical ID c4052ebb8d6c6f6ac866233721f2afe398d1ba30287345e5df9d89fdb829467c
- attempt 4266aac9d0fc42a1aabe0a30dd512143
- request ID gốc dự kiến 0486319e32f70c94f05f87754a383b752b8d8c52321f51dfa0be7d01af255d49

Đính chính 18/12 sau audit tại 8e2eef4. ID trong REPORT_A.md sai. Tính lại bằng reconciliation_proof.request_id trên đúng arm theo contracts.logical_id của bundle đã ghim, khớp ATTEMPT_101_TIMELINE.json và RECEIPT_AUDIT.csv. Commit đính chính này thay mốc decision_commit 6e27bef trong code và schema mới. Giữ nguyên mọi ràng buộc khác và quyền B đã duyệt.

- SHA-256 SNAPSHOT_MANIFEST.json 281ef0c42e32aefea9a063548697f4a9d9c16e15f0fa6a50737385b8ad080615
- SHA-256 CHECKPOINT_A.json cf003c0ac739f20ff46a58e830c66415d7af9bc579075c597e231306b9df7553
- SHA-256 snapshot/b2_bundle.json 72ef6d3cf55eabb6d25f9ee88fd9360d6c34f08e902744ce7a2939830ed58ec6
- SHA-256 intent.json d2118bbabc21acd7c6268e9dc7adff5c99fb7e07e01150673fc9dc0e73f09e0e

## Thiết kế bắt buộc

1. Giữ nguyên verifier và đường proof R2.7e mặc định. Thêm đường B riêng, khóa bằng các hằng đã duyệt và commit quyết định. Không --force, không tin allowlist tùy ý từ config, không tự ký proof. Xác thực capture B bằng manifest đã ghim và tính lại từng file, kiểm cả inventory độc lập, legacy source, SQLite/WAL trên bản sao, lineage, receipts, signature, scorer và counters. Hash không chứng minh backend chưa nhận. Phân tách hoàn toàn mock và real. Không phụ thuộc issuer Ed25519 cho B. Nếu thiếu định dạng manifest thực, lấy mô tả schema đã lọc từ AG.
2. Dry-run chỉ đọc, trả lý do và forecast từng arm. Chỉ chấp nhận trạng thái đúng phần A sau đối soát mới của AG. Có receipt/call ID thì ưu tiên đường thu hồi, có admission hoặc dấu hiệu active thì chặn B. Không đổi UNKNOWN thành FAILED_SAFE. Kiểm lại trước dispatch.
3. Dùng chung registry bền vững với continuation, gắn một root chuẩn cho parent, chống đổi child/config/root để cấp lại. Claim nguyên tử theo parent và attempt gốc trên mọi đường gửi. Lưu quyết định, intent mới với replacement_for, cùng logical ID, signature và đúng input. Tiêu quyền và commit fence trước network. Crash từ lúc tiêu quyền trở đi không tự gửi lại kể cả chưa có submission. Không reset registry. Báo giới hạn nếu rollback hoặc mất registry.
4. Chỉ sau receipt thay thế hợp lệ mới cho phép phần còn lại theo thứ tự. Kế thừa 100 SUCCESS và 23 alias, giữ riêng reservation cũ và usage UNKNOWN. Kiểm từng counter theo [bảng AG](CM4_R27E1_B2_AG.md). Không cấp lại toàn bộ ngân sách. Dừng khi có lỗi hoặc UNKNOWN mới. Sau dispatch cố định winner là replacement, lưu receipt gốc về muộn riêng, không dùng nó để che lỗi replacement. Khóa đúng 153 kết quả logic trước evaluate.
5. Test độc lập cả hai đường cũ, B thành công và từ chối sai từng binding, extra/missing file, rollback phát hiện được, mock giả real, thay registry, hai process/child, crash trước và sau fence, spawn, receipt, late receipt khác score, replay, alias, over-budget và gold gate. So 153 IDs và vector với oracle fixture. Kiểm parent bất biến, số lần gửi thay thế ≤1 và không gửi tiếp khi lỗi. Chạy suite R2.7e và regression liên quan bằng .venv/Scripts/python.exe. Ghi rõ skip và dependency chưa kiểm thật.

Bàn giao REPORT.md và AG_HANDOFF.md có CLI PowerShell chính xác dùng placeholder, input schema, dry-run, execute, status, collect, điều kiện dừng, evaluate và cách kiểm registry. Review diff, commit, push nhánh, báo SHA và giới hạn. Không chạy B2 thật.
