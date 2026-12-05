# P1 smoke 4 — 26/11/2026

Đã đối chiếu trực tiếp receipts và source payload sau báo cáo AG. **4/4 success**, không invalid/failure/unknown/pending admission; exact token/runtime/model pin, schema/ref/result seals PASS. Input **20.215**, output **1.054**, provider latency **98.353,15 ms**. [Snapshot](smoke4_validation.json), [paired analysis tại mốc 4/37](smoke4_analysis.json). Không gọi inference bởi Codex, không sửa code/prompt/cap.

**AG tiếp tục 33 calls theo plan đã khóa**, không cần một vòng xin xác nhận thêm cho cùng scope. [AG_RUN.md](AG_RUN.md) đã quy định tiếp tục sau smoke hợp lệ. Đây là hoàn thành phép đo P1, không duyệt native 290 pairs hoặc semantic acceptance. Giữ cả ca tốt/xấu và phân tích đủ cohort, không đổi prompt/evidence theo bốn outputs đầu.

- Q01_011064: reason nhận biết A dẫn FCA và B áp dụng Aqua-Gem; chưa nêu được cầu nối A→B itself. Cần giữ như một suy luận chưa được hỗ trợ đầy đủ, không suy toàn A không dẫn B ở nơi khác.
- Q04_011064: context mới A `[12036,13236)` chứa `244 F.T.R. 256 (T.D.), at para. 39`; B `[18487,20507)` có [39] trích Lemieux với phần văn bản tương ứng. Đây là evidence bổ sung thực sự cho liên kết qua nguồn trung gian. B trích C không tự loại B; A có thể viện dẫn B đang thuật lại C. Reporter B chưa hiện trong header nhận được, nên không tự adjudicate binary positive, cũng không bác chỉ vì B trích Lemieux.
- Bốn reason đều dài 240 ký tự, một số dừng giữa ý. JSON hoàn chỉnh và finish_reason stop; không phải terminal token-length failure. Khả năng audit reason có giới hạn cần ghi, không tăng cap trong arm hiện hành.

Sau đủ 37, kiểm reason/ref fidelity và label transitions trên toàn cohort, giữ Q58 binary negatives tách khỏi unresolved và strong links/disputed chưa adjudicate. Native bound/readiness vẫn not_assessed, chưa có kết luận F1.
