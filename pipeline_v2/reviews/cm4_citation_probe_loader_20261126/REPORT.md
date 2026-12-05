# Sửa loader P0 — 26/11/2026

AG phát hiện đúng hai lỗi trước khi gửi request: `modal.Function.from_id` không tồn tại trên SDK local 1.5.3; transport cần instance có `generate.spawn`, không phải Function. Bộ kiểm trước bỏ sót nhánh `transport=None`. Lần sửa này chỉ đụng runner P0 và unit tests, không đổi CM4 runtime, evidence, host guard, prompt/schema, model, cap, payload hoặc thứ tự arm.

`core.py` nay resolve `modal.Cls.from_name(APP_NAME, 'Qwen')()`, hydrate `generate`, kiểm `object_id` với **ID trong plan** rồi trả về instance cho `ModalQwenTransport`. Sai ID raises `TransportError('modal_function_mismatch')` trước spawn. Giữ `wait_seconds=None`, admission/result/receipt và no-resend như cũ. Lookup lỗi vẫn có failure receipt với `submission_attempted=false`; không tự retry.

**9/9 test P0 PASS**, gồm 6 regression và 3 test mới qua nhánh mặc định `transport=None`: success cho cả hai arm bằng transport thật + SDK stub, sai method pin, lookup exception. Success dùng một ID plan khác global để phát hiện loader kiểm nhầm constant; failure được lưu và lần run sau không retry. [Lệnh/kết quả](test_completion.json). Mock ở biên SDK, không inference/deploy hay metadata lookup qua mạng.

[Prepare/validation](preflight_validation.json) PASS: namespace mới `cache/cm4-citation-p0-loaderfix-20261126`, 37 completed decisions / 74 initial submissions, **0 admission, 0 result, 0 provider calls**. Tất cả 74 payload/schema/spec và thứ tự job bằng nguyên bytes bản cũ; chỉ code binding/plan seal mới. [Script tái hiện](prepare_and_validate.py) chỉ dùng namespace mới chưa tồn tại.

Namespace cũ `cache/cm4-citation-p0-preflight-20261126` giữ nguyên mọi file/hash ([manifest](old_namespace_hashes.json)), vẫn 0 admission/result; loader mới chủ động bác resume namespace này vì binding đã đổi. Không sửa seal cũ. Native `cache/cm4-citation-review-021095-preflight-20261126` vẫn load-prepared PASS vì runner P0 không thuộc binding native.

AG đã báo profile/deployment/model/revision/vLLM khớp trước sửa. Codex không xác minh lại qua mạng, không gửi model request. Bước tiếp theo: AG chạy smoke 4 calls trên namespace mới, kiểm receipt/schema/token rồi mới chạy phần còn lại; native vẫn sau gate P0. Chưa có real structured-decoder completion, semantic acceptance hoặc F1 mới. [Lệnh hiện hành](../cm4_citation_contract_20261126/AG_RUN.md).
