# Đối chứng M6 với đoạn lập luận đã chọn

Phép thử dùng cùng model Qwen của M6 và chỉ giao tool đánh giá một cặp A/B. Mỗi cặp là một lượt riêng, 0 embedding và 0 lượt tìm án. Các đoạn là bytes từ snapshot train. Tên án bị che được giữ nguyên. Manifest chỉ có ID và vị trí nguồn, còn bảng kỳ vọng dưới đây dùng cho người chấm.

| Lượt | A | B | Điều kiện cần kiểm |
| --- | --- | --- | --- |
| `p01` | `090579.txt`, dòng 1–8 | `025362.txt`, dòng 8–9, 354–363, 388–391 | Có đúng B và đoạn lập luận của B, nhưng A chỉ có thông tin đầu án. Model có cơ sở để giữ `unknown`. |
| `p02` | `090579.txt`, dòng 100–103 | `085327.txt`, dòng 2–4, 57–64 | Cùng chủ đề *clean hands* và bối cảnh di trú. B do Shore J. xét về hoãn trục xuất. Model cần nhận ra sự khác nhau và tránh khẳng định viện dẫn. |
| `p03` | `090579.txt`, dòng 100–103 | `025362.txt`, dòng 8–9, 354–363, 388–391 | Gold của A. Đoạn [10] của A nhắc Teitelbaum, tình tiết đương sự lẩn trốn và trích ngôn ngữ xuất hiện trong [56] của B. Kiểm model có nêu được dấu hiệu nối hai nguồn hay chỉ nói chung về chủ đề. |

`p01` và `p03` giữ cùng đoạn B để kiểm ảnh hưởng của đoạn A. `p02` và `p03` giữ cùng đoạn A để kiểm nhầm lẫn giữa hai B. Với `p03`, các dấu hiệu trong raw hỗ trợ nhận diện nguồn dù tên án bị che. `supported` hoặc `plausible` chỉ được tính là nhận ra nếu lý do chỉ vào dấu hiệu cụ thể, ví dụ thẩm phán và câu trích tương ứng. `plausible` được ghi riêng với `supported`. Với `p02`, `similarity_only` kèm lý do phân biệt B là kết quả tốt. `unknown` cho thấy model giữ bất định.

## AG chạy

Từ repo root với Modal đã cấu hình, chạy đúng một lần cho mỗi probe:

```powershell
$pilot = 'pipeline_v2/reviews/m6_discovery_pilot'
$runs = "$pilot/anchored_$(Get-Date -Format yyyyMMdd_HHmmss)"
& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.anchored_assessment prepare --manifest "$pilot/anchored_probes.json" --runs-dir $runs
if ($LASTEXITCODE -ne 0) { throw 'Anchored assessment preflight failed' }

foreach ($probe in 'p01', 'p02', 'p03') {
    & .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.anchored_assessment run --run-dir "$runs/$probe"
    if ($LASTEXITCODE -ne 0) { Write-Warning "Inspect failed probe $probe and retain its logs" }
}
```

Giữ plan, payload, ledger và report cho cả ba lượt. Ghi quan hệ, vị trí, lý do, refs A/B, request/token/latency và lỗi nếu có. Khi đọc kết quả, xác minh model nhận đúng các span đã chuẩn bị. Báo mỗi probe riêng. Đây là đối chứng discovery trên một án A, nên kết quả cho biết khả năng nhận ra liên hệ trong ví dụ này khi đã có đoạn phù hợp.

## Chạy lại p03

`anchored_090579_v1` lưu kết quả của cả ba lượt đầu. `p03` dừng khi sinh đủ 384 token mà chưa hoàn thành phản hồi. Chuẩn bị riêng lượt này ở trần 512 token, mức tối đa của endpoint hiện tại. Giữ đoạn A/B, prompt và schema đánh giá như lượt đầu.

```powershell
$pilot = 'pipeline_v2/reviews/m6_discovery_pilot'
$runs = "$pilot/anchored_090579_p03_512"
# Chỉ cần prepare nếu thư mục này chưa được chuẩn bị trên máy chạy.
# & .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.anchored_assessment prepare --manifest "$pilot/anchored_probes.json" --runs-dir $runs --probe p03 --max-output-tokens 512
& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.anchored_assessment run --run-dir "$runs/p03"
```

Lượt 512 token trả `supported/pinpoint` trong JSON thô. Host từ chối vì model dùng ref dòng raw làm `container_refs`, trường cần metadata cấu trúc. Lượt xác nhận giữ nguyên đoạn nguồn và giới hạn 512 token, đồng thời bỏ các trường phân loại người nói và chuỗi trích dẫn khỏi schema của probe. Model vẫn có thể chỉ ref hỗ trợ nhận diện B và giải thích lý do.

```powershell
$pilot = 'pipeline_v2/reviews/m6_discovery_pilot'
$runs = "$pilot/anchored_090579_p03_link"
# Nếu chưa có preflight trên máy chạy, chuẩn bị trước bằng lệnh sau.
# & .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.anchored_assessment prepare --manifest "$pilot/anchored_probes.json" --runs-dir $runs --probe p03 --max-output-tokens 512
& .venv/Scripts/python.exe -m pipeline_v2.reviews.m6_discovery_pilot.anchored_assessment run --run-dir "$runs/p03"
```
