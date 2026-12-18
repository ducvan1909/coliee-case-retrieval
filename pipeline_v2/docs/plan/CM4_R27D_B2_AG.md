# Prompt AG · R2.7d chuẩn bị và tự chạy B2 trên GPU

> **18/12/2026 · Đã chạy và bị gián đoạn.** Đây là hướng dẫn khởi tạo lịch sử. Không chạy lại execute, collect hoặc resume trên measurement gốc. Dùng [R2.7e](CM4_R27E_RECONCILIATION_AG.md) để đối soát và tiếp tục có điều kiện.

**Quyền vận hành mới ngày 17/12/2026.** Người dùng đã chốt cả ba quyết định. AG được tải tokenizer đúng revision và cài dependency trong môi trường Python cách ly, chạy thật BASELINE + PROPOSITION + CONTEXT trên đúng 5 query case Production, tự chuyển sang GPU ngay khi đạt kiểm tra kỹ thuật. Không hỏi lại, không dừng ở readiness khi đủ điều kiện. Không đặt trần USD, vẫn ghi usage và chi phí. Quyền này thay điểm dừng offline và các đề xuất trần tiền trước đây chỉ cho đợt B2. Codex không vận hành thay AG.

## 1. Phạm vi và đầu vào cố định

Đọc AGENTS.md, CM4_CURRENT.md, CM4_AG_RUNBOOK.md, CM4_AG_MONITORING.md và [kế hoạch mục 6.2](CM4_QUALITY_EXPERIMENTS_CODEX.md) ở E:/Git/coliee-case-retrieval. Tiếp tục từ cm4_r27b_evaluation_preparation_20261217 và cm4_r27b_part_b_20261217 trong pipeline_v2/reviews. Xác minh checksum và giữ nguyên hai gói. Không chạy lại các bước đã được xác minh. Ghi dữ liệu mới ngoài Git dưới pipeline_v2/reviews/cm4_r27d_b2_20261217/. Kiểm tra measurement có sẵn trước mọi thao tác. Không tạo lại phép đo nếu từng gửi.

Dùng bản cách ly của codex/retrieval-quality tại `015320c97da5db8afffd6f503ea78fed656d6b94`. Đọc cm4_quality_r2_7b/AG_HANDOFF.md, cm4_quality_r2_7c/{AG_HANDOFF,CLI_CONTRACT,STATE_MACHINE,COST_ACCOUNTING}. Ghi commit thực, import path, khóa cấu hình và checksum trước khi gửi. Không phụ thuộc Q2.3d. Không tự lấy HEAD đang thay đổi. Nếu R2.7c.1 báo lỗi ảnh hưởng B2, dừng để xử lý. Chỉ dùng bản sửa đã nghiệm thu trước khi chốt phép đo, không thay pins giữa run.

Chỉ Production_complete, giữ nguyên hai run PROD_SELECTED10_EVFIX (23 search query) và PROD_CONTINUE_C74BFD (28 search query) theo inventory, không gộp ID. Khớp chính xác inventory 016438.txt × 6, 024310.txt × 4, 028250.txt × 13, 038947.txt × 15, 053591.txt × 13. Giữ nguyên 51 search query, 3.847 documents theo thứ tự admission mỗi biến thể, B0 pool tối đa 50, Top 10 passage. Không chạy E1, partial, ATTRIBUTION, query mới, retrieval, Survey, Review hoặc pilot toàn pipeline. Không tái chạy campaign cũ. Đây là phép đo reranker độc lập.

## 2. Asset và môi trường

- Tạo venv riêng, không sửa .venv dùng chung. Cài transformers==4.53.2 và dependency tương thích với worker cùng các gói cần cho CLI và client hiện có. Ghi Python, dependency lock, pip check. Chỉ tải tệp tokenizer và config cần thiết từ nguồn chính thức Qwen/Qwen3-Reranker-0.6B revision `e61197ed45024b0ed8a2d74b80b4d909f1255473` vào cache cách ly. Xác minh snapshot, hash, template và quyền đọc local. Không tải model weights về máy, không thay bằng tokenizer chat, không bật remote code, không ghi credential.
- Dùng build_inputs --tokenizer-dir đúng handoff, đầu ra mới. Kiểm lại hash 344 dòng nội dung so với phần B, phân biệt trường số liệu token bổ sung. Có thể đo offline toàn bộ 25.416 slot đã chuẩn bị. Chỉ Production B2 được gửi GPU. Đối chiếu Production baseline với receipt 1.200.422 token, padded 1.729.504, max 645 và 506 batches. Xác minh từng cặp với instruction, prefix/suffix, padding trái, batch 8, cap 8192. Bất kỳ sai lệch chưa giải thích, token UNKNOWN hay quá cap trong B2 đều chặn gửi. Không truncate hoặc loại document.
- Xác minh client, function ID, worker 0.6B L4, revision, dtype, template, protocol và môi trường đang phục vụ. Chỉ dùng worker đúng định danh cho B2. Không thay deployment dùng chung hoặc tự đổi model. Nếu không xác minh được worker phù hợp, báo blocker cụ thể.

## 3. Import và kiểm trước gửi

