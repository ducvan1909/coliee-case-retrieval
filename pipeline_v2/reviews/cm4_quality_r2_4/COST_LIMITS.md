# R2.4 — Chi phí và giới hạn

Mọi USD ở đây là **known historical subtotal**, không là chi phí biến thể mới hay tiết kiệm live. Join từng run × query case × search query × candidate case với [R22_PAIR_COSTS.csv](../cm4_quality_r2/R22_PAIR_COSTS.csv); giữ request IDs ở nguồn. `HISTORICAL_COST_PARTITION.csv` tách Review/open navigation của cặp B0 giữ và loại, shared navigation, cặp ngoài B0, tokens/requests/attempts/retry/repair/unknown. Không tính trùng các policy thành workload mới hoặc mượn phí cùng candidate case từ search query khác.

## Known usage và phần chưa biết

Known total lịch sử riêng từng cohort: Production **0.45168589936 USD**, E1 **0.24152402216**, partial **0.12782543160**. Shared navigation chưa gán cho cặp tương ứng **0.02128765720 /0.00911610888 /0.00521840432 USD**, luôn giữ riêng. Main và tester kiểm known Review+open giữ+loại+shared bảo toàn bằng B0; source R22 có946/406/248 rows (hai bucket cho mỗi cặp473/203/124), không cộng cohort chồng lấn để tính quality.

**Bốn retry thiếu usage vẫn UNKNOWN**:2 Production,2 E1,partial0. Chúng thuộc retained historical requests của sáu mode; không gán input/output tokens hay USD bằng0. HTTP/request errors và repair flags theo R2.2 vẫn nằm trong physical attempts cũ, không bỏ để tạo “tiết kiệm”. Phase1 không thuộc partition này; Modal USD vẫn UNKNOWN. Cặp bị loại đã tiêu tiền trong lịch sử, không trừ phí đó rồi tuyên bố đã tiết kiệm.

## Cặp ngoài B0 có chi phí mới UNKNOWN

| Policy | Production | E1 | Partial006926 |
|---|---:|---:|---:|
| a tuần tự | 0 | 0 | 0 |
| b tuần tự | 18 | 11 | 6 |
| c tuần tự | 18 | 11 | 6 |
| a foresight | 51 | 25 | 21 |
| b foresight | 60 | 30 | 22 |
| c foresight | 59 | 30 | 24 |

`RESTORED_B0` trả nguyên nhóm passage của cùng candidate case/search query, tính đủ hit cost; không là cặp ngoài B0. Có cost lịch sử của cặp này không chứng minh payload, fit hay usage counterfactual giống lịch sử.

Tổng số hit510/210/140 không ràng buộc cùng số candidate case, số cặp hoặc Review/read/identity/repair/retry requests. Không suy USD hoặc tokens từ số cặp mới. Không có unique gold hoàn chỉnh tăng thêm ở sáu mode nên không tính USD/TP tăng thêm. Navigation sau thay menu và wall latency mới đều UNKNOWN; transport sum lịch sử không phải wall time R2.4.

## Giới hạn mô phỏng

Sequential chỉ dùng current B0 + bank trước; observed506/208/139 hits, không có SQ>10. Với quota đã khóa, bank cuối dư4/2/1 hit theo cohort; a gần phục hồi B0, b/c tăng diversity mà không thêm gold. Đây chưa chứng minh phân bổ hiệu quả.

Foresight dùng hết510/210/140, cực đại14/15/14 hits/SQ; phải biết toàn bộ điểm và có các prefix vay tương lai. Cap20 là lựa chọn prototype trước chấm, **không đổi cap10 runtime**. Không dùng budget toàn query case để bypass caps, pins, receipt hoặc quyền đọc của campaign.

## Tradeoff riêng

Tradeoff thay nguyên nhóm ở query seed=B0=10 trước-delivery giả định, không recall evidence đã cấp trong sequential. Cost old giữ/loại nằm riêng trong CSV, cost cặp thay mới UNKNOWN. Không dùng tradeoff qua gate bảo toàn P1.

Production410hits/375cặp/7 trên12gold; E1165/160/3 trên6; partial98/87/3 trên7. E1 mất030760 duy nhất; partial bỏ2refs021974 nhưng union còn qua paths khác. Querycase016438 có6 swaps/lost seed refs dù tổng60hits và gold1/4 không đổi. Không có gain unique gold trong tradeoff.

## Quyền đọc và bàn giao

Mỗi group có source rank/ref/binding; source file/hash/span resolve được chỉ là kiểm nguồn host. `RESTORED_B0` không tạo receipt/delivery cho request mới; ngoài B0 permission UNKNOWN. Mọi bổ sung ghi current_request_read_authority=UNKNOWN_NOT_GRANTED. Byte sau fit, alias, verdict, TP/F1 và phí mới chưa đo.

Tất cả flow audit/replay/evaluator/fixture kể cả lỗi đọc và rerun local: **0 pipeline provider/helper requests,0 inference tokens/cost mới**. Không inference/retrieval/prefetch mới, prepare, migrate/resume, deploy hoặc R3. Không đổi production/CLI/config/pins/model/reranker/caps. Các công thức đã khóa không đạt gate hoàn chỉnh; giữ B0, dừng sau R2.4.
