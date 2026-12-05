# Một lệnh prepare và runbook AG dùng lại

Ngày: 02/12/2026. Phạm vi: tự động hóa chuẩn bị local và operator dùng lại; không tự deploy/upload/submit/inference.

## Cách dùng

Tại root repo:

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff prepare
```

`prepare` tự tạo code overlay, archive reference, manifest/hash, plan chạy, upload inventory và `commands.json`. Cùng code/request tái dùng gói đã có; thay code tạo phiên bản gói khác. Không sửa bundle/plan cũ hoặc xóa journals đã chạy.

[Runbook AG cố định](../../docs/CM4_AG_RUNBOOK.md) dùng các lệnh `inspect → preflight → deploy CPU → upload → submit một lần → collect cùng call`. Không phải viết operator/AG_RUN riêng cho mỗi code fix. `preflight` chỉ đọc remote và chạy trước deploy để chặn sai account/owner hoặc run đã có state. Không được clear owner/grants để vượt bước này.

## So với trước

| Trước | Nay |
|---|---|
| Pack, tạo archive reference và sinh launch/plan bằng operator theo từng review | Một entry point và request JSON; tự sinh artifact/plan/commands |
| Mỗi lần sửa phải phối hợp lại đường dẫn/script hướng dẫn | Runbook và CLI cố định, chỉ truyền package path |
| Dễ nhầm prepare lại thành quyền submit thêm | Package không đổi được tái dùng nguyên bytes; admission chặn submit lần hai |
| Collect qua operator cũ có thể bị working-tree hash guard chặn | Collect xác minh artifact/call đã seal, không yêu cầu code/base ở working tree vẫn giống cũ |
| Base/data lớn phải giữ nguyên | Tiếp tục tái dùng base tar/index; chỉ upload code overlay và metadata nhỏ |

## Artifact thật đã tạo

Package: `G:/Git/coliee-case-retrieval/cache/cm4-prepared/5d6b68fa95567ee5ba8031f1-79cf4a6d9b2c`.

- Bundle ID: `5bde38935b7cc691d4b990f4`.
- Stage mặc định: **rehearsal, 0 model calls**, không phải chạy legal pipeline mới hoặc kiểm preemption thật.
- Upload inventory: **4 files / 20.610.385 byte**. Overlay code: **1.290.240 byte**; còn lại là manifests và archive reference. Base tar không được copy vào gói hoặc đưa vào upload inventory.
- Gói có `request.json`, `metadata.json`, `plan.json`, `plan.sha256`, `complete.json`, `commands.json` và `bundle/`; receipts/admissions/results sau này nằm riêng trong `execution/`.
- [Kiểm gói thật](real-package-verification.json): prepare lại trả `reused=true`, cùng bundle/package; **11 immutable files giữ nguyên hash và mtime**, 235 source hashes khớp working tree. Base tar **12.428.840.960 byte** được tái dùng, không copy.

Đây là artifact đã chuẩn bị, **chưa remote preflight/deploy/upload/submit**. Kết quả preflight trong tương lai mới cho biết có thể chạy ở account hiện tại; không coi package tồn tại là owner đã được giải phóng hoặc run đã được cấp allowance mới.

## Kiểm tra

[Validation](validation.json), [log](validation.log): **40 tests, 0 failure/error, 1 symlink skip**, 6,922 giây, 0 network attempts/model calls/deploy. Các test kiểm: local-only/default0model; cùng code/request trả cùng gói không ghi đè; code đổi có namespace mới; hash/plan/inventory/path tamper; partial prepare giữ nguyên; remote file cũ phải khớp hash; admission trước RPC và không resend khi outcome unknown; profile/workspace/environment; collect cùng call sau khi code thay đổi. Preflight kiểm các trường hợp clear/held-owner/existing-run/busy endpoint trước bất kỳ spawn nào.

Hai test bổ sung của Main dùng **validator stage thật** cho fresh survey A và B-resume: chỉ top-level manifest SHA thay đổi; query/source contracts, nested source manifest hashes, run IDs, allowance_reset và caps1109/1096 giữ nguyên; tăng cap bị từ chối. Đây là kiểm transformation/validator, không phải provider-stage execution trên cloud.

Tester độc lập chạy bốn modules builder/operator/archive/layered trên code freeze: 38 tests/0failure-error/1skip, không thấy P1 trong các luồng đã kiểm. Main chạy lại cả bốn modules cùng hai positive-template tests thành40tests như trên. Test symlink bị skip vì Windows không cho tạo symlink; không nâng quyền chỉ để chạy test này. Những guard symlink/archive khác vẫn có tests, nhưng không dùng chúng để coi physical symlink test bị skip đã PASS.

Main đã chạy CLI `prepare` trên workspace thật và gọi lại prepare API; [kết quả reuse](real-prepare-repeat.json), [snapshot trước reuse](real-package-before.json) và [proof](real-package-verification.json) giữ bằng chứng cụ thể. Model/provider calls, deployment và remote mutations của task chuẩn bị này là **0**. Chi phí/thời gian inventory và CPU local không được đồng nhất với model tokens hoặc cloud latency.

Lệnh kiểm:

```powershell
.\.venv\Scripts\python.exe pipeline_v2/reviews/cm4_prepare_handoff_20261202/validate.py
```

File mới: `experiments/cm4_modal_runtime/handoff.py` (CLI), `handoff_prepare.py` (local producer/inspector), `handoff_operator.py` (AG operations); tests tương ứng và runbook/template trong docs. Không sửa API cũ của `cli.py`, core packer, runtime restart, model/solver hoặc artifact lịch sử.

## Phạm vi và giới hạn

- Default chỉ là CPU rehearsal. Muốn chuẩn bị `fresh-case`/`survey-b-resume` phải cung cấp launch template được validator stage hiện hành chấp nhận. Chỉ top-level `manifest_sha256` được cập nhật; run IDs, source contracts và ngân sách giữ nguyên. Prepare không mint grant hoặc allowance.
- Phần dữ liệu giữ hash của base; local overlay preparation không phải fresh content audit toàn corpus. Cloud extraction vẫn kiểm từng file từ base/overlay.
- Những run/bundle cũ đã admitted, gen412/effect82 unknown và việc chuyển state qua phiên bản không tự được giải quyết bởi lệnh này. Không dùng một gói mới để tự coi unknown là chưa gọi model.
- Test dùng fake Modal và base nhỏ kiểm workflow, không chứng minh deployment/preemption/legal quality trên cloud. CPU rehearsal cũng tiêu CPU/I/O; 0 model calls không có nghĩa 0 chi phí nền tảng.
