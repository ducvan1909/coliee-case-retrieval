# R3.2b.2 · Nghiệm thu local và bàn giao native runner

Kế hoạch main `56235d5`, base `b108ce4`. Đã nối runner pilot riêng vào Review gốc bằng native Engine constructor, source permit, `prepare`, fitting/visibility, `reply` và `execute_pending`. Không sửa Engine/worker/full_case_v1/LOCKED_TEN, model, chunk, reranker, caps hoặc production. B1 MOCK_ONLY vẫn tương thích; NATIVE là root mới, exact năm tuple đã duyệt × hai biến thể, còn TEST_NATIVE chỉ dùng fixture Python và không seal vận hành.

CLI có prepare/preflight/verify/seal/execute/status/stop/resume. Factory cố định tái dùng InputPolicy và durable API transport chuẩn với retry/wait tự động tắt, kiểm pins ở cả asset checkout và checkout thực thi. Prefix/header/Survey/recovery giữ nguyên, mỗi session có namespace/ledger/source/observation/receipt riêng. Host publication dùng observation locked B2 qua source permit và reducer native, không gọi retrieval/rerank, không cấp quyền từ hit/open_ref, không copy verdict hoặc provider receipt Review cũ.

Registry commit reservation/INTENT trước native admission, bind prepared payload/schema/prompt spec và head, giữ raw receipt/error/usage trước validation. Resume chỉ nhận suffix đúng admission → receipt → action → outcome và kiểm action canonical, không gửi lại. STOP được kiểm sát transport; ERROR đã biết tách UNKNOWN chưa xác định, cả hai chặn egress toàn pilot. Native request ID có thể trùng giữa hai phía nhưng attempt/session/transport namespace tách riêng. Status quan sát riêng, ghi session scopes, prefix usage/cost evidence một lần, reservation và native transport cost subtotals, giữ phần phí thiếu là UNKNOWN.

## Kiểm đã thực thi trên code cuối

| Kiểm | Kết quả |
|---|---|
| Tester độc lập, toàn pilot module | **33/33 PASS**, 0 skip, 17.482s |
| Pool R3.2a.2 regression | **37/37 PASS**, 10,914s |
| Native Engine/evidence/passage regression | **75 run: 71 PASS, 4 skip**, 33,044s; skip do thiếu corpus/candidate gốc |
| CLI b1 compatibility subprocess | **PASS cả hai provenance formats**, setup/status/simulate/resume/stop |
| CLI help và raw-string Engine probe | **PASS**, không provider |

Bộ độc lập đi qua Engine thật trên registry TEST_NATIVE tổng hợp: native admission/receipt/action commit, mười cửa sổ crash và resume lặp không gửi; timeout, receipt binding và ledger action bị tráo; STOP tại ranh giới transport có **0 egress** và ERROR giữ qua resume; hai session trùng native ID có attempt ID khác nhau; source-permit publication; pins asset/executing root; allowlist và TEST_NATIVE không seal. Kiểm post-fit loại excerpt không tạo delivery sử dụng original evidence validators. B1 giữ kiểm process exit thật và hai process cùng root; đã sửa assertion cạnh tranh để chấp nhận cả success-idempotent và đúng writer-lock rejection, không chấp nhận lỗi tùy ý.

HTTP fixture gọi **durable_api_transport chuẩn**, chỉ thay constructor assets/tokenizer và `session.post`, không vá send/_send/_reply. Kiểm structured/frozen request, spec bị tráo không POST, duplicate request không POST lại và HTTP 503 không retry. Hai response giả lập có phí tổng $0,0002; một response 503 có phí UNKNOWN. Đây là số fixture, không chi phí inference thật. Raw JSON-string reply được giữ qua parser/Engine gốc, không ép dict để che sai protocol.

Reviewer chuyên sâu đã tái hiện và yêu cầu sửa STOP-before-send, code pin sai checkout và action suffix lệch receipt; cả ba có regression độc lập. Main còn sửa hai lỗi nối protocol: preview ID nằm trong manifest và action OpenRouter là chuỗi JSON. Xem [REVIEW_FINDINGS.md](REVIEW_FINDINGS.md). Source/log SHA và lệnh chính xác nằm tại [VALIDATION.json](VALIDATION.json); log local được xuất LF, giữ riêng digest gốc.

## Giới hạn nghiệm thu

Nghiệm thu là **LOCAL_PROTOCOL_VERIFIED; AG_PREFLIGHT_REQUIRED**, không phải pilot đã chạy hay semantic quality PASS. Fixture registry được dựng từ Engine thật nhưng không thay thế toàn bộ official native prepare trên 51 nhóm/năm prefix thật. Source-permit fixture dùng cấu hình native source-bound legacy; v5 closure, response recovery, model/tokenizer revision, code/PLAN/runtime identity và quyền đọc trên nguồn thật vẫn phải qua AG preflight. HTTP tokenizer/render counter là fixture, không chứng minh remote token parity. Bốn corpus skips không được tính PASS.

Thiếu durable wrapper receipt sau transport vẫn giữ UNKNOWN, kể cả khi còn raw backend artifact; runner không tự đoán receipt hoặc POST lại. Known transport fees là subtotal riêng, không tổng phí toàn run; prefix cost evidence được giữ theo hash một lần và phần chưa đối soát vẫn UNKNOWN. Không có registry toàn cầu giữa những pilot độc lập do operator tạo ở root/máy khác. Không được tạo root mới hay sửa SQL/pins để vượt guard.

Codex đã gọi **0 provider, 0 retrieval/rerank, 0 prepare campaign thật**, không đọc/sửa measurement hay SQLite AG. AG kiểm lại a2 chính thức, đủ 51 BASELINE/510 ordered refs mỗi phía và năm prefix/10 nhánh độc lập, rồi prepare/preflight/verify/seal trên đúng tài sản. Binding hoặc assets khác phải BLOCKED, không hạ guard. [AG_HANDOFF.md](AG_HANDOFF.md), [CONTRACT.md](CONTRACT.md), [STATE_MACHINE.md](STATE_MACHINE.md) và [POLICY.schema.json](POLICY.schema.json) là gói bàn giao. Dừng sau R3.2b.2, không sang mốc khác hoặc tích hợp advisory.
