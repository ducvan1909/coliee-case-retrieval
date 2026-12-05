# Chuẩn bị tiếp tục B từ checkpoint thật — 02/12/2026

**Cập nhật authorization:** Sau báo cáo kiểm nguồn dưới đây, user trả lời **“Cho luot moi”**. Đã cho phép bỏ nhận kết quả generation95 và dùng generation mới trong allowance còn lại, giữ unknown/reservation/cost. Quyền deploy/inference vẫn thuộc user/AG. [Bản ghi phạm vi](../../docs/operations/templates/cm4-live-checkpoint-approval-20261202.json). Phần dưới lưu trạng thái kiểm nguồn trước quyết định; kết quả triển khai sau quyết định sẽ được ghi riêng.

**Đã tải, phục hồi và kiểm chứng checkpoint thật. Chưa có gói được phép submit để tiếp tục gen412.** Lượt controller #95 đã admitted nhưng không có call ID hoặc kết quả lưu; không thể coi việc thiếu ID là bằng chứng chưa gọi provider.

Đây là công việc chuẩn bị theo yêu cầu “làm để cbi chạy tiếp pipeline thật”, tiếp nối sửa same-input worker restart và công cụ prepare. Codex không deploy, upload, submit hoặc chạy inference trong đợt này. Các RPC mới chỉ đọc trạng thái và tải checkpoint; owner/grants giữ nguyên.

## Nguồn đã xác minh

| Mục | Kết quả |
|---|---|
| Source run | `cpu-survey-053591-B-resume-20261201-01` |
| Source CPU call | `fc-01M8RVNCG3F04MPMPTXSYF0KNJ`, terminal failure |
| Bundle nguồn | `982e108606aa4f65c34ffdb7` |
| Sealed tip | 412, SHA `5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7` |
| Export | 412 generations và seals; 1.716 blob, 90.147.503 byte, đều kiểm hash |
| Ledger | 379 events liên tục; 95 requests, 94 phản hồi, 94 actions; không có pending/active action |
| Context | Replay khớp baseline trước khi thay adapter; SHA `2ad60cc802ccd27f7baf41df7350a4b6283b39e9df29ffcaa4803e456546f25c` |
| Helper đã trả phí | 18 embedding + 18 reranker; không có helper RPC unknown/invalid |
| Helper cache | Nằm ở `work/waves` và `work/helper-rpc`; không bỏ các thư mục này |
| M3 runtime | Toàn bộ 412 generation không đăng ký file `m3_runtime/`; thư mục phục hồi rỗng đã có bằng chứng riêng |
| Owner | Giữ owner campaign B ban đầu và các grant/fence đã có |

Export local nằm ở `cache/b412/`; [gate mới](actual_source_gate.json), [script kiểm local](verify_local.py). Bằng chứng worker terminal: [worker-cause-metadata.json](../cm4_sbr2_incident_20261201/worker-cause-metadata.json).

## Chi phí và allowance được giữ

| Thành phần | Đã sử dụng | Trần tích lũy | Còn lại |
|---|---:|---:|---:|
| Controller requests | 95 | 1.109 | 1.014 |
| Controller actions | 94 | 1.109 | 1.015 |
| Embedding requests | 18 | 23 | 5 |
| Reranker requests | 18 | 24 | 6 |

Known cost floor toàn B đến checkpoint này là **826.912 input token, 9.848 output token**: controller reported input 463.627 cộng helper input 363.285. Đây chưa phải tổng chi phí cuối cùng. Controller charged input 465.531 và charged output 10.872 vẫn giữ reservation của lượt #95; helper reserved pair tokens 9.306.112 cũng không reset. Số lượt request là lượt admitted, không phải tất cả đã hoàn thành.

Lượt #95: request `492f5352039d30f38df0fe6e3d5de3f156eedba481d32da32592518675d0782b`, effect `000082-36df2f1ed7924a18`, payload SHA `36df2f1ed7924a183d0a411b2f17fe7d06827f2324cd2ab29fb95db3ece3707c`. Có `attempt.json` và raw attempt seal, không có persisted submission ID hoặc returned raw. Reservation: **1.904 input + 1.024 output**.

Không có action #95 đã được host thực thi. Điều này cho phép cân nhắc tạo lượt generation mới nếu được cho phép rõ ràng, nhưng không chứng minh lượt GPU cũ chưa chạy hoặc miễn phí.

