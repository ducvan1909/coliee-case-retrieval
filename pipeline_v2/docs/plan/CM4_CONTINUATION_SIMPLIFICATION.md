# Đơn giản hóa việc tiếp tục named train run

Kế hoạch ngày 13/12/2026, đối chiếu checkout `8ee9e17`. Mục tiêu là một lệnh chuẩn bị offline cho Codex khi nâng runtime tương thích và một lệnh resume cho AG. Với run tạm dừng thông thường và pins khớp, AG tiếp tục dùng ngay `resume --run <tên>`.

## Chi phí và nguyên nhân đã kiểm

| Quan sát | Hệ quả |
|---|---|
| CLI trong `pipeline_v2/run.py` có resume. Migration nằm ở các module riêng. `source_context_recovery.py` chọn từ hai source RUN hash, event hash, số requests/actions cố định, lấy hai case đầu và một active case cố định. | Một checkpoint mới dù đã settle vẫn cần sửa source và kiểm lại pins. |
| Manifest của `selected10-evidencefix-20261213` liệt kê 2.836 file nguồn, tổng 1.323.259.283 byte. Journal trên đĩa chiếm 1.322.401.792 byte. `materialize` đọc file hai lần để ghi BLOB vào journal rồi xuất bản bản sao. | Chi phí sao chép tăng theo lịch sử. Lần chuẩn bị này từng gián đoạn vì khóa SQLite trong lúc đọc tiến độ. |
| `train_run.execute_run`, `runner.execute` và `runner.runtime` đều có đường gọi validate_import. Validator duyệt tổ tiên, hash inventory và kiểm bản kế thừa. | Cùng một lần resume có thể đọc lại cùng chuỗi nhiều lần. Cần đo byte đọc và thời gian từng bước trước khi đặt mục tiêu tốc độ. |
| Artifact OFFLINE_REOPEN_VALIDATION ghi 27 events, 8 requests, 5 actions, hai query case COMPLETE, preview request 9 với 0 provider/helper calls. | Đây là fixture nghiệm thu. Lỗi ở mốc trước chỉ xuất hiện khi prepare sau một action thành công, nên test cần đi qua cả bước kế tiếp. |

## Thứ tự triển khai

1. **Tách quyết định resume khỏi nghiệp vụ xử lý sự cố.** Trong train_run, đọc manifest, fence, các PLAN/RESULT, ledger controller, helper receipts và trạng thái writer. Phân loại từng query case theo thứ tự đã seal, gồm đã hoàn tất, đang xử lý và chưa bắt đầu. Dùng cùng bộ kiểm cho CLI, status và vận hành trực tiếp. Nếu pins khớp, tiếp tục đường resume hiện hành. Nếu run đã terminal, trả kết quả hiện có. Nếu có writer đang hoạt động, outcome chưa biết hoặc action/helper chưa settle, trả checkpoint, ID và lý do cần đối soát. Chi phí lịch sử chưa biết của một request đã xử lý phải được kế thừa riêng với outcome chưa biết có nguy cơ gửi trùng.

2. **Thêm lệnh đề xuất `migrate --run <tên>` vào pipeline_v2.run.** Lệnh đọc checkpoint và pins ngay dưới khóa, tự chọn target theo fingerprint nguồn, ledger và runtime đích. Dùng descriptor có version cho toàn bộ tập query case, prefix, source hash, model, options, helper bindings, corpus và thay đổi runtime được review. Định nghĩa compatibility theo phiên bản contract và bản vá đã review. Hash từng run chỉ là dữ liệu thu khi chạy. Drift chưa phân loại, đổi model/corpus/config hoặc receipt lỗi cần thay đổi cách diễn giải phải trả lý do cụ thể. Với lỗi có quy tắc sửa riêng, bổ sung adapter có test cho loại lỗi đó. Giữ khả năng đọc các descriptor cũ và giới hạn bypass cũ tại đúng checkpoint đã duyệt.

