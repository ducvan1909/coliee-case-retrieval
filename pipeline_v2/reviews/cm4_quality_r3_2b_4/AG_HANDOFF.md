# R3.2b.4 · Bàn giao offline cho AG

Chỉ tái hiện fixture/mock. Không có lệnh prepare, seal, migrate/resume measurement thật hoặc inference trong gói này. Gate vận hành vẫn `BLOCKED_NOT_CERTIFIED`; mã thoát 0 của CLI chỉ xác nhận các phép kiểm prototype đã đạt.

Từ worktree `codex/r32b-runtime-compat`, dùng Python của `.venv` đã có. Ví dụ PowerShell (thay các placeholder bằng đường local tương ứng; output phải chưa tồn tại):

```powershell
Set-Location '<WORKTREE>'
& '<CHECKOUT>/.venv/Scripts/python.exe' -X utf8 -B -m pipeline_v2.experiments.cm4_r32_runtime_compat.delivery_cli --repo '<WORKTREE>' --metadata-root '<METADATA_CHECKOUT>' --audit '<METADATA_CHECKOUT>/pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/CODE_PIN_AUDIT.json' --output '<FRESH_OUTPUT>.json'
```

`--metadata-root` và `--audit` phải đi cùng nhau. Chế độ này chỉ đọc code/settings/options từ PLAN được metadata chỉ định, đối chiếu pin hợp nhất theo runtime. Bỏ cả hai chỉ kiểm raw Git source, không được gọi đó là đối chiếu PLAN lịch sử. Không đọc corpus, ledger, gold, score hay credential.

CLI materialize source/config tạm của ba revision bằng Git raw bytes, kiểm hash trước/sau và chạy mỗi runtime trong subprocess `-I`. Child chặn socket connect/DNS/bind, subprocess và os.system. Remote leaf và bộ đếm tokenizer là fixture. Không tải model/tokenizer, không truy cập Modal hoặc GPU.

Output JSON gồm `status`, `operational_status`, `runtime_results`, số request/token provider thật và retrieval thật. Mỗi runtime có revision, tình trạng PLAN pins, đối chiếu Git/filesystem và kết quả probe từng ca. `PROTOTYPE_GUARD_VERIFIED` không có nghĩa pilot READY. `BLOCKED_PROBE` hoặc exception phải giữ output/log và điều tra; không sửa pins/journal để đổi kết quả. CLI không ghi đè output cũ.

Chạy bộ test local:

```powershell
$env:CM4_R32_METADATA_ROOT='<METADATA_CHECKOUT>'
& '<CHECKOUT>/.venv/Scripts/python.exe' -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_runtime_compat/tests -v
```

Oracle R3.2b.3a và CLI mặc định của package giữ nguyên: lệnh `python -m pipeline_v2.experiments.cm4_r32_runtime_compat` vẫn kiểm oracle cũ và có thể trả BLOCKED đúng thiết kế. CLI mới có hậu tố `.delivery_cli`; không đánh tráo hai kết quả.

API thử nghiệm: tạo `DeliveryGuard` với journal mới cho đúng request; cài `install_native_fence(engine)` và `install_transport_fence(transport)` trước khi giữ/gọi bất kỳ method nào; lấy native manifest/admission cuối; gọi `send` với bytes bất biến và `recheck` kiểm state/manifest sống. Callback chỉ gọi transport đã fence, chuyển nguyên kết quả/usage/transport receipt vào proof. `authorize_native` cho phép đúng một receipt cùng request vào `Engine.reply`. Đường reconcile thành công cũng bị fence. Xem mã probe làm ví dụ fixture, không dùng nó làm runner vận hành.

Journal dùng exclusive create + flush/fsync trước transport; terminal success lưu file riêng. Giữ nguyên INTENT khi exception/timeout/receipt sai. Không gửi lại khi có INTENT hoặc UNKNOWN; không coi mất file là bằng chứng chưa gửi. `restore_success` chỉ đọc terminal proof phù hợp; native fence vẫn kiểm live admission/manifest/source trước ghi delivery. Không cấp quyền cite từ proof thiếu binding hoặc prefix chưa được audit.

Còn thiếu trước khi xem xét ba worker: tích hợp và kiểm đúng toàn bộ đường gửi/recovery thực tế của worker, ownership của instance và method, registry/accounting chung, trusted prefix của AG, asset-backed tokenizer và workload/cap thật. Chưa triển khai controller/registry/ba worker, chưa migration. Không tự mở 3b từ gói bàn giao này.