## Phần code đã chuẩn bị

`experiments/cm4_modal_runtime/live_checkpoint.py` là core chưa nối vào stage thực thi:

- Audit bản án, code solver/model, cumulative caps, ledger/context, helper usage và inventory. Kiểm effect đang dở khớp chính xác frozen prompt/schema/cap của admission cùng raw capture seal.
- Tạo child header mới, giữ nguyên binding của repair request13 để replay event52 còn hợp lệ; nhập nguyên các event nguồn sau header, các frozen manifest và provenance.
- Mang theo helper journal, waves/cache, effects, raw captures và allowance; không chép header/ledger cũ đè lên child mới.
- Dùng logical SQLite identity cho hợp đồng nguồn; không sửa DB để làm hash trùng.
- Chặn nguồn missing call ID. Đã loại bỏ nhánh `attested_same_call` chỉ kiểm chuỗi hash vì chuỗi đó chưa xác thực được bằng chứng provider. Không có nhánh resend hoặc bỏ unknown tự động.

Test positive dùng call ID giả chỉ trong bản sao tạm để kiểm code import. **Đó không phải ID provider thật và không được đưa vào launch/config/gói chạy.** Kiểm trên nguồn thật phải trả `VERIFIED_SOURCE_LAUNCH_BLOCKED`.

## Điểm cần quyết định trước phần thực thi

Đang chờ câu trả lời cho lựa chọn đã gửi trong chat:

1. Cho bỏ nhận kết quả generation #95 và tạo generation mới trong allowance còn lại; vẫn giữ #95 unknown và toàn reservation/chi phí. Phương án này có thể trả phí thêm cho cùng một nội dung generation.
2. Chỉ tiếp tục khi tìm lại đúng call/kết quả #95.

Chưa kích hoạt phương án 1. Không suy ra quyền này từ việc source worker đã terminal. API `FunctionCallList` không có sẵn qua API của workspace; lỗi đã lưu ở `cache/b412/controller-call-lookup-failure.json`. Call graph không có child cũng không chứng minh không có RPC.

Sau khi có phương án hợp lệ mới hoàn thiện phần phụ thuộc: event/accounting và idempotent bootstrap tương ứng; paid-cache bindings; dedicated service với retained owner/source-tip fence và same-input restart; worker/native/runtime gates; stage/plan caps **1.014/5/6**; actual-prefix gate qua worker và delta restore; sealed live package rồi lệnh AG deploy CPU/upload/onesubmit/samecallcollect. Đây là các việc còn lại, không phải chức năng đã triển khai xong.

Gói `5bde38935b7cc691d4b990f4` trước đó là CPU rehearsal, không phải continuation gen412; không dùng gói đó hoặc old submit B-resume để chạy tiếp.

## Kiểm chứng

[AG_RUN.md](AG_RUN.md) hiện chỉ có lệnh audit/test local. [actual_source_gate.json](actual_source_gate.json) xác nhận chain/blob/source/context/counters và gate missing-ID, với 0 provider calls, 0 remote mutations. Kiểm local được chạy lại sau khi thêm đối chiếu file phục hồi với sealed head và giữ nguyên kết quả.

Tester chạy **10 tests: 9 pass, 1 skip vì Windows không cho tạo symlink, 0 failures/errors**, 89,158 giây; [validation](validation.json) cũ được giữ. Raw log cũ sau đó bị ghi đè khi chạy test approved; không dùng log mới làm bằng chứng cho lượt cũ và không dựng lại raw log giả. Phủ charged counters/remaining caps, helper carry idempotence, exact 379-event import và context, giữ repair binding, missing-ID/hash-only attestation rejection, effect đổi payload rồi tự re-seal bị từ chối, SQLite logical identity và terminal writer proof. Một lượt kiểm trước có lỗi thiếu import trong test; đã sửa test và lượt cuối pass. Không dùng kết quả này để khẳng định tích hợp service/worker/cloud đã đạt.

Implementer đã tạo core ban đầu rồi hết usage; reviewer chuyên sâu cũng không chạy xong vì usage limit. Main review và siết guard, tester độc lập kiểm core. Chưa có nghiệm thu tích hợp worker/service hay thử preemption trên cloud cho continuation gen412.
