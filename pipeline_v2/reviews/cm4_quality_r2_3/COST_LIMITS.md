# R2.3 — Chi phí và giới hạn suy luận

Mọi USD dưới đây là **known historical subtotal** từ request ID đã đối soát tại R2.2. Không phải cost của chạy mới, dự báo chắc chắn hoặc tiết kiệm live. Không inference/retrieval/helper mới để đo biến thể. Xem [R22 cost audit](../cm4_quality_r2/R22_REPORT.md) và [R22_PAIR_COSTS.csv](../cm4_quality_r2/R22_PAIR_COSTS.csv) để tìm request IDs, input/output tokens, retries, failures và transport từng cặp.

## Chi phí cặp giữ, loại và navigation

Cả hai biến thể mới giữ đúng seed B4a + P1 nên phần request lịch sử gắn cặp B0 được chia giống seed. Không lấy lại candidate case đã có trong B0 của cùng search query, vì vậy mọi cặp thêm thực sự không có Review request lịch sử cùng pair để gán chi phí.

| Known historical USD | Production complete | E1 paired complete | 006926 partial audit |
|---|---:|---:|---:|
| Review cặp seed giữ | 0.30327878 | 0.16970145 | 0.07945228 |
| Mở/navigation riêng cặp giữ | 0.04775489 | 0.02090890 | 0.01035901 |
| Review cặp B0 bị seed loại | 0.06677931 | 0.03613306 | 0.02823736 |
| Mở/navigation riêng cặp loại | 0.01258526 | 0.00566451 | 0.00455838 |
| Navigation chung, chưa phân bổ cho cặp | 0.02128766 | 0.00911611 | 0.00521840 |
| Tổng lịch sử đã biết | 0.45168590 | 0.24152402 | 0.12782543 |

`HISTORICAL_COST_PARTITION.csv` giữ riêng cả năm policy, gồm Review/open navigation giữ–loại, shared navigation, physical/logical requests, input/output tokens, retry/repair và unknown. Known cost giữ + loại + navigation chung được kiểm bảo toàn bằng B0 riêng từng cohort; không cộng các policy thành usage mới. Không tính request mở lần nữa vào Review. Không dùng chi phí cùng candidate case nhưng search query khác cho cặp thêm.

Bốn retry lịch sử thiếu provider usage vẫn **UNKNOWN**: 2 Production và 2 E1, đều nằm trong phần cặp seed giữ; partial không có retry thiếu usage trong scope. Không gán token/cost bằng 0. Tool repair flags trong audit R2.2 là 0; lỗi HTTP/request và retry đã được tính trong physical attempts cũ, không bị loại để tạo “tiết kiệm”. Phí Modal và phần chưa có hóa đơn vẫn UNKNOWN. Phase 1 ngoài phép phân bổ này; không thay upstream, không tái gọi embedding/reranker.

## Phần tăng thêm quan sát được và cơ hội trên E1

| Cohort | Add-one: cặp mới / gold paths mới / gold unique mới | Fill: cặp mới / gold paths mới / gold unique mới |
|---|---:|---:|
| Production | 24 / 0 / 0 | 100 / 0 / 0 |
| E1 | 7 / 0 / 0 | 44 / 1 / 0 |
| Partial 006926 | 8 / 0 / 0 | 41 / 1 / 1 |

“Cặp mới” là thêm so seed, ngoài toàn B0 của cùng search query. USD, requests và token để Review các cặp mới đều **UNKNOWN**. Thêm một hit không chứng minh một request là đủ; navigation, identity checks, supplementary reads, retry hoặc repair có thể phát sinh. Không suy số request/token/dollar từ số cặp. Không tính giới hạn hit thành ngân sách controller USD.

E1 fill có 44 cặp mới, chỉ thêm một đường của gold `030760.txt` đã tiếp cận được bằng B0; 43 cặp mới còn lại không có nhãn gold trong tập đánh giá. Đây chưa là 43 FP: verdict tương lai chưa có. Tổng cặp fill 204 vượt B0 203, unique candidate case theo query case 153 vượt B0 146 mà vẫn chỉ 4/6 gold. Add-one có 7 cặp mới nhưng không thêm gold path. Đó là chi phí cơ hội rõ trên mẫu E1, chưa có USD tăng thêm để định lượng.

Production fill có 475 cặp, hơn B0 473 và seed 375, không thêm gold path hoặc unique gold. Chỉ partial fill phục hồi `031058.txt` tại rank13 trong 41 cặp thêm; không lấy mẫu dở làm bằng chứng promote.

B4d lịch sử là đối chứng không cắt: có cặp ngoài B0 cần cost UNKNOWN ở Production107/E1 80/partial11; đồng thời loại một số cặp B0 khác. Các known cost giữ–loại của B4d ở CSV không phải tổng cost B4d counterfactual. Không sao chép estimate AG theo số cặp thành phí đo thực.

## Giới hạn cố định

- Mỗi search query giữ mọi seed hit; thêm tối đa 1 (`add_one`) hoặc tối đa `10 - len(seed.hits)` (`fill_slots`), chỉ từ pool đã chấm và một hit tốt nhất cho mỗi candidate case chưa có trong B0. Không chuyển chỗ trống giữa search queries.
- Quan sát: Production có 100 chỗ trống nhưng 27/51 search query hết chỗ; E1 có 44 nhưng 14/21 hết chỗ; partial có 41 nhưng 6/14 hết chỗ. Các con số là phân bố của mẫu này, không là cấu hình mới.
- Không có ngưỡng USD/requests mới hay override budget. Production K=10, pool=50, model/reranker/chunk/caps/pins không đổi. R2.2 custom-limit/equal-score fallback giữ nguyên và không cấp thêm hit từ fallback.
- Source file/hash/span của new hits resolve được chỉ là kiểm nguồn ở host. Quyền mở ref ngoài Top 10, receipt/delivery, byte sau final fit, alias, verdict và F1 vẫn UNKNOWN. Điểm phân kỳ là shortlist/menu và các bước Review sau đó; không giả định request/fit/cost của seed còn nguyên chỉ vì hit rows giữ nguyên.
- Bảo toàn input hits không chứng minh model nhận đủ evidence hoặc kết luận đúng. Không chiết USD/TP khi chưa có TP mới được inference xác nhận.

**Không đạt gate tăng ít nhất một unique gold hoàn chỉnh. Giữ B0, không đề xuất mở thử tiếp từ kết quả này, dừng sau R2.3.**
