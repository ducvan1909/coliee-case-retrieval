# Compact JSON: chuẩn bị sửa vòng whitespace — 28/11/2026

User yêu cầu tiếp tục xử lý sau khi actual continuation thất bại. Đã kiểm raw/cost và chuẩn bị deployment config + canary một call. **Chưa deploy, chưa inference policy mới, chưa tạo cache/cjson1.** Codex không tự gọi provider; [AG_RUN.md](AG_RUN.md) giao AG deploy rồi hydrate pin thật để prepare/run canary.

## Lỗi đã quan sát được

Actual cache/c3c1 first new request69:6.717input/1.024output/finishlength. Text dài3.022bytes:463ký tự đầu đóng args nhưng thiếu rootbrace; sau đó2.559ký tự chỉ là newline/spaces tới cap. Raw capture đã giữ đủ/hash/seals. Không action mới, không redo survey/retrieval; imported checkpoint và freshdelta accounting đúng. [Actual audit](../cm4_citation_continuation_actual_20261128/REPORT.md).

Từ bằng chứng này có thể nhắm vào whitespace ngoài cấu trúc JSON. Chưa có decoder/tokenmask trace để kết luận một bug cụ thể của xgrammar, và không coi việc thêmbrace bằng tay là khôi phục hợp lệ. Reason240characters là fieldlimit riêng; không tăng max_tokens chỉ vì output đã chạm1.024.

## Thay đổi code

`pipeline_v2/deployments/modal_qwen36_27b/app.py` thêm engine config `STRUCTURED_OUTPUTS_CONFIG={"backend":"xgrammar","disable_any_whitespace":True}`. Sau LLMinit, đọc effective `llm_engine.vllm_config.structured_outputs_config`, require backendxgrammar/cờTrue; nếu không khớp thì dừng startup. Response trả effectiveconfig, installedxgrammarversion và deployment_source_sha256 để canary xác minh deployment thực sự dùng policy mới.

Giữ nguyên model/revision/vLLM0.19.1/image digest/GPU, SamplingParams temperature0, inputprompt/schema, enable_thinkingFalse và maxoutput1.024. Không đổi các phase, evidence preparation/host improvements hoặc suy luận P2. Policy này nhằm giới hạn arbitrary whitespace cấu trúc; không xóa whitespace trong source/reason strings. Không hứa mọi output tương lai luôn complete.

Đã đối chiếu đúng version, không lấy API latest để mặc định cho0.19.1:

- [vLLM0.19.1 config](https://github.com/vllm-project/vllm/blob/v0.19.1/vllm/config/structured_outputs.py): khai báo cờ và backend hỗ trợ.
- [vLLM0.19.1 xgrammar backend](https://github.com/vllm-project/vllm/blob/v0.19.1/vllm/v1/structured_output/backend_xgrammar.py): compile_json_schema dùng any_whitespace nghịch đảo cờ engine.
- [XGrammar0.1.32 grammar API](https://github.com/mlc-ai/xgrammar/blob/v0.1.32/python/xgrammar/grammar.py): any_whitespaceFalse dùng định dạng indent/separators; thông tin này giải thích cơ chế, không thay cho kiểm installedversion thật sau deploy. vLLM0.19.1 cho phép một khoảng versionxgrammar, nên không gánversion0.1.32 cho image hiện hành nếu chưa đo.

## Canary và pin mới

`probe.py` mới dùng exactliteralpayload/renderedprompt frozen của request68/69,6717input/cap1024, savedschemaobject/canonicalhash. RawRPCschema serialization/keyorder gốc không lưu; không claim byte-for-byte decoder replay. Source/hash/offset provenance giữ; không gold/modeljudge/dispatch.

Prepare bắt buộc explicit controllerfunctionID hydrate **sau deploy**. Run kiểm cùng instance.generate.hydrate().object_id trước admission. Không dùng loaderhardcodedpin cũ hoặc giả định functionID không đổi là policy đã đổi. Plan pin script/appsource, model/revision/vLLM, exactpayload/spec/schema/sourcebytes/tokenizer; kết quả phải chứa effectiveconfig/version/sourcehash khớp trước Base validation. Raw envelope/text được lưu trước cả policycheck; policy mismatch vẫn giữ knownusage và không parse/dispatch.

O_EXCL lock/admission, durablecallID trước same-call polling/nohostdeadline. Existingadmission kể cả unknown/failure/pending/corrupt đều chặn resend. Mộtrequest mới trừ trong62remaining, còn61sau reservation; retry0, embedding/reranker0. Không tự prepare tiếp fullpipeline hoặc fork terminalc3c1 trong bước này. CanaryPASS thì AG gửi report, chờ chuẩn bị namespace/pin/budget pipeline mới.

## Kiểm và giới hạn nghiệm thu

Main đã kiểm source wiring/effectiveguard/strictplanbinding/rawcaptureordering và chạy transport regression **9/9PASS**. Suite canary/fakeload **14/14PASS**,118,399s, trên finalstablecode, [execution summary](local_tests.log) (summary không phải verbatim stdout). Gồm các invariant cũ rawcapture/callID/locks/noresend/IOcost/tamper và policy missing/False/wrongsource/xgrammarversionmissing/empty, wrongpostdeployfunctionpin, whitespace-length rejection ngay cả khi policyverified, cùng actual load AST với fakeLLM effectiveTrue/False. Không cài/chạy vLLM/xgrammardecoder tại máy local (không có packages/weights), không dùng fakeRPC làm bằng chứng hiệu quả model thật.

Reviewer advanced hếtquota trước nghiệm thu lượt actual này. Implementer chạy targetedtests, Main review và kiểm cuối; **không claim independentfinalPASS**. Một suite đang chạy khi deploymentcode được cập nhật đã failbinding ở fixture, sau đó phải chạy lại finalstablecode; không sửa sealed historical files để bỏ qua guard.

Tổng actual trước canary giữ **138controller+2embedding+1reranker**, **772711input/28609output**, componentlatency3895728.025530ms. Mọi namespace lịch sử giữ hashes361+425+434+17+449files; [verification](historical_verification.json). Reportcũ giữ làm lịch sử, chỉAG_RUN được đánh dấu lệnh đã dùng không chạy lại. Deploy chưa làm và canarynamespace chưaprepare là chủ ý: chưa có postdeploypin thực để seal.
