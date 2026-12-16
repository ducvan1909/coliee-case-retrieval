# R2.4 — Thiết kế cố định trước khi chấm

Đầu vào là B0 và seed B4a + P1 qua API R2.2 nguyên trạng, pool passage đã chấm được bind theo run × query case × search query. Không có gold/verdict/usage, ID cụ thể, tên cohort hoặc điểm tương lai trong policy tuần tự. Budget là số hit B0 thật của từng query case, tính cả hit lặp giữa search queries. Cap **thử nghiệm** 20 hits/search query; cap runtime 10 không đổi. Không điều chỉnh công thức sau khi xem gold.

## Nhóm và tín hiệu

Candidate case có trong seed không tạo nhóm bổ sung. Mỗi candidate case B0 bị seed loại tạo nhóm `RESTORED_B0` gồm **mọi** hit B0 của case đó trong đúng search query, giá nhóm bằng số hit; không chia nhóm. Candidate case ngoài B0 tạo nhóm `NEW_CANDIDATE` là đúng hit tốt nhất trong pool, giá1; quyền đọc UNKNOWN, không gọi nhóm này là P1. Giữ mọi field/ref/span/source rank của seed; nhóm mới giữ nguyên rows và source ranks riêng. Thứ tự nhóm cơ sở là best source rank, hit ref, candidate case ID, theo R1.

Chuẩn hóa chỉ trong từng search query: z=(score-min)/(max-min); t=clip((0.985-min)/(max-min),0,1). Code scale trước để tránh overflow với score hữu hạn cực trị; không ép kiểu, bỏ score hoặc tự chữa score sai. Nếu rỗng hoặc mọi score bằng nhau, giữ fallback R2.2, không bổ sung.

- Proximity nhóm p=1/(1+abs(z_best-t)).
- Demand D=sum(p/cost) trên tối đa20 nhóm đầu theo rank.
- C=sum(w_i²), với w_i=(z_i+1e-12)/sum(z+1e-12), trên toàn pool passage của search query.
- R2.4a: W=D, nhóm theo source rank.
- R2.4b: W=D như a; nhóm ưu tiên candidate case chưa được cấp cho query case rồi source rank. Không xóa evidence seed của case đã thấy ở query khác. Quota cùng công thức a nhưng chi thực có thể khác vì nhóm nguyên tử.
- R2.4c: W=D*(1-C); nhóm ưu tiên unseen, proximity giảm dần, source rank/ref/ID. Tín hiệu concentration dùng tương đối trong query, không mặc định raw scores giữa queries đã hiệu chuẩn. Đây là heuristic chưa học/tune trên nhãn.

## Sequential

Một API step chỉ nhận query hiện tại và checkpoint prefix. Available surplus = bank_trước + B0_hits_hiện_tại - seed_hits_hiện_tại. Quota bổ sung = min(20-seed_hits, floor(available*W/(1+W))). Duyệt nhóm theo thứ tự policy; chỉ lấy nguyên nhóm vừa quota còn lại, nhóm không vừa không bị cắt và có thể bỏ qua để xét nhóm sau. Không nhìn tổng số query hay số dư/score tương lai. Dừng khi hết nhóm hoặc không nhóm nào vừa quota; bank giữ phần dư chưa dùng. Không ép tiêu hết ngân sách.

Seen lúc chọn gồm candidate case đã được cấp ở prefix và seed query hiện tại, không gồm mọi case mới xuất hiện trong retrieval pool. Checkpoint bind config/variant/run/query case, processed IDs/order/bindings, cumulative B0/spent/bank/seen và hash prefix. Cùng prefix đổi suffix phải giữ output prefix. Tổng spent không vượt tổng B0 ở **mọi prefix**; không recall hit đã cấp. Snapshot mô phỏng không là writer lock hoặc bằng chứng chống rollback ngoài checkpoint đã cung cấp, không cấp quyền resume campaign.

## Foresight

Chỉ nhận toàn bộ query trong **một run × query case** theo thứ tự gốc, reserve mọi seed trước; remaining = sum(B0_hits)-sum(seed_hits). Seen khởi tạo bằng union mọi seed (có thông tin tương lai, chỉ được dùng ở mode này). Mỗi vòng chọn SQ có nhóm vừa ngân sách và cap, ưu tiên lớn nhất W/(1+added_hit_cost_của_SQ), tie thứ tự SQ gốc; nhóm theo policy như trên. Cập nhật seen sau mỗi cấp, dừng khi hết dư hoặc không có nhóm nào vừa. Không vay chéo case/cohort. Không bảo đảm prefix budget ở mode này; chỉ toàn case. Kết quả phải gắn FORESIGHT_SIMULATED, không dùng để duyệt sequential.

## Tradeoff riêng

Chỉ đo trước-delivery trên query có seed=B0=10 hits. Bỏ **nguyên nhóm** seed có best source rank tệ nhất (tie candidate ID), thêm nguyên nhóm nonB0 có best rank tốt nhất khi giá vừa nhóm bị bỏ; tối đa1 replacement/search query. Ghi mọi ref/hit mất và nhóm thêm. Không thay checkpoint hay output sequential; không trộn vào bảo toàn P1, không đủ điều kiện qua positive gate. Báo riêng query case có mọi search query đầy (như 016438), kể cả khi tradeoff không đạt.

## Khóa và giới hạn

Adapter freeze config/input/code/selection checksum trước evaluator nối gold, verdict hoặc usage. UNKNOWN giữ mẫu số; không bù điểm hay giả lập nhóm. Baseline/comparator mismatch chặn kết luận. Các ngưỡng, cap và tie-break trên không phụ thuộc case/cohort/label và được giữ cho cả hai mode. Foresight và tradeoff không chứng minh chạy được trên kiến trúc hiện hành; xem FLOW_AUDIT.md.

Input isolation: R2.4 từ chối explicit label/verdict/usage dictionary keys kể cả metadata lồng (không so nội dung source text). Adapter chuyển record nhiễm thành UNKNOWN giữ scope/mẫu số; không strip trường kỹ thuật hợp lệ, không thay công thức. Không có leakage được xác nhận trong raw audit86, guard được thêm qua fixture trước khi chấm gold R2.4.
