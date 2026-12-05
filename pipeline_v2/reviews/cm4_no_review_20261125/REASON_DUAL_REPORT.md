# No-review v3: reason so với reason + nguyên văn

Người dùng chốt phép thử ngày 25/11/2026 sau khi đối chiếu nhu cầu thật của
model: dùng lời giải thích đã có, không gọi model tạo câu tìm kiếm mới.

| Thành phần | Single | Dual |
| --- | --- | --- |
| Query thứ nhất | Nguyên `decision.reason` đã lưu | Cùng reason |
| Query thứ hai | Không có | Nguyên `permit.query_text` đã khóa từ A và citation |
| Rerank query | Query nguyên văn A đã khóa | Cùng query nguyên văn |
| Pool | RRF tối đa 50 án | RRF hợp hai branch, tối đa 50 án |
| Điểm cuối | Max passage reranker | Cùng quy tắc |
| Chọn | Tối đa 5 án/permit rồi hợp ID | Cùng quy tắc |

Giữ rerank query chung để chỉ đổi tập ứng viên search. Không biến reason thành
nguyên văn A; reason là model-generated explanation, không phải gold hoặc
query được tối ưu. Không tự sửa nó khi thiếu điều kiện hoặc lệch scope.

## Đầu vào đã kiểm

Survey đầu tiên của `021095.txt`, closure
`survey-closure-791c133d9bc5631e7ff12142`, seq557/T142:

- 58/58 permit có reason không rỗng, giống chính xác `requested_args.reason`
  trong quyết định model đã được chấp nhận.
- 58/58 reason khác query nguồn tương ứng; 55 reason khác nhau, 57 query nguồn
  khác nhau, hợp có 112 text. Các số này là text duy nhất, không phải usage thật.
- Raw query/citation/support giữ source hash, UTF-8 offsets, provenance.
- Lịch sử survey vẫn 142 request, gồm 6 malformed, 794.926 input/27.818 output.

## Encoding và lifecycle

Version/branch policy mới tách nhánh `reason` và `source`. Plan freeze từng text,
hash, embedding budget và provenance reason từ accepted decision. Giữ nguồn
canonical; không dùng reason để sửa `proposition` hoặc closure. Không có
controller ID, frozen generation schema hoặc transport trong active experiment.
Summary giữ generation usage bằng 0, physical embedding/reranker và logical
usage riêng; run lỗi/partial/unknown vẫn giữ evidence.

Các bản v1/v2 và preflight trước giữ nguyên. **Không resume** chúng bằng v3.
Run mới `cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125` sử dụng
reranker `fu-iyM7JdEhLXeZ7H2d7LqDN9` theo metadata AG cung cấp; local prepare
không phải xác minh deployment hiện hành. AG chạy từ đầu cả 58 permit; không
dùng kết quả search/rerank namespace cũ. Survey có sẵn dùng chung, không chạy lại.

## Nghiệm thu và giới hạn

Kiểm query reason/raw đúng dữ liệu đã seal, source/reason tamper và empty reason
bị từ chối, single reason-only/dual thêm source, một RRF vote cho text trùng,
cùng query rerank, max score/top5/union, no-controller prepare/run, cache resume,
unknown không resend, plan/version drift, partial và evaluator trước gold.

Evidence local cuối ghi riêng `validation_reason_dual.json`; bằng chứng v1/v2
không thay thế nó. Codex không inference/deploy; provider tests là fixture.
Chưa có prediction/F1 hoặc quality/speedup mới. Không commit/push.

Main chạy lại trên code cuối: **25/25 package + 8/8 regression = 33/33 PASS**.
Có kiểm prepare/run cấm controller, exact saved reason/empty/tamper, v1/v2 plan
rejection, cùng rerank source và resume không thêm provider fixture calls.
Reviewer read-only độc lập không thấy blocker.

Prepare thật [preflight_reason_dual.json](preflight_reason_dual.json) đã đạt:
58 permit, cả 58 có reason/source branch khác nhau; embedding reason 40–87
token, source 47–179 token, tất cả fit. Plan/code/source/reason binding PASS,
closure và usage survey cũ giữ nguyên. Cấm `ModalQwenTransport.__init__` trong
lúc prepare thật không gây lỗi, call count 0. Namespace chỉ có ba file
`plan.json`, `plan.sha256.json`, `survey.json`, không provider admission.

[Lệnh AG đầy đủ](AG_RUN.md), [thiết kế hiện hành](../../docs/plan/CM4_NO_REVIEW_AB_20261125.md).
