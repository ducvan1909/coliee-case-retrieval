# Fresh query case 053591.txt với thay đổi hiện hành — 05/12/2026

User yêu cầu lệnh AG chạy query case cũ với thay đổi mới. Gói này chuẩn bị **một query case từ trước survey**, dùng account mới `ducvan122006/main` và full-controller Qwen3.8-27B-FP8. Đây là engineering pilot riêng; không giả paired E1 đã chạy và không tuyên bố quality upgrade/migration accepted.

## Phạm vi code/config

Fresh configured spec v2 bật `writer_source_v1` và code/prompt/terminology hiện tại. Giữ dual retrieval của source và search query model viết, attribution hợp lệ trong source query, `retrieval_query` cùng lượt model, survey priority/multi-span/sentence và luồng một chiều; pool50/top10passages giữ nguyên. Cùng corpus/index/embedding/reranker semantics; không re-embed, thay model phụ hoặc tune top-k.

`configured_operator.py` là đường AG mới cho configured account; không retarget legacy handoff vốn khóa account cũ. Dùng configured service/worker/checkpoint/restart hiện có. PREPARATION pin config/sources/controller/helper deployment sources/G1 acceptance/corpus bundle và base archive SHA; local spec không cấp quyền provider. AG deploy CPU bằng frozen deployment snapshot, lưu subprocess log và lookup actual method; sau đó bind launch write-once. Không sửa G1/oldrun seal hay function IDs mặc định trong `current.json`.

## Deployment và dữ liệu

CPU phải deploy lại vì code/context/prompt mới chưa nằm trong CPU đã bootstrap. Controller GPU recipe không đổi và có G1 runtime attestation; embedding/reranker sources phải trùng observed pins, actual IDs phải trùng trước submit. Helper source provenance là local frozen source + AG deploy report, không gọi đó là remote source hash attestation. CPU receipt dựa vào deploy subprocess thành công với source pins và actual method lookup, cũng không giả remote hash API.

Account mới chưa có chứng cứ corpus/archive upload. Upload trực tiếp exact base archive12,428,840,960bytes dưới bundle mới cùng overlay/base manifest/manifest và launch. Không pointer sang volume account cũ và không copy12GB tại local. Local chuẩn bị SHA toàn archive; AG kiểm lại local bytes rồi kiểm remote bytes trước reuse/upload, forcefalse, không overwrite. Full cloud extraction kiểm từng file theo base/overlay manifests trước provider. Qdrant restore/ingest vectors đã có không phải embedding mới; chờ index có thể lâu.

## Không gửi trùng và giữ chi phí

Một run ID mới, không nhập historical survey/decisions/cache paid state/grants. Max1109controller/46embedding/24reranker lấy nguyên current policy. Mọi phase dùng cùng durable budgets; max controller9,426,500input/1,135,616output tokens là trần, không phải bill estimate. Max CPU submission1.

Local admission ghi trước atomic remote operator fence. Chỉ invocation có atomic put trả True được spawn; journal clone hoặc existing fence không thể gửi lần nữa. Saved call ID chỉ collect đúng call, source drift không retarget collection; admission thiếu call ID chặn resend. Configured service còn có remote run/config grant + global CPU owner và authenticated same-input restart giữ checkpoint/cost qua preemption. Không reset owner/grant khi app idle.

Returned CPU raw được lưu trước semantic shape validation; direct native result không bị nhầm thành wrapper legacy. Collector kiểm query case ID, status, prediction shape, saved call/plan/receipt binding; export review bằng hash/size bound blob. Partial/failure/unknown giữ raw/receipts/checkpoint; không tự submit lại. Tiền/allocated idle/billing unknown phải báo unknown, gồm cả run lỗi.

## Kiểm local và lệnh

Main đã kiểm actual worker prepare trên final manifest: Qwen3.8 input5462tokens, configured v2 và `writer_source_v1` đúng, provider lookup bị chặn;0controller/embedding/reranker calls. Kiểm229source pins và manifest có46,511files; số file là inventory, không phải tuyên bố rehash toàn bộ corpus/index local. Hash dữ liệu kế thừa base; cloud extraction phải kiểm đủ trước provider. Base archive đã được hash toàn bộ local.

Tổng kiểm cuối trên code đã chốt: **70tests PASS** (FINAL_TESTS.txt), gồm operator mới, configured/shared context/token fit, deployment và authenticated worker restart. Tester độc lập chạy bộ51tests PASS; 15tests thuộc operator mới. Main kiểm scope/manifest/old-state exclusion/no-gold, actual worker0provider và dry-run. Không có failure/skip trong bộ kiểm cuối; không gọi fakes là provider evidence.

Chuẩn bị local ban đầu được giữ ở `draft-before-raw-result-check/PREPARATION.json`: chưa seal READY và chưa AG execute. Trong lúc chuẩn bị đã bổ sung kiểm saved result phải bằng returned raw/receipt. PREPARATION hiện hành revision2 pin helper local cuối và pin draft cũ; runtime bundle/manifest/data/tokenizer không thay đổi, không chạy lại/archive thêm hoặc làm sai báo cáo lịch sử. Một lần chuẩn bị inventory được dừng local trước khi tạo bundle do chưa có progress output; lần sau có trace đã hoàn thành. Không có provider/deploy/request trả phí ở cả hai lần.

Xem VALIDATION/READY và actual worker proof trước chạy. Local dry-run không RPC/provider/deploy; tests dùng fakes và actual worker preflight chặn lookup provider. Không gọi chúng là fresh model trajectory hoặc semantic quality PASS. Gói này không chạy inference/deploy trong Codex. Collection giữ khả năng đọc sau source drift, nhưng vẫn cần giữ local bundle/preparation/base archive đã pin; không xóa các artifact này khi CPU đang chạy.

Lệnh thật cho AG: [AG_RUN.md](AG_RUN.md). Sau run thu result/review/prediction/coverage/loss boundaries/cost; gold chỉ đánh giá offline. Một query case discovery không thay được paired E1 hoặc full benchmark adoption criteria.
