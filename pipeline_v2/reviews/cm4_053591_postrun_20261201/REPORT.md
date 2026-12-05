# Kết quả án mới 053591 — 01/12/2026

Run `cpu-fresh-053591-20261201-01`, call `fc-01M8QPJFV77KTE6FDBFESAW2HT` đã terminal `partial`, không có runtime error. Hàng đợi hoạt động đúng trên run này; chất lượng nhận diện viện dẫn vẫn còn lỗi. Không sửa production, kết luận model hoặc evaluation AG; không gọi Modal/deploy/inference mới.

## Kiểm chứng và giới hạn

Đã chạy `audit.py`: đối soát saved call/bundle/source contract, SHA và kích thước terminal review, 286 source refs theo byte offsets/hash/text, bộ đếm/cost và tính lại metrics bằng evaluator hiện có. Kết quả trong [audit.json](audit.json); output bằng evaluation AG. Chưa restore/replay toàn delta chain hoặc kiểm raw wire của từng request.

Nguồn A là `053591.txt`, SHA-256 `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989`. Result SHA-256 `44c640a43b51e5db08183a04f9e5bc8e42ff24055c0732381fcfb6cab9841e40`. Các hash evaluation giữ trong audit. Gold chỉ dùng offline sau terminal.

## Completion và hàng đợi

- 15/15 queries workflow complete; 145/145 cặp final; 0 pending.
- Kết luận: 3 `cites_B`, 72 `cites_other`, 70 `unresolved`. Các kết luận thiếu chứng cứ đã final không còn block queue; vẫn giữ riêng số liệu ngữ nghĩa.
- Không còn approved/unresolved source needs; controller và helper đều không có unknown receipts mới.
- Run dừng theo `controller_stop`, không hết budget hoặc gặp lỗi provider.

`partial_source_survey` phát sinh vì model đóng survey với coverage partial: assessed 12.666/12.790 byte body, còn 124 byte tại `[13188,13312)`:

> [30] THIS COURT ORDERS that the application for judicial review be dismissed. No question is certified. [End of document]

Nguyên văn có CRLF và hash/offset nằm trong audit. `context_manager_v2/survey_policy.py` cho phép kết thúc với survey partial; `engine._final` báo partial đúng thực tế. Đây không phải 70 unresolved lại chặn queue. Host không tự đánh dấu đoạn cuối là đã được model đánh giá.

Nếu mục tiêu run sau bắt buộc full source coverage, cần thay policy và cho model dùng `resume_source_survey`. Chưa thực hiện thay đổi đó; không chạy lại 397 request chỉ để đổi cờ trạng thái.

## Ngữ nghĩa và gold

| Chỉ số quan sát | Giá trị |
|---|---:|
| TP / FP / gold chưa thu hồi | 1 / 2 / 3 |
| Precision | 1/3 = 33,33% |
| Recall | 1/4 = 25% |
| F1 | 2/7 = 0,2857 |

`final_micro=null` vì run partial. Đây là đánh giá quan sát trên toàn mẫu số 4 gold, không phải kết luận chất lượng toàn COLIEE. Không so F1 trực tiếp với run 065831 vì là án khác.

Prediction: `034951`, `038147`, `094029`. Gold: `009880`, `030760`, `036378`, `038147`.

Shortlist có 120 án unique, chứa 2/4 gold (`030760`, `038147`). Cả hai được đọc/chốt nhưng chỉ `038147` được chọn. Hai gold còn lại chưa vào shortlist; chưa có bằng chứng chúng vắng ở toàn dense/BM25 union.

[decision-diagnostics.json](decision-diagnostics.json) giữ accepted reasons/refs nguyên bản và source hash/offset/text cho các ví dụ:

- **TP 038147:** A `[8868,9212)` dẫn `[2007] F.C.J. No. 882`, đoạn 1; B header/đoạn 1 `[0,1360)` khớp Harrington J., June 18, 2007.
- **FN 030760:** A `[8591,8868)` nêu Justice Lagacé, `[2008] F.C.J. No. 564`, đoạn 23–24. B có identity Lagacé/April 3, 2008 và đoạn 23 `[9506,10317)` khớp. Model nhận ra identity khớp nhưng bác khi thấy B trích tiếp án năm 2007. Đây là evidence mạnh của lỗi: B trích C không phủ định A đang dẫn B.
- **FP 094029:** A `[10635,10892)` nêu Décary, đoạn 11–12. B tự nhận Harrington/2006; đoạn B `[33590,34600)` trích lại án FCA của Décary `[2002] F.C.J. No. 457`. Model lấy lời B trích C làm bằng chứng A dẫn B.
- **FP 034951:** A dẫn `324 F.T.R. 71` tại `[6634,6647)`. B có temporary citation `[2013] F.T.R. TBEd. JL.026`. Model khẳng định reporter tương đương nhưng refs không chứng minh; toàn văn B không có chuỗi `324 F.T.R. 71`. A header là November 10, 2010. Chỉ dấu 2013 cần đối chiếu thêm, không dùng riêng năm temporary reporter để khẳng định ngày quyết định. FP được xác nhận theo gold; phép nối model thiếu evidence.

