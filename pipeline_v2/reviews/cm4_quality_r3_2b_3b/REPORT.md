# R3.2b.3b — native Review pilot với ba worker

Kiểm local bằng fixture/mock ngày 21/12/2026, trên nhánh `codex/r32b-runtime-compat`, base `4d29e0978d182faca05ad2e196c653efadf1b48b`. Quyết định mở mốc lấy từ main `4d3860d`; AG R3.2b.5 đã nghiệm thu cùng base, không chạy lại toàn bộ audit đó.

## Phạm vi và kiến trúc

Package bổ sung `pipeline_v2.experiments.cm4_r32_multiworker` cung cấp controller và ba process Python cách ly. Mỗi process chọn một runtime lịch sử trước import, kiểm toàn bộ Python source bằng Git blob, kiểm nguyên PLAN code pins ở cả executing_root và assets_root, rồi chỉ import package native từ root đã xác minh. Không đổi runtime trong process. Loader đọc source đã kiểm hash, không dùng bytecode cache. Supplemental namespace chỉ cho phép runner và guard đã bind; môi trường Python và các thư viện trực tiếp được ghi vào manifest.

Ba nhóm đúng yêu cầu: `638ebda` cho 024310/053591, `a250c88` cho 016438, `fcd2e0f` cho 038947/028250. Mỗi query case có BASELINE và CONTEXT cùng runtime, model, tokenizer, PLAN và prefix; observation/state/journal độc lập từng session. Controller không import Engine/Ledger native vào process cha.

Một registry SQLite bền vững dùng khóa writer liên process. Reservation và counter commit trước admission; mọi attempt chưa SUCCESS chặn egress toàn pilot. Khóa được giữ qua transport/commit: gửi được tuần tự hóa trên registry, ba worker phục vụ **isolation**, chưa tuyên bố tăng throughput. Restart không tái tạo registry hay cấp lại counter. Prefix giữ nguyên, import một lần cho mỗi child state và tính usage một lần theo prefix_id; không cộng usage prefix từ cả hai child ledgers.

Mỗi worker đi qua native LIVE factory, `durable_api_transport`, `OpenRouterQwenTransport`, fitter/tokenizer thực và guard R3.2b.5. Giữ `max_upstream_retries=0`. HTTP giả nằm ở adapter cuối; không thay constructor/formatter/Engine để làm test đạt. Guard kiểm final fitted HTTP body và evidence, admission, receipt, quyền delivered/cite, commit và recovery. Resume chỉ phục hồi từ proof hiện có; thiếu hoặc mâu thuẫn thì chặn, không POST lại.

## Tái sử dụng và thay đổi

Không merge `codex/retrieval-quality`. Mang sang closure có kiểm duyệt từ `2e852b48914f03f213d6a91f0f5b0da7e833cde7` dưới namespace mới: pilot/native factory, pool/compat/state, shortlist/observation và các validator input/receipt cần thiết. `VENDORED.json` ghi SHA nguồn gốc. Ba hàm validator `signature`, `receipt_valid`, `validate_receipt` được đối chiếu AST với nguồn gốc và giống hệt; các phần execution/reconciliation không cần thiết không mang sang. Giữ nguyên code/runtime/pins/oracle/snapshot và guard R3.2b.5 cũ.

Bản port sửa các lỗi có ca tái hiện local: đường PLAN từ Ledger directory; biến local che hàm manifest; lazy import pool trên prepare; recovery phải nhận proof `.recovered` hợp lệ sau crash thay vì bắt buộc `.success`; namespace phải giữ đúng vị trí nguồn đã attestation. Bổ sung khóa RPC, deadline RPC đủ bao native timeout đã pin, kiểm budget nguyên bản, kiểm runner/environment và nguồn trước import. Các thay đổi này nằm ở adapter bổ sung, không vá runtime lịch sử.

## Bằng chứng kiểm

Kết quả chi tiết, lệnh, hash source và từng worker nằm trong `VALIDATION.json`, `WORKER_MATRIX.json` và các tệp kết quả kèm theo. [Bàn giao CLI](AG_HANDOFF.md).

