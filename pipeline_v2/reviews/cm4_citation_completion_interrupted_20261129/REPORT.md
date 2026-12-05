# c3full bị dừng giữa search — audit chỉ đọc, 29/11/2026

**91/91 controller mới success/stop/schema/compact policy PASS; lần chạy bị ngắt giữa một action search, chưa terminal và chưa thể resume bằng runner hiện hành.** Audit local không gọi Modal, không sửa run/receipts/snapshot, không recovery hoặc mở gold. [audit.json](audit.json), [run_hashes.json](run_hashes.json), [helper_hashes.json](helper_hashes.json).

AG báo đã cancel local task310, không còn Python job, Modal Tasks=0 và containers trống. Codex chưa kiểm lại trạng thái remote; đây là thông tin từ AG. Không còn container chạy **không chứng minh** một request bị mất receipt chưa từng chạy hoặc usage bằng0.

## Checkpoint hiện tại

- Exact **870events**:507seed +91request_admitted +91request_result +91action_started +90action_result. Prefix2–507 giữ, parent/ancestor pins và copied helper artifacts khớp. Không run_stopped/final, không controller inflight/pending; có **active action seq870**, `search_corpus`, action ID `fb56d55d4da3a9e3800bd834b2ec8c697fb9bd1e78c362be6dfba88552c8ef41`, need `need-fff58640541edfc4847627c6`.
- Outer admission và launch có seal, **chưa có native_result/result**; outer vẫn admitted. Budget chưa hết: allowance child còn **1.109controller/27embedding/28rerank** theo reservations đã dùng. `safe_to_resume=false` do active/unknown work, không phải controller cap.
- Controller mới91success,395.328input/7.216output, provider845.579,066882ms/transport2.136.500,667400ms;0length/invalid mới. 91action bắt đầu,90 hoàn tất. Tổng native220controller/215action starts, một action chưa result.
- Embedding mới4completed/304knowninput +1started/reserved69input chưa receipt. Rerank mới4completed/62.813input,94.500padded,1.916.928reserved,520,114714s elapsed.
- **Sửa số liệu AG:** canonical `citation_contract.reduce` và edges cuối cho **69decisions =1cites_B/7cites_other/61unresolved**, prediction vẫn `004268.txt`. 62=1+6+55 không khớp checkpoint cuối. Fresh38conclude_candidate cộng31inherited bằng69. [decisions.json](decisions.json) giữ nguyên model claims, không phải gold.
- Source gate50screened/8searched/21approved/1superseded. Need đang bị ngắt vẫn thuộc21approved vì chưa có search action_result. Chưa có query thứ9 hoàn tất. Không coi approved hoặc unresolved là negative đã được chứng minh.

## Unknown embedding và giới hạn recovery

Embedding journal rows33–34: search_admitted +embedding_admitted, M3 request `dee22e95cb2544cf84323d88ecb2a2ae`. Ledger M3 có attempt1/phasev2_query/statusstarted, elapsed/tokens/receipt null; chưa có durable remote call ID. Reservation69 giữ nguyên. Cần phân biệt controller request đã success với tool embedding đang không biết kết quả.

Code `optimization_v2/runtime.py:request_embedding` ghi ledger.begin trước `OptModalEmbedder.encode`, nhưng encode gọi `.remote(...)` đồng bộ; chưa lưu call ID trước chờ. Kill client ở khoảng này làm mất đường poll cùng call qua artifact hiện có. Do đó không được coi đây là terminal known-length hoặc clean budget checkpoint để dùng hai cơ chế continuation cũ. Runner chặn active action đúng nguyên tắc; không xóa admission, lockfile hoặc gán action success để chạy lại.

Tiếp theo cần đối soát remote receipt/log theo request/query hash/thời điểm nếu tìm được. Nếu không khôi phục được receipt, giữ attempt unknown và reservation; muốn gửi một attempt thay thế cần protocol/authorization riêng, accounting unknown vẫn giữ và không gửi lại các công việc đã hoàn tất. Audit này chưa triển khai protocol đó.

## Chi phí cộng dồn, gồm unknown

Fresh known floor **458.445input/7.216output/3.708.949,811182ms** (controller provider +4embedding client RPC +4rerank elapsed). Không gồm usage của embedding started. Không cộng transport/tool latency chồng lên tổng component latency.

Campaign known floor sau phần đã xong: **1.551.092input/41.336output/11.060.740,613223ms**. Controller290known receipts +1cjson1unknown =291charged; embedding9known +1unknown =10charged; rerank8charged. Hai unknown khác nhau cùng giữ: cjson1controller cũ và embedding mới. Không coi total unknown bằng0; không cộng native cumulative lần hai. Đây là floor token/latency, không phải hóa đơn hoàn chỉnh.

## Kiểm lại báo cáo tốc độ

Trace dừng ở elapsed5.915,06s≈98,6phút, không có footer terminal nên không chứng minh wall time chính xác tới lúc kill. Completed stages: compile320,539s; controller_remote_wait2.133,034s; execute_action2.943,247s. Lượt action cuối chỉ có heartbeat, chưa duration hoàn tất.

| Thành phần | Client/provider timing đã ghi | Khoảng tính toán được ghi bên remote |
|---|---:|---:|
| Controller91 | transport2.136,501s | provider845,579s |
| Embedding4 | clientRPC2.343,256s | remote2,522s; GPU model/pool2,214s |
| Reranker4 | elapsed520,115s | inference7,572s |

Bốn embedding có **bốn instance_id khác nhau**, model load14,62–15,01s. Controller có5đoạn metadata startup khác nhau,136,62–155,17s; giá trị startup lặp trên nhiều response của cùng instance, không cộng91lần. Số đo ủng hộ nhận định lifecycle/chờ dịch vụ là vấn đề lớn. Phần chênh transport/provider hoặc client/remote còn có RPC, serialize, polling và host; **không thể quy chính xác toàn bộ79%/85% cho GPU queue+coldstart**, cũng không gọi provider latency controller là GPU kernel time thuần.

Thứ tự ưu tiên đề xuất: giải quyết receipt/active action trước, sau đó thử giữ container ấm có giới hạn cho cùng pipeline. Chưa cần đổi prompt, gom retrieval theo pha hoặc gộp hai model vào một L4 để hoàn tất pilot này. Các thay đổi gom pha/prefetch đổi lịch xử lý, cần kiểm riêng; cộng hai con số VRAM rời không chứng minh peak khi cohost.

Theo [Modal cold-start docs](https://modal.com/docs/guide/cold-start), scaledown_window chỉ tăng cơ hội reuse và có phí tài nguyên idle; container không nhất thiết sống hết window. min_containers đặt floor container ấm và cũng tăng idle cost; không nên diễn đạt là bảo đảm “giữ nóng tuyệt đối” trong mọi tình huống hạ tầng. Audit chưa đổi scaler/deploy và chưa hứa tăng tốc hay chọn giá trị window tối ưu.

## Điểm dừng

Chưa chạy evaluator vì active action và missing receipt/result; gold chưa mở. P2 reasoning risk đã được chấp nhận, không mở semantic repair loop. Giữ mọi run cũ; AG_RUN trước được đánh dấu không dùng để run/recover lại. Cần xử lý lifecycle/recovery cụ thể trước lượt provider tiếp theo.

Lệnh audit local đã PASS:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_citation_completion_interrupted_20261129.audit
```

Audit kiểm read-only namespace trước/sau khớp,91rawcaptures/schema/policy metadata, exact seed prefix, helpers và reducer; không phải model quality/F1 hoặc remote-idle verification.
