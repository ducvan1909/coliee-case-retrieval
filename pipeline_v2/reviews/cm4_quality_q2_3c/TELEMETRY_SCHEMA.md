# Q2.3c — host telemetry

Nguồn cấu hình policy vẫn là module Q2.3b: `cm4-compact-case-profile-v1`, ba mode OFF/CORE/CORE_WITH_JUDGES. Telemetry không thay selector, allowlist, source/evidence semantics hoặc quyền conclude.

## Producer: observation trong manifest host

`Engine.prepare` ON thêm `compact_case_profile_observation` vào **manifest host**, sau fit và ngoài payload/spec/schema/tool/feedback. Version observation: `cm4-compact-profile-observation-v1`. Không thêm ledger event hoặc request. Preview `admit=False` chỉ trả manifest transient; chỉ manifest của admission thật được lưu theo cơ chế cũ.

| Field | Nghĩa và mẫu số |
|---|---|
| `request_id`, `revision`, `mode` | ID request hiện hữu, context revision và mode đã chụp trước fit; không phải target ID mới |
| `eligible` | Có Review/need/candidate case/InputPolicy phù hợp tại lần prepare; khác với có field eligible và khác với đã gửi |
| `included` | Profile thực sự còn trong payload cuối; không suy từ số field ban đầu |
| `fields` | Chỉ enum neutral_citation / decision_date / judges thực sự được gửi; không giá trị, tên người, raw text hoặc refs |
| `reason` | Outcome Q2.3b giữ nguyên: included / not_applicable / no_signal / empty / binding / budget / preservation / projection_unavailable |
| `omissions.duplicate`, `omissions.ineligible` | Số **field observations** bị bỏ, cộng trên hai vai trò nguồn; không phải số request. Ineligible gồm thiếu/bị che/conflict/lexical rejection |
| `failure_category` | null hoặc enum source_unavailable / verification_or_projection_error / projection_unavailable. Không có exception text; lỗi baseline trước hook vẫn propagate |
| `baseline_input_tokens`, `final_input_tokens`, `additional_input_tokens` | Số đếm đã có tại fit, delta cùng payload baseline tương đương; không tokenize lại để đo telemetry |
| `cpu_ms`, `wall_ms` | Thời gian `_augment` của **lần prepare được admission dùng**, bao gồm chi phí Q2.3b; không phải overhead riêng của collector hoặc tổng các preview |
| `index_reuse` | null / UNKNOWN vì hiện chưa có producer quan sát reuse; không tự suy thành 0 lần |

Không lưu nội dung dòng profile, source hash, tên người, credential, raw payload hay reason nội bộ trong observation. Các số đếm là ước lượng local theo tokenizer hiện hành, không phải provider billing hoặc bằng chứng cải thiện F1.

## Consumer và artifact

`cm4_modal_runtime.compact_profile_telemetry.collect(engine, transport=None)` đọc native admissions/manifests/receipts và attempt journal đã có. Local runner ghi `<CASE_DIR>/COMPACT_PROFILE_TELEMETRY.json` tại checkpoint sau khi Engine tồn tại. `write_snapshot` tái dùng atomic JSON helper, giữ counters ở root và thêm `snapshot_version=cm4-compact-profile-snapshot-v1`, `snapshot_sha256` của summary. `read_snapshot` kiểm checksum nhúng rồi trả summary. Không dùng immutable `storage.write` hoặc checksum sidecar cho snapshot thay đổi; nếu đường này đã có external seal thì từ chối ghi đè. Snapshot không phải receipt, grant, gate hoặc cost authority.

Mẫu số `admitted_requests` là số `request_admitted` **duy nhất** theo request ID. Lặp preview không tăng số này. `eligible_requests`, `included_requests`, `field_requests` là số quan sát đã biết; phải đọc cùng `eligibility_unknown_requests`, `unobserved_requests`, `invalid_request_records`. Không coi N/A của lịch sử chưa có observation là không dùng profile. Với OFF cũ, có thể suy phase eligibility từ admission context + frozen spec; `eligibility_basis` ghi rõ nguồn suy ra. Không đọc/parse hint text để suy field đã dùng.

`additional_input_tokens_observed` là tổng **logic theo request có số đo**, không nhân retry và không phải tổng token provider. Mỗi attempt có `estimated_profile_tokens_if_submitted`; UNKNOWN submission giữ dạng điều kiện, không được cộng thành token đã gửi. `provider_input_tokens`, `provider_output_tokens`, `http_status`, `http_elapsed_ms` chỉ lấy số hợp lệ từ response đã đối chiếu binding; thiếu usage là null/UNKNOWN, kể cả HTTP error/retry. Chi phí USD vẫn ở journal/cost summary hiện hành.

| Trạng thái | Bằng chứng |
|---|---|
| `admitted_not_observed_sent` | Admission có nhưng chưa có attempt/receipt chứng minh bước gửi |
| `attempt_recorded_submission_unknown` | Attempt record được ghi trước POST; không đủ kết luận đã gửi |
| `response_observed_not_reconciled` | Có response file hợp lệ gắn đúng attempt/body/schema/transport nhưng chưa có native receipt; logical outcome UNKNOWN |
| `ledger_receipt_observed` | Có native receipt; giữ riêng `receipt_status`, `received_response`, `logical_outcome` và physical submission evidence |

Physical attempts dùng request root và hậu tố retry số hiện hữu; `retry_of` logic của admission khác với retry_index vật lý cùng frozen body. File attempt đơn lẻ, JSON lỗi, hash/binding sai đều UNKNOWN. Không echo tên folder lạ hoặc nội dung response. Mode/version/revision observation sai bị bỏ khỏi số đo, không hợp thức hóa thành 0.

Collector là read-only và **không tokenize**. Hiện duyệt O(N) admissions/manifests mỗi checkpoint, chưa cache. `preview_cpu_wall_total=NOT_ACCUMULATED`; không có tổng CPU preview bền vững. File thiếu, stale hoặc `HOST_TELEMETRY_UNAVAILABLE` phải được coi là số liệu chưa đủ; đối chiếu số admissions/IDs với native ledger và checkpoint log. Không dùng telemetry để sửa pins hoặc vượt resume guard.
