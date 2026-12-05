# Completion sửa xong; chuẩn bị án mới 053591

Đã tách hoàn tất workflow khỏi sự chắc chắn ngữ nghĩa. Candidate final unresolved/insufficient vẫn là not_select hợp lệ, giữ nhãn, semantic counters và khóa quyết định. Query chỉ được conclude khi mọi candidate final. Query lịch sử có conclusion nhưng còn pending được đưa lại vào active queue, không sửa conclusion hay ledger cũ. Artifact thật xác nhận 41 pending vẫn được xếp hàng trong12 active queries, 188 final unresolved giữ nguyên.

Engine final báo workflow_complete/unfinished counts riêng semantic_review_status. Candidate chưa xử lý, approved source chưa search hoặc survey chưa đủ vẫn chặn complete. Query trace giữ concluded_queries lịch sử, thêm workflow counters. blocked_only không coi mọi query có conclusion là hết việc. Instruction text/model/output schema3nhãn/phases không đổi; đổi gating/query queue và báo cáo workflow. Host budget guard read-once từ lượt trước giữ nguyên.

## Chọn án mới

Chọn053591.txt từ query membership của train, chỉ dùng metadata văn bản:9–17KB,15–55paragraphs,4–20reporter markers; loại các ID đã được nhắc trong Markdown reviews/docs; xếp abs(bytes−13000),ID. Có19eligible;053591 đứng đầu:13.312byte/29paragraphs/7markers, sourceSHA3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989. Exact scalar query_id search trong cache/review spec/plan/manifest JSON không thấy run cũ. Không khẳng định về remote experiments không có dữ liệu. Không dùng gold candidate IDs/counts/outcomes để chọn; chưa mở đáp án riêng053591. Chi tiết selection.json.

## Run mới độc lập

Spec/stage fresh-case không kế thừa614requests/cache/unknown/budget spent của065831. Fresh work/M3 sạch, bắt đầu0requests/actions/helpers/cache/blockedrefs. Dùng corpus7708files/index/Qdrant snapshot có sẵn. Fresh compute bindings dùng current declared code hashes trên cùng model/index/embedding/rerank parameters; legacy plan chỉ làm template cấu hình, không nhập paid results. Default legacy checker giữ strict và bác workflow code đã đổi, không reseal old cache.

Model Qwen3.6-27B-FP8/revision, embedding/chunk/reranker/index, tokenizer/instructions và bốn functionIDs vanmmm400/main giữ nguyên. Năm deployment/config hashes so với sealed5e manifest đã được reviewer kiểm byteexact, rồi pin trong fresh_case.py; không tự hash code mới để tự chấp nhận model drift.

Budget độc lập từ finite profile hiện có:1109controller requests/actions,9.804.672input/11.026.256total,8500payload/1024output;23embedding/261360input;24reranker/74842112reserved. Đây là quota mới của án user giao, không reset campaign cũ. Helper waves chạy trong worker boundary bằng CloudWaveRunner trên Modal, không Docker/on-demand local dense. Helper cost và unknown journal được cộng vào kết quả, tránh báo0helper vì RPC bypass HybridSearch.

Grant per-case và global owner chống duplicate; uncertain/failure giữ claim, không auto-resend. Delta backend đã qua cloud gate giữ nguyên. Nguồn/snapshot reuse, không reingest hoặc backup parent history. Terminal review xuất thành blob theoSHA để evaluate offline mà không tải2GB. Eval kiểm call/blob/source refs rồi mở gold; complete có final_micro, partial giữ observed metrics/null final. Gold không vào runtime bundle/payload.

## Kiểm tra

- Implementer69tests completion/replay/navigation PASS23,185s; Main chạy lại69PASS24,560s.
- Main21tests fresh spec/grants/budget/helper protocol/runner PASS3,828s.
- Actual fresh worker/Engine/tokenizer/cache/new admission/delta restore PASS13,991s, network forbidden:0oldrequests/helpers/cache, request mới retry_ofNone, restore đúng1request/0actions, không oldabort/unknown.
- Worker accounting fixture knownhelper+unknown PASS12,070s: knownfloor giữ600tokens, actual unknown làm cost null, không mất helper accounting.
- Reviewer kiểm actual41pending/188unresolved projection, projected fresh bindings không sửa oldplan, model/indexpins không đổi. Reviewer và implementer sau đó usage-limited, nên chưa có independent final acceptance toàn nhánh fresh. Main hoàn tất kiểm.

Actual tests đã bắt thiếu import write_once và field inherited_parent_state thiếu trong report; đã sửa và chạy lại đạt. Một accounting fixture có lỗi patch with statement, đã sửa/testPASS. Không có provider call/deploy/Modal RPC bởi Codex. Protocol/replay PASS không chứng minh chất lượng COLIEE.

## Bàn giao

Bundle48db6ff83182ea36c05b844b, SHA48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9,208codepins,5uploadfiles/20.329.377bytes; overlay1.013.760bytes. Plan cache/f053591/plan.json,0admission/upload/deploy/inference. Tar12GB không copy/hash lại toàn bộ khi prepare; inherited hashes được kiểm lúc cloud extract. Run cpu-fresh-053591-20261201-01/stagefresh-case.

AG_RUN.md: cập nhật riêngCPU,upload5file,submit một run thật,collectsamecall,evaluateoffline cả partial,rồi báo cáo. Không thêm livegate/smoke, không hứa tốc độ/chất lượng trước khi có kết quả. Old065831 snapshots/results/grants giữ nguyên. Không cần giải unknown dee22 để bắt đầu một án độc lập.
