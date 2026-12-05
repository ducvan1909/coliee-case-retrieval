# Khôi phục run sau preemption từ gen377

Ngày 30/11/2026. Đây là thiết kế triển khai tiếp theo, **chưa phải code recovery đã hoàn thành hoặc quyền chạy lại remote**. Kiểm offline và kết quả thực tế nằm trong [audit cuối](audit-reviewed.json) và [REPORT.md](REPORT.md). Không thêm model judge, đổi prompt, model, chunk hoặc reranker.

## Nguồn và trạng thái phải giữ

- Run nguồn `cpu-full-20261130-02`, checkpoint 377, SHA/seal `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0`.
- Source bundle SHA `da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc`. Main đã đối chiếu 193 code hash trong bundle với checkout: không có khác biệt.
- Giữ nguyên toàn bộ 1.190 event. Seq1188 admit request `ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1`; seq1189 ghi unknown; seq1190 đóng run với `transport_unknown`.
- Call đã gửi `fc-01M8MB3VT4B96TA1X6JNY0T9SQ` đã có raw stop, 6.401 input / 151 output. Không gửi lại prompt, không sửa reason hoặc tự đổi relation.
- Giữ 16 kết quả materialize, 32 helper admissions/receipts, effect journal, manifests/raw/submissions, source DB và grants. Hai unknown lịch sử cjson1/dee22 không được xóa vì đã lấy được call300.

Đính chính theo durable receipts: legacy4 materialized có1 đã consume/3 chưa; wave mới16 có3 đã consume/13 chưa. Các số liệu 4legacy/0new trong báo cáo trước là sai. Giữ toàn bộ kết quả và provenance, không ghi đè báo cáo lịch sử.

## Vì sao resume hiện hành chưa dùng được

`resume.py` hiện hỗ trợ checkpoint smoke sạch gen20/887, bốn controller call, không có helper journal/wave mới. Nó chủ động bác source377 có final failure, last receipt unknown và helper work đã tồn tại. Không nới lỏng các kiểm tra đó để coi source377 là checkpoint887.

`CloudCacheManager` đòi boundary sạch; cache mới còn pin `cloud_runtime` của bundle cũ. Khi nâng code recovery, chỉ chấp nhận current binding sẽ làm mất khả năng dùng 16 cache đã trả tiền. Cần xác minh và cho phép đúng historical binding từ source bundle, không reseal hoặc tính lại cache.

Owner cũ vẫn giữ và successor grant hiện hành đã dùng. Cần recovery grant có lineage riêng, không pop grant cũ hoặc cấp lại allowance từ đầu.

## 1. Đối soát offline trước khi thay reducer

Đọc source DB và raw vào bộ nhớ hoặc bản sao thử nghiệm. Kiểm generation/hash/size, request/admission, effect/submission call ID, manifest, prompt/schema hash, exact token count, model/policy pins, wire aliases và source refs/hash/offsets. Dùng validator hiện hành, không dùng gold để quyết định.

Đầu ra là proof và dự kiến thay đổi counters, không ghi response thành receipt thành công trong DB nguồn, không dispatch. Host PASS chỉ chứng minh hợp lệ về giao thức và provenance; relation vẫn là suy luận của model.

## 2. Thêm sự kiện đối soát có kiểm soát

Ưu tiên một event append-only `request_reconciled` trong child mới. Event mang recovery ID từ checkpoint SHA, request ID, call ID và raw SHA; chỉ rõ receipt1189 và stop1190 được đối soát; lưu replacement receipt đầy đủ cùng proof hashes. Không bỏ hoặc sửa event1189/1190, không append một `request_result` thành công thông thường để che unknown.

Reducer chỉ nhận khi đồng thời đúng:

- Receipt hiệu lực của đúng request là unknown1189, chưa received response; không có action của request đó được bắt đầu.
- Final hiện tại đúng stop1190 do `transport_unknown`; không dùng để mở lại semantic completion, source drift hoặc budget terminal.
- Không có in-flight request, pending action hoặc active action khác; proof và recovery ID hợp lệ, không xung đột.

Trong một transaction, thay receipt hiệu lực, ghi exposure của response đúng một lần, đưa canonical action vào pending và gỡ đúng transport final. Requests/retries không tăng. Lặp cùng recovery ID phải no-op có kiểm chứng hoặc bị từ chối rõ ràng; khác raw/call/proof phải bị bác. Giữ bộ đếm lịch sử unknown tách khỏi unknown còn chưa giải quyết.

Nếu chỉ usage được xác minh nhưng action không qua schema/ref/provenance validation, có thể đối soát chi phí bằng một nhánh audit riêng; không biến receipt thành success, đặt pending action hoặc tự mở final. Không suy ra chất lượng ngữ nghĩa từ cấu trúc hợp lệ.

Phải cập nhật cả replay chuẩn lẫn incremental runtime, context/exposure/navigation, guard history và trace delta; không chỉ sửa `RunState` rồi để các projection khác bỏ qua event mới.

## 3. Giữ ngân sách và helper work đã chi