- Healthy: 5 query case × 2 variant, hai lượt mỗi phiên, 20 SUCCESS/20 HTTP giả. Lượt hai có 6 canonical excerpt refs mỗi phiên, đều có trong delivered state; delta 5 refs/phiên so với prefix.
- Crash/resume trên source cuối: 18/18 ca đạt, 12 SUCCESS, 4 UNKNOWN, 1 RECEIVED và 1 SENDING đúng kỳ vọng; hard exit thực ở các biên intent, admission, transport, receipt, reply, action, registry commit và recovery. Với receipt/proof đầy đủ thì phục hồi SUCCESS; 4 ca trước khi có proof gửi giữ UNKNOWN; 2 ca action outcome chưa rõ giữ RECEIVED/SENDING, chặn gửi tiếp. Không biến HTTP0 thành quyền tự gửi lại.
- Tester độc lập trên source cuối: 11 ca, 23 startup xác nhận đúng engine origin; thiếu registry, PLAN/scope/session sai chặn trước HTTP; timeout cả 3 runtime giữ UNKNOWN qua hai cold resume; receipt thật từ session khác bị chặn kể cả khi trùng native request ID; thiếu wire proof không được nhận; hai worker cùng session chỉ một HTTP; cold restart giữ counter/reservation và 5 prefix/10 request kế thừa.
- Adapter tổng hợp: validator pool/state thật tái dựng 1 scope/2 observation, setup độc lập 2 session/1 prefix/0 request. Native prepare assembly riêng dựng 10 session/5 prefix/0 request từ staging tổng hợp đã kiểm. Hai ranh giới được kiểm riêng; không tuyên bố đã prepare end-to-end adapter thật của AG.
- CLI prepare trên adapter tổng hợp đi xuyên ba worker và validator thật, từ chối đúng allowlist (1 scope tổng hợp thay vì 5 scope đã duyệt), chưa tạo pilot và không gửi HTTP. CLI status/resume trả một object accounting chung.
- Regression guard/transport/fences: 17/17 đạt; fences 3/3 được kiểm lại sau thay đổi cuối. Không có network/provider thật.

## CPU, RAM và overhead trên fixture cuối

| Runtime | Startup tổng gồm attestation (s) | CPU startup (s) | Peak RAM process (MB) | Request fixture (s) | Pin check cha/request (s) | RPC overhead/request (ms) |
|---|---:|---:|---:|---:|---:|---:|
| 638ebda | 2.867 | 2.109 | 460.7 | 2.46–4.11 | 0.169 | 1.45 |
| a250c88 | 2.578 | 1.859 | 344.7 | 2.31–4.40 | 0.166 | 1.43 |
| fcd2e0f | 2.646 | 1.906 | 466.2 | 2.34–4.23 | 0.173 | 1.54 |

Peak là đỉnh riêng trong đời từng process, không cộng thành peak đồng thời của máy. Native fixture còn thay data service bằng nguồn tổng hợp; số đo không đại diện thời gian truy cập index thật hay provider. Chưa benchmark throughput; registry tuần tự hóa request để giữ accounting.

## Giới hạn vận hành

Kết quả là chứng cứ offline. Chưa tạo, prepare, seal, execute hoặc resume campaign thật; chưa cấp operational readiness. AG kiểm độc lập commit này, tài sản/corpus/index, prefix/PLAN, môi trường và toàn bộ 5 × 2 phiên bằng CLI trước khi vận hành. Không mở 46 nhóm sau hoặc mốc tiếp theo.

Windows đã tái hiện WinError206 khi root và tên thư mục test dài làm journal native vượt giới hạn đường dẫn. Driver dùng thư mục số ngắn; AG phải chọn root pilot ngắn trên filesystem hỗ trợ, kiểm các journal path trước vận hành. Không sửa runtime/pins để né lỗi và không coi request chưa rõ outcome là an toàn gửi lại. Giữ nguyên artifact lỗi, không xóa hoặc viết lại lịch sử.

Raw HTTP/proof B2/pool trước cắt còn UNKNOWN trong lịch sử R3.2b.5 vẫn là giới hạn lịch sử; không dùng refit làm proof delivery mới. Cost tổng còn UNKNOWN khi thiếu fee gốc; giữ native transport subtotal và prefix evidence, không chuyển thành 0. Các số CPU/RAM/latency là dữ liệu fixture với tokenizer thực trên máy local, không dự báo latency provider hoặc chất lượng COLIEE.
