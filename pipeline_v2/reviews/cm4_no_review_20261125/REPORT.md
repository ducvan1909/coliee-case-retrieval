# CM4 single/dual không review B — 25/11/2026

**Đã thay thiết kế:** bản hiện hành dùng `reason` đã có trong survey so với
`reason` + nguyên văn A, xem [no-review v3](REASON_DUAL_REPORT.md) và
[lệnh AG](AG_RUN.md). Không gọi model viết query mới. V1 bên dưới và
[v2 hai query nguyên văn](VERBATIM_REPORT.md) là lịch sử, không dùng để run v3.

## Đính chính binding tài khoản Modal — 25/11/2026

AG kiểm metadata trên `aitestvip1`, chưa inference: reranker hiện hành là
`fu-iyM7JdEhLXeZ7H2d7LqDN9`, trong khi namespace `*-final-20261125` dùng
`fu-S8RKhdaJennebaBP7lTrH2` từ tài khoản cũ. `load_prepared` PASS chỉ xác minh
local, không chứng minh deployment/profile đúng. Chạy namespace cũ có thể tốn
embedding trước khi reranker từ chối. Hướng dẫn lấy ID từ plan lịch sử đã sửa
thành hydrate metadata trên profile hiện hành.

Codex đã prepare **namespace mới**
`cache/cm4-no-review-021095-aitestvip1-20261125` với ID AG cung cấp.
`load_prepared` PASS, 58 permit, `survey.json` giống từng byte với namespace cũ,
hash cả ba file namespace cũ không đổi, **0 provider calls**. Không sửa code
hoặc seal cũ. [Evidence rebind](rebind_aitestvip1.json) tách khỏi validation
lịch sử. Codex không hydrate lại remote trong đợt này; function ID dựa trên
metadata AG đã xác minh và người dùng cung cấp. AG chạy `--max-queries 1`, khi
cả single/dual thành công mới chạy hết cùng namespace theo [hướng dẫn](AG_RUN.md).

Theo lựa chọn người dùng, dùng điểm **reranker** làm điểm cuối thay RRF;
giữ survey đầu tiên của `021095.txt`, dual thêm câu diễn giải từ cùng nguồn A.
Triển khai package mới `pipeline_v2/experiments/cm4_no_review/`, không sửa
luồng engine/live của CM4 hiện hành.

## Hành vi

Single tìm bằng query nguyên văn đã khóa. Dual tìm bằng query đó và câu diễn
giải do controller hiện hành tạo; RRF chỉ chọn pool tối đa 50 án. Cả hai dùng
cùng query nguyên văn để chấm Qwen3-Reranker-0.6B. Lấy max điểm passage cho
mỗi án từ **toàn bộ** passage đã chấm, chọn tối đa 5 án khác nhau mỗi permit.
Prediction của A là hợp các tập này, không bị giới hạn 5 án toàn cục.

Không có candidate survey/review B, đọc identity, assessment supported hay
model select. Đây là prediction xếp hạng retrieval. `selected` giữ điểm,
passage thắng/hash/span/open ref; `scored_passages` giữ toàn bộ evidence và
origin. Hai đường giữ model/chunk/reranker/fallback; chỉ thêm nhánh search
diễn giải. Namespace mới không đọc admissions của retrieval lịch sử.

## Đầu vào thật đã xác minh

- Run survey: `cache/cm4-survey-budget-final-20261125`.
- Closure đầu tiên: `survey-closure-791c133d9bc5631e7ff12142`, seq557/T142.
- 58 permit; hash nguồn `a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf`.
- Giữ 142 request/reply, gồm 6 malformed; 794.926 input/27.818 output token;
  provider latency ~3.498,504 giây và transport ~3.900,057 giây.

Snapshot được trích bằng SQLite read-only đến đúng closure đầu tiên; không
resume, kill, resend hoặc sửa run lịch sử. Các lỗi scope/attribution của
[survey đã audit](../cm4_survey_semantic_20261125/REPORT.md) giữ nguyên.

## Kiểm local

Lệnh kiểm thích hợp cho package cô lập:

```powershell
.venv/Scripts/python.exe -m unittest discover -s pipeline_v2/experiments/cm4_no_review/tests -p 'test_*.py' -v
.venv/Scripts/python.exe -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_dual_search -v
```

Suite mới kiểm max/tie/empty/top10 trap, duplicate passage, dual-only candidate,
rerank query giống nhau, snapshot thật, durable cache/unknown/truncated rewrite,
và freeze trước gold. Các kiểm provider dùng fixture, không phải inference thật.
Chi tiết nghiệm thu cuối và prepare được ghi trong `validation.json`.

Main chạy lại trên code cuối: **22/22 test package + 8/8 regression DualSearch
= 30/30 PASS**. Hai test orchestration dùng provider giả kiểm single/dual,
top 5 riêng từng permit, hợp vượt 5, partial rồi resume và resume hoàn tất
không phát sinh thêm retrieval/rerank/rewrite. Reviewer read-only độc lập
không thấy blocker. Evaluator chỉ dùng gold fixture tạm trong kiểm local;
chưa đọc gold thật để chấm một prediction mới.

Prepare trung gian `cache/cm4-no-review-021095-preflight-20261125` đã thành
công với 58 permit/0 provider calls, sau đó code binding đổi do bổ sung
accounting và integrity. `load_prepared` đã từ chối namespace này đúng như
thiết kế. Giữ artifact trung gian, dùng namespace final ghi trong validation.

Prepare cuối `cache/cm4-no-review-021095-final-20261125` đã đạt: cùng closure
seq557/58 permit, plan seal/code/source verified, toàn bộ frozen rewrite input
112–249 token. Chỉ có `plan.json`, `plan.sha256.json`, `survey.json`, không có
provider admission. Đây là kiểm local, không phải query rewrite/inference thật.

## Resume, accounting và giới hạn

Plan bytes có seal riêng; snapshot/code/source/tokenizer/prompt/frozen schema
drift bị chặn. Mọi branch/rewrite/query có admission và result hash. Cache
thành công dùng lại; admission không có result dùng được dừng để kiểm call gốc,
không tự retry bằng ID mới. Rewrite lưu call ID khi spawn và receipt trước khi
parse; `length`/malformed không trở thành query. STOP/max-queries/lỗi giữ kết
quả partial và không tạo prediction hoàn tất.

`summary.json` và các `attempts/*/outcome.json` giữ chi phí cả lỗi/reuse và
unknown; logical usage mỗi mode tách khỏi usage vật lý dùng chung. Survey
lịch sử tách khỏi incremental usage. Wall clock của paired run có reuse không
đại diện cho hai run độc lập. Hard crash sau admission mà chưa có result vẫn
cần kiểm call gốc; runner cố ý không tự phục hồi một call chưa rõ trạng thái.

[Lệnh AG và đánh giá offline](AG_RUN.md) có prepare/run và freeze/score.
Evaluator chỉ mở gold sau khi freeze completed prediction và xác minh artifact;
không dùng nhãn để viết query. Per-permit recall đối chiếu gold toàn A chỉ là
diagnostic, không phải nhãn riêng của permit.

Codex chưa inference/deploy, không có prediction hoặc P/R/F1 mới, không có
bằng chứng tiết kiệm token/latency hay chất lượng tốt hơn. Chưa commit/push.