Dự kiến sau đối soát call300 hợp lệ, trước dispatch:

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Controller requests | 300 | 300 |
| Actions | 294 | 294, có một pending action |
| Reported input | 1.372.887 | 1.379.288 |
| Reported output | 33.597 | 33.748 |
| Charged input | 1.379.288 | 1.379.288 |
| Charged output | 34.621 | 33.748 |
| Controller requests còn lại | 1.029 | 1.029 |
| Controller input còn lại | 9.448.461 | 9.448.461 |
| Controller total token còn lại | 10.662.555 | 10.663.428 |

Chênh 873 output token là phần reserve không dùng của cùng call đã gửi, không phải grant mới. Sau normal dispatch action, actions tăng đúng một lên 295. Campaign known floor dự kiến là 2.301.944 input / 47.953 output; không cộng lại 75 call trước hoặc helper16.

Helper journal giữ cumulative caps **23 embedding / 24 reranker**, đã dùng16 mỗi loại, nên còn **7/8**. Không đổi caps thành7/8 rồi mang theo16 admission, cũng không reset journal rỗng để cấp lại23/24. Giữ cả input/reserved-token/logical-item caps, blocked unknown query và các receipt đã chi.

Thời gian provider generate 18.978,442229ms được cộng đúng một lần. Thời gian CPU chờ trước ngắt và lần lấy raw sau đó là các phép đo riêng; không tự ghép thành latency end-to-end hoặc billing.

## 4. Successor mang lineage và dùng cache cũ

Thêm source contract riêng cho recovery377, không thay contract887 đã kiểm. Chép exact semantic prefix và helper/cache/raw journals vào workdir mới; giữ source sealed bất biến và ghi provenance cho mọi path projection.

Đọc cache qua source bundle/plan đã xác minh để chấp nhận đúng historical cloud-runtime binding. Các effect mới vẫn pin code/runtime hiện hành. Nhận cache chỉ khi source need, query, closure, decision fingerprint và sources vẫn khớp; cache lookup chưa phải evidence đã được model đọc hoặc permit đã consume.

Recovery grant gắn đúng source377, raw call300 và một successor. Owner handover chỉ thực hiện sau khi xác nhận call CPU cũ terminal và không còn worker cạnh tranh. Không dùng helper release lỗi trước provider cho run đã có 75 call và 32 helper effects.

Một số vector stage đang lưu absolute path tới helper raw dưới `/tmp/cm4-runtime-runs/cpu-full-20261130-02/work/helper-rpc`. Giữ nguyên byte/seal của plan/vector/prepared/result; nếu cần đọc lại raw, chỉ project prefix nguồn đã attested sang helper directory của successor trong bộ nhớ rồi kiểm hash. Không dùng fallback tìm file rộng hoặc sửa sealed path. Tách archive controller effects/raw cũ khỏi journal effect mới, nhưng journal mới chỉ được mở sau khi đã đối soát effect76 có lineage rõ ràng.

Checkpoint commit phải xong trước effect mới. Sau restore/reconciliation, normal dispatcher xử lý pending action của call300 trước khi xin một request model mới. Cài cache adapter theo thứ tự cho phép action này chạy đúng một lần mà không bỏ guard boundary sạch một cách tổng quát.

## 5. Kiểm nghiệm bắt buộc

- Fixture từ actual1190 events + actual raw: request giữ300; unknown300 chuyển thành known; exposure một lần; pending action đúng; historical events/hash không đổi.
- Sai request/call/schema/prompt/ref/hash, raw length hoặc policy mismatch phải bị bác trước mutation. Raw hợp lệ nhưng khác semantic conclusion không bị host tự đổi nhãn.
- Full replay và incremental projection cùng usage, context, progress, warnings và prediction; reconciliation không tự tạo thêm citation decision trước dispatch.
- Trước deploy, so normal `RuntimeSnapshot` với reducer recovery và offline projection theo hashes/usage/prediction/coverage. Hai recovery ID khác nhau cạnh tranh cho cùng request/call phải bị bác, không chỉ kiểm lặp một ID.
- Khi action không hợp lệ nhưng provider usage hợp lệ, vẫn giữ được reported cost mà không cấp quyền dispatch hoặc mở lại terminal.
- Crash trước/sau append, checkpoint và dispatch: không gửi lại call300, không dispatch hai lần; receipt/action lineage vẫn truy được.
- Nếu crash sau `action_started` mà chưa có `action_result`, giữ unknown của action; không tự chạy lại. Muốn retry an toàn cho riêng `conclude_candidate` phải có transaction/idempotent commit được kiểm, không suy rộng sang external search.
- Mang 16 cache và 32 helper records qua successor không gọi provider; chi phí/caps giữ đúng; source bundle mismatch bị bác.
- Idempotency với recovery ID, grant/owner cạnh tranh, successor admission chưa có call ID, latest checkpoint đổi và checkpoint chưa seal.
- Cuối cùng AG deploy/run successor trên Modal bằng code đã chuẩn bị. Local test PASS không được báo thành actual recovery hoặc chất lượng COLIEE PASS.

## Phạm vi phân công

Implementer chịu trách nhiệm recovery contract/event reducer, worker/service integration và cache lineage; tester độc lập kiểm actual fixture, replay/idempotency/crash/budget. Main nghiệm thu từ artifact thật và chuẩn bị lệnh AG. Chỉ chạy song song file có ownership tách biệt; không tự gọi Modal từ Codex.
