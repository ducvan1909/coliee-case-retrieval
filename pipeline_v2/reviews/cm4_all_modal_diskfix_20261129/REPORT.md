# Sửa disk request khi đăng ký Modal Function — 29/11/2026

**Đã bỏ `ephemeral_disk=102400` và dùng disk mặc định của Modal.** Giữ CPU 4 core, RAM 16 GiB; thêm kiểm dung lượng trống thực trước extraction. Chưa gọi deploy/upload/remote trong lượt sửa này. [AG_RUN.md](AG_RUN.md) là lệnh tiếp theo.

## Lượt AG vừa chạy

Image build sau env fix đã **PASS**: `im-RbAc0I5lLHXkWzplF6Y4u6`, 3,71 giây. Function registration **FAIL** với `Function disk request out of bounds: 102400 MiB. Must be between 524288 and 3145728 MiB.` App `ap-CQOUGd0zZBY3717vvMaFiy` stopped theo AG. Chưa upload/rehearsal/model, 0 token mới. Billing image build chưa có số đo; giữ riêng chi phí chưa biết thay vì coi cả đợt bằng 0. Codex không gọi API kiểm lại trạng thái remote.

## Sửa cấu hình và kiểm local

Theo [Modal resources](https://modal.com/docs/guide/resources), quota disk mặc định 512 GiB, còn `ephemeral_disk` dành cho yêu cầu tăng dung lượng. Request disk tường minh có thể tăng memory request theo tỷ lệ 20:1. Vì vậy bỏ override phù hợp hơn tự tăng lên 512 GiB và thay đổi tài nguyên tính phí. Quota không phải dung lượng SSD vật lý được giữ riêng; chưa kết luận billing hay peak usage.

SDK 1.5.3 không kiểm range server ở bước convert: giá trị cũ 102400 vẫn serialize bình thường, nên import/test cũ không phát hiện. Bản sửa kiểm cấu hình thật `execute._spec` và gọi converter SDK: **disk None → protobuf 0**, CPU **4000 millicore**, RAM **16384 MiB**. Không giả lập SDK có rule server mà thực tế không có; chỉ actual registration sau sửa mới chứng minh server chấp nhận.

`check_scratch_space` đo dung lượng trống trên worker trước giải archive/Qdrant. Floor `max(64 GiB, 2*bundle_bytes + 2*points*2560*4 + 8 GiB)` là headroom bảo thủ cho extraction/vector/snapshot/index, không phải peak đã đo. Với bundle hiện tại floor là 64 GiB. Thiếu dung lượng sẽ dừng trước extraction/provider; log free/floor để AG báo. Guard nằm sau global owner claim, nên lỗi sớm giữ owner và chưa có checkpoint cloud; cần giữ CPU call/log/collect failure và đối soát, không tự pop hoặc submit lại.

**44 test local PASS**: 4 resource tests mới + 40 regression image/layer/runtime/vector/attestation. Tester độc lập xác nhận spec/converter và test resource; kiểm biên 64 GiB đủ và thiếu 1 byte bị bác. Các kwargs CPU còn lại được SDK 1.5.3 hỗ trợ, không gọi đó là đã qua kiểm server.

## Bundle và điểm dừng

Tạo namespace overlay mới `cache/cm4-modal-overlay-20261129-diskfix` **từ base gốc** `cache/cm4-modal-bundle-20261129-131326`, không layer chồng layer, không repack/copy/xóa tar 12.428.840.960 byte. Overlay imagefix cũ giữ nguyên cho lịch sử. Code cập nhật vẫn chỉ `app.py`, `bundle.py`, `cli.py` so với base gốc; corpus/model/config/campaign/budgets/unknown giữ nguyên.

Kết quả kiểm artifact thật và hash mới ở [validation.json](validation.json); ghi nhận failed attempt ở [before.json](before.json). Chỉ kiểm manifest hash và tar stat, không hash hoặc extract lại tar thật 12 GB ở local. Cloud vẫn phải kiểm base→overlay→final trước runtime.

AG dùng [AG_RUN mới](AG_RUN.md): local checks → deploy CPU app → upload lần đầu → CPU rehearsal 4 query bằng embedding đã có → báo rồi dừng. Không redeploy GPU models, đổi scaler, fresh-case run hoặc resume c3full/cjson1 unknown. Actual server registration, Linux extraction/restore/replay và tốc độ cloud vẫn chưa nghiệm thu.

## Artifact thật đã kiểm

Manifest SHA256 `5ac3a7ee7e9d0cf687f34730998389e3a1de08e2488b44329577978578b81987`, bundle ID `5ac3a7ee7e9d0cf687f34730`. Overlay 51.200 byte (50 KiB), tổng bốn file mới 19.356.686 byte. Kiểm độc lập: đúng ba member code với hash/size khớp code hiện tại; base manifest và imagefix cũ giữ nguyên, metadata/campaign/budget/blocked query kế thừa chính xác. Tar gốc chỉ kiểm size/mtime, không đọc hash toàn archive. Không còn concern được xác nhận trước bàn giao AG, vẫn cần actual registration/replay.