Chưa adjudicate toàn bộ 72 negatives hoặc 70 unresolved. Unresolved không tự là lỗi. Diagnostic này không chứa đủ raw SDK wire/per-call tokens của từng quyết định; không thêm model judge hoặc đổi nhãn sau khi thấy gold.

## Thời gian và cách diễn giải

Stats AG đã lưu được sao chép nguyên byte vào `ag-trace-stats.json`, nguồn/hash ghi trong `validation.json`. Raw trace được AG đọc trong memory rồi không lưu, nên chưa thể độc lập tái tính mọi stage hoặc lý do rejection.

| Thành phần | Số lượt | Tổng giây | p50 giây |
|---|---:|---:|---:|
| compile_context | 397 | 69,529 | 0,116 |
| controller_remote_wait | 397 | 5696,472 | 12,005 |
| Provider method latency, nằm trong wait | 397 | 3651,929 | 8,132 |
| execute_action | 395 | 45,388 | 0,094 |

Worker elapsed 6228,264 giây; submit đến collect khoảng 106 phút 33 giây theo AG. Ngoài ba stage trên còn 416,875 giây cho các công việc khác. Không thấy dạng overhead reply khoảng 24 giây lặp mỗi lượt như trước. Khác án/độ dài lịch sử nên không suy một hệ số tăng tốc toàn pipeline.

Cần chỉnh ba cách diễn giải trong báo cáo AG:

1. **Chưa có bằng chứng startup 28 phút.** First guard lúc 09:25:26,682, khoảng 2 phút 49 giây sau submit 09:22:38. Worker clock origin 09:25:11,617; startup stage 15,065 giây. Quan sát một container lúc 09:50:59 không chứng minh first model call bắt đầu lúc đó. Có hai startup metadata 143,293/142,382 giây nhưng thiếu raw trace để xác định đầy đủ chuyển container.
2. **Remote wait bao cả durable checkpoints.** `live.py` đo quanh `send_frozen`; `effects.py` persist trước spawn, sau call ID và sau raw result. Transport 5705,463 giây trừ provider 3651,929 còn 2053,534 giây trộn commit/serialization/metadata/spawn/queue/transfer. Không quy cả 34 phút này cho GPU idle/network hoặc bỏ barrier để tăng tốc. Cần đo riêng các phần trước khi tối ưu tiếp.
3. **`get(timeout=30)` là long poll**, trả ngay khi có output, không ngủ cố định 30 giây. Chỉ 13 pending polls/397 calls. Chưa có cơ sở giảm interval. Provider method latency cũng không đo physical GPU utilization.

Stats ghi 2 `tool_input_rejected` và 1 progress warning. 397 requests/395 actions không phải hai action bị mất; chưa có raw trace để xác nhận lý do rejection.

## Token, quota và bàn giao

- Controller: 397 requests / 395 actions; 1.788.190 input, 35.028 output; retry 0, unknown receipt 0.
- Helper: 15 embedding requests / 1.467 input; 15 reranker requests / 304.256 input; unknown/invalid 0. Tất cả 15 cache queries đã materialize/consume; ready/blocked 0. Các component cũ bằng 0 không có nghĩa helper chưa chạy: usage nằm trong cache components.
- Tổng known input: **2.093.913**, output **35.028**. Billing USD/credits chưa có; envelope latency vẫn null. Không cộng component time thành wall time.
- Quota còn 712 controller requests / 714 actions / 8 embedding / 9 reranker; không cần dùng hết.
- Theo AG: bốn apps tasks 0, containers rỗng, global owner None, grants giữ. Codex không kiểm remote lại. Old 065831/dee22 không bị resume/reset/resend.

Giữ run này làm bằng chứng host/protocol và đánh giá ngữ nghĩa thực. Nếu tiếp tục tối ưu, ưu tiên đo riêng durable checkpoint/transport và phân tích retrieval loss trên artifact; thay đổi chất lượng model cần đánh giá riêng. Không tự mở thêm live gate hoặc chạy lại chỉ để đổi partial thành complete.
