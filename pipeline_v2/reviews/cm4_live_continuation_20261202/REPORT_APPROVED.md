# Continuation B sau quyền “Cho luot moi” — 02/12/2026

User đã cho phép bỏ nhận kết quả generation #95 và tạo generation mới trong allowance còn lại. Code đã triển khai cho stage `live-checkpoint`. Quyền này không làm thay đổi phân công: Codex kiểm local và chuẩn bị gói; user/AG deploy CPU và chạy pipeline thật.

## Hành vi mới so với run đang bị ngắt

| Mục | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Request #95 không có call ID/raw | Chặn mọi generation tiếp theo | Ghi nhận quyết định bỏ chờ chỉ cho #95, giữ unknown/reservation rồi cho request mới |
| Trạng thái đã hoàn tất | Nằm trong source gen412 | Nhập nguyên prefix 379 events sau child header mới; không thực thi lại action cũ |
| Helper đã trả phí | 18 embedding + 18 reranker và wave/cache | Copy nguyên dữ liệu, allowance và seal; tiếp tục sử dụng cache này |
| Giới hạn | Cumulative 1.109 controller, 23 embedding, 24 reranker | Giữ cumulative caps; còn tối đa **1.014 / 5 / 6** lượt mới |
| Worker bị preempt tiếp | Old run không có restart identity | Child mới có same-input restart, original baseline và sealed checkpoint |
| Recovery của generation mới | Có thể nhầm raw cũ nếu payload giống hệt | Effect ghi request ID + hash raw capture trước dispatch; recovery đòi đúng liên kết này |
| Chi phí | #95 chưa biết usage | Vẫn chưa biết usage; reservation không hoàn lại, known floor và new delta báo riêng |

Source vẫn là `cpu-survey-053591-B-resume-20261201-01`, bundle `982e108606aa4f65c34ffdb7`, tip412 SHA `5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7`. Child target: `cpu-survey-053591-B-continue-20261202-01`. Không chạy lại survey từ đầu hoặc seed về request13.

## Trạng thái và encoding

Ledger child giữ binding cũ để repair event52 còn replay hợp lệ. Header mới có profile fingerprint của spec mới; các event nguồn 2–379 được nhập nguyên nội dung. Bootstrap thêm:

1. Event380: host ghi `request_result` unknown, không có response/action hoặc usage provider cho #95.
2. Event381: giữ stop `transport_unknown` theo protocol hiện hành.
3. Event382: `controller_generation_abandoned`, gắn quyền cụ thể của user, source tip, request/effect và witness spec; mở lại thực thi.

Sự kiện thứ ba không khẳng định provider chưa chạy. `unknown_receipts` và các số liệu unknown lịch sử vẫn giữ. Các trường `unresolved_unknown_*` cho biết phần còn chặn vận hành, cùng bộ đếm `abandoned_controller_generations`. Charged input/output và số admissions không giảm. Nếu đã xuất hiện call ID/raw, bootstrap từ chối trước khi ghi thêm ledger; marker không có event hợp lệ cũng bị từ chối.

Effect mới có thêm `controller_request_binding` gồm version, request ID và hash raw attempt đã seal. JSON action của model, refs, nguồn, offsets và source hash không đổi encoding. Các effect nguồn cũ không bị sửa; marker bỏ chờ được ghi trên bản sao child và chỉ có hiệu lực sau khi ledger đã xác thực sự kiện.

`unresolved()` vẫn liệt kê effect #95 trong lịch sử. `blocking_unresolved()` chỉ bỏ chặn effect đã được cho phép và xác thực; unknown khác vẫn chặn như trước. Kết quả #95 đến muộn không được dùng để tạo action hoặc gán cho request mới.

## Chi phí không bị xóa

Tại source: 95 admissions, 94 responses/actions; helpers 18+18. Known cost floor là **826.912 input / 9.848 output token**. Riêng #95 giữ **1.904 input + 1.024 output** reservation. Charged controller input/output trước bootstrap là **465.531 / 10.872** và giữ nguyên sau bootstrap.

`campaign_known_cost_floor` là tổng known tích lũy của B; `new_known_cost_floor` và `new_delta` chỉ tính thêm sau checkpoint này, trừ cả controller và helper lịch sử. Không cộng lại source13, source95 hoặc helper18+18 lần nữa. Tổng cost input/output tiếp tục là unknown vì #95; khi pipeline kết thúc, service giữ global owner để kiểm tra và trả lại saved result nếu cùng input restart. Không tự xả owner, grant hoặc fence.

## Kiểm chứng

