# Contract checkpoint lệch do thứ tự cộng thời gian — 02/12/2026

AG báo deployment v10 đã qua startup, nhưng saved call `fc-01M8TQHZE99JFWHC7FEZ6AZ0HD` terminal failure ở `inspect_source`: `Live checkpoint: source changed after contract was pinned`. Đây là lỗi khác với `ModuleNotFoundError: app` trước đó. Theo snapshot AG: chưa có model call mới hoặc child checkpoint, CPU đã idle nhưng hai successor fences đã claim. Codex chưa refresh remote; không coi các thông tin snapshot này là kiểm chứng cloud độc lập.

## Kết luận có bằng chứng

Trên36 helper admissions thật của `cache/b412` (18 embedding,18 reranker), `RPCJournal.usage()` cộng tuần tự `provider_seconds` theo `glob()` chưa sort. Cùng các số thời gian và cùng receipt bytes, đổi thứ tự file có thể cho reranker totals khác nhau:

```text
22.923641022999988
22.92364102299999
22.923641022999995
```

Contract cũ đã pin `22.923641022999988`. Khi serialize và so exact, khác vài chữ số cuối cũng fail. Đây là lỗi cơ học tái hiện được. **Đây vẫn là suy luận về nguyên nhân trực tiếp của lần fail Modal**, vì chưa thu diff giữa expected/actual bên trong container đó. Không khẳng định filesystem Linux luôn có một thứ tự cụ thể hoặc mọi khác biệt contract đều chỉ do float.

Python3.12 built-in `sum()` có cách cộng float khác vòng `total += value` hiện hành; dùng nó để mô phỏng có thể che mất lỗi và cho số không trùng contract. Bản sửa giữ phép cộng trong implementation cũ, chỉ làm ổn định thứ tự đầu vào.

## Sửa gì so với hiện tại

| Mục | Trước | Sau |
|---|---|---|
| Helper source audit | Đọc admissions theo thứ tự filesystem | `SourceAuditRPCJournal` trong runtime đọc theo relative path đã sort |
| Phép cộng provider_seconds | `+=` trong implementation đã pin | Giữ nguyên cùng implementation và `+=`, đầu vào ổn định |
| So contract | So exact nhưng báo một lỗi chung | Vẫn so exact; khi lệch báo tối đa8 JSON paths và hash giá trị |
| Source helper implementation | `cm4_gpu_schedule/journal.py` đã pin | Không sửa; hash vẫn khớp source manifest |
| Token/caps/receipts |95 admissions94 actions, helper18+18 | Giữ nguyên; không round/tolerance hoặc normalize mất thay đổi thật |

Helper usage đã sort **trùng nguyên byte canonical encoding** với contract hiện có; không sửa source contract để làm kết quả mới trông đúng. Thời gian embedding vẫn1.6507808310000058, reranker22.923641022999988; known helper input363.285 tokens. All source files, refs, offsets, lineage, unknown95/reservation và allowance giữ nguyên.

Diagnostics chỉ đưa đường dẫn JSON và SHA của giá trị, không in source/prompt/raw text. Nếu có receipt/time thay đổi thật, strict equality và source inventory vẫn phát hiện và từ chối.

## Kiểm chứng

[validation.json](validation.json)/[log](validation.log): kiểm mới về thứ tự file, core source-contract/seed/carry và full `inspect_source` dưới thứ tự glob đảo ngược. Test negative thay raw time/receipt phải fail.

Main chạy **14 tests: 0 failures/errors,1 Windows symlink skip** (167,148 giây), sau đó full `inspect_source` dưới glob đảo ngược PASS_EXACT; cả lượt201,739 giây. Ledger379 events,95 requests94 actions, source contract và pinned helper journal không đổi. Chạy riêng lại3 focused tests của bản test cuối cũng PASS5,306 giây. Network/provider bị cấm trong lượt validation,0 remote mutations. Thời gian này là kiểm local, không phải chi phí hoặc latency inference.

Reviewer độc lập cũng tái hiện reducer cũ và kiểm **toàn bộ build_contract dưới glob đảo ngược trùng canonical byte chính xác** với contract cũ, cùng SHA `d92f77a69cce93e94030776d720eb93bdb7d51b0b374d93eeb3a4dc95ac6f537`. Rà các trường inventory/effects/ledger/SQLite/JSON không thấy thêm nguồn phụ thuộc thứ tự filesystem trong phạm vi build_contract. Reviewer chạy3 focused tests PASS, không RPC và không sửa file. Đây là review phạm vi source audit, không khẳng định toàn bộ telemetry runtime đã deterministic.

Không claim đã sửa hết lỗi cloud: bản sửa mới chỉ kiểm local, chưa deploy, chưa có diff từ Linux hay inference mới. Lượt local trước dùng built-in sum không tái hiện được lỗi; lượt dùng đúng `+=` và actual RPCJournal.usage mới là bằng chứng liên quan.

## Tác động tới lần chạy tiếp

User đã nói không cần cứu call cũ. Giữ nguyên old admission, submission và `collect-failure-0001.json`; không tiếp tục collect như thể call còn pending và không gửi lại mặc định. Giữ nguyên cả global/source grants và hai successor fences đã claim theo báo cáo AG; không xóa để vượt guard.

Đây là thay đổi runtime source, nên **gói9f37 không chứa bản sửa**. Khác với sửa riêng cách gọi `deploy -m`, chỉ redeploy CPU dùng bundle9f37 vẫn có thể để worker extracted code chạy bản audit cũ. Lần áp dụng phải đóng bundle chứa runtime mới và giải quyết scope chạy mới phù hợp state/fence hiện hành. Chưa tạo launch replacement hoặc sửa khóa trong đợt này.

Lỗi trực tiếp đã có bản sửa local. Việc áp dụng cloud/run tiếp được tách rõ khỏi nghiệm thu code; không mở thêm tính năng survey/retrieval, không đổi model/chunk/reranker hoặc cấp allowance mới.
