# Pause lỗi parser và phục hồi host terminal đã ghi

Kế hoạch ngày 13/12/2026, sau kiểm tra trên checkout `fc8a2c7`. Trạng thái **PLAN_ONLY**: chưa sửa runtime, chưa tạo continuation hoặc chạy inference/deploy. Đọc [CM4 hiện hành](../CM4_CURRENT.md), [generic migration](../CM4_GENERIC_MIGRATION.md) và [kế hoạch nền](CM4_CONTINUATION_SIMPLIFICATION.md).

## 1. Sự cố và phạm vi

Nguồn là `cache/cm4-runs/selected10-evidencefix-20261213`, query case `038947.txt`, thư mục `cases/0004-038947`. Ba query case trước COMPLETE. Request cuối `1f32c61da575aefc30c3656a799206c340adfcba5ea759981163f0e113e7e64a` được admit tại event 1462; event 1463 ghi `response_rejected:ResponseSchemaError`, received=true, schema rejected, telemetry_error=null; event 1464 là `run_stopped/failure/response_rejected`. Không có `action_started` cho request lỗi. Còn một search query và hai candidate pair chưa xử lý.

Raw response khớp nguyên văn receipt. HTTP 200, finish_reason=stop, output 34/1.024 tokens. `parse_model_response()` ném `ResponseSchemaError('invalid_json')` bọc `JSONDecodeError`, dòng 9 cột 2. JSON sai cú pháp, có đoạn cấu trúc lặp trong `candidate_ref`; chưa đến validation kiểu của trường này. Không có bằng chứng chạm token cap; chưa biết nguyên nhân bên trong provider.

`action_contract.rejected_model_schema()` thiếu loại exception này nên `_stop()` bỏ qua pause. Repro scripted local với raw response thật tạo terminal và restart/prepare báo `Run already terminal`. PLAN nguồn bật action_contract; pins engine/action_contract khớp code đã kiểm.

Phân biệt **366 logical requests / 367 physical attempts** của query case này. Giữ cả attempt retry/unknown, token, cost và latency unknown; không đổi chúng thành 367 logical requests. Baseline vận hành phải được audit lại dưới khóa khi triển khai, không dùng các số trong kế hoạch làm điều kiện hardcode.

Mục tiêu: response tương tự dừng ở pause bền; checkpoint terminal do đúng lỗi host có đường phục hồi được review qua `migrate`. Không đổi model, output cap, chunk, reranker, JSON schema hoặc tự sửa chuỗi JSON để đoán action. Không sửa nguyên nhân provider khi chưa có bằng chứng.

## 2. Bản sửa pause cho response mới

- Sửa `context_manager_v2/action_contract.py`: nhận diện chính xác `response_rejected:ResponseSchemaError` và biến thể scripted. Giữ điều kiện schema rejected, không telemetry_error; gate phải yêu cầu receipt đã nhận, outcome xác định. Review callers/legacy fixtures trước khi siết thêm trường này.
- Kiểm `Engine.reply`, `_stop` và `prepare`: receipt malformed cùng raw reply và telemetry phải commit bền trước khi ném WorkflowPaused; không ghi run_stopped, không tạo action. Restart vẫn pause vì receipt cũ, không tự submit lại request hoặc tự admission lượt mới.
- Phân loại rõ phạm vi ResponseSchemaError hiện có: invalid JSON, duplicate key, nonfinite number và các lỗi validator liên quan. Không mở catch-all mọi HarnessError/Exception thành lỗi phục hồi.
- Thêm nhận diện exception chưa đủ để resume. Việc cho phép request kế tiếp phải qua authorization được review cho receipt/checkpoint cụ thể; lỗi mới ở lượt sau phải pause lại, không bypass vô hạn.

## 3. Adapter lỗi trong generic migrate

Thêm adapter có version, đề xuất tên `response_schema_recovery.py`, tích hợp qua classifier/descriptor hiện có. `migrate --run <source>` tự nhận diện bằng bằng chứng; không thêm hash run, query case ID, số request/event của từng sự cố vào source code. Hash/ID/seq là dữ liệu trong descriptor.

Adapter chỉ chấp nhận khi đồng thời:

