# Continuation reranker 016438: sửa timeout polling, giữ ba calls cũ

AG dừng lúc 12:11:02+07:00 ngày13/12/2026. Local artifact xác nhận source owner/input/pins nguyên vẹn,3admissions/3submissions,2inspect receipts hợp lệ,1scoring receipt chưa collect. SDK Modal1.5.3 `_functions.py:331` ném built-in `TimeoutError`; old `replay.wait_call` chỉ bắt `modal.exception.TimeoutError`. Bộ test trước kiểm failure/unknown nhưng thiếu regression built-in polling timeout rồi trả success. Đây là lỗi client đã xác nhận, không phải bằng chứng model/GPU scoring fail.

Saved log ghi `RERANK_END request=9dc081ddd437c8a8 status=success seconds=3.912` lúc12:11:14, sau lúc client thoát. Call `fc-01M9PWZ5XAGJS6XVJQ3Z1618FE` phải collect cùng ID; không resend. Score/token/VRAM của call vẫn chưa được Codex xác minh từ receipt. Hai inspectors đã có receipts valid; token sums mỗi arm58394, gồm9855/25636/22903 theo ba inputs.

Giải pháp dùng module continuation mới, manifest/runtime pins riêng, giữ nguyên các source đã pin `core.py/replay.py/cli.py`, owner và records nguồn. Local prepare đóng snapshot history; AG collect saved call rồi run đúng5cells chưa admit. Tổng lineage vẫn8calls; mới5score/411pairs/106933inputtokens,0retry. Poll bắt hai kiểu timeout, không resend; transport exception khác dừng. Owner claim mới và original admission exclusivity giữ không chạy trùng; pause/deadline giữ outcome unknown trung thực.

Đầu vào/order/documents/source hash/offsets/top10/revisions và gold-only evaluator như [gói nguồn](../cm4_reranker_targeted_016438_20261213/REPORT.md). Gói mới không thay production/campaign, không gọi lại baseline/inspect/score đã submit. [Lệnh AG](AG_RUN.md) là handoff hiệu lực cho continuation này; không chỉnh READY hoặc report lịch sử để che lỗi.

Codex chỉ kiểm local, không inference/deploy/collect remote. Kiểm regression và prepare/validate/status ghi trong `VALIDATION.json`, release/input pins ở `READY.json`. Chưa có quality comparison mới hoặc full scoring receipts; hai apps đã được AG xác nhận deployed ở preflight nguồn, chưa cần redeploy.
