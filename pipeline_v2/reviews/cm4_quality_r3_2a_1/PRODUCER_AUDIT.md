# R3.2a.1 · Producer và bốn blocker

Audit source base4420be2 và tài liệu main787116c; chỉ đọc hai JSON kết quả AG đã được yêu cầu, không mở SQLite/score B2 thật. VERIFICATION_SUMMARY báo official static0/51 do nullbranchID, state5UNKNOWN; chẩn đoán bỏ guard51khớp chỉ là bằng chứng nguyên nhân, không được dùng làm nghiệm thu. SPLIT audit xác định5nhóm query_order1 có0priorconclude,46nhóm sau cóReview trước đó; không dùng state của46nhóm này cho CONTEXT.

## 1. ID quan sát và ID suy ra

Engine._apply_action sinh parent=fingerprint([request_id,'action']) và direct branch=fingerprint([parent,'cm4-hybrid-branch',text]); Harness._apply_action ghi action_started.request_id/action_id và successful action_result. DualSearch._prepare_branches dùng observation.get('cm4_branch_action_id'), nên field action_id trong branch_records vẫn hiện diện nhưng null nếu callback không cung cấp ID.

Đường producer thứ hai là CloudWaveRunner trong cloud_wave.py: branch callback trả m6_hybrid.observation(rawhybrid,need), không thêm cm4_branch_action_id. HiddenCache.put lưu item_id/plan_sha256/binding/observation/candidates; lookup kiểm plan/current action/pins, rồi chỉ thay m6_source_need bằng need của native action hiện tại. Vì thế branch metadata có thể null hợp lệ dù parent native action vẫn có ID. Đây không phải lý do để chấp nhận null bất kỳ.

Proof phải khóa raw artifacts và producer code pins, liên kết original parent admission/received action/action_result với saved observation, original branch key/text SHA/span/request ID từ nguồn độc lập (M6 journal hoặc cache/wave plan/hybrid stage/seal tương ứng). Không giả raw branch hits/prepared. ID tính lại chỉ xuất host metadata DERIVED, không ghi đè null trong observation; missingfield hoặc sai observed ID vẫn bị chặn. Sidecar tự chép branch record hoặc chuỗi version/commit không đủ tự chứng minh nguồn có thẩm quyền.

## 2. Campaign và ledger identity

B2 run_id là campaign label, còn RunIdentity.run_id của local runner là per-case ID từ case directory. train_run RUN.json cases có query_id/source_sha256/run_relative, PLAN.json có query_id/source_sha256 và history_source; ledger run_created.config.cm23.run_binding.local_plan giữ plan đã dùng. Không suy từ basename hoặc query case đơn lẻ. Mapping cần cả campaign/querycase/percase ID/source hash/ledger digest và continuation lineage, kèm raw source manifests/plans có hash. Hai campaign cùng query case vẫn là hai scope riêng. Giữ cả ID gốc, không rename ledger hoặc B2 arm.

## 3. Ranh giới sạch

Tìm action_started của first search theo fullscope và request ID, kiểm parent fingerprint và successful request/result/action order. Prefix kết thúc trước request_admitted của request đó, sau successful complete_source_survey. Cắt trước action_started sẽ giữ pending_action của search; số seq cố định cũng không chứng minh boundary. Không xóa pending/in-flight/active state. Prefix phải tự replay ra idle và source gate approved; kiểm thất bại báo reason.

## 4. RunState / recovery

RunState khi history_source có response_schema_recovery hoặc inherited_recovery_authorities khởi tạo hashlib suffix state. deepcopy(RunState) không dùng được và không cần thiết. Mỗi nhánh phải có list events deepcopy riêng rồi khởi tạo RunState từ list đó, giữ validator recovery hiện hành. Không sửa event recovery/schema lịch sử, không serialize state để bỏ trường hash. So catalog/current/delivered/receipts/context/Survey/recovery digest+count và kiểm mutation không lan sang nhánh kia hoặc prefix gốc.

## Những gì chưa chứng minh

STATIC reconstruction khác SIMULATED host session. Quyền đọc hiện hành, post-fit bytes, modern Review receipt và execution runner vẫn UNKNOWN/BLOCKED_RUNTIME. State export/provenance từ AG là trust boundary có checksum: adapter kiểm consistency nhưng không thể tự chứng minh một export tự dựng có thật. Xem [runtime gaps](RUNTIME_GAPS.md); không nới guard hoặc chuẩn hóa nguồn để tạo PASS.
