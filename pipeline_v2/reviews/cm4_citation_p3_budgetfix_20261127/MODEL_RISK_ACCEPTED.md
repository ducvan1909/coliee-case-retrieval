# Chấp nhận giới hạn suy luận P2 — 27/11/2026

Người dùng xác nhận: “có thể chấp nhận lỗi suy luận của model ... chấp nhận đi”. Từ thời điểm này, lỗi attribution/identity đã ghi nhận ở P2 là giới hạn chất lượng được chấp nhận, **không còn là điều kiện chặn chạy provider P3**. Không đợi semantic PASS, không thêm vòng prompt/context/judge hoặc tự đổi model/kiến trúc.

Giữ nguyên kết quả lịch sử `P2 NOT_PASSED_CLOSED`; đây không phải relabel thành semantic PASS. Trong config chạy mới, `known_p2_limitations=true` đã có authorization của người dùng, không xin xác nhận lại mục này.

Budget/recovery code đã đạt57unit+12native-scripted scenarios và AG chạy lại độc lập. Chưa có blocker kỹ thuật được xác nhận còn mở trong phạm vi đã kiểm. Actual provider/decoder/embedding/reranker chưa kiểm là mục tiêu của lần chạy thật đầu tiên, không đòi chúng phải PASS trước khi được chạy thử.

Namespace `cm4-citation-p3-budgetfix-local-v2-20261127` được seal với1controllerrequest/job, provider executionfalse và confirmationsfalse để kiểm local; không sửa flags tại chỗ. Cần namespace cấu hình thực thi mới, với controller/embedding/reranker/global caps phù hợp thay cho fit-only config. Một query đầu cohort (`065831.txt`), hai arm, giữ baseline/model/retrieval hiện hành là phạm vi khởi đầu đã được đề xuất; không cần thêm một vòng kiểm giả lập để giải quyết lỗi suy luận đã chấp nhận.

Phân công giữ nguyên AGENTS: Codex chuẩn bị cấu hình/namespace/lệnh; người dùng hoặc AG gọi Modal. Người dùng chưa chuyển quyền inference/deploy sang Codex. Profile/function pins kiểm lại tại thời điểm AG chạy; hiện không có bằng chứng mới rằng deployment đang lỗi.

Việc còn thiếu để gửi request: cụ thể hóa và chốt giới hạn công việc/budget cho run thật, prepare namespace mới bằng code đã nghiệm thu, rồi giao AG thực thi. Không biến cohort/baseline/config hoặc P2-risk thành các vòng xin xác nhận lặp lại. Budget lớn cho20fulljobs chưa được mặc định phê duyệt chỉ từ việc chấp nhận lỗi suy luận.
