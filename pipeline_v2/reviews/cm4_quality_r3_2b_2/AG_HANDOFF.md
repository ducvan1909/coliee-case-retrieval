# R3.2b.2 · CLI bàn giao AG

Đọc [CONTRACT.md](CONTRACT.md), REPORT.md và kết quả kiểm local trước khi dùng. Đây là runner cách ly, không nối vào worker/campaign/full_case_v1. Codex không chạy prepare hay inference thật. AG có quyền pilot có điều kiện theo main `56235d5`, chỉ sau official a2 verification và native preflight/verify/seal đạt.

## Đầu vào phải khóa

- Adapter `cm4-b2-pool-scored-v1` đã kiểm chính thức a2 trên 51 nhóm, 510 ordered hit refs mỗi phía, baseline/consumer diff; không output bypass.
- Selector v2 có đúng năm first-search tuple của pilot, need/source hash/lineage và prefix trước request_admitted đã kiểm. Năm query case: 016438.txt, 024310.txt, 028250.txt, 038947.txt, 053591.txt. Không đổi scope lỗi sang nhóm khác.
- Local asset checkout đúng PLAN đóng băng: source/index manifests, code, tokenizer/model revision, renderer/API/schema, budget/caps. Không sửa pins hoặc snapshot để vượt kiểm. Factory native kiểm bằng constructor Engine và tài sản hiện hành; thiếu/sai asset là BLOCKED.
- Policy JSON exact fields: profile='NATIVE', model đúng API model trong effective_controller, max_requests là giới hạn **attempt mới mỗi session**, input_token_cap/output_token_cap đúng technical caps gốc. max_requests không reset request/usage prefix, không phải số logical sessions hoặc quyền retry. AG ghi giới hạn cụ thể theo phạm vi đã duyệt. Không đặt trần USD hay hard deadline mới trong code.

## Chuỗi lệnh trước execute

Từ worktree đúng commit bàn giao, dùng venv repo. Mọi placeholder phải được AG đối chiếu rồi ghi lệnh cụ thể vào gói vận hành; không sao chép lệnh campaign full-case.

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot prepare --root "<new-native-pilot-root>" --manifest "<verified-adapter.json>" --state-manifest "<five-prefix-selector-v2.json>" --policy "<native-policy.json>" --assets-root "<frozen-assets-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot preflight --root "<native-pilot-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot verify --root "<native-pilot-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot seal --root "<native-pilot-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot status --root "<native-pilot-root>"
```

Prepare chỉ tạo root mới. Không upgrade root MOCK_ONLY/TEST_NATIVE; TEST_NATIVE không seal vận hành. Hai child ledgers giữ prefix và identity gốc trong namespace riêng. Native preflight materialize locked B2 observation bằng host permit và local action; không retrieval/rerank/model call. Đối chiếu đủ năm scope×hai biến thể, ordered refs, 49 cặp BASELINE/45 CONTEXT cộng theo search query, cùng model và Case Profile/advisory OFF. Phân biệt status từng hàng với exit code.

Nếu prepare/preflight bị chặn, giữ nguyên output và bằng chứng; không sửa manifest/SQLite/pins, không chuyển full-case runner. File PREFLIGHT là proof trước lần gửi đầu, không dùng để reset session đã chạy. Native manifest/implementation/source/header/head bị đổi phải chặn, không tự "repair".

## Execute, quan sát và dừng

```powershell
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot execute --root "<native-pilot-root>" --session-id "<exact-manifest-session-id>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot status --root "<native-pilot-root>"
# Chỉ đối soát artifact đã có; không tự POST lại request thiếu receipt.
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot resume --root "<native-pilot-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot stop --root "<native-pilot-root>"
```

Mỗi `execute` xử lý tối đa **một native controller request** trong session chỉ định. Một logical Review session có thể cần nhiều lệnh. AG chỉ tiếp tục khi request trước có receipt/commit hợp lệ, không unresolved/UNKNOWN, scope còn ACTIVE và chưa vượt quota; theo dõi tiến triển need–candidate case, không chỉ action success. Dừng khi conclude_search_query hoàn tất; không gửi search query tiếp theo. Không tự retry khi lỗi hoặc tạo request_key/root mới để vượt guard. API transport tắt upstream retry/wait tự động.

STOP là latch độc lập, có thể yêu cầu khi network đang chờ. Không hủy được request đã gửi; giữ accounting/receipt của nó. Status là observer, không thay verify; đọc attempts, reservations, session state, native in-flight và error/receipt artifacts. UNKNOWN chặn egress toàn pilot. Resume chỉ commit receipt đã xác minh hoặc giữ UNKNOWN, không collect provider bằng suy đoán. Receipt thiếu hoặc schema/prompt/admission/suffix khác phải trả evidence cho Codex.

Artifact chính: MANIFEST.json, PREFLIGHT.json, SEALED.json, STOP.json, registry.sqlite3, sessions/<id>/prefix.jsonl và native/events.sqlite3, observation/PLAN/mapping/sources; attempts/<id>/prepared/prior_events/admission/receipt/error; transport attempt/response/receipt dưới session. Không mất WAL, xóa registry hoặc sửa event để làm lại. Ghi native request ID và namespaced attempt/session ID riêng; hai phía có thể trùng native request ID nhưng không đồng nghĩa alias.

Shared prefix accounting theo prefix_id một lần; attempts mới giữ input/output reservation, usage/fees biết được và UNKNOWN riêng, gồm lỗi/in-flight. Không cộng usage của cả hai child ledger để tính tổng prefix, không coi thiếu phí bằng 0. Giữ raw transport metadata và source provenance để đối soát.

## Kiểm lại local

```powershell
& $python -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_pilot/tests -t . -v
& $python -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_pool/tests -t . -v
```

Giới hạn local và phần kiểm vận hành còn thiếu được ghi trong REPORT.md. Không suy chất lượng/citation F1 từ protocol PASS hoặc fixture. Dừng sau đúng năm nhóm đầu; không mở rộng 46 nhóm sau, không tích hợp Q3.1.3/advisory. Ghi báo cáo kết quả sau khi khóa output, tách BASELINE/CONTEXT và mọi chi phí lỗi/retry/UNKNOWN.

ERROR đã xác nhận (kể cả known-zero trước send) khác UNKNOWN chưa xác định; cả hai vẫn khóa gửi tiếp. Status bổ sung session_scopes và native_transport_costs dùng reader chuẩn trên journal thực có mặt; journal thiếu/hỏng là UNKNOWN, không tổng 0 thay dữ liệu thiếu.
