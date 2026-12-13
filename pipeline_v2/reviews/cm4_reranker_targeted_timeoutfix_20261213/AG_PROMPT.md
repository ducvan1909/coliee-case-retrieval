# AG: collect saved scoring call và tiếp tục năm cells

Thực hiện [AG_RUN](AG_RUN.md), [REPORT](REPORT.md), `READY.json` và [monitoring](../../docs/CM4_AG_MONITORING.md). Dùng module continuation mới, không sửa source/owner/pins cũ, không chạy lại CLI nguồn.

Collect `fc-01M9PWZ5XAGJS6XVJQ3Z1618FE` bằng saved ID, reuse hai inspect receipts. Chỉ khi cả3inherited receipts valid mới run đúng5missing score cells,0retry/0deploy. Không resend ba calls cũ, không đổi model/batch/GPU/top10, không controller/retrieval/embedding mới. Input query case016438 exact3requests/232passages mỗi arm giữ nguyên; gold chỉ local evaluator.

Theo dõi full logs xuyên suốt, pinfunctions và deadline1200s; pause/unknown/mismatch/OOM dừng theo handoff. Không xóa owner, đổi directory hoặc tăng allowance để retry. Sau mất kết nối chỉ collect savedcalls, không run lại. Báo ranks/unionrecall ba model khi đủ receipts; giữ toàn bộ source error/clientwait và chi phí lỗi/unknown/startup/idle, không gọi shortlistrecall là finalF1 hoặc tự promote production.
