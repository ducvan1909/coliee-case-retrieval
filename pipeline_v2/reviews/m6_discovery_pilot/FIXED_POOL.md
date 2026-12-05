# Pilot M6 với 10 ứng viên có sẵn

Đo khả năng M6 mở đoạn và nhận ra án được viện dẫn khi pool đã chứa toàn bộ gold. Chạy ba query discovery của v22. M6 dùng các tool đọc A, tìm đoạn trong từng B đã cấp, mở rộng ngữ cảnh và đánh giá cặp A/B. Hai đường tìm án toàn corpus bị khóa, lượt chạy dùng 0 request embedding và không cần Qdrant. Đặt trần 36 request cho mỗi query để có chỗ đọc và đánh giá 10 ứng viên, với cùng trần 7.400 input token mỗi payload và 384 output token mỗi request như v22.

## AG lập pool

Lấy đủ gold của từng A từ train labels và dùng án thật trong cùng snapshot. Điền số án ngoài gold theo bảng. Ưu tiên các án dễ nhầm, có điểm chung pháp lý hoặc ngữ cảnh tố tụng và kiểm được bằng đoạn raw. Một án chỉ tính vào một nhóm. Trong từng nhóm, ưu tiên ứng viên đứng cao trong kết quả hybrid top 20 đã lưu. Nếu thiếu, mở rộng tìm theo chủ đề trong train corpus. Khi dùng tiêu chí dự phòng, ghi rõ trong hồ sơ lập pool.

| Query | Gold | Ngoài gold | Cách chọn án ngoài gold |
| --- | ---: | ---: | --- |
| `017984.txt` | 6 | 4 | Hai án về thu hồi hoặc hiệu lực hồi tố của quy định nhập cư. Hai án cùng bối cảnh xét thường trú hoặc tuổi/điều kiện của diện người nghỉ hưu. |
| `090579.txt` | 1 | 9 | Năm án về tư pháp xem xét quyết định đánh giá rủi ro trước trục xuất hoặc yếu tố nhân đạo. Bốn án về *clean hands*, hành vi của đương sự hoặc quyền tùy nghi từ chối judicial review. |
| `021095.txt` | 5 | 5 | Ba án về reply/supplementary affidavit hoặc việc bổ sung chứng cứ trong judicial review. Hai án về kháng cáo quyết định của prothonotary hoặc chuẩn xem xét quyết định thủ tục. |

Nếu thiếu ứng viên ở một nhóm, bù từ nhóm kia của cùng query. Lưu hồ sơ riêng cho AG với lý do đưa vào pool, nguồn tìm và đoạn raw hỗ trợ tiêu chí, gồm case ID và byte span nếu có. Tránh án trùng nguồn hoặc khác bản của cùng quyết định nếu phát hiện được. Nhãn ngoài gold chỉ áp dụng theo cặp trong tập train.

File `pools.json` chỉ là object có ba key `017984.txt`, `090579.txt`, `021095.txt`. Mỗi giá trị là mảng đúng 10 tên file án khác nhau, loại chính án A. Gửi ID, giữ các nhãn, lý do chọn, rank cũ và đoạn xác minh trong hồ sơ AG. CLI sắp ID theo thứ tự chữ số trước khi lập run. AG tự kiểm đủ gold trước khi chạy, vì preflight chỉ kiểm cấu trúc và tính hợp lệ của các ID. Sau khi freeze, scorer sẽ kiểm lại độ phủ gold. Trong lượt live dùng cùng hướng dẫn và chạy mỗi query một lần. Giữ ledger của cả lượt lỗi hoặc thiếu assessment.

## AG chạy và chấm

Từ repo root, với `pools.json` đã lập và Modal đã cấu hình:

```powershell
$runs = "pipeline_v2/reviews/m6_discovery_pilot/fixed_pool_$(Get-Date -Format yyyyMMdd_HHmmss)"
& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.fixed_pool prepare --pools pools.json --runs-dir $runs
if ($LASTEXITCODE -ne 0) { throw 'Fixed-pool preflight failed' }

foreach ($case in '017984.txt', '090579.txt', '021095.txt') {
    & .venv/Scripts/python.exe -m pipeline_v2.m6_live run --run-dir "$runs/$case"
    if ($LASTEXITCODE -ne 0) { throw "Inspect failed run for $case before continuing" }
}

& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.fixed_pool freeze --runs-dir $runs --out "$runs/freeze.json"
if ($LASTEXITCODE -ne 0) { throw 'Fixed-pool freeze failed' }
& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.fixed_pool score --runs-dir $runs --freeze "$runs/freeze.json" --out "$runs/gold_diagnostic.json"
```

M6 hiện chưa nối selector. `final_metrics` là null. Báo riêng hai cách đọc kết quả assessment đã được host lưu, `supported` và `supported` hoặc `plausible`. Cả hai tính precision/recall/F1 trên đủ 30 cặp và loại cặp có kết luận tích cực xung đột với `contradicted`. Gold thiếu đánh giá vẫn nằm trong mẫu số recall. Đây là số đo khả năng nhận diện ở tầng đánh giá.

Với mỗi gold, ghi bước đầu tiên bị hụt, gồm mở B, giao cặp A/B, assessment hoặc đánh giá quan hệ. Khi nhãn đã lưu nhưng sai hoặc thiếu bằng chứng, ghi event sequence, raw refs, span và lời giải thích của model. Kiểm raw để phân biệt đọc nhầm đoạn, thiếu phần lập luận hoặc suy luận quá mức. Gold cấp cặp dùng để chấm chọn án. Muốn kết luận model xác định đúng vị trí viện dẫn hoặc đúng chủ thể phát ngôn thì kiểm nguồn riêng.

## Chạy lại sau lượt ngày 13/11

