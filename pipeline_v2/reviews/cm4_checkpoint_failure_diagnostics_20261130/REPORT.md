# Checkpoint failure: audit và bản sửa giới hạn

Ngày 30/11/2026. Đầu vào là báo cáo AG và quickcollect gen 88. Không gọi Modal, deploy hoặc inference trong lượt Codex này. Không sửa receipt, checkpoint nguồn, budget hay các báo cáo lịch sử.

## Evidence thực tế

Đã kiểm lại seal gen 88 và 10 file / 13.062.649 byte local, metadata có seal của gen 84–88, payload effect 28 khớp rendered prompt/schema/cap trong manifest. `audit.json` ghi SHA, đường dẫn, JSON evidence và offsets UTF-8 bytes của trace. Bốn source file trước khi sửa được lưu byte nguyên gốc trong `pinned_sources/` và khớp bundle f1288b99.

Gen 84/85/86 lần lượt là attempt/submitted/returned của lượt 27. Gen 87 là native_terminal_state, thêm attempt lượt 28; gen 88 thêm native-result. Không có generation provider_attempt của lượt 28. Theo code đã review, SDKspawn chỉ chạy sau ACK checkpoint thành công; ACK thành công buộc phải có một generation provider_attempt trước đó. Vì vậy evidence hỗ trợ mạnh lỗi ở checkpoint trước SDK, khác với suy đoán chỉ dựa vào thiếu submission marker.

Giới hạn: hash các helper trong image CPU thực chạy chưa được đo trực tiếp; code pins đã kiểm là source bundle/local. Call graph thiếu cả các child đã biết thành công nên không dùng absence của graph để chứng minh không có RPC. Underlying exception của checkpoint cũ đã bị mất. Giữ receipt unknown, reserve 2.325/1.024 và không tự cho phép resend hoặc đổi usage thành 0.

## Hai lỗi host đã xác nhận độc lập

1. Runtime chỉ gửi exception class trong ACK tạm ngoài checkpoint roots; worker thay bằng RuntimeError chung. Khi transport báo unknown, nguyên nhân và file gây lỗi không còn trong artifact.
2. Checkpoint hash/copy trực tiếp telemetry đang được heartbeat append. Reviewer và implementer đều tái tạo bằng production Checkpoints/EffectJournal/FunctionProxy: append sau digest trace làm ValueError `Checkpoint blob content differs`, 0 SDKspawn, 0 generation. Đây là lỗi có thể tái tạo; chưa chứng minh nó chính là nguyên nhân actual lượt 28.

## Phạm vi sửa

Giữ diagnostic có giới hạn trước ACK lỗi: reason, ordinal, phase, source relative, error class/code, errno/sqlite code và stack frame không có locals/message/payload. Diagnostic nằm dưới workdir để checkpoint cuối có thể bảo toàn; lỗi ghi diagnostic vẫn chặn provider. Worker giữ diagnostic reference thay vì bỏ toàn bộ nguyên nhân. Không đổi nhãn transport, retry, budget, model, prompt hay phases.

Chỉ ba telemetry path `work/native/trace.jsonl`, `work/native.stdout.log`, `work/native.stderr.log` được snapshot thành prefix có giới hạn. Các file SQLite/evidence/manifest và state khác tiếp tục qua consistency checks nghiêm ngặt. Chi tiết cuối và kiểm thử ghi trong validation.json sau nghiệm thu.

Main đã chạy 57 test PASS trong 1,205s: 12 mới, 14 runtime, 27 diagnostics trước và 4 local reuse. Reviewer độc lập đọc bản cuối và chạy 33 test PASS trong 0,417s, không có finding chặn trong phạm vi này. Có kiểm thêm empty prefix rồi append; phép thử atomic replacement thực trên Windows bị OS chặn nên không tính PASS (nhánh inode/device đã review). Chưa deploy/test cloud hay đo tăng tốc. Diagnostic local chỉ trở thành durable khi một checkpoint tiếp theo thành công; lỗi storage lặp lại vẫn có thể ngăn bảo toàn diagnostic.

## Bảo toàn và bước kế tiếp

Đã thêm công cụ local `seed_export.py`: đọc inventory có pin gen 300 và quickcollect, tìm file theo SHA/size, kiểm nội dung thật rồi sao chép sang namespace gen 88 mới. Không hardlink và không sửa bản nguồn. AG dùng exporter cũ `--resume` để tải phần thiếu; chưa cần deploy bản sửa để đọc backup. Prefill không đồng nghĩa đã có full gen 88 hoặc replay đạt.

Prefill thực tế hoàn tất: 4.755 files / 757.595.930 byte đã tái sử dụng; còn 385 files / 391.688.023 byte phải tải. Receipt tại `cache/cm4-account-unknown-gen88-20261130/prefill-result.json`. [AG_RUN.md](AG_RUN.md) đã sẵn sàng cho bước tải nốt rồi dừng.

Sau full export mới kiểm DB 1.696 events, request/receipt cuối, replay/progress, cache consume và lineage để chuẩn bị successor. Không chạy lại cutover, upload 18 GB, xóa grant hay submit từ namespace cũ. Prediction hiện vẫn 004268.txt, whole_case_complete=false; chưa mở gold/F1.
