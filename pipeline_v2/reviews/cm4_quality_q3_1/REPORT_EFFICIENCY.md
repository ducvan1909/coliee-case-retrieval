# Q3.1 — kiểm tra 72 lượt nghi dư thừa

## Kết luận

Đã xác minh theo request ID **52 lượt sau positive ở 17 episodes + 20 lượt không thêm byte = 72 request duy nhất, giao nhau 0**. Phí quan sát chính xác **0,0239225926 USD**, không phải savings đã chứng minh. Toàn bộ 72 omitted counterfactuals vẫn **UNKNOWN**: không có trace model/state sau khi bỏ thao tác. Không cắt runtime hoặc cache verdict theo cặp query case–candidate case. 303 lượt cần redesign ngoài phạm vi.

## Nguồn và cách kiểm

Main đối chiếu `USAGE_ATTEMPTS.csv` (1.735 physical/1.733 logical) với 473 `REVIEW_EVIDENCE.csv` episodes, tự dựng thứ tự positive và cohort theo episode/request. Không dùng nhãn `proven_safe_removable` làm kết luận. Kiểm checksum đủ **8 files Phần A + 19 reconciliation files**, đọc 5 native SQLite bằng `mode=ro`, không có WAL/SHM, hash trước/sau giống nhau. Không sửa báo cáo/ledger/RESULT/AG artifact. [EFFICIENCY_HISTORICAL.json](EFFICIENCY_HISTORICAL.json) chứa checksum và mẫu số; [TURNS_72.csv](TURNS_72.csv) giữ nguyên request/action/need/search-query IDs và source seq để tra lại.

Mỗi turn lần theo context trước/after action, attribution comparison context, read request lifecycle, receipt, next request/model-input hash, identity/conclude refs phía sau và episode binding. First observed state effect trong CSV là trường đại diện theo thứ tự key đã sort trong diff before/after, **không phải first causal divergence của một counterfactual chưa quan sát**. Các lớp read permission/aggregation/model input của omitted trace không được bịa từ hash hoặc hit refs.

## Những gì quan sát được

| Cohort | Lượt | Context đổi ngoài revision | Read-request lifecycle đổi |
|---|---:|---:|---:|
| Sau positive | 52 | 52 | 15 |
| Không thêm byte | 20 | 20 | 17 |
| Hợp | 72 | 72 | 32 |

Không thêm byte vẫn có thể tái nạp refs đã evict, đổi target/cursor, feedback hoặc trạng thái pending/release. Sau positive vẫn có need mới, accounting và yêu cầu final từng candidate/search query; existential case aggregation không chứng minh các thao tác phía sau tương đương. Cắt đứt trace trước một khác biệt không cho phép áp lại verdict/usage lịch sử sau đó.

Hai HTTP 502 ở ngoài 72 lượt, giữ unknown usage/cost riêng trong nguồn, không ghi bằng 0. Phí cohort đã biết ở trên không chứa chúng. `provider_latency_ms`/compile time thiếu trong audit gốc không được thay bằng HTTP wait hoặc cộng thành wall liên tục. Không có inference mới trong đợt này.

Cohort 72 lượt có **322.118 input / 4.611 output tokens quan sát** và tổng **572,502 giây HTTP wait**; đây là tổng thời gian chờ từng attempt, không phải continuous wall time hoặc chi phí sẽ tiết kiệm. Không có retry 502 trong cohort; hai unknown attempts bên ngoài vẫn phải được tính khi báo toàn run.

[CROSS_NEED_EPISODES.csv](CROSS_NEED_EPISODES.csv): 125 repeated episodes đều đổi need. Với định nghĩa **episode_union_c_spans của lượt lặp so với episode đầu cùng cặp**, Main đo 106/125 khác span. Con số này không tái lập 89 trong tóm tắt cũ; không sửa số cũ để ép khớp và không coi nó là cùng phép đo pool spans của audit khác. Bất đồng định nghĩa/span count chưa giải quyết đủ để làm policy; kết luận không cache theo candidate case không phụ thuộc vào 89 hay 106. Ba TP cần episode sau giữ ở bảng risk riêng.

## Giữ/bỏ thao tác bằng fixture

`compare_traces` kiểm mười lớp: need, source, attribution, state, read_permissions, release, receipt, aggregation, next_action, model_input. Mỗi lớp dùng wrapper observed; empty value chỉ biết khi observed=true. Thiếu trace/lớp → UNKNOWN; khác biệt ở lớp quan sát được → DIFFERENT và ghi `FIRST_OBSERVED_DIFFERENCE`. Khi trace đầy đủ khớp, chỉ `SIMULATED_TRACE_EQUIVALENT` hoặc supplied equivalence, không runtime removal/reuse authorization.

[EFFICIENCY_FIXTURE_RESULTS.json](EFFICIENCY_FIXTURE_RESULTS.json): **12 paired cases**, gồm 10 direct-omission mutations từng lớp, 1 complete semantic no-op và 1 missing trace. Zero-byte state/receipt/need divergence được kiểm riêng trong test. Không phải replay model thật sau khi input đổi. [HISTORICAL_TRACE_INPUT.json](HISTORICAL_TRACE_INPUT.json) chỉ chuyển các field thực quan sát được từ 72 kept turns; CLI xuất [HISTORICAL_TRACE_RESULTS.json](HISTORICAL_TRACE_RESULTS.json), **72/72 UNKNOWN**, không invent omitted state.

Điều kiện muốn chứng minh tái dùng sau này: cùng episode/need/candidate/query/source/attribution; grants và lifecycle release/receipts/aggregation hợp lệ; trace đến model-input và following action tương đương dưới contract thật. Cần dữ liệu/adapter hoặc thiết kế được cấp quyền riêng. Không mở Q3.2 hoặc sửa contract để biến các lượt này thành removable.
