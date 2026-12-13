# AG: kiểm shortlist 016438 bằng 4B và 8B

Thực hiện [AG_RUN.md](AG_RUN.md), [REPORT.md](REPORT.md), `READY.json` và [quy trình giám sát](../../docs/CM4_AG_MONITORING.md). Chỉ gói targeted replay độc lập trên 3 frozen inputs/232 passages của query case `016438.txt`; giữ top10 passages. Dùng hai deployment comparison 4B/8B hiện có, không deploy lại hoặc đổi production.

Preflight release/input pins và actual `ducvan122006/main` deployments trước admission. Thiếu app hoặc sai receipt/model/source/function pins thì dừng báo Codex. Chỉ chạy tối đa 2 tokenizer inspections + 6 scoring calls, 0 retry; không chạy lại baseline0.6B, controller, embedding/retrieval hoặc campaign. Gold chỉ local evaluator.

Theo dõi logs xuyên suốt và lưu console cùng hai app logs. Giữ admission/submission/receipt/error/client records; unknown không resend. PAUSE ở canonical directory dừng admission/client wait, không tự hủy in-flight; chỉ cancel saved call thuộc gói theo handoff. Không stop app chung, reset owner hoặc đổi directory để chạy lại. Collect chỉ saved call, không submit phần thiếu.

Khi đủ receipts hợp lệ, chạy evaluate và báo per-request gold ranks, shortlist gold gained/lost và union coverage /4 của0.6B/4B/8B; usage/latency/VRAM/chi phí gồm startup, lỗi, unknown. Không gọi shortlist coverage là final COLIEE F1; không tự promote model. Khi lỗi/mismatch/OOM/unknown, dừng và bàn giao artifact/call IDs, không tự sửa code hay retry.