Giữ nguyên `pools.json` và thư mục `fixed_pool_20261113_200343`. Sau bản sửa, chạy lại ba query bằng khối lệnh trên để tạo thư mục mới và so sánh trên cùng pool. Plan cũ đã gắn với mã của lượt cũ. Với `021095.txt`, ledger cũ dừng ở `request_admitted` của request thứ tư. AG ghi nhận call ID `fc-01M7AGQ3M9FEVM3N88BVJ96TJT`. Giữ ID này để đối chiếu với Modal nếu cần xác nhận usage của lượt cũ.

Trong lượt mới, kiểm riêng `017984.txt` khi có lần đọc lại cùng B, và `090579.txt` nếu tìm đoạn trong B trả 0 kết quả. Nếu dùng đoạn mở đầu để điều hướng, ghi rõ đoạn đã giao và hành động kế tiếp. Với cả ba query, ghi lần giao A/B đầu tiên và hành động tiếp theo để xác định model đánh giá ngay, đọc thêm bằng chứng hay chuyển án.

Checkout hiện tại đã chuẩn bị `pipeline_v2/reviews/m6_discovery_pilot/fixed_pool_retry_v2` với cùng pool và ngân sách. Nếu dùng thư mục này, đặt `$runs` về đường dẫn đó và bắt đầu từ vòng `foreach` trong khối lệnh trên.

## Kiểm bước đọc bằng chứng sau khi nhận pool

Phiên bản đọc bằng chứng mới dùng các paragraph đã có trong snapshot A để tìm dấu hiệu chữ như mã viện dẫn hoặc tên bị che, lời tòa nhắc đến lý do của án trước, thẩm phán và câu trích. Tối đa bốn đoạn có nhiều dấu hiệu được đưa ra dưới dạng lựa chọn điều hướng `inspect_source_use_in_A`, kèm handle, span và preview. Đây là quan sát từ A. Gold và ID ứng viên không tham gia xếp các lựa chọn này. Dấu hiệu chữ có thể bỏ sót cách viện dẫn khác, nên AG cần kiểm đoạn model chọn và phần nguồn chưa đọc.

Khi A có lựa chọn đó nhưng raw liên quan chưa được giao, model mở A trước khi đọc các B trong pool. Nếu raw đã có trong payload, model có thể dùng ngay. Sau đó model chọn cụm trong A để tìm nội bộ B. Khi nạp lại A, host ưu tiên đoạn có dấu hiệu viện dẫn đã đọc. Khi có danh sách dấu hiệu, các đoạn A dùng cho assessment phải chạm một trong các vùng đó. Nếu bộ đọc trả cả đoạn B khớp truy vấn và đoạn lân cận, host ưu tiên đoạn chứa hit khi ghép cặp. Mọi assessment tiếp tục cần raw A/B cùng hiện diện. Profile số lượt, pool và bước chấm dùng cùng giá trị với retry v2.

Thư mục preflight cho bản này là `pipeline_v2/reviews/m6_discovery_pilot/fixed_pool_evidence_v5`. AG chạy riêng `090579.txt` trước, giữ nguyên ledger:

```powershell
$runs = 'pipeline_v2/reviews/m6_discovery_pilot/fixed_pool_evidence_v5'
& .venv/Scripts/python.exe -m pipeline_v2.m6_live run --run-dir "$runs/090579.txt"
```

Ghi handle và raw span A được model chọn, cụm tìm trong từng B, raw span B, assessment và usage. Với `090579.txt`, kiểm trong ledger sau khi chạy xem model có tự mở đoạn [10] và phần tương ứng của `025362.txt` hay không. Nếu model chọn đoạn khác, ghi đúng hành động và evidence. Chỉ chấm khả năng phân biệt án khi ledger xác nhận model đã nhận những đoạn đó. Hai query còn lại chạy và freeze/score theo khối lệnh ở trên, cùng thư mục mới.

## Giữ lựa chọn đọc tiếp B trong payload đánh giá

Lượt v5 của `090579.txt` đã tự mở vùng [10] của A. Với `025362.txt`, lượt mở B dừng ở [46]–[48]. Payload đánh giá sau đó lược toàn bộ `expansions` khi co danh sách điều hướng lịch sử, nên model không còn lựa chọn mở ngay [49]. Model gán gold là `similarity_only`, đồng thời gán `009575.txt` ngoài gold là `supported` từ sự giống nhau về chủ đề.

Phiên bản v6 giữ tối đa hai lựa chọn đọc tiếp của B hiện tại ngay trong payload A/B. Chúng lấy từ cursor gần nhất hoặc `next_ref` của raw B đang giao. Các lựa chọn này được giữ khi lược danh sách điều hướng cũ. Hướng dẫn yêu cầu model đọc lập luận sau tiêu đề hoặc câu hỏi mở đầu và đối chiếu câu trích, thẩm phán, tình tiết riêng trước khi xác nhận nguồn.

AG chạy riêng query này trong thư mục mới, cùng pool và ngân sách:

```powershell
$runs = 'pipeline_v2/reviews/m6_discovery_pilot/fixed_pool_evidence_v6'
& .venv/Scripts/python.exe -m pipeline_v2.m6_live run --run-dir "$runs/090579.txt"
```

Kiểm liệu các lượt có B `025362.txt` giữ `read_more_context`, model có mở tiếp [49]–[56] hoặc tìm lại bằng cụm đặc trưng trong A, và đã thấy dấu hiệu nối nguồn trước khi assessment hay chưa. Đối chiếu riêng dương tính giả `009575.txt`. Các label trước và sau phải được giữ trong ledger. Việc hiện lại tool đọc tiếp xác nhận khả năng thao tác, còn việc model sử dụng tool và phân biệt đúng hai án cần kết quả live.
