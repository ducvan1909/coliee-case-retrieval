# P1 ref trùng: phục hồi định dạng và tiếp tục 27 ca — 26/11/2026

Đã xác minh blocker và triển khai chính sách host **`stable_role_ref_dedup_v1`**. **38/38 local tests PASS**, reviewer độc lập không còn blocker. Đã prepare namespace mới chỉ có **27 request chưa gửi**; **0 model call mới**, không retry 10 calls cũ. [Lệnh AG hiện hành](AG_RUN.md).

## Parent được giữ nguyên

`cache/cm4-citation-p1-context-20261126` đã có **10 calls: 9 success / 1 invalid**, không failure/unknown/pending admission. [Audit đầy đủ](parent_audit.json), [hash mọi file parent](parent_namespace_hashes.json).

Q19_059569 có receipt received/stop, 4.951 input/239 output token và JSON hợp schema. `b_refs` là `['ra9f8e9516a','ra9f8e9516a']`; host strict bác duplicate. Đây không phải truncated JSON, không phải ref ngoài nguồn và không phải bằng chứng kết luận model sai/đúng về viện dẫn.

Lịch sử **vẫn 9 success / 1 invalid**, kể cả sau recovery. Chi phí toàn bộ 10 calls, bao gồm invalid, giữ **49.951 input / 2.402 output token / 259.782,79 ms provider latency**. Không sửa admission, receipt, raw reply, result seal hoặc status cũ.

## Chính sách mới chỉ khử trùng ref giống hệt

1. JSON phải đầy đủ; duplicate object keys không được chấp nhận. Kiểm **schema gốc trước** khi chuẩn hóa, gồm enum, required, min/maxItems và độ dài reason.
2. Chỉ bỏ các chuỗi ref trùng **chính xác trong cùng role**, giữ thứ tự lần xuất hiện đầu. Không trim/casefold/alias-rewrite, không gộp giữa roles; không thêm ref hoặc đổi label/reason.
3. Lưu raw reply nguyên vẹn, action chuẩn hóa, policy, refs bị bỏ và occurrence indexes. Kiểm lại tương đương từ raw khi đọc result; không âm thầm thay raw bằng action.
4. Truncated JSON, key trùng, ref sai, maxItems overflow, invalid reason/schema hoặc receipt/runtime sai vẫn bị bác. Unknown/pending không phục hồi và không resend.

Chính sách áp dụng theo cấu trúc cho mọi label, không riêng ca positive Q19. Cả 10 parent outputs được audit; 9 strict outputs không có duplicate, chỉ 1 ca cần recovery. 111 outputs của các comparator P0 cũng đã audit và không có duplicate refs. Recovery không xác nhận semantic/gold.

Parent invalid Q19 được lưu **một bản dẫn xuất offline riêng** trong `parent_recovery.json` của namespace mới, có raw/result hash và `canonical_edges_written=0`. Bản dẫn xuất chỉ đổi `b_refs` thành `['ra9f8e9516a']`; parent invalid không bị đổi thành success. Đây là thay đổi acceptance protocol sau lỗi thực tế, được báo rõ, không gọi nguyên protocol37/37PASS.

## Continuation chỉ chứa công việc chưa admitted

Namespace: **`cache/cm4-citation-p1-continue-dedup-20261126`**. [Preflight validation](preflight_validation.json), [script prepare/kiểm](prepare_final.py).

- Chỉ 27 jobs; IDs không giao với 10 calls đã nhận. `parent_job_id` giữ mapping; cùng job ID chỉ được dùng vì parent request đó chưa từng admitted.
- **108 file** payload/schema/spec/evidence giữ nguyên bytes: không re-render model input, đổi prompt/schema/cap/evidence/model hay deploy.
- Pin **181 parent files**, inventory toàn bộ request, các reference/raw sources cũ và recovery hash. Parent có receipt sau một khoảng trống unsubmitted, duplicate jobs/cases, unknown/failure/pending hoặc invalid khác duplicate-only bị từ chối.
- Loader kiểm parent/source/request hashes trước lock và trước **mỗi** admission. Parent xuất hiện thêm admission/result sau prepare cũng chặn để tránh tiếp tục trên một lịch sử đã đổi.
- Tổng input dự kiến của 27 ca còn lại **129.529 token**. Không dùng model để sửa ca Q19, không trả phí gửi lại 10 calls.

Old parent chỉ inspect read-only với code drift rõ ràng; `run` bằng binding mới bị bác. Root `code_binding_matches=true` của continuation là điều kiện cần; nested `parent_summary.code_binding_matches=false` là expected vì parent giữ code hash cũ, được audit read-only bằng seals.

## Kiểm tra đã thực hiện

[Validation cuối](local_validation.json), [test log](local_tests.log), [review độc lập](independent_review.json). **38/38 PASS**: 29 regression P1/P0 và 9 kiểm mới về normalization/continuation. Gồm schema-first, ref-set/thứ tự/field preservation, relation-independent policy, cross-role refs, duplicate JSON keys, no salvage invalid, immutable parent, chỉ copy unsubmitted jobs, no resend, parent/recovery tamper, receipt sai/unknown/pending/nonsequential schedule và default transport với SDK stub.

Toàn bộ bytes parent và native code binding được kiểm lại giữ nguyên; code binding của kiểm cuối bằng binding namespace mới. Kiểm local/SDK stub không gọi network/inference. Protocol PASS chưa chứng minh model suy luận đúng hoặc native-ready.

## Cách chấm sau khi đủ cohort

Dùng [analysis hợp parent + continuation](analyze_results.py), không dùng tool analysis cũ chỉ đọc jobs mới. Tách **9 strict + 1 offline format-recovered + 27 calls mới**; future normalized outputs cũng có nhóm riêng. `all_success` của continuation chỉ bao phủ 27 jobs, không relabel lịch sử37. Chi phí parent cộng đúng một lần với chi phí mới; invalid đã tiêu không bị loại khỏi denominator.

Vẫn cần audit lý do/refs và attribution, giữ Q58 negatives và disputed/strong links chưa adjudicate. Không tạo canonical citation edges, không nới native validator và chưa chạy native290pairs. Các cải tiến evidence/host/runtime native giữ nguyên; lần sửa chỉ ở runner P1 `core.py`, `cli.py` và tests. Chưa deploy/commit/push hoặc có semantic/F1 mới.