- [Ledger bridge](ledger_bridge_7b4e2b43a6b3.json): replay 379 events giữ nguyên state snapshot, context, prefix và counters cũ.
- [Tester độc lập](validation_approved.json): core 11 tests, 1 Windows symlink skip; abandonment 5/5, gồm restart cuts380/381/382, giữ reservation/caps, chặn provider ID mới trước mutation. Không lỗi.
- [Regression](regression_approved.json): 76 tests, 0 failures/errors, 0 network attempts, code hash không đổi trong lượt chạy. Hai skip: Windows symlink và một class dùng historical cache có sealed compute code khác checkout hiện hành; không nới production guard để làm fixture này pass.
- Review sâu độc lập: đã tái hiện và đóng P1 nhầm effect của request có payload giống nhau; 5 ca binding pass và phép tái hiện độc lập sau sửa bị chặn với 0 reply/0 RPC. Đã sửa trạng thái prepare của runtime và tách rõ cost floor mới/tích lũy. Không còn P1/P2 xác nhận trong phạm vi đã review.

Các lỗi tìm thấy khi kiểm source thật đã được sửa: thiếu allowance seal/copy reserialize; thư mục M3 rỗng không được tạo khi restore; source cache dùng nhầm function IDs của template legacy; late-ID precheck; request/effect binding. Một lượt gate dùng spec có quyền execution trong modeprepare bị guard chặn đúng, đã sửa harness; lượt code hash drift trong lúc Main sửa được giữ là lượt chưa đạt, không coi là PASS.

**[Actual worker gate trên gói cuối](actual_approved_prefix_9f37d217d486.json) PASS**: nhập đúng379 source events, bootstrap382 events, controller95/94 và charged465.531/10.872 giữ; historical unknown1 nhưng operational unresolved0; helper18+18. Real Engine khởi tạo request96 ID `16133ec3e4d3dd3d7b383a7c6c2109284d239eb491bcc61bc63074af8e697374`, input **1.904 tokens**, không gửi provider. Delta restore bằng nguyên ledger/counters. Known campaign floor826.912/9.848; new floor0/0 và unknown cost cũ vẫn giữ. Lượt kiểm mất khoảng240 giây. Nguồn, model và semantic decisions không bị thay đổi; request96 trong test là state tạm, không phải inference đã chạy.

Một lượt gate trước đó dừng do harness kích hoạt lồng hai checkpoint registry; đã sửa scope của harness, không sửa production guard để bỏ qua. Bài gate cuối chạy thành công trên cùng code/bundle đã qua regression/review, 0 network/provider và 0 remote mutations.

## Gói bàn giao

Package `cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68`, bundle **`9f37d217d486b4e9791a5a5a`**, manifest SHA `9f37d217d486b4e9791a5a5ace7bf769910597e48a479d1e726dc9e47e1e58f0`; stage `live-checkpoint`, child `cpu-survey-053591-B-continue-20261202-01`. Plan SHA `92c9dbf24d615670509f5bb1cb9e617404b46e8a2a44e76190d959267b97d031`.

Gói có224 code pins; 5 upload files21.223.135byte, overlay1.351.680byte; tham chiếu base12.428.840.960byte đã có, không copy/upload lại. [Repeated prepare](package_repeat_approved.json) trả lại cùng gói, giữ nguyên12 immutable artifact hashes và mtime. Hash code trong gói, validation và regression đã kiểm khớp; cú pháp5 PowerShell blocks của runbook đã parse thành công. Gói3563 trước sửa P1 được giữ như lịch sử và không được dùng.

**Đã sẵn lệnh cho AG tại [AG_RUN.md](AG_RUN.md)**: kiểm gate/inspect → remote preflight chỉ đọc → deploy CPU → upload → một submit → collect cùng saved call. Codex chưa chạy remote preflight, deploy, upload, submit hoặc inference trong đợt này. Khả năng chạy cloud còn phụ thuộc preflight account/owner/grants/CPU và source tip hiện hành; các guard sẽ kiểm lại trước provider.

## Phạm vi chứng minh

Test local xác minh protocol, source/state/cost và đường khởi tạo request tiếp theo. Không thay thế thử preemption trên Modal hoặc đánh giá ngữ nghĩa/COLIEE. Source không có M3 runtime file đã đăng ký; helper/waves có dữ liệu thật đã được carry, kiểm copy M3 có dữ liệu dùng fixture tổng hợp. Historical preapproval raw test log từng bị ghi đè; `validation.json` cũ được giữ, kết quả approved dùng log và JSON riêng, không dựng lại raw log giả.

[AG_RUN.md](AG_RUN.md) sẽ là lệnh bàn giao hiện hành sau actual gate. Các báo cáo trước quyết định và package thử trước sửa vẫn được giữ làm lịch sử, không dùng để submit.
