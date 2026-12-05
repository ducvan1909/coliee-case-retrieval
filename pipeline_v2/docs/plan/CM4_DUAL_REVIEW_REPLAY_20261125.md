# Áp dụng pha đánh giá CM4 hiện có lên dual đã chạy

## Phạm vi đã được giao

Người dùng yêu cầu làm các thay đổi cần thiết để AG chạy **pha đánh giá có
sẵn trong CM4** trên kết quả dual trước. Không thiết kế prompt judge/protocol
đánh giá khác hoặc thay thuật toán chốt viện dẫn. Codex triển khai và kiểm
local; chỉ AG/người dùng gọi controller thật. Không inference/deploy ở Codex.

Đầu vào là run đã complete
`cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125` và freeze
`pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json`.
Chỉ đọc **dual**; giữ nguyên survey seq557, 58 permit và selected top 5 án
mỗi permit: 290 cặp need–candidate case, 166 candidate case khác nhau. Giữ mọi passage đã rerank thuộc
đúng năm candidate case được chọn, không cắt lại top 10 passage rồi làm mất candidate case. Không đổi
sang top 3, global top 20, source-only hay RRF aggregation mới.

Không rerun survey, reason generation, retrieval, query embedding hoặc
reranker. Search trong candidate case và đọc context cục bộ của review hiện hành vẫn được
phép. Không bật citation lookup tự chọn án hoặc tạo permit mới.

## Cách nối dữ liệu

Package adapter `pipeline_v2/experiments/cm4_review_replay/` tạo namespace mới,
dùng nguyên `Engine`, `passage_review`, `query_review`, prompt profiles,
controller transport và `live.run_loop` hiện có.

1. Xác minh input freeze, code/config, source query case / candidate case hashes, UTF-8 spans và
   provenance của survey, selected cases và scored passages. Gold không nằm
   trong solver plan/payload. Freeze reference dùng để kiểm byte artifact,
   không cấp các metric/gold cũ cho model.
2. Import closure đã được model chấp nhận bằng **host** ledger actions có
   provenance rõ. Không tạo request/receipt model giả, không sao chép delivery,
   assessment hoặc kết luận từ run cũ. Không thêm event kind mà reducer không
   hiểu, không sửa ledger lịch sử.
3. Host tự kích hoạt permit đầu và permit kế sau khi query trước đã kết luận.
   Dựng canonical need và xác minh permit bằng Engine hiện hành, import đúng
   saved result qua action/result host (`executes_tool=False`). Đây là đọc lại
   kết quả đã seal, không phải thực thi search mới.
4. Đưa kết quả vào native passage-review với `cm4_passage_review=True`; source
   registration không có nghĩa model đã đọc. Existing reader cấp evidence query case / candidate case
   mới và chỉ receipt thật mới ghi delivered.
5. Model dùng tools hiện có: mở candidate case, đọc identity/attribution/context, xin final
   identity check, `conclude_candidate`, và kết luận query. Giữ chốt một lần,
   unknown/pending, ref validation và semantic judgment như hiện tại.
6. Ở cuối schema và tại host dispatch, chặn source-survey reopening, sửa/gom/
   defer permit, tìm nguồn mới hoặc rời sang đường retrieval khác. Không chỉ
   ẩn tool ở menu rồi bỏ host guard. Không khởi tạo hybrid/reranker client.

Adapter không đánh giá hộ model và không suy query case → candidate case chỉ từ điểm/rank/độ trùng câu.
Chỉ tự động hóa phần đọc snapshot và điều phối cơ học đã xác định.

## Lifecycle và kết quả

- Import local phải idempotent: resume không consume/activate một permit hai
  lần, không bỏ active query, không đánh dấu candidate case đã nhận raw trước receipt.
- Started import chưa có result phải được xác minh/hoàn tất hoặc dừng rõ;
  không lẫn với provider admission unknown. Controller unknown giữ cơ chế
  không resend của engine.
- Source drift hoặc input/code/function/prompt binding drift dừng trước call
  mới. Prepare chỉ đếm/render tokenizer local; kiểm deployment qua metadata
  thuộc AG, không dùng inference probe.
- STOP/max turns/failure giữ partial prediction và số query/candidate pending.
  Existing query conclusion có thể partial: không biến model bỏ đọc thành
  `not_select` giả, không gọi đó là review đầy đủ.
- Final prediction lấy từ native selector và candidate conclusions, không từ
  selected top 5 tự động cũ. Hợp và khử trùng candidate case đã được model chốt select.
- Báo riêng historical survey/search/rerank usage và controller review mới,
  gồm lỗi, malformed, unknown, latency và token. Không tính việc thiếu review
  hoặc dừng sớm thành tiết kiệm.

Shortlist dual này có 4/5 gold trên án discovery đã biết. Đây là trần coverage
của đầu vào hiện tại, không được hứa review khôi phục gold ngoài shortlist.
Chấm đủ denominator 5 gold sau freeze final; ghi riêng shortlist retention và
review precision/recall, pending và raw/read coverage. Không đổi shortlist theo
gold để làm lần đánh giá này trông tốt hơn.

## Tiêu chí nghiệm thu local

Prepare thật không gọi provider, first payload là native candidate list đúng
5 cases của permit đầu, render/count khớp frozen body/schema dưới ngân sách.
Scripted tests đi qua native Engine/passage_review: mở candidate case, receipt raw, negative
conclusion, identity-only positive path, one-shot guard, query conclusion và
next activation; restart và import interruption. Chặn survey/new retrieval cả
schema và host; không lộ score/rank cho model. Kiểm giữ toàn bộ scored hits
của selected cases, source drift/plan drift, STOP/partial/unknown và không
gọi hybrid/reranker hoặc embedding.

Kiểm source/hash/offset/ref/protocol chỉ chứng minh adapter đi đúng contract,
không chứng minh controller nhận định viện dẫn đúng. Chất lượng và chi phí
review thật chỉ có sau AG run.