1. Manifest, PLAN, raw response, attempt, native admission/schema/manifests và receipt khớp provenance; runtime nguồn là phiên bản host bị ảnh hưởng đã review, target runtime/contract có exact digest transitions được duyệt. Cùng error string không tự chứng minh cùng lỗi host.
2. Receipt đã nhận, malformed/schema rejected thuộc nhóm parser/validator được adapter hỗ trợ; telemetry hợp lệ. Reparse raw bằng parser/schema đã pin để xác nhận loại lỗi. Không phải transport unknown, length recovery, budget stop hoặc lỗi action/tool.
3. Không có action_started/action_result hoặc pending/in-flight action cho request lỗi; helper đã settle. Không có event công việc mới sau terminal. Không dựa riêng vào action=null của receipt để kết luận chưa có effect.
4. Terminal nếu có phải là event ngay sau receipt, đúng failure/response_rejected do nhánh host đã xác định. Không mở lại COMPLETE, partial hợp lệ hoặc terminal có nguyên nhân khác. Đường paused chưa terminal dùng cùng adapter authorization nhưng không cần event reopen terminal.
5. Thứ tự toàn cohort đã seal hợp lệ: prefix COMPLETE/ACCEPTED_PARTIAL, đúng một query case cần phục hồi, các query case sau chưa bắt đầu; không fresh lại query case đã inference.

Nếu thiếu bằng chứng, trả BLOCKED kèm query case, request/call IDs, artifact/checkpoint và lý do. Giữ fail-closed mặc định của generic migrate cho mọi terminal khác; không bỏ gate `state.final` toàn cục.

## 4. Giữ toàn ledger và mở lại bằng event tường minh

Chọn hướng append-only trong run con:

- Import toàn bộ suffix ledger nguồn sau header, **kể cả event terminal 1464**. Source ledger, RESULT và seals giữ nguyên. Không truncate nguồn hoặc child ở event 1463 rồi gọi đó là full-prefix preservation.
- Chỉ run con thêm một event recovery có version, đề xuất `host_terminal_reopened`. Event liên kết descriptor hash, source RUN/ledger prefix, request/receipt/terminal IDs và hashes, rule version, lý do terminal được thay thế trong trạng thái vận hành. Giữ original terminal làm evidence lịch sử.
- Reducer chỉ clear final/final_event hiệu lực sau khi kiểm proof đúng transition; giữ toàn bộ requests, receipts, usage/cost, exposure, evidence, decisions và context. Cập nhật cả replay đầy đủ và RuntimeSnapshot/cached reducers; event giả, thiếu proof, lặp hoặc trỏ sai terminal phải bị từ chối ngay khi replay.
- Không dùng event như lệnh clear-final tùy ý. Proof phải ràng buộc header/import descriptor của child và trạng thái ngay trước event; validator runtime/status/evaluate xác minh cả source artifacts. Core replay không tự gọi provider hay đọc credentials.
- Giữ RESULT terminal lỗi của query case đang phục hồi ở nguồn, tham chiếu nó trong proof/audit; không đặt RESULT lỗi vào vị trí RESULT hoạt động của child. Ba query case COMPLETE kế thừa PLAN/RESULT/ledger bằng reference đã kiểm hoặc copy fallback. Child active chưa có kết quả mới cho đến khi runtime thật hoàn tất.
- Tách **source prefix count/hash** khỏi **recovered head count/hash**. Fixture dự kiến source 1.464 events, child 1.465 sau recovery; số này phải suy từ ledger. Marker, READY, import validator và verification session phải bind cả prefix và recovery event, không đổi nghĩa event_count của descriptor legacy.
- Authorization một lần cho request mới dựa vào recovered head/receipt; admission kế tiếp tiêu thụ quyền. Không resend request bị reject, không replay action hoặc submit lại saved helper call. Fixture dự kiến logical ordinal kế tiếp 367; physical attempt chỉ tăng khi AG thực sự submit, không tăng trong rehearsal.

Trước sửa reducer, implementer kiểm cách RuntimeSnapshot replay/commit và legacy reconciliation events đang làm; chốt schema event/descriptor và invariants với Main. Nếu không thể giữ các invariant bằng append event, báo blocker thay vì chuyển sang xóa terminal hoặc reset ledger.

## 5. Giao dịch, khóa và compatibility

Tái dùng transaction/journal/fence/READY của `migration.py`. Thêm recovery event idempotent sau import và trước preview; crash sau append nhưng trước marker phải nhận ra cùng event, không append lần hai. READY chỉ publish sau replay/reopen và audit PASS. Chỉ một target được phép chạy inference.