1. Xuất riêng inventory B2 từ bản sao đã kiểm. Chỉ lọc theo cohort, run và danh sách 51 search query cố định, không dùng gold, score hay verdict. Lọc đồng bộ history, inputs, sidecar, bindings theo CLI. Đối chiếu need, prepared_path/binding, admission_path/sha256/request_id, document_index, case_rank, hit_ref, hash và span. Không dùng thứ tự sau rerank. Giữ lịch sử 13 UNKNOWN, trong đó 6 search query Production có 12 slot mơ hồ. Mọi mapping mới phải được chứng minh độc lập VERIFIED_PRE_SEND. Không gán bằng text hoặc score trùng.
2. Dùng cấu hình real đúng schema, context_enabled=true, reuse_identical=true, operator_authorized=true. Xác minh đủ 51 nhóm, mỗi nhóm có đủ 3 arm, cùng documents và mapping. Dùng BASELINE chạy mới. Không dùng score lịch sử thay kết quả. Chỉ reuse SUCCESS trong measurement này khi signature của harness khớp toàn bộ, gồm scope, query, documents, passages, pair_tokens, scorer và mode.
3. Đối chiếu 153 lượt logic / 11.541 cặp trước reuse. Dự kiến 124 request vật lý / 9.437 cặp gồm 51 BASELINE, 50 PROPOSITION và 23 CONTEXT khác biệt. Xác minh 29 alias bằng signature thực trước gửi. Nếu chênh, đối soát và giải quyết nguyên nhân trước khi chạy. Không cố gán alias. Tính budget.requests, attempts, pairs, batches và tokens theo công việc vật lý đã xác minh, tokens tính padded theo từng batch. retries=0, inflight=1. Đặt cost_usd, gpu_seconds, startup_seconds, queue_seconds, idle_seconds, deadline_seconds bằng null, unsupported_ack liệt kê đủ sáu khóa theo contracts.py. Không dùng ngưỡng USD cũ, không chờ duyệt giá. Không bỏ guard kỹ thuật.
4. Chạy import-inputs, validate và dry-run theo CLI_CONTRACT. Chú ý dry-run hiện báo tổng logic và real_execution_eligible=NOT_CHECKED. Kiểm riêng điều kiện real, token và authorization qua validator thật không submit. Kiểm fixture mock và đối chiếu forecast vật lý. Chuẩn bị log, stop rules, journal, lệnh cụ thể, nơi lưu call IDs, xác nhận không có request cũ in-flight. Lưu readiness theo từng mục. Không sửa code, pins, receipt hoặc bỏ kiểm để ép PASS.

## 4. Tự execute ngay khi đạt

Dùng một measurement directory cố định trên ổ local, không chạy hai tiến trình. Các biến dưới đây trỏ tới Python cách ly, bundle đã kiểm, thư mục measurement và gold riêng cho evaluator. Dùng đúng CLI commit đã xác minh.

```powershell
$pkg = 'pipeline_v2.experiments.cm4_controlled_rerank'
& $py -B -m $pkg execute --bundle $bundle --run-dir $measurement --allow-real
```

Không dùng --retry-safe. Không thực hiện thêm canary ngoài phạm vi. Giám sát từ request đầu theo monitoring, kiểm tiến triển, usage, trường hợp lặp, receipt, call ID và in-flight liên tục. Dừng gửi ngay khi có lỗi đầu tiên, UNKNOWN, sai binding, mất tiến triển đã xác nhận hoặc nguy cơ gửi trùng. Không retry tự động, không tự resume sau lỗi. Nếu cần đối soát, dùng status và collect theo call ID đã lưu, không submit lại. Không xóa journal, rollback hay đổi directory để làm mới. Báo thời điểm, request, trạng thái trước/sau, phí và phần chưa rõ. Khi chạy thành công tiếp tục đánh giá, không chờ xác nhận.

## 5. Đánh giá và bàn giao

Sau khi đủ receipt, khóa kết quả trước khi đọc gold. Chạy evaluate --bundle $bundle --run-dir $measurement --gold $gold. So baseline mới với lịch sử 7/12, 473 cặp và 510 hit. Báo drift, MRR, rank delta, Recall@10 micro/macro và theo pool, gold thêm/mất và đường evidence theo từng query case. So PROPOSITION chính và CONTEXT bổ sung riêng với baseline mới. Nếu thiếu arm, không tuyên bố thắng. Không suy F1 Review. Chỉ đề xuất dùng tiếp khi tăng gold duy nhất, không mất gold cũ theo query case, không vi phạm binding. Không tự đổi mặc định.

Báo logical/physical, alias, token thực/padded, attempts, lỗi/unknown, worker, startup, queue, client wall không cộng chồng thời gian, chi phí đo được hoặc ước tính có căn cứ. Thiếu giá ghi UNKNOWN, không dùng làm điều kiện chặn. Giao REPORT.md, READINESS.json, INPUT_BINDING.csv, USAGE.csv, GOLD_DELTA.csv, BASELINE_DRIFT.csv, nhật ký và checksum. Không commit/push. **Dừng sau B2 hoặc tại lỗi kỹ thuật chưa thể xử lý an toàn.**
