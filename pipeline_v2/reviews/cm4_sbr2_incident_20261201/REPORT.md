# Đánh giá sự cố B continuation và kết quả survey

Ngày lập: 02/12/2026, Asia/Saigon. Sự cố xảy ra 01/12/2026.

## Cập nhật: đã xác định nguyên nhân bằng metadata Modal

Trong lượt người dùng yêu cầu xác định nguyên nhân, Main đã đọc trực tiếp metadata hai task, saved call graph và container logs, không tạo model call hoặc sửa cloud. [Metadata gốc](worker-cause-metadata.json), [log worker đầu](worker-first-last200.log), [log worker thay thế](worker-replacement-last60.log), [script chỉ đọc](inspect_worker_cause.py).

**Worker đầu bị preemption**, được chính `TaskGetInfo.result.exception` xác nhận: `Container terminated due to preemption.` Không còn chỉ là suy đoán từ việc xuất hiện worker mới.

| Thời điểm 01/12/2026, +07:00 | Chứng cứ trực tiếp |
|---|---|
| 21:05:36 | Worker đầu ghi `original_error=KeyboardInterrupt`, đồng thời `failure_checkpoint_error=ValueError`. Chưa có traceback giải thích ValueError này |
| 21:05:38,861410 | Task đầu kết thúc, `GENERIC_STATUS_TERMINATED`; exception ghi rõ preemption và sẽ restart cùng input |
| 21:05:40,941129 | Task thay thế bắt đầu, cùng app `ap-GOTFEdmjO3lf6odaarQL3D` |
| 21:05:43 | Traceback worker thay thế tại service dòng125: target có state → `RuntimeError: Resume state exists; collect saved call` |

Phân biệt trạng thái container và input: container thay thế có TaskInfo status SUCCESS/exitcode0 không có nghĩa invocation thành công; traceback và saved call graph mới là bằng chứng lỗi Function input. Cơ chế kích hoạt gián đoạn đã xác định là preemption; lý do nội bộ khiến Modal chọn preempt host này không nằm trong metadata thu được. Lỗi lưu checkpoint cuối mới biết loại `ValueError`, không suy thành checkpoint đã seal bị hỏng.

Call graph đọc lần này có root input FAILURE, không có descendants được trả về. Không dùng việc thiếu descendants làm chứng cứ rằng effect82 chưa được gửi; kết luận về effect82 vẫn chưa thay đổi.

Hướng sửa phải nhắm đúng nhánh restart cùng input. Không cần coi đây là bằng chứng tăng RAM hoặc tăng timeout sẽ sửa được lỗi. **Chưa triển khai thay đổi runtime hay cứu gen412 trong lượt xác định nguyên nhân.** Chỉ đọc lifecycle/call graph; chưa full-chain restore gen412 hoặc resolve effect82.

## Kết luận

Survey B có cải thiện đo được theo số liệu AG xuất: 38 → 29 requests, input 212.400 → 186.213 token, assessed 12.790/12.790 byte thay vì thiếu 124 byte. Chưa có kết quả toàn pipeline: Modal preempted worker đầu, input chạy lại trên worker khác rồi gặp guard trước retrieval/selection hoàn tất. Không tính phần chưa chạy thành tiết kiệm và chưa có P/R/F1 của B.

Có thiếu sót trong service continuation do Codex chuẩn bị: bảo vệ chống chạy trùng đã được triển khai, nhưng chưa có nhánh phục hồi từ checkpoint của chính continuation khi hạ tầng chạy lại cùng input. Cần bổ sung nhánh này, không bỏ guard và submit lại.

## Nguồn và mức xác minh

| Nguồn | Main đã kiểm gì | Giới hạn |
|---|---|---|
| Báo cáo AG `C:/Users/ducva/.gemini/antigravity/brain/63910777-413a-494d-aace-9c87f4b3e4dd/cm4_survey_b_resume_report.md` | Đọc toàn báo cáo, đối chiếu phép tính và logic với code | Các generations/receipts mới trên cloud chưa được Main restore độc lập |
| `cache/sbr2/submission.json`, `collect-failure-001.json`, plan và upload receipts | Saved call, bundle/run ID, lỗi RuntimeError, 107 pending polls, resend_authorized=false; năm upload receipts khớp plan | Không chứng minh nguyên nhân worker đầu mất |
| `survey_b_resume_service.py`, `effects.py`, raw capture và runtime/worker | Guard target tồn tại, one-shot grant, thứ tự persist attempt → spawn → persist submission, nhánh seed request13 | Code review không thay thế xác minh actual gen412 |
| Review độc lập `tester_advanced` | Cùng xác định thiếu same-input restore, khoảng unknown sau spawn và yêu cầu mang helper/cache/quota | Read-only, không RPC hoặc actual gen412 replay |
| Main đọc TaskGetInfo + call graph + logs ngày02/12 | Xác nhận trực tiếp preemption, thời điểm kết thúc/bắt đầu hai task và traceback guard | Chưa kiểm nguyên nhân ValueError lúc lưu checkpoint cuối; chưa full-chain restore hoặc reconcile effect82 |
| Modal Docs, truy cập 01/12/2026 | Container crash/preemption có thể dẫn tới chạy lại cùng input | Chỉ giải thích cơ chế có thể xảy ra, không xác định nguyên nhân riêng của worker này |

