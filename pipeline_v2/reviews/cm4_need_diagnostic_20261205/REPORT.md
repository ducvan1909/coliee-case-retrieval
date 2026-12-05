# Đối chứng nguồn và search query với Qwen3.8

Đã triển khai bộ diagnostic riêng trong `pipeline_v2/experiments/cm4_need_diagnostic/`, dùng **Qwen/Qwen3.8-27B-FP8** và cấu hình/deployment pins hiện hành. Codex chỉ chuẩn bị và kiểm local; AG thực hiện inference. Không sửa production pipeline hoặc lịch sử đã seal. Lệnh chạy tại [AG_RUN.md](AG_RUN.md).

## Bài đối chứng

Bốn packet từ query case053591.txt: N03/đoạn[15], N10/đoạn[20], N13/đoạn[21], N15/đoạn[25]. N dùng excerpt lịch sử; C mở rộng context; S cố định một lựa chọn nguồn tham chiếu để kiểm viết query; U kiểm hiểu nghĩa riêng và không truyền câu trả lời sang nhánh khác. Hai repetitions/cell, tối đa32 controller generations +1runtime inspection. Hai null-context controls N03/N10 có input N=C; N13/N15 thực sự thay context.

Source bytes/hash/offset và provenance audit/manifests được kiểm. Focal task scope ngăn model chọn nhu cầu từ excerpt không liên quan. N/C/U không nhận candidate IDs, reference queries hoặc ghi chú reviewer. Selector/schema/prompt diagnostic được dựng riêng, không gọi đây là native production replay. N/C thay cả context access và available refs, không tuyên bố đã tách hai tác động đó.

Reference S do assistant review từ nguồn, chưa có xác nhận chuyên gia/gold. Đặc biệt N10 không ép hai reporter thành hai authority độc lập; span pháp lý ngắn là một giả thuyết có thể thiếu chuẩn hardship đầy đủ, không tự coi tốt hơn đoạn dài. Rubric giữ alternatives và unresolved. Xem [REVIEW_RUBRIC.md](REVIEW_RUBRIC.md).

## Retrieval riêng từng kênh

Chỉ dùng source bindings/query budget hợp lệ. Query inventory khử trùng theo raw text hash, tối đa56 embedding calls; giữ riêng canonical source query, model retrieval_query và reviewer reference. Query budget448 rendered tokens, không cắt đuôi. Corpus/chunk/embedding semantics giữ nguyên; không gọi reranker/final review.

Lexical dùng SparseSession production. Dense dùng exact float64 CPU cosine từ cached document vectors, kiểm toàn bộ shards với inventory gốc đã pin. Giữ4096 raw cap/top100 unique candidate cases và loại query case. Không cần restore Qdrant. Batch các query để đọc/decode corpus một lần cho scoring, score matrix tối đa~178MiB; vẫn có lượt preflight toàn corpus trước provider. CPU backend không cam kết bit-exact Qdrant ở ties.

Chỉ N10 có target IDs lịch sử009880/036378 để đo top100 coverage; ba packet khác chưa có target IDs xác minh. Không suy target rỗng thành recall100%, không coi rank tăng là chứng minh đúng quan hệ pháp lý.

## Kiểm tra local

- Independent reviewer chạy17/17 unittest PASS ở checkpoint review; bản cuối Main chạy19/19 PASS, thêm kiểm usage và malformed provider raw. Gồm journal/reuse/uncertain/no-resend, tamper, nguồn/provenance/focal scope, không lộ evaluator labels, query composer, null controls và dense batch oracle.
- Dense batch:4.500vector/151cases, hai query so oracle exhaustive độc lập; đúng top100/cap4096/exclusion, cache một scan và không sửa input vectors.
- Bốn packet source SHA/UTF8 spans/visibility/reference bindings PASS. Reference search texts fit actual embedding tokenizer, tối đa433/448tokens.
- Actual cached full corpus audit:415.693vectors,415.660eligible sau loại query case; historical top100 case order khớp100/100, max score error1.2870782006846326e-07.0new provider calls. Chi tiết [OFFLINE_DENSE_VALIDATION.json](OFFLINE_DENSE_VALIDATION.json).
- Lần kiểm full corpus đơn-query mất235.62s tổng, trong đó dense scoring88.65s; đây là đo single-query trước tối ưu batch, không phải ETA run AG. Synthetic batch test kiểm phiên bản cuối. Full-corpus initialization/hash scan là host cost cần báo riêng.
- New diagnostic schemas có kiểm real CPU XGrammar0.1.33 accept/reject, gắn plan/schema digests ở [DECODER_AUDIT.json](DECODER_AUDIT.json). Đây là decoder/protocol evidence, không phải semantic PASS.

## Resume và chi phí

Namespace/run/journal riêng, không xóa owner hay grant cũ. Mỗi effect lưu request/admission/call ID/raw/receipt; uncertain không resubmit. Invalid cells giữ chi phí và các cell độc lập tiếp tục; retrieval báo rõ valid/excluded cells. Collection-only không mở task mới. Corpus preflight diễn ra trước paid controller calls. Report tách controller, inspection và embedding; malformed/missing usage để unknown, billed GPU time/money unknown khi chưa có telemetry.

`COMPLETE_MANUAL_REVIEW_PENDING` chỉ có nghĩa hoàn thành thu dữ liệu theo plan. Chưa có inference Qwen3.8 từ gói này, chưa có kết luận model yếu ở phần nào. Bước sau khi AG trả artifacts là chấm từng chiều theo rubric và đối chiếu N/C/S/U, không chọn lại reference sau khi nhìn rank.
