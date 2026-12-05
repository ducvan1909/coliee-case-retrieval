# Phục hồi Qdrant từ cache ngày 11/11/2026

Kết quả PASS trên checkout `G:/Git/coliee-case-retrieval`, commit `17c6d3c`. Collection `coliee_m3_full_ef2f4d6950a5b9fd` đã được phục hồi bằng cache local trên Qdrant 1.20.0. Full verify đạt đủ 415.693 points. Trạng thái cuối là `green`, optimizer `ok`, đủ 415.693 indexed vectors.

- Kiểm lại toàn bộ 6.496 batch cache trước khi ghi DB. Collection chính ban đầu chưa tồn tại.
- Thử một batch 64 points trên collection riêng, kiểm đọc lại và nhánh bỏ qua batch đã khớp. Fixture được dọn sau khi đạt.
- Nạp 6.496 batch, tổng 415.693 points. Script vận hành của lần phục hồi nằm trong `restore_cache.py`.
- CLI `pipeline_v2.m3_full verify` exit 0, đối chiếu toàn bộ expected unique IDs, payload, vectors với cache và exact count.
- CLI cached hybrid diagnostic exit 0, trả 20 án. Kiểm độc lập xác nhận loại query case, 100 unique cases mỗi kênh, RRF k=60 khớp thứ tự và điểm top 20. Query vector cùng 200 passage leads được đối chiếu với sealed M2, hash nguồn và raw byte spans.
- Sáu kiểm thử storage độc lập đạt 6/6. Production code và cấu hình repo có Git diff rỗng. Hash ledger, execution state, manifest và seal khớp audit trước phục hồi.

Trong lúc nạp, một số request ghi chờ tới 39 giây khi HNSW được xây đồng thời. Main tạm đặt `indexing_threshold=0`, rồi trả về giá trị gốc 10.000 ngay sau khi nạp xong. Toàn bộ cấu hình collection cuối cùng khớp cấu hình ban đầu. Cách hoãn HNSW trong bulk import được mô tả trong [hướng dẫn chính thức của Qdrant](https://qdrant.tech/documentation/operate-and-maintain/bulk-data-import/).

| Phần thực thi | Thời gian đo | Kết quả |
|---|---|---|
| Prewrite cache audit, fixture và phục hồi | 3.365,88 giây | Đủ 415.693 points |
| Full verify CLI | 1.286,26 giây | PASS, exit 0 |
| Cached hybrid diagnostic CLI | 103,39 giây | Thành công, exit 0 |

Phát sinh 0 request Modal và 0 token model mới. Một lần GET trạng thái phục vụ theo dõi bị timeout với giới hạn 15 giây trong lúc xây HNSW. Full verify tiếp tục và đạt. Ledger lịch sử, gồm attempt `started` có usage chưa biết, giữ nguyên hash.

Diagnostic dùng vector document passage đã cache làm query surrogate. Phạm vi nghiệm thu lần này là phục hồi DB, kiểm toàn vẹn dữ liệu và đường hybrid dùng cache. Query embedding thật và chất lượng COLIEE thuộc các bước nghiệm thu tiếp theo của M3.

Các bằng chứng chính nằm cùng thư mục với báo cáo.

- `events.jsonl` và `restore_receipt_1794368180750058400.json` ghi tiến trình phục hồi.
- `full_verify_stdout.json` và `full_verify_command_receipt.json` ghi kết quả và exit code của full verify.
- `diagnostic_hybrid_stdout.json`, `diagnostic_hybrid_command_receipt.json` và `diagnostic_review.json` ghi diagnostic cùng kiểm tra độc lập.
- `optimizer_before.json`, `optimizer_defer_receipt.json` và `optimizer_restored_receipt.json` ghi thay đổi tạm thời và hoàn nguyên cấu hình.
- `final_state.json` ghi trạng thái green, số indexed vectors, cấu hình và hash protected files. Chỉ còn collection chính sau khi dọn các fixture.
