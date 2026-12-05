# Chạy single/dual không review trên 021095.txt

[Thiết kế đã chốt](../../docs/plan/CM4_NO_REVIEW_AB_20261125.md).
Người dùng chọn dùng lại survey đã có và điểm cuối là điểm reranker.
Codex chỉ prepare/kiểm local; AG hoặc người dùng chạy lệnh `run`.

## Chế độ hiện hành: reason + nguyên văn, không gọi controller

Single dùng `decision.reason` model đã viết sẵn trong survey; dual thêm
`permit.query_text` nguyên văn mệnh đề A + citation đã khóa. Không dùng primary
thay reason và không tạo câu mới. Cả 58 reason khác query nguyên văn; query
giống nhau giữa các permit được dùng lại. Cả hai đường rerank bằng cùng query nguồn.
Không có model generation, survey mới hoặc review B; chỉ embedding/reranker.

Code/branch policy v3 cần namespace mới; **không resume các namespace v1/v2**
(`*-final-*`, `*-aitestvip1-*`, `*-verbatim-*`) bằng code hiện tại.

## Binding cho tài khoản aitestvip1

AG đã hydrate metadata trên `aitestvip1`: reranker
`fu-iyM7JdEhLXeZ7H2d7LqDN9`. Chế độ mới không dùng controller.
Namespace `cache/cm4-no-review-021095-final-20261125` giữ reranker ID của
tài khoản cũ; **không chạy namespace đó**, kể cả khi `load_prepared` PASS.
Kiểm local không chứng minh function ID khớp tài khoản Modal hiện hành.

Namespace mới cho profile này:
`cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125`.
Đã prepare local 58 permit, reason/source budget và binding PASS, 0 provider
calls. Kiểm code cuối 33/33 PASS, xem [báo cáo v3](REASON_DUAL_REPORT.md).
AG chạy mới toàn bộ 58 permit:

```powershell
$pilotRun = 'cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.live run --run-dir $pilotRun
```

Nếu profile/deployment/code đổi, kiểm metadata và prepare namespace mới theo
phần dưới; không sửa seal namespace cũ. Không deploy hoặc gửi inference probe
để lấy function ID.

## Chuẩn bị namespace mới

Tại `G:\Git\coliee-case-retrieval`:

```powershell
$pilotRun = 'cache/cm4-no-review-021095-reason-dual-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
$oldSurvey = 'cache/cm4-survey-budget-final-20261125'
$rerankerId = (.venv/Scripts/python.exe -c "import modal; from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME; print(modal.Cls.from_name(APP_NAME, 'Reranker')().score.hydrate().object_id)").Trim()
if ($LASTEXITCODE -ne 0 -or $rerankerId -notmatch '^fu-[A-Za-z0-9]+$') { throw 'Khong lay duoc reranker ID tren profile hien hanh' }
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.live prepare --survey-run $oldSurvey --run-dir $pilotRun --reranker-function-id $rerankerId
```

Prepare đọc snapshot survey qua SQLite read-only, không gọi controller,
embedding hay reranker. `survey.json` phải có query `021095.txt`, closure seq557,
58 permit, hash nguồn
`a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf`.
Lệnh hydrate chỉ đọc metadata trên profile hiện hành, không chạy GPU. Không
lấy reranker ID từ plan lịch sử. Trước `run`, AG đối chiếu metadata reranker
và embedding với binding hiện hành. Reranker client vẫn kiểm pin trước
khi gọi reranker, nhưng bước này xảy ra sau search/embedding; vì vậy phải
kiểm metadata trước khi chạy để tránh chi phí và admission lỗi không cần thiết.

## Thực thi

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.live run --run-dir $pilotRun
```

Một lệnh chạy cả hai đường từ đầu trên cùng 58 permit, không tái dùng retrieval
hoặc reranker receipts của namespace cũ. Survey có sẵn vẫn được dùng lại.
Không chạy CM4 live cũ để làm
thử nghiệm này, không xóa STOP hay resume namespace cũ. Không cần deploy worker
mới cho code host thử nghiệm.

Có thể chạy giới hạn trước rồi tiếp tục cùng namespace:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.live run --run-dir $pilotRun --max-queries 1
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.live run --run-dir $pilotRun
```

Giới hạn một permit chỉ kiểm đường chạy, chưa có prediction đầy đủ của A.
`--max-queries N` luôn là N permit đầu tiên của snapshot, không phải N permit
tiếp theo chưa chạy; resume đầy đủ dùng lệnh không có cờ này.
Khi dừng bằng STOP hoặc lỗi, giữ mọi artifact. Admission chưa có kết quả dùng
được phải được kiểm call gốc; không sửa ID/xóa admission để gửi lại. Modal pending
vẫn poll cùng call, không áp deadline host.

## Đọc kết quả

`queries/<permit>/single/result.json` và `dual/result.json` lưu pool, các đoạn đã rerank và
top 5 án khác nhau. `summary.json` ghi trạng thái, số permit đã hoàn tất,
prediction của từng đường và usage. Điểm án là max điểm passage; không cộng
điểm qua các passage hoặc query. Hợp top 5 theo permit có thể chứa hơn 5 án.

Chỉ `complete` cho cả 58 permit mới là prediction hoàn tất. Partial/failure
giữ các kết quả đã tính và không được báo như recall/F1 cuối. Đây là prediction
theo xếp hạng retrieval, không có model review/identity hay assessment supported.

Survey dùng chung đã tốn 142 request (gồm 6 malformed), 794.926 input và 27.818
output token. Báo riêng chi phí lịch sử này với chi phí incremental. Source search
được dùng chung chỉ tính một lần trong usage vật lý. Wall clock của paired run
không đại diện cho hai run độc lập vì có reuse/cache.

Không thay prompt/query/top-k theo gold. Đóng prediction rồi mới đánh giá
precision/recall/F1; một án chỉ là diagnostic. Các lỗi semantic survey được giữ
nguyên như [audit](../cm4_survey_semantic_20261125/REPORT.md).

## Đánh giá offline sau khi complete

Hai lệnh tách riêng: freeze không mở gold, score xác minh toàn bộ artifact đã
freeze rồi mới đọc gold. File evaluator đặt ngoài run và không ghi đè.

```powershell
$evalBase = 'pipeline_v2/reviews/cm4_no_review_20261125/eval-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.evaluate freeze --run-dir $pilotRun --out ($evalBase + '-freeze.json')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_no_review.evaluate score --freeze ($evalBase + '-freeze.json') --out ($evalBase + '-metrics.json')
```

Metrics so sánh prediction hợp của single/dual với gold của cả án A. Pool recall
và top 5 mỗi permit là chẩn đoán; không có gold riêng theo từng permit.
