# Lệnh AG — policy quyết định tìm nguồn Qwen3.8

Đọc `AG_PROMPT.md` trong cùng thư mục: đây là prompt giao việc chạy **và chấm ngữ nghĩa**, không chỉ chạy lệnh rồi báo schemaPASS. Đọc READY/PLAN/COST_BUDGET/REVIEW_RUBRIC. Không tự reseal hoặc sửa packet sau khi nhìn kết quả.

## Kiểm local

Tại `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_source_need_decision_20261206.run_ag --dry-run
```

Dry-run exit0/LOCAL_VALID_NO_RPC mới được execute. Source/SDK/function/model/schema mismatch thì trả Codex, không fallback hoặc cập nhật pins.

## Chạy đợt1

```powershell
.\.venv\Scripts\python.exe -B -u -m pipeline_v2.reviews.cm4_source_need_decision_20261206.run_ag
```

Run `source-need-qwen38-policy-20261206-01`;24generation+1runtime inspection,0retry/embedding/reranker/deploy. Không chạy corpusretrieval hoặc fullcase. Guard đọc global owner trước admission; owneractive phải dừng khôngclear/retire task khác. Runtime phải đúng Qwen3.8 đã pin. Full native action catalog trong representation compactv2, không ép model chỉ chọn assessment; alternative đọc/skip/close được báo riêng và không execute trong đợt1, không giả resolution sau đọc. Host replay assessment bằng Engine.step thật.

Khi mất kết nối chỉ collect calls đã admit:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_source_need_decision_20261206.run_ag --collect-only
```

Lệnh thường tiếp tục cells chưa admit trong cùngplan; calls đã có savedID phải collect/reuse. Admission thiếu callID là uncertain, dừng khôngresend/xóa state. Không tăngcap/đổi runID sau lỗi. Errors/raw/receipt và usage của invalid giữ nguyên.

## Đánh giá local sau khi thu

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_source_need_decision_20261206.run_ag --evaluate-only
```

Lệnh này không gọi provider; report xuất native proposed/effective state và review_tasks so sánh haiarms. AG chấm từngpair theo AG_PROMPT/REVIEW_RUBRIC, ghi bằng chứng/source offsets và các khoản chưa đo. Không dùng expecteddecision để autochấm source correctness. C01–C04 có conditionalalternatives; N-controls kiểm false-search.

Đợt2 follow-up sequences đang NOT_READY/0authorizedcalls. BM25/dense trong query case là phần làm sau. Không chạy thêm bất kỳ pha nào vì thấy đợt1xong.

Theo dõi full logs và điều kiện dừng tại `pipeline_v2/docs/CM4_AG_MONITORING.md`; báo actualrequests/tokens/latency/startup/wait/hosttime/unknownbilling, invalid/retry và uncertainty. Nếu cancel chỉ đúng savedcall của gói, không đụng workloads khác. Gửi toàn bộ journal `cache/cm4-source-need-decision/source-need-qwen38-policy-20261206-01/`, logs, AG-report và bảng chấm24cells về Codex; chưa có semanticreview thì giữ PENDING.
