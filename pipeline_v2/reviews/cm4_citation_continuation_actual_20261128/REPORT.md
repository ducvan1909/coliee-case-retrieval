# Actual continuation: tái hiện vòng khoảng trắng — 28/11/2026

**Run đã tái hiện output length và raw diagnostic đã ghi được phần bị thiếu trước đây.** First new controller request trong cache/c3c1 trả6.717input/1.024output/finishlength; không có action mới. Continuation giữ checkpoint và accounting đúng, nhưng chưa đi tiếp review. Codex audit read-only,0provider/deploy, không vá JSON hoặc sửa receipts.

## Bằng chứng raw

Request `8b1fd27f74dbd6d3def69144640492d799e8841fc0578998fca73fc85176cba5`, call `fc-01M8H1YQ4CBT63GHE4GS40SWH0`. Raw3.022UTF-8bytes/SHA256 `f1e9e2cf0fbcb514b6469f676753cca63c8fb43e1dee5a84c5a19f27036d6fc8`.

463ký tự đầu chứa actionconclude_candidate và các args, reason240ký tự. Text đóng args bằng1dấu `}`, còn thiếu1dấu `}` để đóng root object. Sau đó có **2.559ký tự chỉ gồm1.706newline và853spaces** đến khi hết1.024tokens. `json.loads` lỗi tại EOFchar3022.

Audit thử phản thực tế trên bản sao trong bộ nhớ: rstrip whitespace rồi thêm1dấu đóngroot thì JSON hợp exact schema. **Không lưu thành action được khôi phục, không đưa qua Engine/dispatch.** Điều đó chỉ định vị chỗ thiếu; không cho phép sửa hoặc thi hành output thật bị cắt.

Quan sát được là whitespace tail khi root JSON còn mở. Chưa có trace token/logits/grammar matcher để kết luận một bug cụ thể của xgrammar, hoặc bảo đảm một config mới sẽ giải quyết mọi truncation. Canonicalpayload/schema/instructions/renderedprompt hashes trùng các lượt trước; rawRPC schema byteorder cũ không lưu. Không cần suy ra model thiếu ngân sách để lập luận dài: phần tiêu thêm quan sát ở lần này là khoảng trắng cấu trúc.

## Runtime và trạng thái

Length bị Base từ chối; request_result action/raw_model_reply/schema_validationnull, received_responsefalse. Raw tồn tại riêng trong raw_requests, các4seal và text/hashlink PASS. Nativefinalfailure/safe_to_resumefalse; khôngrun/recover/resendcache/c3c1.

Fresh delta:1controllerrequest/0actions,6.717input/1.024output/provider89.102,015040ms/transport242.327,5334ms;0embedding/reranker mới, không unknown. Cumulative native69requests/64actions,5decisions/fullsurvey21.403bytes/1query9candidates/predictionpartial004268 giữ nguyên;28needs/4candidates còn lại. Imported68controller+1embed+1rank không bị cộng vào freshcost lần hai.

Cộng toàn chiến dịch: **138controller+2embedding+1reranker=141requests**, **772.711input/28.609output**, componentlatency3.895.728,025530ms (controllerprovider+embeddingRPC+rankelapsed). Còn **62controller/14embedding/7reranker** trong caps gốc.

[audit.py](audit.py) kiểm exactevents/prefix, rawseals/bytehash/shape, schema counterfactual, costdelta và lịch sử; [audit.json](audit.json), [failed_request.json](failed_request.json), [run_hashes.json](run_hashes.json) lưu bằng chứng riêng. Parent434files và probe17files giữ nguyên. Reviewer độc lập đã được giao nhưng hếtquota trước hoàn tất lượt này; Main chạy audit và kiểm trực tiếp, không claim independentfinalPASS.

## Hướng sửa đã có căn cứ

Đối chiếu **đúng vLLM0.19.1**: `StructuredOutputsConfig.disable_any_whitespace` mặc địnhFalse và hỗ trợxgrammar; backend truyền nghịch đảo cờ này vào `compile_json_schema(any_whitespace=...)`. Nguồn chính: [config v0.19.1](https://github.com/vllm-project/vllm/blob/v0.19.1/vllm/config/structured_outputs.py), [backend v0.19.1](https://github.com/vllm-project/vllm/blob/v0.19.1/vllm/v1/structured_output/backend_xgrammar.py).

Chuẩn bị bật cờ ở **engine initialization**, giữ model/revision/vLLM/image/prompt/schema/cap. Không chỉ tăng max_tokens, không thêmbraceởhost, khôngstripspaceđểchấpnhậnJSONdởdang. Bản config cầnAGdeploy và canary mộtcall córaw/policy telemetry, trước khi tạo continuation chạy pipeline lần nữa. [Compact JSON canary](../cm4_citation_compact_json_20261128/AG_RUN.md). Chưa có actualcanary của policy mới; chưa hứa fullpipeline/semantic acceptance.