Mở rộng descriptor theo cách đọc được version cũ; source pins/compatibility policy chỉ cập nhật cho target mới. Không chỉnh RUN/PLAN pins cũ rồi resume. Validation token phải bind recovered head/authorization, hết lease hoặc đổi identity thì kiểm lại đầy đủ. Status/evaluate phân biệt original terminal failure ở nguồn với child chưa terminal đã phục hồi, không báo child COMPLETE vì giữ RESULT cũ.

Đo chuẩn bị offline và ghi accounting_scope. Audit của selected named run phải giữ mọi physical attempt và retry/unknown; chi phí campaign lịch sử giữ riêng ngoài RUN tiếp tục theo handoff gốc. Không suy missing/unknown billing thành 0.

## 6. Kiểm thử và nghiệm thu

| Nhóm | Điều kiện PASS |
|---|---|
| Parser thật | Raw JSON lỗi thật tạo đúng exception/cause; stop/34 tokens được giữ, không phân loại length |
| Reply/restart/prepare | Actual Engine.reply với scripted response: receipt durable, pause, final=None, actions=0; restart prepare vẫn pause, không admission mới |
| Âm tính | Telemetry lỗi, response chưa nhận, unknown, error khác, terminal COMPLETE/budget/tool failure, action/helper chưa settle hoặc action đã thực thi đều bị chặn |
| Recovery replay | Import full prefix có terminal; đúng một recovery event; replay và RuntimeSnapshot cho cùng state/context/usage. Proof sai/tamper/duplicate bị từ chối |
| Checkpoint động | Ít nhất hai checkpoint và cohort khác selected10 qua cùng adapter, không thêm ID/hash/count vào source |
| Actual fixture | Giữ thứ tự 10 query case, ba query case COMPLETE; 366 logical/367 physical của active case cùng toàn tokens/cost/retry/unknown không đổi; raw source/RESULT/ledger hashes nguyên |
| Preview/reopen | Hai lần runtime thật prepare(admit=False) cho cùng next request ID mới, khác request bị reject; pending search query/candidate pair và evidence còn nguyên; 0 provider/helper calls, 0 admission mới |
| Crash/concurrency | Hai migrate; migrate đối đầu resume; crash sau import/recovery event/marker/fence/READY; retry cùng command không duplicate event/request, target đã có request mới không bị rewind |
| Đọc độc lập/legacy | status/evaluate/reopen từ process mới xác minh recovery; completed reference/missing ancestor/tamper fail-closed; các continuation legacy và normal migrate vẫn PASS |

Không coi parser test hoặc SimpleNamespace gate PASS là đã kiểm actual reply/restart/reopen. Kết quả chất lượng viện dẫn của source được giữ làm baseline; workflow recovery PASS không chứng minh COLIEE F1 tăng.

## 7. Phân công và bàn giao khi triển khai

1. Main audit artifact dưới khóa, chốt adapter/event contract và accounting baseline. Nếu model chuyên trách còn quota bị chặn, báo rõ; không âm thầm đổi model.
2. Implementer sở hữu production changes: action_contract/engine, agent_harness reducer và RuntimeSnapshot dependency thực, migration/runner/train_run/verification, module adapter và exact compatibility policy theo review Main. Không sửa artifact đã seal, không inference/deploy.
3. Tester hoặc tester_advanced sở hữu tests/review độc lập, gồm JSON thật, negative evidence, replay/cache và crash. Không sửa production. Có thể chuẩn bị scenarios song song; phải kiểm bản code cuối. Main sở hữu tài liệu, artifact audit và nghiệm thu cuối.
4. Codex chuẩn bị target mới bằng migrate chỉ sau local gates PASS; ghi rõ authorization continuation giữ lịch sử. Bàn giao AG dựa trên target/next request ID thực tế, không đoán tên hoặc request ID trong kế hoạch. Cập nhật CM4_CURRENT/report rồi commit/push đúng phạm vi.
5. Handoff phải kèm [monitoring](../CM4_AG_MONITORING.md), [runbook](../CM4_AG_RUNBOOK.md), lệnh status/resume/pause/evaluate cụ thể, log/trace/ledger/checkpoint/receipts, guard/caps thực, dependency retention và accounting scope. Giữ profile hiện hành; AG dừng ngay khi lỗi/unknown/duplicate risk hoặc lặp đạt ngưỡng đã bàn giao, không tự retry/reset sau lỗi mới.

Lượt lập kế hoạch này chỉ thêm/cập nhật tài liệu. Việc sửa runtime và chuẩn bị continuation sẽ là đợt triển khai sau; kế hoạch không cấp quyền chạy lại source hoặc target chưa có READY.
