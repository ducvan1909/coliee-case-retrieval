# AG: deploy và replay Qwen3-Reranker-4B

Đã sửa lỗi lệnh deploy ở preflight: bắt buộc `modal deploy -m pipeline_v2.experiments.cm4_reranker_compare.modal_app`, dùng READY mới sau module fix. Seal cũ giữ trong `pre-module-fix/68d5c45c953b94e1/`. AG recheck pins/profile/apps/campaign hiện tại rồi tiếp tục deploy/chạy trong allowance đã giao; không cần xin lại vì sửa này giữ nguyên worker/input/caps. Ghi console stdout/stderr bằng Tee theo AG_RUN, giữ log preflight cũ. Nếu có call/campaign mới xuất hiện thì đối soát trước, không xóa marker hoặc gửi lại.

Đọc `AG_RUN.md`, `READY.json`, `REPORT.md` trong thư mục này và `pipeline_v2/docs/CM4_AG_MONITORING.md`. Làm theo lệnh và kiểm pins trước execute. Authorization: deploy riêng gói reranker comparison trên ducvan122006/main, tải weights revision đã pin, chạy một tokenizer inspector và tối đa 24 scoring calls (2 parity 0.6B, 22 request 4B). Không controller, embedding, retrieval mới hoặc full-case replay. Không đổi production, model/revision, batch, giới hạn hoặc tự tăng allowance. Không sửa artifact nguồn hay dùng gold để tạo input.

Giữ app 0.6B hiện hành; chỉ deploy app comparison riêng. Đối soát local campaign marker, active workload và logs trước chạy. Không xóa marker để chạy lại, không chạy campaign từ máy/thư mục khác; local marker không thay thế fence remote đa máy. Nếu có run đang thực hiện hoặc unknown call, chỉ collect cùng saved call ID.

Theo dõi toàn bộ log xuyên suốt run: CPU/coordinator, controller, embedding/reranker, checkpoint, lỗi/retry/unknown, progress_guard và tiến triển evidence. Lưu full log ra file, không chỉ đọc dòng cuối hoặc đợi terminal. Giữ log monitoring riêng với checkpoint correctness.

Phân biệt canonical need ID, candidate case và source revision; wire aliases như r24/r25 có thể đổi giữa các request. Theo dõi stage và timestamps. Gói này chỉ replay reranker: không có controller loop/progress_guard. Kiểm từng admission/submission/receipt, số request đã hoàn thành và microbatch logs. Dừng ngay khi source/model/target mismatch, parity fail, OOM, scores invalid, thiếu receipt hoặc nguy cơ gửi trùng. Không tự thay batch/GPU/model hoặc retry. Nếu log im lặng, kiểm trạng thái đúng saved call; không suy idle/timeout thành chưa thực thi.

Khi dừng: ghi nguyên nhân, request/call IDs, input hash, các receipt đã nhận và thời điểm. Chỉ cancel call/child đã chứng minh thuộc campaign; không dừng workload khác hoặc xóa owner/grants/state. Child/call chưa rõ usage giữ unknown; chỉ collect cùng saved call, không resend. Không resume submit sau dừng. Một lượt tiếp theo cần gói/allowance mới sau đối soát.

Báo attempted/admitted/submitted/returned/accepted/executed riêng; token/provider latency, transport wait, wall time, startup và billing riêng. Giữ chi phí run lỗi/cancel/retry/unknown; không coi bằng 0 hoặc gọi credits là không có chi phí. Partial/pending không phải complete. Không auto-promote 4B vào pipeline.

Sau replay, chạy evaluator trên đúng input và receipts; đọc bảng per-query và hai shortlist. Chấm passage union bằng nguồn thật theo rubric trong AG_RUN, không dùng file gold làm semantic label. Báo coverage gold riêng với relevance/identity đúng search query. Nếu chưa chấm semantic, ghi pending. Bàn giao full logs, deployment/function IDs, receipts, reports và chi phí thực; không chỉ gửi nhận xét rằng 4B tốt hơn.
