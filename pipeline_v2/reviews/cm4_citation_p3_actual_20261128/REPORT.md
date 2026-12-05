# P3 citation-only: kết quả actual `cache/p3c3` — 28/11/2026

**Đã vượt các blocker tokenizer, encoding và MAX_PATH trên đường thực chạy; chưa hoàn tất P3.** Embedding, Qdrant/BM25, reranker GPU và candidate decisions đã chạy thật. Run dừng terminal tại controller request 68 vì `finish_reason=length`/output 1.024 token. Codex chỉ audit read-only, không gọi thêm provider, không sửa production hoặc namespace đã seal.

## Tiến độ đã xác minh

- Query `065831.txt`, arm `citation_native_v2`, một job; profile/pins theo AG khớp preflight. Current code binding và snapshot hashes đã đối chiếu lại local.
- Model hoàn tất survey ở request53: assessed/exposed đủ **21.403/21.403 bytes**, source hash `08c6f76c2686603667857d7519c2291dde5571f74455b0f33c5e841360fc136b`. 29 search needs; mới search **1/29**, còn **28**. Full byte survey không đồng nghĩa full retrieval hoặc full case.
- Embedding GPU L4: 1 request/97 input, Qdrant/BM25 thành công. Diagnostic thực ghi được: **208 UTF-16 units**, 463.770 bytes, hash/link khớp receipt.
- Reranker GPU L4 thật: **68 pairs**, 24.498 input/33.316 padded tokens, 557.056 reserved tokens, 29,928 s elapsed. Admission/submission/result đủ, không unknown; reservation **214 units**, result202 units. Lỗi MAX_PATH cũ không tái xuất hiện trên nhánh này.
- Một search query trả 9 candidates; 5 accepted decisions: `004268.txt` cites_B/select; `027878.txt`, `032530.txt` cites_other/not_select; `011512.txt`, `021818.txt` unresolved/not_select. Canonical partial prediction **`["004268.txt"]`**. Còn 4 candidates chưa kết luận, gồm `047054.txt` đang đọc lúc lỗi.
- Tổng 64 actions đều success: 47 assess_source_needs, 2 assess_source_need, 1 complete_source_survey, 1 search_corpus, 6 open_candidate_passages, 1 request_identity_check, 5 conclude_candidate, 1 show_context_page. Có 6 opens nhưng chỉ 5 candidate raw deliveries: lượt cuối mở 047054 trước request68; request68 lỗi nên evidence chưa có accepted delivery receipt.

## Điểm dừng thực tế

Request68: `19a853372f2f7627e34469b876cf0ef7fbea66b06e2d281fcc171e84e15b5cee`, Modal call `fc-01M8FZ7DTXJEHPZ6SGT91DK0XF`, profile `candidate_review`, B `047054.txt`.

Input **6.717**, output **1.024**, `finish_reason=length`, `modal_incomplete_generation`; provider77.051,452786ms/transport78.507,9578ms. Input parity đúng, không phải bằng chứng input context overflow. Usage được tính đầy đủ. `raw_model_reply=null`, `action=null`, `schema_validation=null`, không action_started cho request này. Host đã từ chối output bị cắt đúng nguyên tắc; không được ghép JSON hoặc suy ra quyết định.

`status=failure`, native_final=true, whole_case_complete=false, active/pending action=false, safe_to_resume=false, retries0. **Không run/recover/resend namespace này.** Lỗi xảy ra khi còn request/token budget, không phải controller/global cap đã hết.

Transport hiện kiểm finish_reason trước đọc `result.text`, vì vậy local receipt không giữ 1.024 token bị cắt. Không đủ bằng chứng kết luận model lặp, schema gây bế tắc, hay cap1024 nói chung quá thấp. 67 response trước có finish stop/hợp schema; 3 trong đó bị host từ chối riêng vì invalid_survey_batch, vẫn tính chi phí. Không tự tăng cap hay mở lại P2 semantic repair.

## Usage: gồm malformed, truncated và cả ba lần chạy

| Attempt | Controller | Embedding | Reranker | Input | Output | Component latency ms* |
|---|---:|---:|---:|---:|---:|---:|
| Lần1: tokenizer/encoding | 13 | 0 | 0 | 71.825 | 2.516 | 275.223,519111 |
| Lần2: MAX_PATH | 55 | 1 | 0 | 304.893 | 11.293 | 1.696.702,926599 |
| Lần3: output length | 68 | 1 | 1 | 382.559 | 13.546 | 1.797.954,997330 |
| **Tổng actual** | **136** | **2** | **1** | **759.277** | **27.355** | **3.769.881,443040** |

*Cộng controller provider + embedding client RPC + reranker elapsed, không phải wall time hoặc một phép đo GPU đồng nhất. Controller transport cộng dồn4.273.255,6022ms, không cộng chồng vào cột latency trên. Lần3 controller357.964in/13.546out; embedding97in, reranker24.498in. Mọi unknown counter lần3 bằng0; 136 controller call IDs riêng qua ba attempts. Request ID có thể lặp giữa namespaces, không dùng làm khóa dedup chi phí.

## Kiểm local và toàn vẹn

[audit.py](audit.py) kiểm actual receipts/68 admission-manifest-payload hashes và input parity, 67 raw schema validations, request68 không thực thi; diagnostic hash/link và reranker files; canonical accepted labels; snapshot170solver/165baseline files; hai parent namespaces361+425 hashes. Không gọi provider. Audit ban đầu gặp lỗi biểu diễn path separator và tên trường action trong helper; đã sửa helper chẩn đoán, không sửa runtime hoặc receipts.

[audit.json](audit.json) lưu rows/call IDs/cost/coverage; [failed_request.json](failed_request.json) giữ exact admission payload, schema/manifest, telemetry và trạng thái output không khả dụng; [citation_provenance.json](citation_provenance.json) giữ accepted decisions/refs/source records; [run_hashes.json](run_hashes.json) giữ inventory của run đã dừng. Gold không dùng trong payload/audit suy luận. Reviewer độc lập xác nhận 17 role-ref rows có membership/hash/UTF-8 spans đúng; không adjudicate ngữ nghĩa của các nhãn.

## Bước tiếp theo đề xuất

Không chạy lại nguyên survey ngay. Cần xử lý riêng nhánh generation bị cắt: trước hết lưu được raw incomplete output trong diagnostic receipt nhưng vẫn cấm dispatch; giữ payload/schema request68 làm fixture. Nếu thử model tiếp thì dùng một probe cô lập trên đúng payload đã lưu, với request/token allowance tính đủ và namespace mới, để biết output đang phình ở đâu trước khi quyết định đổi cap hay cấu trúc. Chưa thực hiện thay đổi/probe đó trong lượt audit này.

Nếu tiếp tục full native run cần thiết kế continuation từ accepted checkpoint vào namespace mới có provenance và budget kế thừa; adapter hiện chưa hỗ trợ nhập checkpoint065831 này, không thể gọi resume terminal là an toàn. Với cap gốc còn **64 controller /14 embedding /7 reranker requests**, làm survey lại khoảng53 calls sẽ dùng gần hết allowance controller trước retrieval/review. Đây là lý do cần tránh một lần restart toàn bộ nữa, không phải yêu cầu mở lại P2 reasoning gate.

Chốt được: runtime paths/provider components trên nhánh quan sát và cơ chế không thực thi truncated JSON. Chưa chốt: generation completion, 28 needs/4 candidates còn lại, semantic/gold/F1 hoặc whole-case completion. Không tạo namespace/provider command mới trong audit này.