3. **Ra mắt lệnh chung với cơ chế copy hiện có trước.** Tái dùng writer lock, transaction và các bước so PLAN/header, import lịch sử, prepare không admission và reopen. Kiểm danh sách query case và kết quả terminal, phát hiện nhiều case đang dở ngoài contract. Ghi bằng chứng usage, cost, retry/unknown, số event và request kế tiếp trước/sau reopen. Xuất tên run đích và lệnh AG từ kết quả thực tế. Persist trạng thái giao dịch để cùng lệnh có thể hoàn tất sau crash ở bất kỳ điểm nào, kể cả giữa ghi fence và đánh dấu ready. Chỉ một target được chạy inference. Một target đã có request mới phải được nhận diện để resume đúng vị trí.

4. **Giảm I/O sau khi đường chung đúng.** Thêm bộ đọc artifact kế thừa cho status, evaluate, cache và runner. Kết quả terminal và file bất biến dùng tham chiếu đến bản đã seal với hash và đường dẫn tương đối trong kho được quản lý. SQLite đang ghi, trace, checkpoint và các file append dùng bản ghi riêng của run con. File nguồn còn được tham chiếu cần được giữ khi dọn cache hoặc chuyển máy. Nếu chưa xác nhận được tính bất biến hoặc caller còn cần đường dẫn vật lý, giữ chế độ copy đã kiểm. Journal của file copy lưu source locator, size, digest và trạng thái publish, có thể đọc lại từ nguồn đã xác minh. Payload chỉ phát sinh trong giao dịch vẫn cần lưu bền. Báo tiến độ qua file nhỏ ghi atomic, tránh quét cột BLOB khi writer hoạt động.

5. **Gộp xác minh lặp và bàn giao.** Truyền kết quả xác minh xuống các lớp trong cùng phiên giữ khóa, ràng buộc với target, pins, fence và prefix. Entry point được gọi độc lập vẫn tự kiểm. Mở tiến trình mới hoặc đổi identity phải tái xác minh. Xuất báo cáo thống nhất cho AG với next request, usage, guard, log, lệnh pause và evaluate. Áp dụng trước trên bản sao offline. Đưa vào checkout vận hành tại boundary phù hợp để AG có thể dùng run đã chuẩn bị theo pins đang bàn giao.

## Điều kiện nghiệm thu

- Cùng runtime, resume run tạm dừng tiếp tục đúng query case. Runtime mới đã review, một lệnh migrate xử lý được ít nhất hai checkpoint khác nhau và một tập query case khác selected10 mà không thêm hash/ID vào source.
- Tại fixture event 27, bảo toàn thứ tự 10 query case, hai RESULT/PLAN terminal, các events sau header và usage của query case thứ ba. Preview request 9, reopen rồi preview lại cho cùng ID, 0 admission mới. Test fixture riêng đi qua reply/action thành công và prepare tiếp. So kết quả evaluate và tổng usage/cost trước/sau, kể cả unknown.
- Thử hai process cùng migrate, migrate đồng thời với resume, crash sau import/trước và sau fence, retry cùng lệnh. Mỗi trường hợp chỉ có một run thực thi được, không gửi lại request. Thử sai hash, thiếu ancestor, sai model, helper còn in-flight và trạng thái không đọc được. Mỗi lỗi dừng trước inference và báo đúng dữ liệu cần xử lý.
- Đo trên cùng fixture event 27 ở chế độ copy và tham chiếu. Ghi thời gian từng bước, byte đọc/ghi, dung lượng tăng của target và journal, số lần hash mỗi artifact. Với chế độ tham chiếu, cùng artifact terminal chỉ tồn tại một bản vật lý quản lý, journal không chứa payload copy của nó. Kiểm lại khi thiếu file nguồn, khi đọc đường dẫn Windows dài và khi mở status/evaluate từ tiến trình độc lập.
- Main nghiệm thu compatibility và quyền chạy. Implementer giao CLI và transaction trước, sau đó mới tối ưu lưu trữ. Tester kiểm độc lập crash/reopen, chi phí, đường chạy cũ và đối chiếu fixture. Có thể phát hành bước 1–3 ngay khi đạt tiêu chí chức năng, đo riêng hiệu quả bước 4–5.
