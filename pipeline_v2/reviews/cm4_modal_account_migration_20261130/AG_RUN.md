# AG — backup nguồn trước khi chuyển hoàn toàn tài khoản Modal

Tài khoản đích chưa tạo; người dùng sẽ đăng nhập sau. **Lượt này chỉ backup read-only trên `aitestvip1`, rồi dừng.** Không deploy, inference, submit/retry, đổi pin hoặc nhả owner/grants. Không cần Docker local.

## 1. Kiểm profile và nguồn cũ

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
Get-PSDrive G
```

Profile phải là `aitestvip1`, không có worker/container hoạt động hoặc operator khác chạy lại nguồn. Nếu đang ở profile khác, chọn lại profile cũ trước khi export. Dự trù khoảng7GB trống cho533MB checkpoint, snapshot5,05GB và metadata. Exporter bác `MODAL_TOKEN_ID`/`MODAL_TOKEN_SECRET` environment overrides mà không in credential; nếu gặp lỗi này, dừng và báo, không in token/config bí mật.

Old CPU call `fc-01M8N28TZ6B67MDT50NG2YKYSP` còn backend pending theo báo cáo;0 container không tự chứng minh call terminal. Giữ owner nonce `f7abb8d2ded84447bf24ca4661a1a593` và grants cũ. Không coi việc hủy poll local là hủy call remote.

## 2. Export gen300 đầy đủ

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.export_checkpoint
if ($LASTEXITCODE -ne 0) { throw 'Preserve partial export and report; no rebind or cutover.' }
```

Mặc định `cache/cm4-account-source-gen300-20261130`. Tool kiểm latest300/hash/seal/binding trước và sau download; tạo đường dẫn/thư mục tuần tự rồi đọc tối đa4 worker. Kỳ vọng `EXPORTED_SEALED_GEN300_ALL_FILES`, **2.870 file /533.013.483 byte**, SHA `b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014`,0 inference/CPU spawn/source writes.

Nếu lần trước partial hoặc mất terminal: kiểm file result/failure trước. Chỉ khi vẫn thiếu file và nguồn giữ nguyên, dùng explicit resume; không ghi đè/xóa file hỏng:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.export_checkpoint --resume
```

Source latest/hash đổi thì dừng, giữ backup như một snapshot lịch sử; không tự lùi hoặc gán nó thành nguồn mới nhất.

## 3. Backup snapshot Qdrant và provenance

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.export_snapshot
if ($LASTEXITCODE -ne 0) { throw 'Preserve partial snapshot and report; no cutover.' }
```

Mặc định `cache/cm4-account-snapshot-20261130`. Kỳ vọng snapshot **5.054.873.088 byte**, SHA `d224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7`, có `verified.json` và manifest gốc của bundle `5ac3a7ee7e9d0cf687f34730`. Tool pin receipt local và kiểm remote metadata/data key trước khi stream. Không chỉ copy snapshot trần vì runtime cần đủ provenance.

Nếu tải bị ngắt, giữ file và dùng explicit resume sau khi kiểm failure/result:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_modal_account_migration_20261130.export_snapshot --resume
```

SDK1.5.3 không có read offset ở API này: resume có thể truyền lại prefix qua mạng để đối chiếu, nhưng chỉ append suffix thiếu, không ghi đè prefix. Full file đúng hash được bỏ qua network. Hash/size sai thì dừng và giữ file, không force.

## 4. Báo rồi dừng

Gửi đường dẫn export, generation/seal, result/failure/resume audit và snapshot result/verified/source-manifest. Báo số byte, thời gian cả lượt lỗi/resume, free disk và trạng thái app/container sau cùng. Không gán network I/O thành model tokens; billing unknown nếu không có số đo.

Codex cần đọc DB thật để phân loại request/action cuối `3326113e3662912520e94e043ad5218c51a53a07da3b3ae2b100f8176cd3707e`, call `fc-01M8N7R9G7FZW1P9X4TP338STQ`. Raw GPU hoàn tất không chứng minh action đã commit. Không gửi lại call98 hoặc chạy recovery377 cũ cho gen300.

## Khi người dùng đăng nhập tài khoản mới

Người dùng tự đăng nhập; không gửi token vào chat. Có thể tạo profile local riêng để giữ profile cũ:

```powershell
.venv/Scripts/python.exe -m modal token new --profile cm4-new --activate
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal profile list --json
```

Lệnh `token new` là bước tương tác của người dùng trong trình duyệt, chưa chạy trong công việc Codex này. Xác nhận workspace là tài khoản mới, không phải chỉ đổi tên profile của tài khoản cũ. Gửi tên profile/workspace/environment; không gửi credential. **Chưa deploy hoặc dùng lệnh submit cũ sau login.** Runner migration và bốn runtime IDs mới còn phải được bind sau khi kiểm DB nguồn.
