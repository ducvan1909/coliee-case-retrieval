# Sửa snapshot mount root — 29/11/2026

Cloud continuation preflight **chưa đạt**: call `fc-01M8KMGJTV3V0HEYNP7Y3R2JN1`, run `cpu-cont-20261129-192937`, dừng tại `find_verified_snapshot` trước Qdrant sidecar/continuation/provider. Saved local collect failure xác nhận `SnapshotReuseError`; AG logs báo root mount `/inputs` hoặc `/state` là symlink. Đây là lỗi guard host do Codex viết; test ban đầu chỉ dùng thư mục thường nên không phát hiện.

## Những phần đã đạt từ lần AG chạy

- Deployment CPU v2 thành công, 6,811 giây theo AG, cùng app/function hiện hành.
- Upload reference đúng **19.471.203 byte / 7,98 giây**, `archive_upload_bytes=0`; không truyền lại tar12GB. Upload receipt local khớp bundle `61edec936aeced3ff9aad1c9`.
- AG báo base→overlay→final extraction/hash đã qua khoảng128giây; saved failure chứng minh chưa tới bước dùng snapshot. Không coi preflight đã PASS hoặc chất lượng model đã được đánh giá.
- 0modelcall/token mới; CPU client wait130,985giây, khoảng128giây container theo AG; billing/peakRAM chưa đo, không phải zero cost. AG báo tasks0/container0, owner giữ chính xác nonce `cbce9955f8ef4853a1e57bcc7ab4e121`, State run folder trống. Các số đo remote/logs/owner vẫn là evidence AG, Codex không gọi remote để xác minh lại.

## Bản sửa

Chỉ `experiments/cm4_modal_runtime/snapshots.py` đổi so với continuation2: resolve hai root do coordinator cấu hình thành thư mục canonical, kiểm chúng tồn tại và là directory. Root là trusted Volume attachment; manifest không được tự chọn root. `contained()` vẫn bác symlink/ancestor link/đường dẫn thoát ở mọi file index, manifest, proof hoặc snapshot bên dưới canonical root. Không sửa data key, proof/hash/schema checks, native state/budget/prompt hoặc cache keys.

Thêm hồi quy cho platform mount flag và descendant guard, root thiếu/file, cùng hai bài real symlink. Windows sandbox không cấp quyền tạo symlink (`WinError1314`), nên hai bài real symlink được đánh dấu **SKIP**, không tuyên bố đã test Linux mount thật. Một thử nghiệm `resolve(strict=True)` cũng gặp WinError5 trong sandbox; bản cuối dùng resolve mặc định kèm is_dir và đã kiểm root thiếu/file fail.

Kết quả cuối **53 tests: 51 PASS, 2 SKIP**, 6,922giây, không fail. Gồm snapshot/archive/runtime/resource/image/layered/cache/wave và3tests releaseowner. Không cần chạy lại full semantic prepare chỉ vì đổi snapshot root: kết quả4.169token/64tests cũ thuộc continuation2, được ghi là evidence kế thừa, không gán binding mới. Actual mount reuse trên Modal vẫn chưa chạy sau sửa.

## Owner và bước AG tiếp theo

Giữ nguyên mọi receipt/history và owner remote trong lượt Codex. Thêm operation riêng `release_failed_owner.py`: preview read-only, release explicit chỉ exact old owner/call/exception/empty State run, xác nhận không active worker, lưu admission/result. Pending/expired/khác owner/checkpoint không trống phải dừng. Đây là thao tác một lần do AG, không TTL hoặc tự recovery/resend. Dict chưa có compare-and-pop atomic ở đây; yêu cầu không operator khác sửa owner đồng thời, recheck ngay trước pop và kiểm deleted value sau pop.

[AG_RUN](AG_RUN.md) chỉ định release đúng lease cũ → deploy CPU → upload overlayreference mới → một CPU continuation-preflight0model → collect cùngcall → báo/dừng. Không mở GPU/native/materialization hoặc auto-resume unknown. Chưa deploy/upload/remote call/owner mutation bởi Codex.

Bundle/hash/data key và hash nguồn AG/receipts nằm trong [validation.json](validation.json), kiểm bằng [validate.py](validate.py). Không thay các báo cáo/overlay/failed child đã seal để làm lần chạy cũ trông đạt.

Final bundle `188d41bd41447fa4647d689a`, manifest SHA256 `188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a`, thư mục `cache/cm4-modal-overlay-20261129-mountfix`; overlay163.840B, payload upload19.470.972B cộng reference231B. Tar cũ12.428.840.960B không copy/repack; data key vẫn `9de317a25978d2e085185e043d8aa02e9c78c00cf0203140582ef297c768324e`. Local prepare overlay212,621s là chi phí chuẩn bị, không phải số đo provider. Bản sửa nhỏ và test do Main thực hiện; không claim có independent subagent review lượt này.
