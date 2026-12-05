# Probe model riêng request68 — chuẩn bị 28/11/2026

Đã prepare **cache/t68p1**, ready/0admission/0provider. [AG_RUN.md](AG_RUN.md) là lệnh hiện hành cho AG; Codex không inference/deploy. Đây là một request mới để chẩn đoán output, không resume terminal cache/p3c3 và không chạy lại survey.

## Request được giữ

Literal payload bytes và rendered prompt khớp frozen request68, B047054, input6.717/cap1.024; giữ model/revision/vLLM/function pins. Schema giữ object/canonical fingerprint từ manifest. Sourcehash/UTF-8spans/refs được kiểm trên corpus thật, frozen snapshot toàn bộ file maps và tokenizer được pin; không thêm gold hoặc đổi prompt.

RawRPC schema byteorder cũ không lưu; probe không khẳng định decoder replay byte-for-byte hay model chắc sẽ sinh lại cùng output. Một call mới finishstop chỉ chứng minh call đó hoàn chỉnh, không phải truncation đã hết.

## Raw diagnostic và lifecycle

Subclass transport ngoài production ghi captured provider envelope vào raw_provider_result.json và generated text UTF-8 vào raw_text.txt+hash **trước** khi frozen base validator xử lý finish_reason. Envelope được serialize canonically, không phải rawRPCwirebytes. Length vẫn bị từ chối, không parse/dispatch; stop chỉ kiểm JSON/schema để chẩn đoán, không cập nhật prediction/citation decisions.

Exclusive lock liên process, admission tạo exclusive/durable trước submit; callID được ghi trước same-call polling, không host GPU deadline. Bất kỳ admission/result có sẵn đều chặn submit lại, kể cả pending/unknown/corrupt. MissingcallID giữ unknown/noresend. Known usage được giữ ngay khi result tới, kể cả lỗi ghi raw; partial/unsealed artifacts bị inspect từ chối rõ. Unknown không chuyển thành0. Có provider latency riêng và observed_transport_elapsed_ms riêng, không cộng chồng.

Chỉ1request reservation trong64controller còn lại của cap gốc; cap không tăng, auto-retry0. Sau reservation còn63controller; trạng thái actual_submission_attempted/actual_provider_requests tách riêng, chưa có bằng chứng submit thì không báo chắc đã gọi provider. Không embedding/reranker/corpus search/model judge mới.

## Kiểm local

Reviewer độc lập chạy **9/9 fake-provider tests PASS**,61,974s, với -I/-B/-Xutf8, script hash trước/sau `e9625eea1155c92e9efaef6e1c78730794061531ae25056e4531ea69ad35454e`.

Các ca kiểm: exactfrozenparity, length rawcaptured trước reject/no parse/no resend, stop schema control/no dispatch, unknown và lookup failure, source/tamper guard, callIDdurable trước get và pending cùng call chỉ1spawn, rawsealIO failure giữ knowncost, corrupt admission, missingcallID không poll, nested/secondprocess lock. Socket bị chặn và remote giả; không modelgeneration/nativeEngine/e2e/semantic acceptance.

Prepared namespace mới [preparation.json](preparation.json), [preflight_inspect.json](preflight_inspect.json): ready_for_first_submission=true, admitted=false, raw_captured=false, result=null, new_request_limit1. Không prepare lại namespace này.

Lệnh local test nếu cần, không gọi provider:

```powershell
.venv/Scripts/python.exe -I -B -X utf8 pipeline_v2/reviews/cm4_citation_t68_probe_20261128/test_probe.py -v
```

Không sửa shared production hoặc snapshot. Toàn bộ434file hashes của cache/p3c3 đối chiếu giữ nguyên; [verification.json](verification.json) lưu preflight/hash/acceptance. Khi AG chạy thì cộng cả usage lỗi probe vào136controller+2embedding+1reranker/759277input/27355output đã có; không gửi lại nếu call chưa rõ kết quả.
