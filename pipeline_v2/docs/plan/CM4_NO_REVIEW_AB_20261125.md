<a id="thử-nghiệm-cm4-bỏ-review-b--25112026"></a>

# Thử nghiệm CM4 bỏ review candidate case — 25/11/2026

## Thiết kế đã chốt

Giữ nguyên kết quả survey đầu tiên của `021095.txt` từ
`cache/cm4-survey-budget-final-20261125`, closure
`survey-closure-791c133d9bc5631e7ff12142` tại seq557/T142.
Hai đường dùng cùng 58 permit nguồn. Không chạy lại survey, không resume run cũ,
không tác động request đang pending ở phần retrieval của run đó.

Người dùng đã làm rõ điểm cuối là **điểm reranker**, thay cho đề xuất RRF ban đầu:

| Thành phần | Single | Dual |
| --- | --- | --- |
| Survey | Cùng snapshot đã đóng | Cùng snapshot đã đóng |
| Search thứ nhất | `decision.reason` model đã viết trong survey | Cùng reason đã lưu |
| Search thứ hai | Không có | `permit.query_text`: nguyên văn mệnh đề + citation đã khóa |
| Rerank query | Nguyên văn đã khóa | Cùng nguyên văn đã khóa |
| Pool | Tối đa 50 án | Hợp bằng RRF, giữ tối đa 50 án |
| Passage leads/fallback | Cơ chế hiện hành | Cơ chế hiện hành |
| Điểm một án | Max điểm reranker của passage thuộc án | Cùng quy tắc |
| Chọn mỗi permit | Tối đa 5 án khác nhau | Tối đa 5 án khác nhau |
| Review candidate case/identity | Không chạy | Không chạy |

Hợp các top 5 theo từng permit, khử trùng case ID thành prediction cho query case; không
áp trần 5 cho toàn query case. Tính max trên toàn bộ passage đã rerank trong pool,
không chỉ top 10 passage của giao diện review cũ. Giữ passage thắng cùng
hash/offset/open ref và điểm các passage để đối chiếu. Không tạo assessment
`supported`, `select` hay kết luận viện dẫn do model xác minh.

Theo yêu cầu đã làm rõ, **dùng lại reason, không gọi model viết lại**. Query thứ
nhất là nguyên trường `decision.reason`, đối chiếu `requested_args.reason` từ
reply survey đã chấp nhận. Reason là lời giải thích do model sinh, không phải
nguyên văn query case và không phải gold. Query thứ hai giữ `permit.query_text` gồm
proposition và scoped citations đã khóa, kiểm hash/offset theo raw query case.
Không tạo câu mới hoặc tự thêm context. Giữ embedding, chunk,
Qwen3-Reranker-0.6B, GPU và giới hạn retrieval hiện hành. RRF chỉ chọn pool,
không là điểm cuối. Prepare/run không tạo controller transport hoặc gửi
generation; dùng lại survey cũ nên không có lượt survey mới.

Trên snapshot thật, **58/58 reason khác query nguyên văn**, có 55 reason và
57 query nguyên văn khác nhau. Khử trùng query text giống nhau; không nhân đôi
phiếu RRF. Đây là ablation mới reason-only so với reason+verbatim, không phải
baseline CM4 source-only cũ. Các reason đôi khi chỉ giải thích vì sao cần nguồn,
có thể thiếu điều kiện hoặc lệch mệnh đề; giữ nguyên để đo, không tự sửa theo gold.
Các namespace v1/v2 giữ nguyên và không resume bằng code mới.

## Phạm vi và tiêu chí nghiệm thu local

Triển khai package thử nghiệm riêng `pipeline_v2/experiments/cm4_no_review/`;
không thay luồng CM4 production. Snapshot phải giữ nguồn, provenance, hash,
UTF-8 offsets, closure và chi phí survey. Prepare không gọi provider.

Kiểm độc lập max so với sum/average; nhiều đoạn một án không chiếm nhiều slot;
án có passage ngoài top 10 vẫn được tính; dưới 5/không có hit; tie ổn định;
dual có candidate riêng; hai đường giữ cùng câu rerank; resume dùng lại kết quả
đã ghi và không gửi lại admission chưa có receipt; source/code/snapshot drift;
failure/partial không tạo prediction hoàn tất.

Mỗi provider admission có receipt bền. Search đã hoàn tất chỉ tái sử dụng khi
diagnostic liên kết journal và hash được xác minh. Không đổi action ID để retry
một call chưa rõ trạng thái. Search/reranker admission thiếu kết quả phải
dừng rõ. Namespace riêng không sử dụng admissions của run lịch sử.

## Báo kết quả và giới hạn

Ghi số query hoàn tất/tổng số, pool, passage, top 5 mỗi permit, hợp prediction,
usage/token/request/latency và failures. Search nguyên văn dùng chung giữa hai
đường chỉ tính một lần trong chi phí vật lý; báo riêng phần reuse, chi phí
survey lịch sử và chi phí tăng thêm. Không suy thời gian hai run độc lập từ
thời gian wall clock của phép chạy có dùng chung kết quả/cache.

Đọc gold chỉ sau khi prediction đã đóng để so precision/recall/F1 trên một án;
không dùng gold để tạo query hay đổi thứ hạng. Phân biệt gold vào pool và gold
vào top 5. Một án discovery không đủ kết luận tổng quát về COLIEE.

Survey cũ có 58 permit, không phải 58 authority độc lập đã xác minh đúng.
[Audit survey](../../reviews/cm4_survey_semantic_20261125/REPORT.md) đã ghi
các lỗi scope/attribution và query bị thiếu điều kiện. Thử nghiệm này giữ
nguyên các lỗi đó để so search trên cùng đầu vào, không sửa survey.

Codex triển khai và kiểm local; người dùng hoặc AG chạy inference. Không có
authorization mới cho Codex deploy hoặc gọi inference Modal.
