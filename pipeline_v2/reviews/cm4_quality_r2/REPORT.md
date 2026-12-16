# R2 — Evidence preservation, offline B4a + P1

Nhánh `codex/retrieval-quality`, tiếp tục R1 `b7d58c0`; tài liệu giao việc đọc tại main `9604695`. Không merge main/Review Quality.

- [R2.1 — P1 host API](R21_REPORT.md): 44/44 tests, 86/86 replay PASS; checkpoint riêng đã push `8be3ccc14bd63b075152c6ee1d8598f87b8af54a` trước khi mở R2.2.
- [R2.2 — explicit offline B4a + P1](R22_REPORT.md): 49/49 tests, 86/86 replay PASS; Production/E1/partial 375/160/87 cặp và 410/166/99 hits. B0 mặc định/campaign giữ nguyên.

Chi tiết thứ tự candidate case, full refs, gold paths, focus 024310 và phân bổ usage/cost lịch sử nằm trong CSV/JSON cùng thư mục. Không có inference/retrieval mới, deploy, thay campaign/pins, B4d hoặc R3. Counterfactual downstream bytes/verdict/F1/cost UNKNOWN. Dừng sau R2.2.
