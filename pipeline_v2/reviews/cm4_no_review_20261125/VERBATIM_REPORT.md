# CM4 no-review v2: dual dùng nguyên văn — 25/11/2026

**Bản v2 bị dừng khi người dùng làm rõ ý định. Không chạy bằng code mới.**
Thiết kế hiện hành là [v3 reason + nguyên văn](REASON_DUAL_REPORT.md).

Theo chỉ đạo mới, bỏ model diễn giải query của dual. Hai đường tiếp tục dùng
58 permit từ survey đầu tiên của `021095.txt`, closure seq557/T142. Không sửa
decision, group, citation/support, raw source/hash/span hay chi phí survey cũ.

## Hành vi mới

- Single: `permit.query_text`, nguyên văn mệnh đề và scoped citation nối thêm.
- Dual: query đó cùng `decision.proposition.text`, nguyên văn mệnh đề chính
  riêng. Không thêm context hoặc tự tạo một query mới.
- Hai query giống từng ký tự chỉ dùng một branch/một phiếu RRF.
- Cả single/dual giữ query nguồn có citation để rerank; RRF chỉ chọn pool50.
- Điểm án vẫn là max passage reranker; tối đa 5 án/permit rồi hợp ID toàn A.

Trên snapshot thật, **4 permit khác query, 54 permit trùng query**. Dual chỉ có
thêm thông tin retrieval ở 4 permit đó; không có cơ sở hứa lợi ích trên cả 58.
Khử trùng query text trên toàn snapshot cho 57 source query khác nhau và 61
query khác nhau trong hợp dual; đây là số text, chưa phải usage inference.
Chưa có kết quả inference/precision/recall/F1 mới.

Prepare/run không tạo controller transport và không gửi generation. Chỉ dùng
embedding và Qwen3-Reranker-0.6B khi AG thực thi run. Survey được dùng lại;
review B/identity và model chọn án vẫn không chạy.

## Binding và artifact

Đổi version/branch policy, freeze text/hash của source/primary và kiểm cả hai
query theo embedding budget. Loại frozen rewrite request/controller ID/tokenizer
prompt khỏi plan. Nguồn/hash/span của query vẫn được xác minh canonical.
Đầu ra giữ pool, passage provenance, score, branch và accounting; generation
usage bằng 0. Admissions/cache/STOP/partial và khử trùng không đổi ý nghĩa.

Không resume bất kỳ namespace v1 nào bằng code v2. Giữ nguyên chúng, kể cả
namespace đã bind reranker đúng account. Namespace mới cho AG:
`cache/cm4-no-review-021095-verbatim-aitestvip1-20261125`, reranker
`fu-iyM7JdEhLXeZ7H2d7LqDN9` dựa trên metadata AG đã cung cấp. Local prepare
không phải xác minh remote profile/deployment.

## Nghiệm thu

Kiểm exact raw query/hash/span của 58 permit; chỉ 4 branch thêm khác source;
identical collapse không nhân RRF; cấm controller construction/generation ở
prepare/run; giữ cùng câu rerank, max passage/top5/union; resume cache không
thêm call, unknown không resend, policy/code/plan drift; evaluator trước gold.

Evidence cuối ghi trong `validation_verbatim.json`. Các kiểm provider dùng
fixture; Codex không inference/deploy. Các artifact `validation.json` và
`rebind_aitestvip1.json` là lịch sử v1, không phải nghiệm thu code mới.

[Lệnh AG hiện hành](AG_RUN.md), [thiết kế](../../docs/plan/CM4_NO_REVIEW_AB_20261125.md).
