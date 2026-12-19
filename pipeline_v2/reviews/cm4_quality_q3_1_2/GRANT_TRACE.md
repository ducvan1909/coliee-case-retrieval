# Grant producer → frozen export → advisory

Đối chiếu code base `4db58d3`, không sửa runtime. Các nguồn là admissions của cohort Q3.1.1 đã khóa, không phải trạng thái hiện tại hoặc trace sau quyết định.

## Vì sao Q3.1.1 có candidate_bounded_grants=0

`cm4_q311_history.adapter.validate_episode` chỉ nhận observed proof có tool `read_query_citation_context`; `cm4_quality_q3_1_1/export_history.py:episode_from_wire` chỉ lấy enum của tool này, rồi yêu cầu offer bao visible query case evidence. Vì vậy exporter Q3.1.1 không thể xuất grant candidate case, kể cả payload đang có quyền khác. Đây là thiếu coverage của exporter/schema offline, không phải bằng chứng Source Gate cấm đọc candidate case.

`context_manager_v2/passage_review.py:prepare` (cụm purpose/reading_options) tạo `read_passage_attribution` quanh candidate case passage và `read_query_citation_context` quanh query citation. Producer tính gaps và offer cho payload; `reading_options` giữ case và current window. `read_candidate_identity` là capability có thể có riêng. Frozen payload `available_tools.parameters...target_ref.enum` xác định handle thực sự còn offered tại admission. Chỉ có menu hoặc passage ref không chứng minh quyền.

Q3.1.2 exporter kiểm giao **tool enum × reading_options cùng payload × đúng case × source hash có visible evidence hỗ trợ**. Chỉ lấy `span_bytes` của current window, không lấy `requested_span` rộng hơn. Ví dụ request `64bdc4cfc13355d6c3d6e5560ce311730db349173b5e395732511a2952c71346`: candidate case `023284.txt`, offer `r8` của `read_passage_attribution`, current span `[114150,115350)`; requested span `[114150,117671)` không được biến thành quyền đọc toàn khoảng. Source bytes/hash kiểm riêng bằng inventory. Ví dụ là provenance của capability, không phải nhãn relevance hay citation identity.

`passage_review.py:apply` (nhánh purpose read) resolve frozen manifest handles, thêm evidence request và cập nhật cursor. Request/read permission chưa phải delivery: evidence chỉ được tính nhận sau payload receipt, và semantic readiness vẫn do gate hiện hành. Adapter mới chỉ tạo đề xuất, không gọi tool hoặc cấp quyền conclude.

## Bốn loại trạng thái

| Trạng thái | Ý nghĩa trong gói offline |
| --- | --- |
| VERIFIED | Có current bounded offer, proof tool/alias/payload, role/case/source/episode/need/cutoff khớp. Target cụ thể vẫn phải nằm hoàn toàn trong grant. |
| UNEXPORTED | Có dấu capability nhưng thiếu enum/menu/bounded source cần thiết. Không kết luận được quyền span. |
| OTHER_TYPE | Có route khác loại, như literal paragraph navigation hoặc dynamic focus; chưa chuyển thành generic byte-window grant. |
| NO_PERMISSION | Không có supported offer trong schema đã xuất cho role đó; chỉ kết luận về exported capabilities ở admission này, không phủ nhận toàn runtime. |

Các trạng thái có thể đồng thời xuất hiện cho cùng role vì một capability có byte window và capability khác vẫn thuộc OTHER_TYPE. Số hàng taxonomy không phải số request duy nhất. Unknown không phải denied; VERIFIED không đồng nghĩa model đã đọc hay có đủ evidence.

## Literal paragraph route và Source Index

`passage_review.py` cung cấp `read_case_passages` với `citation_navigation.read_parameters`, cho phép focus hoặc paragraph_number/occurrence. Nhánh apply kiểm mode hiện hành, gọi `citation_navigation.resolve` trên đúng candidate source/hash và chỉ tạo read request khi literal target duy nhất. Focus route cần backend search; không thực hiện trong Q3.1.2.

Source Index Q2.1 dùng parser `source.core`, hỗ trợ marker rộng hơn literal navigation của host. Vì thế tìm thấy paragraph trong Source Index không tự chứng minh host route trả cùng byte span. Q3.1.2 giữ route này OTHER_TYPE; không mở quyền cho toàn candidate case từ việc tool có mặt. Nếu target đã định vị nằm trong một bounded purpose offer được xác minh riêng, generic advisory có thể đề xuất các byte chưa thấy bên trong grant đó. Nếu ngoài grant, vẫn báo chưa có quyền span.

Index toàn source chỉ dùng CPU cấu trúc/hash/offsets; text để tạo tín hiệu phải đến từ visible frozen evidence. Metadata target không phải received evidence. Không suy quyền từ `hit_ref`, `open_ref`, preview, source text hoặc một lần đọc sau cutoff. Giữ query case/candidate case riêng và dừng hướng bỏ trực tiếp 12 thao tác; 60/303 vẫn hoãn.
