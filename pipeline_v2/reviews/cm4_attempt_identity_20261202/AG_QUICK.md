# Chạy tiếp bằng một lệnh

Theo yêu cầu đơn giản hóa ngày02/12/2026, AG dùng lệnh sau tại repo:

```powershell
Set-Location 'G:\Git\coliee-case-retrieval'
.\.venv\Scripts\python.exe pipeline_v2/reviews/cm4_attempt_identity_20261202/run_ag.py
```

Lệnh mặc định đã chuyển sang gói sửa SDK, tiếp tục checkpoint145. Gói696b trước đó đã terminal với lỗi lazy FunctionCall; không submit lại gói đó. Script tự chọn profile/environment và chạy preflight → deploy CPU → upload → submit → collect. AG không cần chuẩn bị lại bundle/plan, kiểm hash thủ công hoặc làm theo nhiều runbook.

Nếu cửa sổ hoặc AG bị ngắt, chạy lại chính lệnh trên. Có saved call thì chỉ collect; có kết quả thì trả kết quả đã lưu. Nếu chỉ có admission mà chưa lưu được call ID, lệnh dừng và báo rõ để tránh gửi trùng. Đây là trường hợp chưa biết submission thành công hay chưa, không tự coi là chưa chạy.

Muốn xem các bước trước khi thực hiện:

```powershell
.\.venv\Scripts\python.exe pipeline_v2/reviews/cm4_attempt_identity_20261202/run_ag.py --dry-run
```

Script điều phối local, không đổi runtime, checkpoint, model hoặc ngân sách. Bản thân Codex chỉ kiểm local; AG/user chạy lệnh thật. Gói đã có giữ giới hạn968 controller/5 embedding/6 reranker. Các kiểm tra nội bộ hiện có vẫn hoạt động; thay đổi này giảm thao tác vận hành, chưa giảm token inference hoặc chứng minh chất lượng retrieval.

AG chỉ cần báo: call/status hoặc lỗi, đường dẫn result và token/request/latency đã dùng. [Báo cáo sửa SDK](REPORT_SDK_REPAIR.md) ghi bằng chứng và gói hiện hành; runbook AG_RUN_ADOPT trước đó là lịch sử của gói696b.
