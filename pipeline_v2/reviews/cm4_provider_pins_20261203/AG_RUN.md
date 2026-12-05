# Chạy campaign đã sửa pin provider

Tại root repo `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/f8882edef50de77ef682867e.json
```

Tự kiểm proof → deploy CPU → upload → T1 successor → đánh giá → T3 fresh → đánh giá. Giữ owner/grants/admission/checkpoints cũ; không chạy lại hai campaign đã lỗi. Nếu có saved call thì chỉ collect; admission thiếu call ID thì dừng. Xem [REPORT](REPORT.md) và [runbook](../../docs/CM4_AG_RUNBOOK.md).
