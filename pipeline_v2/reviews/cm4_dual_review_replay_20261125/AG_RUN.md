# AG đánh giá dual bằng pha CM4 hiện có

## Chạy review trên kết quả đã lưu

Adapter dùng nguyên native Engine, passage review, đọc identity/attribution,
identity-only check và `conclude_candidate`. Không chạy lại survey, search,
query embedding hay reranker. **Run này có gọi controller** để đánh giá A→B.
Codex chỉ triển khai/kiểm local; AG/người dùng thực thi inference.

**Kết quả cuối = hợp tất cả B model chốt `select`, khử trùng case ID.**
Reranker chỉ cấp ứng viên; không có top K hoặc threshold reranker cho final.
Model dùng `not_select` khi kết thúc xem xét không chọn B; pending còn lại
phải báo riêng. Đây đúng semantic selector của pha CM4 đang có.

Input giữ đúng 58 permit dual đã complete, 5 B/permit: 290 cặp, 166 B duy nhất,
472 passage thuộc các B đó. Không dùng global top 20, không đổi sang top 3.
Model vẫn có thể kết luận query partial theo native policy; cần báo pending,
không gọi việc bỏ đọc là đã review đầy đủ.

Tại `G:\Git\coliee-case-retrieval`, AG kiểm profile và pin controller bằng
metadata **trước** run (không GPU probe, không deploy):

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"
```

Lookup phải khớp ID controller đã pin trong `plan.json`. Nếu mismatch thì dừng,
không sửa tay plan/seal hoặc đổi model. Code host này không yêu cầu deploy
controller worker mới. Reranker/embedding không được gọi bởi adapter.

Namespace local cuối được bàn giao:
`cache/cm4-dual-review-replay-021095-final-20261125`.
Prepare verified 1.752 input token/0 provider requests; 28 ca local đạt (24
native regression + 4 integration theo evidence trong [report](REPORT.md)).

```powershell
$reviewRun = 'cache/cm4-dual-review-replay-021095-final-20261125'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.live run --run-dir $reviewRun
```

Không đưa `--max-turns` vào lượt đầy đủ. Cờ này là giới hạn tổng request của
native run và có thể kết thúc terminal theo budget; không xem nó như pause
để tăng cap và tiếp tục tự do. Khi Modal pending, giữ cùng call và poll theo
native transport, không đặt deadline host hoặc gửi call mới vì chờ lâu.

## Khi cần prepare namespace mới

Chỉ dùng khi code/binding đã đổi hoặc chưa có namespace bàn giao phù hợp:

```powershell
$reviewRun = 'cache/cm4-dual-review-replay-021095-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.live prepare --input-run cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125 --input-freeze pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json --run-dir $reviewRun
```

Prepare không admission/gửi controller; chỉ mở local index/source/tokenizer,
kiểm frozen snapshot và render payload đầu của native candidate review.
Gold và metrics cũ không cấp vào solver/payload.

Không resume run retrieval hay namespace intermediate bằng code mới. Adapter
tạo ledger riêng, ghi các host import actions có provenance; không sao chép
model receipts, delivery hay assessments lịch sử. B đăng ký trong catalog
chưa có nghĩa model đã đọc. Host tự kích hoạt permit kế chỉ sau query trước
đã kết luận; không sinh nhu cầu mới.

## Theo dõi, dừng và resume

`trace.jsonl`, `session/events.sqlite3` và `result.json` dùng native CM4.
Kết quả có `review_import`: số query activated/concluded, final/pending pairs,
validated partial prediction và `new_search_embedding_rerank_calls=0`.
Usage controller mới tách khỏi `historical_usage_separate`.

Không xóa admission/call ID/STOP để gửi lại khi trạng thái chưa chắc chắn.
Process bị ngắt ở biên local có thể chạy lại cùng lệnh nếu native state cho
phép; controller admission chưa có receipt phải kiểm call gốc, không resend.
Đã terminal thì đọc kết quả; lệnh run không bắt đầu review mới trên nó.

Muốn operator stop, tạo file `$reviewRun/STOP`; native engine ghi terminal
stop và giữ các kết luận đã xác minh. STOP không phải pause. Unknown,
malformed, partial hay unreviewed phải ghi đúng, không tự gán `not_select`.

## Đóng prediction rồi chấm offline

Chỉ freeze sau terminal, không có active admission/action cần xử lý:

```powershell
$evalBase = 'pipeline_v2/reviews/cm4_dual_review_replay_20261125/eval-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.evaluate freeze --run-dir $reviewRun --out ($evalBase + '-freeze.json')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_review_replay.evaluate score --freeze ($evalBase + '-freeze.json') --out ($evalBase + '-metrics.json')
```

Evaluator không inference. Chấm trên đủ gold của A; báo riêng gold ngoài
shortlist, gold có trong shortlist bị review loại/chưa xét và pending pairs.
Shortlist đã giữ 4/5 gold ở case này; review không thể phục hồi gold ngoài
đầu vào. Đây là discovery case đã biết gold, không phải holdout.
