# AG — G1 Qwen3.8 hữu hạn trên ducvan122006/main

Từ `G:/Git/coliee-case-retrieval`, đọc `REPORT.md`, `READY.json`, `COST_BUDGET.json`. Không chạy lại deploy/bootstrap hoặc inference command cũ. Codex chưa thực hiện lệnh thật bên dưới.

Chỉ kiểm seal/tokenizer/caps và in phạm vi, **0RPC/0GPU**:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_g1_20261205.run_ag --dry-run
```

AG thực hiện đúng G1 đã đóng: tối đa **1 inspect_runtime +12 generate**, không retry tự động:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_g1_20261205.run_ag
```

Lệnh bootstrap SDK profile từ `.env` trước SDK import và kiểm config phải khớp snapshot. Nếu shell có process overrides trỏ tài khoản/config khác, wrapper báo mismatch; không đổi plan/pins để né lỗi.

Lệnh thật sẽ:

1. Kiểm sources, snapshots, actual controller ID `fu-VPDpsilRqZnkym54ljyOXH` và workspace.
2. Tạo configured owners Dict nếu thiếu, atomic once grant mới và fence remote riêng từng effect, không xóa grant hay global CPU owner.
3. Gọi `inspect_runtime` một lần: load weights/GPU, kiểm source/model/revision/image/assets/runtime/decoder/caps/VRAM. Đây có chi phí GPU.
4. Nếu runtime đúng, chạy12 schema probes tuần tự, mỗi probe một generate. Lưu admission/call ID/raw/receipt và summary, kiểm query multiword/host budget448.
5. Xuất `G1_ACCEPTED.json` nếu mọi check đạt. Đây là G1 protocol acceptance, không phải chất lượng pháp lý hoặc cho phép E1/E2.

Journal cố định:

`G:/Git/coliee-case-retrieval/cache/cm4-g1-executions/g1-qwen38-ducvan122006-20261205-01/`

Nếu phiên local gián đoạn: giữ nguyên journal và chạy lại **cùng lệnh** để collect saved call/reuse raw, không tăng cap. Admission thiếu call ID hoặc mất grant/journal thì wrapper dừng; không xóa file/grant, không đổi RUN ID để gửi lại. Đang pending thì poll cùng call; không gọi cancel hoặc đổi model/GPU/runtime vì chờ lâu.

Nếu OOM, runtime mismatch, schema/length/usage sai: giữ receipts và logs, trả Codex. Không deploy bản khác, đổi precision/caps/prompt/schema, ép gọi tiếp hoặc retry đến khi có nhãn mong muốn.

AG trả:

- Command/exit code, plan hash, profile/workspace/function/call IDs.
- `summary-*.json`, `G1_ACCEPTED.json` nếu có, `AG-error-*.json` và full `effects/` receipts/raw.
- Runtime/source/tokenizer/decoder/VRAM free/total/allocated/reserved/peak; startup và latency/token từng probe.
- Failed/invalid/unknown calls và token cost floor; billedGPU/allocated idle/money để unknown nếu chưa có telemetry.
- Không coi nhãn bị schema ép ở smoke là đánh giá semantic đúng. Không chạy E1/E2, case retrieval/review, corpus upload hoặc embedding/reranker trong lệnh này.
