# Kết quả GPU wave gw3 — 29/11/2026

**Đợt chạy hoàn tất: 4 embedding và 4 rerank thành công, tạo đủ 4 kết quả cache, không có unknown mới.** Scheduler và cache đã vượt qua kiểm tra thực tế. Mục tiêu tốc độ vẫn còn nút thắt lớn ở đầu pha reranker.

Codex chỉ kiểm tra local, không gọi provider, scaler hoặc deploy; không mở gold và không bật native worker. Evidence: [audit.json](audit.json), [run_hashes.json](run_hashes.json), [source_provenance.json](source_provenance.json).

## Thời gian thực tế

| Phần | Thời gian |
|---|---:|
| Embedding, gồm BM25 chạy chồng lúc chờ | 267,994 giây |
| Dense search, fusion và chuẩn bị passage | 100,058 giây |
| Reranker | 896,275 giây |
| Tổng | **1.264,369 giây — khoảng 21 phút 04 giây** |

Reranker chiếm 70,9% tổng thời gian. Từ submission đầu tiên đến receipt đầu tiên được host quan sát mất 887,157 giây, trong khi tổng thời gian inference ghi trong bốn response chỉ **5,080 giây**. AG cung cấp log `waiting to be scheduled on a GPU_L4 worker`. Codex chưa lấy thêm remote log; receipts chưa đủ để tách chính xác queue, khởi động, load model, RPC và polling.

Embedding dùng chung một instance (`6f0dcd99-6a10-491a-9008-c71d6c80c96e`) cho cả bốn call. Tổng thời gian remote là 0,906 giây, phần model pool là 0,841 giây; metadata load model ghi 14,210 giây. Từ submission đầu tiên đến receipt đầu tiên được quan sát mất 257,375 giây. Các embedding submission trải trong 1,568 giây; các rerank submission trải trong 4,257 giây.

Chưa có số giây GPU tính phí hoặc vòng đời container đầy đủ, nên **không kết luận 21 phút đều là GPU idle bị tính phí, hoặc chi phí đã giảm**. Bốn query lịch sử khác bốn query hiện tại, nên chưa có phép đo tăng tốc trên cùng đầu vào. Số liệu tham khảo c3full: bốn embedding mất 2.343,256 giây qua bốn instance; bốn rerank ghi elapsed 520,115 giây.

## Kiểm tra artifacts

- 8 RPC thực tế, 8 admission, 8 submission, 8 raw response và 8 receipt: **32 JSON seal khớp**. Tất cả success, có call ID và hash đúng; không retry hoặc unknown mới.
- Mỗi item có lexical, vector, hybrid, prepared và result riêng: **20 JSON seal khớp**. Bốn cache item được lookup lại theo permit hiện hành mà không phát sinh native event hoặc đưa evidence cho model.
- Validate lại query vector bằng tokenizer và model đã pin, token ID thật, attestation và raw response. Không dùng document vector thay query vector; không gọi provider khi audit.
- Kiểm mapping query/document/score theo thứ tự. Chạy lại `DualSearch.finish` với raw score cho cùng kết quả cache và thứ tự candidate. Hash nguồn, byte offsets và nguyên văn của mọi passage khớp; provenance và origins được giữ trong `source_provenance.json`.
- Embedding: 58/59/65/229 token, tổng **411 input và padded token**. Peak allocated 8.113.704.960–8.127.236.608 byte, peak reserved 8.128.561.152–8.149.532.672 byte trên device 23.712.694.272 byte. Số đo chỉ áp dụng singleton và query đã chạy.
- Rerank: **70.930 input, 99.625 padded, 1.884.160 reserved pair token**, output 0; dưới reservation cap 9.830.400. Metadata load model ghi 3,104 giây. Raw response thiếu instance ID và peak VRAM; một container rerank là thông tin AG đọc từ log, không được suy ra chỉ từ metadata load giống nhau.
- Parent c3full giữ nguyên **870 event và 69 quyết định: 1 cites_B, 7 cites_other, 61 unresolved**. Active action và embedding unknown vẫn giữ. Năm file gốc của gw2 không đổi.

AG báo sau chạy Tasks = 0 và container = 0. Codex chưa gọi remote kiểm lại. Protocol, nguồn và cache PASS không chứng minh chất lượng viện dẫn hoặc COLIEE.

## Token và giới hạn còn lại

Đợt mới dùng **71.341 input token = 411 embedding + 70.930 rerank**, output 0, không có controller call. Campaign cộng dồn phần đã biết: **1.622.433 input / 41.336 output**; đã charge 291 controller, 14 embedding và 12 rerank.

Hai unknown cũ vẫn giữ riêng: controller cjson1 và embedding `dee22e95cb2544cf84323d88ecb2a2ae` với reservation 69 token. Controller gồm 290 call đã biết và 1 unknown; embedding gồm 13 call đã biết và 1 unknown. Allowance còn 1.109 controller, 23 embedding và 24 rerank. Không cộng latency của các RPC chạy chồng thành wall time hoặc billing.

Bốn cache item chưa được model nhận hoặc xét. Còn **16 query đủ điều kiện chưa tính trước và 1 need bị chặn do unknown**. Không gọi lại bốn query đã có cache. Native worker mới chưa được bật; c3full chưa có terminal result để đánh giá toàn án.

## Bước tiếp theo

Không cần lặp canary schema hoặc scaler trên bốn query này. Tăng tensor batch chưa có cơ sở giải quyết khoảng chờ đầu đợt, vì inference chỉ chiếm phần nhỏ thời gian.

Ưu tiên xử lý việc cấp GPU L4 đầu đợt và tận dụng bốn cache item đã có. Gom 16 query còn lại giúp chia độ trễ khởi động cho nhiều việc hơn nhưng không bảo đảm hết queue. Prewarm có thể đổi thêm thời gian GPU idle lấy phần thời gian chồng lấp; cohost hoặc đổi GPU cần đo tương thích và VRAM trước. Audit này chưa chọn hay triển khai cấu hình mới.

Trước khi chạy native tiếp, cần xử lý riêng active action/unknown của c3full; không xóa admission hoặc tự gửi lại. Chưa chuẩn bị run mới, chưa cấp thêm budget, chưa kiểm chất lượng toàn án.

Lệnh audit local đã chạy thành công:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gpu_wave_actual_20261129.audit
```
