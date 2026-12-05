# Dùng lại pha review CM4 trên dual đã seal — 25/11/2026

Theo yêu cầu người dùng, đã bổ sung adapter ở
`pipeline_v2/experiments/cm4_review_replay/` để dùng **pha đánh giá hiện có**.
Không sửa Engine, passage review, prompt profiles hoặc semantic selector của
CM4 production, không tạo model judge/protocol mới.

Người dùng xác nhận lại cách chốt: **reranker chỉ đưa ứng viên vào review;
model đánh giá và chốt select/not_select; prediction cuối là hợp toàn bộ B
được native model conclusion chốt select, khử trùng ID**. Không lấy top K hay
điểm reranker để quyết định final. Pending không phải not_select đã chốt.

## Nguồn vào và hành vi

Đọc run `cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125`, kiểm
freeze đã đóng trước chấm gold; chỉ import dual. Giữ **58 permit, 290 cặp
need–B, 166 B duy nhất, 472 scored passage** thuộc đúng top 5 B mỗi permit.
Có 8 permit trên 10 passage (max 14); không cắt theo top 10 passage làm rơi B.

Adapter dùng nguyên native `Engine`, `query_review`, `passage_review`, các
tool đọc/identity/attribution, identity-only packet, chốt một lần
`conclude_candidate`, native selector và `live.run_loop`.

Host import source-survey closure bằng cặp ledger action/result hợp lệ, ghi
`executes_tool=False`, `request_id=None`, external snapshot provenance/hash.
Không copy request/receipt/delivery/assessment lịch sử. Host tự kích hoạt
permit kế tiếp sau query trước kết luận, xác minh canonical need và dùng
native transition để consume. Need ID thêm permit ref để hai permit trùng
canonical source không bị ép thành một query hoặc đụng runtime invariant.

Import candidate/source registration không tính là evidence đã giao. Model
nhận raw A/B qua receipt mới của reader hiện hành. Điểm/rank được giữ ở host,
không cấp vào view đánh giá. Không tự chốt select từ citation lookup.

Không khởi tạo hybrid client hoặc reranker. Forbidden backend, source menu
filter và host guard chặn survey reopening/revise/group/defer/new search.
Đọc/tìm cục bộ trong B và context/continuation của pha review cũ vẫn hợp lệ.
Lượt run thật **có controller inference**, không có survey/embedding/rerank mới.

## Lifecycle, evaluator và accounting

Plan có seal bytes; snapshot có fingerprint; runtime kiểm input freeze,
actual source hash/spans, original permit admission, dual mode, locked rerank
query, index binding, current controller/code/prompt binding. Namespace cũ
không sửa hoặc resume bằng adapter mới.

Local host import interrupted được tiếp tục chỉ khi action/provenance/hash
khớp, không nhân đôi hoặc bỏ active query. Controller unknown giữ native
admission/receipt policy; không tự resend. Native STOP/turn cap là terminal,
không phải pause. Kết quả complete đã seal được đọc lại, không chạy model lại
hoặc ghi đè result.

Native query có thể kết luận partial khi B chưa đọc/chưa chốt. `review_import`
ghi activated/concluded queries, final/selected/pending pairs, per-query state
và validated partial prediction. Không biến default not-select/pending thành
kết luận âm thật. Native result và usage controller mới tách khỏi
`historical_usage_separate` gồm survey/retrieval/rerank cũ.

Evaluator riêng chỉ phục vụ đóng/chấm output native ledger, **không đưa ra
semantic decision**: freeze sau terminal và kiểm toàn artifact trước khi score
mở gold. Chấm đủ denominator, tách gold ngoài input shortlist và gold có trong
shortlist nhưng chưa chọn. Shortlist này có 4/5 gold của case discovery đã lộ;
không dùng gold để thay nó hoặc hứa phục hồi gold ngoài shortlist.

## Kiểm local và bàn giao

Final namespace `cache/cm4-dual-review-replay-021095-final-20261125` đã prepare
local: **1.752 input token**, native candidate list 5 B/9 passage của permit
đầu; source/plan/code/frozen body/schema/count đã kiểm. [Preflight evidence](preflight.json):
0 controller requests, 0 tool calls, 0 delivered raw refs, 0 assessments;
hai actions trong ledger là host imports có nhãn provenance, không phải model.
Import toàn scope58/290/166/472 giữ nguyên.

Constructor hybrid/reranker và controller send bị cấm trong lượt prepare thật
và không bị gọi. Controller pin của plan là `fu-sCh7xIUzGXV26SRHi0gRBi`;
AG phải kiểm metadata tài khoản hiện hành trước run. Codex không lookup/deploy
remote trong đợt này. Một disposable scripted fixture riêng đã mở B bằng native
review ở 2.575 token, không inference và không semantic acceptance.

Xem `validation.json` và [lệnh AG](AG_RUN.md) cho checkpoint cuối. Các run
`cache/cm4-review-replay-impl-*` là intermediate hoặc scripted fixture, không
phải semantic acceptance hay run cho AG.

Reviewer chỉ đọc độc lập không thấy blocker. Fixtures đi qua native Engine và
native review, không thay bằng fake judge. Protocol/ref/token/hash PASS không
chứng minh model chọn đúng A→B; chất lượng, token và latency thật chỉ có sau AG.

**28/28 ca kiểm đã đạt**: 24 native passage-review regression (Main chạy lại)
và 4 integration mới: prepare đúng scope/no-delivery, import idempotent/crash
recovery, native select/not_select + next permit/evaluator, unknown không resend
+ cached result. Suite đầu có hai kỳ vọng fixture sai tên terminal state;
giữ log trong validation, sửa fixture và chỉ chạy lại hai ca bị ảnh hưởng,
cả hai PASS. Không sửa production để chiều kỳ vọng fixture. Kiểm evaluator
chỉ đọc gold giả trong tempdir, không chấm gold thật trước AG review.

Native-loop fixture xác nhận có cả kết luận select và not_select được chấp
nhận, native selected union khớp evaluator, query đầu concluded và permit kế
activated; các cặp khác vẫn pending. Unknown fixture giữ một unknown receipt,
terminal failure/transport_unknown và đọc cached result không tạo controller
hoặc gửi lại. [Validation](validation.json) ghi riêng từng evidence level.

Codex không inference/deploy/commit/push. [Kế hoạch](../../docs/plan/CM4_DUAL_REVIEW_REPLAY_20261125.md).
