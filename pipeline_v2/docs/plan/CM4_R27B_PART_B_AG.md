# Prompt AG · Tiếp tục R2.7b phần B từ checkpoint A

Làm ngay, không chờ R2.7c. Tại E:/Git/coliee-case-retrieval đọc AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md, [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 6.1–6.2, [hướng dẫn phần A](CM4_R27B_PREPARATION_AG.md), runbook và monitoring. Giao việc này chỉ mở phần B offline. Không tự phê duyệt chạy thật.

## 1. Tiếp tục đúng phiên bản

- Kiểm CHECKPOINT_PART_A.json và CHECKSUMS.sha256 ở pipeline_v2/reviews/cm4_r27b_evaluation_preparation_20261217/. Giữ nguyên phần A. Chỉ kiểm lại thành phần có checksum lệch và báo lý do. Ghi kết quả mới dưới pipeline_v2/reviews/cm4_r27b_part_b_20261217/. Không sửa Git, code, nhãn, host bindings, pins hoặc snapshot.
- Builder đã có trên codex/retrieval-quality tại `a5fa8712b6b90238e2760a59824e0c60b5eea3b7`. Đọc pipeline_v2/reviews/cm4_quality_r2_7b/AG_HANDOFF.md tại đúng commit. Nếu nhánh tiến, dùng bản xuất cách ly, không đổi worktree Codex. Xác nhận module import và digest. Dùng venv repo. Chạy CLI offline với fixture rồi theo hướng dẫn export/build tới đường dẫn mới. Không tự viết builder thay thế.
- Không chạy lại toàn bộ phần A. Dùng inventory, baseline, evaluator, cost và stop rules có sẵn. Nếu thiếu asset, tiếp tục các mục không phụ thuộc.

## 2. Nội dung, mapping và tokenizer

1. Đối chiếu 86 search query, 344 dòng gồm 216 READY, 128 IDENTICAL và 6.354 documents theo thứ tự helper admission. Kiểm SHA của query, documents và sidecar từng dòng. Không lấy scored_passages đã sort để ghép index. B0 không chứa 601 documents của fusion thử nghiệm.
2. Kiểm 13 search query có 31 slot mơ hồ, 4 slot từng nằm trong Top 10. Với từng slot ghi các ref có thể, nguồn nào chứng minh mapping mới trước gửi, ảnh hưởng lên Top 10 và khả năng chấm cặp. Không đổi UNKNOWN lịch sử chỉ vì text/score giống nhau. Nếu không thể xác định, báo độ nhạy theo các hoán vị hợp lệ hoặc giữ UNKNOWN. Không bỏ cả search query rồi báo đủ cohort.
3. Tìm tokenizer trong cache và tài sản local đã có của Qwen/Qwen3-Reranker-0.6B revision `e61197ed45024b0ed8a2d74b80b4d909f1255473`. Kiểm hash, revision, phiên bản thư viện và template worker. Nếu có, dùng --tokenizer-dir theo handoff. Nếu thiếu, báo chính xác asset cần cấp, nguồn và cách lấy đúng revision ở bước riêng. Giữ quy định không tự tải asset của phần A. Không dùng tokenizer chat hoặc chars/4. Không gọi GPU để tìm tokenizer.
4. Đo 25.416 cặp logic của 4 biến thể nếu đủ asset. Có thể tính một lần cho input trùng đã xác minh, phải ghi liên kết và giữ mẫu số. Đo token query-document gồm instruction, prefix/suffix, max, p50/p95, batch padding và cap 8192, batch 8. Không truncation. Kiểm lại Production baseline 1.200.422 tokens, padded 1.729.504, max 645 theo receipt. Tách số lịch sử khỏi số tái đo. Nếu lệch, giải thích và chặn phê duyệt phần liên quan.

## 3. Dự toán và tiêu chí quyết định

- Production 51/3.847/506 request, pairs, batches mỗi nhánh. E1 21/1.572 và partial 14/935 báo riêng. Dự toán chạy lại BASELINE + PROPOSITION đầy đủ và phần có thể giảm nếu chứng minh tương đương. Production có một PROPOSITION trùng baseline với 73 documents. Không tự dùng kết quả cũ làm đối chứng mới.
- Dự toán tăng thêm cho CONTEXT theo từng cohort, chỉ đếm phần khác hai biến thể đầu sau xác minh. Đối chiếu 45 đầu vào mới trên toàn inventory. ATTRIBUTION trùng CONTEXT 86/86. Không tự mở thêm arm. Chỉ đề xuất PROPOSITION làm đối chứng chính hoặc NO_GO nếu chưa đủ điều kiện.
- Phân biệt requests, document pairs, batches, thời gian GPU, startup, queue, serialization, transport, idle, CPU, timeout và retry. Giải thích khoảng 82,385 giây worker so với 914,379 giây client Production bằng bằng chứng thời gian có được. Không coi phần chênh là tiết kiệm. Không dùng thời gian baseline làm số đo biến thể.
- Kiểm đơn giá Modal L4 và các thành phần CPU/RAM liên quan bằng bảng giá chính thức hiện hành nếu có quyền truy cập, ghi URL, ngày, đơn vị, giả định và khoảng dự toán. Không gửi dữ liệu án ra ngoài. Nếu không xác minh được giá, ghi UNKNOWN và công thức. Tách mức dự kiến, kịch bản bất lợi và ngân sách đề xuất. Không tự cấp ngân sách.
- Báo READY/BLOCKED/UNKNOWN riêng cho content, tokenizer, mapping, baseline, chi phí, khả năng chấm và phụ thuộc R2.7c. Kiểm giao diện bằng fixture khi có harness, không chờ harness mới bàn giao phần B. Giữ gate tăng gold duy nhất và không mất gold B0 theo từng query case hoàn chỉnh. Không suy ra F1 cuối.

## 4. Bàn giao và điểm dừng

Giao REPORT.md, BUILDER_COMPATIBILITY.md, VARIANT_BINDING.csv, MAPPING_GAPS_B.csv, TOKEN_LIMITS.csv, COST_SCENARIOS.csv, STOP_RULES_B.md, READINESS.json, CHECKSUMS.sha256 và lệnh tái hiện. Dùng khóa ở mục 6.1. Nêu rõ hạng mục chưa thể đo, hành động cần cấp quyền riêng và lệnh mẫu có placeholder. Không commit/push. Không chọn tập vận hành, prepare/preflight thật, seal, deploy, gọi helper, retrieval, rerank, inference hoặc resume run thật. **Dừng sau phần B.**
