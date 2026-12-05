# P3: tiếp tục checkpoint đã nhận — 28/11/2026

Authorization: người dùng đồng ý triển khai runtime raw diagnostic và namespace tiếp tục sau probe, bằng lệnh “làm đi”. Codex viết code/kiểm local/prepare; AG hoặc người dùng gọi inference/deploy theo phân công hiện hành. Không mở lại vòng sửa P2, không đổi model/prompt/chunk/reranker hay các phase.

## Mục tiêu và ranh giới

Tiếp tục query065831/citation_native_v2 từ survey đầy đủ, một retrieval query có9candidates và5accepted decisions. Không làm lại survey/retrieval đã thành công, không import diagnostic action của t68p1. Không resume/mutate terminal cache/p3c3; tạo namespace ngắn mới cache/c3c1.

Checkpoint chỉ đủ điều kiện khi parent có đúng terminal failure từ confirmed finishlength/request68, known usage, không in-flight/pending/active action hoặc helper provider chưa có result. Pin inventory434files của parent, probe receipt đã dùng1request và embedding ledger liên kết nằm ngoài parent directory. Source/hash/UTF-8offsets/current snapshot dependencies được giữ.

## Fork có provenance

Tạo child bằng Engine constructor thật, identity/config/run_binding mới. Child run_created mới phải có initial_result/full_query giống parent. Import nguyên parent events2..receipt68 trong một transaction; giữ failed receipt/cost/rawnull/actionnull. Chỉ không import terminal run_stopped vào child. Giữ parent original bytes và lưu proof về terminal bị bỏ, parentprefix hash, childrun_created hash và marker sealed. Không tạo nhãn mới từ việc không có output.

Copy manifests/evidence, completed embedding journal/ledger links, reranker result+reservation và retrieval diagnostic; không copy locks/process logs hoặc tạo mới provider work đã trả kết quả. RuntimeSnapshot được invalidate rồi replay từ ledger sau seed. Restart phải verify exact prefix kể cả child đã có thêm request, không seed hai lần. Partial seed không được tự chạy; missing completion marker sau commit chỉ được hoàn tất khi toàn prefix khớp.

Nếu marker body đã tồn tại nhưng seal thiếu/sai thì dừng để kiểm tra, không tự sửa marker hoặc cho chạy tiếp. Kiểm crash recovery ở đây chỉ đảm bảo transaction rollback và trường hợp marker chưa được tạo sau full commit; không hứa tự khôi phục mọi lỗi filesystem.

Engine hiện cấm prepare sau lastreceipt error. Bổ sung duy nhất một opt-in authorization seam ở guard này, defaultNone giữ hành vi cũ. Callback external chỉ cho receipt68 đã xác minh trong seeded child, không final/unknown/inflight/pending/active, prefix và marker đúng; hết hiệu lực khi child có request mới. Không monkeypatch require, không giả receipt thành success, không dùng cờ semantic repair/batch recovery và không tự retry các lỗi tương lai. New child treatment engine.py được đổi cho seam hạ tầng này; parent frozen files và baseline giữ nguyên.

## Budget và accounting

| Phạm vi | Controller | Embedding | Reranker |
|---|---|---|---|
| Cũ đã import vào child |68requests/64actions/357964input/13546output|1request/97input|1request/557056reservedinput|
| Cho phép mới |63requests/63actions/535500input/64512output|14requests/114688input|7requests/19103744reservedinput|
| Guard native tổng |131requests/127actions/893464input/971522total|15requests/114785input|8requests/19660800reservedinput|

Payload8500/output1024/retry0 giữ nguyên. Outer reservation chỉ phần mới:84requests/19753932input/64512output, một job. Cộng actual history sau probe (137controller+2embedding+1reranker,765994input/27585output) và upper bounds mới không vượt trần gốc224requests/21491872input/204800output.

Native guard tính cả importedusage để không reset budget. Worker trả rõ inherited/cumulative/delta; outer cost và known-cost floor chỉ dùng phần mới. Component event lists cũng tách imported prefix/new suffix; không báo provider attempts cũ thành request mới. Unknown mới giữnull và known floor riêng, không trừ unknown thành0.

## Raw diagnostic runtime

Wrapper transport ngoài frozen solver ghi attempt trước RPC, callID trước same-call polling; giữ nguyên wait không host deadline. Ghi provider envelope/text và hashes trước Base validation. Truncated output không parse/dispatch. Lỗi ghi raw raise typed TransportError chứa knownusage để real live.run_loop không mất token/provider latency. Partial/unsealed files không coi là capture hoàn chỉnh. Existing attempt hoặc unknown không tự submit lại.

## Kiểm đạt trước AG

- Preflight thực trên copied actual checkpoint: fullsurvey21403bytes,5accepted decisions/prediction004268,1query9candidates/28needs còn lại, activecandidate047054.0newcontroller/embedding/rerank và first prepared phase candidate_review thay vì survey.
- Scripted local integration với constructor/dispatch thật: nhận và execute action hợp current schema, restart tại safe boundary không lặp action/seed/retrieval; không dùng Engine.__new__ fixture thiếu bootstrap.
- Budget boundaries:0newcost lúc prepare, đúngdelta sau một accepted/length/unknown reply; shared reservation/recovery không đếm hai lần. Ref/source/offsets giữ, chưa semantic/gold/F1 acceptance.
- Deny parent unknown/pending/actionerror/nonlength/forktamper/partialmarker; stale/wrongfailedreceipt không được authorize. Default Engine guard vẫn chặn error.
- Full source inventories parent/probe/historical và baseline giữ; chỉ child engine infrastructure seam thay đổi so parent treatment. Raw paths nằm dưới classicWindows limits, giữ SHA đầy đủ.

Khi hết cap báo partial, không hứa hoàn tất cả án. Nếu gặp truncation lần nữa thì ghi raw, dừng và báo receipts; không auto tăng cap hoặc tạo thêm run.
