# Chạy tiếp án 065831 từ checkpoint đã kiểm — 28/11/2026

Người dùng giao “làm đi” sau đề xuất chạy nốt một án, giữ phiên bản và bổ sung ngân sách hữu hạn cho controller/embedding/reranker. Đây là authorization mới cho việc chuẩn bị continuation và lệnh AG chạy một job; không còn giới hạn trong allowance controller cũ đã hết. Phân công giữ nguyên: Codex chuẩn bị và kiểm local; AG/người dùng chạy Modal. Không có inference/deploy/cancel từ Codex.

## Phạm vi và cách đánh giá

Giữ query `065831.txt`, citation arm hiện tại, model/revision, prompt/schema, chunk/retrieval/reranker, evidence và tối ưu host. Không thêm judge hoặc sửa semantic P2. Chỉ đổi hạ tầng continuation và ngân sách cho một lần chạy tiếp.

Parent `cache/c3c2` đã terminal `partial/budget/controller_request_cap`, không có error/inflight/pending/unknown mới. Giữ nguyên parent, snapshots và báo cáo lịch sử. Child dự kiến **`cache/c3full`**, nhập 507 events trước trailing terminal stop của parent, dùng `run_created` mới có ngân sách combined; giữ action result cuối ở seq507. Last receipt tại seq505 đã success, nên không dùng quyền vượt lỗi known-length của các profile cũ.

Giữ 129 requests/124 actions tích lũy, full survey 21.403 bytes nội dung, 4 query/39 cặp/37 candidate, 31 quyết định, prediction trung gian và mọi ref/hash/offset. Không làm lại survey hoặc retrieval đã có. Mục tiêu là cho runtime tự xử lý phần còn lại tới terminal hoặc cap mới; không ép `unresolved` thành nhãn chắc chắn để đạt complete. Nếu model chốt partial, báo partial và metric quan sát trên đầy đủ gold denominator.

Đây là **absolute pilot một án**, không phải chứng minh tốt hơn baseline hoặc đạt G5 nhiều query. Gold chỉ mở bằng chương trình offline sau terminal run, không vào manifest/settings/payload model. Báo funnel cấp case: retrieval union → pool → scored → shortlist → raw đọc → quyết định → prediction; một gold cấp case không tự xác nhận mọi mapping source occurrence.

## Cơ sở chọn allowance

Đo actual delta c3c2: 60 controller/60 actions, 3 search và 3 rerank; 26 conclude_candidate, 25 open_candidate_passages, 3 query closures, 3 context pages. Phần còn lại: 25 approved needs chưa search và 8 cặp chưa có kết luận; 26 quyết định unresolved được giữ nguyên.

Ước lượng thô từ nhịp quan sát: `25 × (60/3) + 8 × 2 + 4 = 520` controller lượt. Nhân hai cho biến thiên đọc/đối chiếu, rồi làm tròn trần **1.200**. Các need có thể khác nhau đáng kể; phép ngoại suy này không hứa số call thực tế hoặc bảo đảm hoàn tất. Helper **32 lượt mỗi loại = 25 needs + 7 dự phòng**. Không thay đổi thuật toán để tiêu đủ allowance.

| Thành phần | Allowance mới của child | Native combined (gồm checkpoint) |
|---|---:|---:|
| Controller requests / actions | 1.200 / 1.200 | 1.329 / 1.324 |
| Controller input tokens | 10.200.000 | 10.827.749 |
| Controller total tokens | 11.428.800 | 12.076.464 |
| Embedding requests / input | 32 / 262.144 | 36 / 262.483 |
| Reranker requests / reserved input | 32 / 78.643.200 | 36 / 80.748.544 |

Controller payload 8.500/output 1.024/retry 0 giữ nguyên. Controller combined input/total dùng **charged** checkpoint 627.749 input + 19.915 output. Rerank reserved input dùng cùng tỷ lệ envelope cũ `19.660.800/8 × 32`, không coi đây là input thực sẽ tính tiền hoặc strict bound theo số leads của mỗi search. Nếu reservation không fit thì dừng theo guard, không tự tăng.

Global child envelope: **1 job, 1.264 component requests, 89.105.344 reserved input, 1.228.800 output**. Các giá trị là trần admission bảo thủ, không phải dự báo token/billing. Không có bảng giá mới hoặc lời hứa tăng tốc.

## Lịch sử và giới hạn mới

Giữ campaign trước child: 199 known controller + 1 cjson1 unknown = **200 charged**, 5 embedding, 4 rerank; known cost **1.092.647 input/34.120 output/7.351.790,802041 ms**. Unknown cjson1 vẫn null, reserve max6.717 input/1.024 output, không giải phóng slot.

Allowance helper mới 32/32 là **toàn bộ** phần được phép của child; không cộng thêm 11/4 allowance cũ chưa dùng. Những slot helper cũ chưa dùng không được đồng thời cấp cho run khác. Trần campaign cập nhật tính từ observed charged floor + child allowance: **1.400 controller, 37 embedding, 36 rerank = 1.473 slots**. Cap gốc 224 vẫn là dữ kiện lịch sử; grant mới ghi tách, không sửa chứng từ cũ.

Outer result chỉ tính delta mới; cumulative/inherited native lưu riêng. Campaign sau run = floor trước child + fresh delta, không cộng cumulative checkpoint lần hai. Báo lỗi/retry/unknown và token/latency của chúng; provider latency, client RPC, transport và wall time tách rõ.

## Kiểm trước khi AG chạy

1. Kiểm exact sealed parent inventory và cumulative usage, không có work đang chờ; thiếu/mismatch dừng trước copy/admission.
2. Child snapshots/baseline giống parent, không đưa implementation hiện tại mới vào frozen solver. Copy/pin manifests/raw/rerank/diagnostics và prefix embedding journal; seed nguyên events 2–507. Fresh constructor config giữ source state và checkpoint.
3. Local boundary tests: sai terminal/detail/last receipt, unknown/pending, cap/grant sai hoặc drift phải bị chặn. Reopen giữ usage, seed và không gửi lại.
4. Disposable integration bằng constructor/native loop thật với fake RPC, network blocked: một request/action mới, fresh delta đúng, 31 decisions/full survey giữ; reopen không tăng call/events. Không dùng actual c3full để chạy fixture.
5. Code freeze rồi mới prepare actual c3full một lần, preflight 0 fresh admission/cost/helpercalls. AG kiểm profile/pins/deployment policy/Qdrant và chạy đúng một job. Không thêm canary.

## Điều kiện dừng và báo kết quả

Không sửa caps/model/prompt hoặc tự mở continuation khác sau khi chạy. `length`, schema/policy failure, unknown, error hoặc budget stop đều giữ receipt/raw và báo lại. Chờ cùng Modal call không có fixed host deadline; không kill/resend chỉ vì chờ lâu.

Sau terminal: inspect, lưu hash inventory/refs/provenance và tính metric offline. Chỉ gọi whole-case complete khi native thực sự báo complete; hết need chưa đủ nếu query/citation vẫn unresolved. Báo phần chưa giải quyết và điểm mất gold thay vì điều chỉnh thuật toán theo gold vừa xem. Kiểm một án không thay nghiệm thu nhiều query hoặc paired baseline.