Lần Main xin chạy sampler Modal read-only trước đó không được thực thi vì automatic approval review hết usage. Ở lượt xác định nguyên nhân sau đó, các lệnh đọc logs/metadata qua cùng cơ chế review đã thực thi được; không bypass. Phần lifecycle nay đã xác minh trực tiếp, nhưng **số liệu survey/retrieval B trong bảng sau vẫn do AG báo**, chưa Main full-chain verified.

## So sánh với pipeline cũ

| Chỉ số | A cũ | B continuation, theo AG | Đánh giá |
|---|---:|---:|---|
| Survey controller requests | 38 | 29 = 13 prefix + 16 mới | Giảm 23,68%; giữ cả chi phí prefix đã trả |
| Survey input token | 212.400 | 186.213 | Giảm 12,33% |
| Survey output token | 5.517 | 4.665 | Giảm 15,44% |
| Tổng survey token | 217.917 | 190.878 | Giảm 12,41% |
| Survey malformed replies | 2 | 0 | Tín hiệu tốt trên một án |
| Assessed source domain | 12.666/12.790 byte | 12.790/12.790 byte | Phủ hết domain được host theo dõi; không chứng minh hiểu đúng/phát hiện đủ issue |
| Survey provider latency | 765.492,377 ms | 551.457,713 ms | Giảm 27,96% |
| Survey transport latency | 1.012.706,941 ms | 1.401.109,948 ms | Tăng 38,35%; không suy ra toàn bộ là GPU idle hoặc một nguyên nhân riêng |
| Needs được duyệt | 15 | 18 | Tăng 20%; có thể tăng recall hoặc tăng nhu cầu dư, cần xem nội dung/kết quả B |
| Helper calls | 15 embedding + 15 reranker | 18 + 18 | B đã phát sinh nhiều helper hơn |
| Helper input token | 305.723 | 363.285 | Tăng 18,83%, thêm 57.562 token; lớn hơn 26.187 input token tiết kiệm ở survey |
| Survey + helper input được báo cáo | 518.123 | 549.498 | Tăng 6,06%; token của nhiều model/tokenizer, không phải tỷ lệ tăng USD |
| Toàn bộ retrieval/selection | A đã terminal partial | B chưa xong, còn effect unknown | Chưa so sánh chất lượng hay tổng chi phí hợp lệ |

B thay đồng thời thứ tự ưu tiên cơ học, multi-span và sentence boundaries. BM25 đang **observe**, chưa quyết định thứ tự. Không thể quy mức giảm này riêng cho scorer, BM25 hay một thay đổi đơn lẻ. B là continuation có sửa lỗi host, không phải một fresh replicate độc lập.

AG báo ba lỗi ranh giới cụ thể ở `[17]`, `[21]`, `[25]` đã được sửa trong B và 124 byte cuối đã được screened. Đây là bằng chứng theo từng trường hợp, không phải cam kết bộ tách câu không còn lỗi trên mọi án. Hai cụm `(Emphasis added.)` vẫn thành gate riêng; cần kiểm chúng có được giữ cùng attribution/quote khi đánh giá, không vội gộp bằng suy luận ngữ nghĩa ở host.

## Điều cần sửa trong diễn giải báo cáo AG

1. **18 query SHA khác nhau** chỉ chứng minh không trùng byte của query. Chưa chứng minh không có hai query khác chữ nhưng cùng nhu cầu pháp lý.
2. Bảng actions ghi 28 `conclude_candidate`, còn văn xuôi ghi “3 candidate conclusions”. Hai số không nhất quán. Số 3 thuộc `search_corpus` trong bảng; không dùng nó như số candidate đã kết luận. Số final pairs/citation edges phải lấy lại từ projection query review, vì số action cũng không mặc nhiên bằng số cặp distinct đã final.
3. “100% coverage” là assessed source domain, chưa phải semantic recall. Thay đổi 6 quyết định trong 33 gate chung chưa có gold adjudication: thêm 5 needs và loại 1 không tự động là sửa đúng cả 6.
4. Ban đầu `RuntimeError` và hai task IDs chưa đủ kết luận preemption. Nay metadata kết thúc task xác nhận preemption; xem cập nhật đầu báo cáo. Không tiếp tục dùng “chưa rõ nguyên nhân worker mất” như trạng thái hiện hành.

## Sự cố worker: thiếu nhánh phục hồi, không phải hết thời gian chờ host

Saved call: `fc-01M8RVNCG3F04MPMPTXSYF0KNJ`; input theo AG: `in-01M8RVNCH9DKDW3WZS19YEMYF8`. Target: `cpu-survey-053591-B-resume-20261201-01`; bundle `982e108606aa4f65c34ffdb7`.

