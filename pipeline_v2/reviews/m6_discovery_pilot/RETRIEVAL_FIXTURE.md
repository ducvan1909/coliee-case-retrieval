# Đầu vào mô phỏng kết quả retrieval cho M6

Phép thử bắt đầu tại đầu ra retrieval. AG cấp cùng ba query và pool 10 án đã chọn, đồng thời cấp đoạn A đã dùng để tìm và một hoặc hai đoạn gợi ý cho mỗi B. Code lấy passage thật theo paragraph handle trong snapshot, dùng lại adapter `m6_hybrid.observation` và đưa kết quả vào M6. M6 dùng các tool đang có để mở nguồn, đọc thêm và assessment. Lượt chạy dùng 0 embedding.

Đầu vào này bổ sung những đoạn mà bản fixed-pool chỉ có ID đã thiếu. Preview giữ vai trò gợi ý. Host phải mở nguồn để đưa raw vào payload assessment.

## AG chọn đoạn và lập file

Dùng pool trong `pools.json` và giữ nhãn gold ở hồ sơ chấm riêng.

Với mỗi query:

1. Chọn một paragraph A chứa vấn đề hoặc việc viện dẫn tương ứng với lượt retrieval giả lập. Ghi handle, source hash và span trong hồ sơ AG.
2. Với mỗi B trong pool, chọn một hoặc hai paragraph có passage trong chỉ mục hiện tại. Đoạn đầu mô phỏng hit retrieval liên quan tới đoạn A. Đoạn thứ hai có thể là phần lập luận, tình tiết, câu trích hoặc nhận diện nguồn giúp kiểm quan hệ A→B.
3. Với án gold, bao gồm ít nhất một đoạn có nội dung phù hợp để kiểm liên hệ. Với án ngoài gold, chọn đoạn gần chủ đề để kiểm model có nhận nhầm không. Nội dung phải lấy từ án gốc. Ghi lý do chọn và offsets trong hồ sơ ngoài input model.

Với `090579.txt`, đoạn A [10] tiếng Anh có handle `p000031`. Kiểm các đoạn B chứa lập luận thực chất, ví dụ [49]–[56] của `025362.txt`. Cấp đoạn phù hợp của `009575.txt` để giữ đối chứng gần chủ đề. Tìm đúng handle trong navigation đã seal. Với hai query còn lại, đối chiếu phần lập luận và viện dẫn theo cùng tiêu chí.

File `retrieval_fixtures.json` có ba key query. Giá trị của mỗi query gồm:

- `a_handle` là handle paragraph A.
- `candidates` là object có đủ 10 ID từ pool của query.
- Giá trị mỗi ID là mảng một hoặc hai handle paragraph B khác nhau.

Mỗi handle được kiểm lại theo case ID, sealed navigation, indexed passage và raw bytes. Code chọn passage đã có trong chỉ mục chứa paragraph đó. Đường mở nguồn sử dụng passage ID như kết quả retrieval thật.

AG có thể đọc bản đồ nguồn bằng CLI hiện có, rồi dùng `next_offset` để xem trang tiếp:

```powershell
& .venv/Scripts/python.exe -m pipeline_v2.m3_search case-map --case-id 090579.txt --limit 20
& .venv/Scripts/python.exe -m pipeline_v2.m3_search case-map --case-id 025362.txt --limit 20
```

Điểm số và thứ hạng trong fixture là giá trị giữ chỗ, thứ tự theo case ID. Receipt ghi `execution_mode=simulated_retrieval`. Chúng phục vụ phép thử sau retrieval.

## AG chuẩn bị và chạy

```powershell
$pilot = 'pipeline_v2/reviews/m6_discovery_pilot'
$runs = "$pilot/retrieval_fixture_$(Get-Date -Format yyyyMMdd_HHmmss)"
& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.fixed_pool prepare --pools pools.json --retrieval-fixtures retrieval_fixtures.json --runs-dir $runs
if ($LASTEXITCODE -ne 0) { throw 'Retrieval fixture preflight failed' }
& .venv/Scripts/python.exe -m pipeline_v2.m6_live run --run-dir "$runs/090579.txt"
```

Đọc ledger để xác nhận lựa chọn đầu mở B đi qua `route=open_observed_lead`. Lượt đó mở ref từ fixture trực tiếp. `focus` vẫn là tham số của tool đọc hiện tại, nhưng ở đường này nó chỉ được ghi lại, không dùng để tìm lại B. Các đoạn khác được cấp qua `read_more_context`. Khi cần đọc thêm ngoài các hit đã cấp, model vẫn dùng các tool đọc nguồn hiện tại.

Sau khi kiểm query đầu, chạy hai query còn lại, rồi dùng các lệnh `fixed_pool freeze` và `fixed_pool score` với cùng `$runs`. Giữ nguyên receipt của các run cũ để đối chiếu. Báo rõ đoạn A/B nhận từ fixture, raw thực tế được mở, phần đọc thêm, assessment, lỗi và usage. Kết quả chấm đo khả năng xử lý sau khi đã cấp những ứng viên và đoạn gợi ý này.

## Lượt v2 sau báo cáo v1

V1 đã mở đúng ref retrieval và lưu `supported` cho cặp `090579.txt` → `025362.txt`. Hai run chạm trần output 384 token. Run `017984.txt` có nhiều lượt đã giao A/B và tool assessment nhưng model tiếp tục mở các B khác.

V2 dùng trần output 512 token trong giới hạn endpoint hiện tại, giữ 7.400 input token mỗi payload và 36 request. Tổng trần input vẫn là 266.400 token, tổng input/output là 284.832. Phiếu mô phỏng bổ sung bản đồ A từ source reader để agent có đường đọc các vùng A khác bằng `read_query_passages`. Trong lượt vừa giao cặp A/B của ứng viên chưa có assessment, tool đọc các B khác được ẩn. Agent vẫn có thể đọc thêm ngữ cảnh hoặc ghi assessment bất định/thiếu bằng chứng.

Checkout hiện tại chuẩn bị `pipeline_v2/reviews/m6_discovery_pilot/retrieval_fixture_v2` với cùng `retrieval_fixtures.json` và `pools.json`. AG chạy riêng:

```powershell
$runs = 'pipeline_v2/reviews/m6_discovery_pilot/retrieval_fixture_v2'
& .venv/Scripts/python.exe -m pipeline_v2.m6_live run --run-dir "$runs/017984.txt"
```

Kiểm từng lượt có cặp raw A/B: model có đánh giá, đọc thêm B hoặc đọc thêm A; ghi label và bằng chứng dùng. Sau đó chạy hai query còn lại và freeze/score như trên. Chấm cả các cặp chưa assessment và các run lỗi. Chỉ số trên một gold đã được nhận diện không cho biết khả năng loại đúng các ứng viên còn lại chưa được đọc hoặc chưa đánh giá.
