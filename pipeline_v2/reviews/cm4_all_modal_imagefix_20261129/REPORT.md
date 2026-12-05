# Sửa image và tái dùng archive — 29/11/2026

**Đã sửa thứ tự build image và thêm overlay code để không pack/copy lại tar 12,4 GB.** Chưa deploy/upload hoặc chạy remote sau sửa. [AG_RUN.md](AG_RUN.md) là lệnh hiện hành.

## Lượt AG đã chạy

AG báo 26 test PASS, pack thành công 46.419 file / 12.348.825.501 payload byte; tar 12.428.840.960 byte. Hash mất 292,71 giây, pack 1.368,46 giây, tổng **1.661,17 giây**. Manifest SHA256 `7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea`; Codex đã đọc xác nhận hash/size này.

Deploy CPU app `ap-551EDenv3lAGqXPbiJFNB9` dừng vì build step sau `add_local_*`. AG ghi ba image trung gian build 19,77 / 25,14 / 5,15 giây; chưa upload, submit rehearsal hoặc inference. **0 model call/token mới**, nhưng billing image build chưa được đo; không gọi toàn đợt miễn phí. Trạng thái remote là thông tin AG cung cấp, Codex chưa gọi API kiểm lại.

## Lỗi và sửa

`app.py` đặt `.env({'PYTHONPATH': '/opt/cm4'})` sau `.add_local_dir(...)`. Đã gộp PYTHONPATH vào `.env(...)` trước mount. Import app chưa đủ phát hiện vì SDK 1.5.3 xử lý mount lazily; kiểm local ban đầu thiếu bước này.

Regression mới mô phỏng đúng bookkeeping deferred mount rồi gọi guard thật `_assert_no_mount_layers`, không gọi loader/resolver/client. Image sửa PASS; cách viết cũ tái hiện đúng `InvalidError`. Actual image build mới vẫn cần AG xác nhận.

## Giữ nguyên base, cập nhật nhỏ

Không xóa/sửa bundle gốc hoặc tạo tar lớn mới khi G: còn khoảng 3,6 tỷ byte trống. `prepare-update` tạo namespace mới:

- `base-manifest.json`: nguyên byte manifest gốc, kèm hash pin.
- `manifest.json`: inventory cuối, lineage base và hash/size overlay.
- `overlay.tar`: chỉ ba Python file thay đổi: `app.py`, `bundle.py`, `cli.py`.
- `archive-source.json`: chỉ dẫn local đến tar gốc với size/mtime, không upload descriptor này.

Uploader stream tar gốc một lần cùng ba file portable nhỏ, không copy/hardlink tar hoặc force overwrite. Cloud kiểm toàn bộ base trước khi áp code, rồi kiểm lại inventory cuối. Chặn đổi config/model/campaign/unknown, xóa file kế thừa, thêm data, layer chồng layer, sai code binding, member thiếu/trùng/unlisted, symlink và traversal.

Hash data được kế thừa từ base, chưa đọc hash lại toàn data hoặc tar 12 GB ở local. Với base thật chỉ xác nhận manifest hash và archive size/mtime; **không gọi stat là bằng chứng hash archive**. Cloud phải xác minh toàn bộ nội dung trước runtime. Với fixture nhỏ đã kiểm base nguyên byte và extraction đúng. Giữ cả tar gốc và namespace overlay đến khi upload hoàn tất.

## Kiểm tra

**40 test PASS**: 2 SDK graph, 12 layered bundle, 14 migration runtime, 9 vector cache và 3 adapter regression. Tester độc lập chạy 14 test image/layer và các case adversarial bổ sung, không còn defect xác nhận. Một thử nghiệm loader SDK trực tiếp của tester được dừng local và thay bằng kiểm graph không gọi loader; không có remote/provider call.

Validation overlay thật ở [validation.json](validation.json); failed-attempt accounting và base binding ở [before.json](before.json). Không sửa báo cáo/receipt lịch sử để gọi deploy lỗi là PASS.

Chưa actual deploy mới, upload, cloud extraction/restore hoặc Linux replay. C3full/cjson1 unknown giữ nguyên, không resume/resend. Bước AG tiếp chỉ CPU rehearsal, 0 model calls; không redeploy ba GPU app hoặc đổi scaler. Thứ tự image và cơ chế update đã qua kiểm local, chưa đủ kết luận cloud chạy thành công hoặc tăng tốc.

## Overlay thật đã chuẩn bị

Namespace `cache/cm4-modal-overlay-20261129-imagefix`, manifestSHA256 `8951c386e60311e56fbc2adf4b58bc0edc6a70bc128fd03ed5b56c314645abbf`, bundle ID `8951c386e60311e56fbc2adf`. Code overlay **51.200 byte (50 KiB)**; toàn bộ bốn file mới **19.356.686 byte** gồm hai manifest và descriptor, không tạo tar lớn mới. Tester độc lập xác nhận raw cả ba member khớp manifest/code hiện tại, base-manifest nguyên byte, toàn bộ metadata/campaign/budget/blocked query kế thừa chính xác. 46.419 path giữ nguyên. Không recompute hash toàn tar thật hoặc cloud extract trong lượt này.