Theo AG, worker đầu đã đến gen412, seq379, rồi input chạy trên worker khác. Service thấy target có state và ném `Resume state exists; collect saved call`. Guard đúng trong việc ngăn chạy mới từ đầu; thông báo và đường xử lý không đủ cho trường hợp **chính input đang được hạ tầng khởi động lại**. Collect cùng parent call chỉ lấy được lỗi đã trả, không tự khôi phục worker đã fail.

`retries=0` không bảo đảm container không được thay thế. Modal tách retry của Function failure với rescheduling khi container crash; preemption cũng có thể khởi động lại cùng input. Thiết kế phải chịu được việc này bằng checkpoint và hành vi lặp an toàn. [Modal: Failures and retries](https://modal.com/docs/guide/retries), [Modal: Preemption](https://modal.com/docs/guide/preemption).

Chưa đổi `nonpreemptible`, tài nguyên, timeout hoặc retries. Tăng timeout không bổ sung nhánh restore; đổi loại CPU cũng không giải quyết mọi kiểu mất worker hoặc khoảng unknown.

## Vì sao effect #82 chưa được phép gọi lại

Theo AG, gen412 có request #95 admitted, effect `000082-36df2f1ed7924a18/attempt.json`, chưa có `submission.json`. Code hiện chạy:

```text
1. Ghi attempt + checkpoint durable
2. Gọi original.spawn(...)
3. Lưu provider call ID vào submission + checkpoint durable
4. Poll cùng provider call → lưu raw result/returned → ghi ledger receipt
```

Mất worker giữa 2 và 3 có thể để lại model đã nhận request nhưng host chưa lưu ID. Do đó “thiếu submission” không chứng minh “chưa gọi model”. Cần nối request95, payload hash, raw capture, child call graph và provider logs/receipt. Không tìm thấy child trong một snapshot cũng chưa đủ chứng minh không có RPC.

- Có call ID khớp payload: poll/lấy kết quả **cùng call**, không spawn mới.
- Có raw result đầy đủ, nguồn và schema hợp lệ: nhập receipt theo cơ chế phục hồi có provenance rồi xử lý action còn pending.
- Có chứng cứ đáng tin cậy RPC chưa xảy ra: dùng quy trình pre-effect recovery được kiểm riêng, vẫn giữ unknown/reservation lịch sử; không sửa xóa receipt cũ.
- Chưa đủ chứng cứ: giữ unknown và reservation. Không tự chuyển thành zero-cost hoặc quyền gửi lại.

## Kế toán phải giữ khi tiếp tục

Theo AG: 95 admitted / 94 replied / 94 actions, known controller 463.627 input + 9.848 output; helpers 363.285 input. **Known floor tổng là 826.912 input / 9.848 output, cộng phần chưa biết của effect82**, không phải final cost. Replay action13 không thêm model request.

Nếu ledger thực xác nhận số này, còn 1.014 controller admission slots trong cap1.109; action allowance tính riêng từ state. Nếu 18+18 helper receipts được xác minh, còn tối đa 5 embedding / 6 reranker requests. Token reservation phải lấy từ journals/caps, không trừ reported input hoặc padded tokens để tạo allowance mới.

Không dùng lại adapter request13 làm nguồn phục hồi: adapter này yêu cầu source13requests/12actions/helper rỗng. Gen412 cần phục hồi toàn prefix, M3 cache, helper waves/journals/receipts, source/query manifests và quota hiện có.

## Việc đã làm và bước tiếp

Main đã hoàn tất review local và review độc lập; tạo [kế hoạch chi tiết](../../docs/plan/CM4_SURVEY_B_WORKER_RESTART_RECOVERY_20261202.md), cập nhật checkpoint bàn giao. `read_snapshot.py` là sampler chỉ đọc các generations chọn trước; chưa chạy cloud, không phải full exporter hoặc resume adapter.

Kiểm local sampler: **4 trường hợp PASS**, 0 network connect attempts: đọc 44 generations B gốc đã có local và giải mã 50 tail events đến seq51; từ chối seal sai, tail blob sai và foreign run binding dù seal được tính lại. [validation.json](validation.json) lưu nguồn/hash và phép tính so sánh. Kiểm này không restore database base, không full-chain audit và không phải kiểm actual gen412. Không chạy lại suite production vì lượt này không sửa production.

Reviewer độc lập đã đọc cả REPORT/plan và xác nhận không ám chỉ bundle/submit đã sẵn. Main bổ sung hai yêu cầu reviewer nêu: atomic initial claim chứa identity + writer fencing/lifecycle proof; resolution append-only tách historical unknown khỏi operational unresolved, giữ accounting và test crash/replay. Đây là yêu cầu thiết kế cần hiện thực/kiểm, chưa phải các bảo đảm runtime đã đạt.

**Chưa sửa production service/worker trong lượt hậu kiểm này; chưa có bundle gen412 sẵn chạy.** Điều còn thiếu để nghiệm thu phục hồi actual run là sealed checkpoint/receipts thực và bằng chứng giải quyết effect82. Không deploy/inference/submit, không xả owner hoặc sửa sealed bundle/report lịch sử.
