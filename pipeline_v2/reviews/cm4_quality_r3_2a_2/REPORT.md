# R3.2a.2 · Nghiệm thu offline

Sửa cả hai đường chọn pin bằng resolver chung theo từng khóa. Bảng code trực tiếp không còn che bảng PLAN khi thiếu producer. Hai nguồn cùng có khóa phải đồng ý; thiếu, sai dạng, bytes khác hoặc xung đột bị chặn. PIN_SOURCES.json ghi path/hash và những bảng cung cấp pin. Không thay guard, nguồn đã seal hoặc manifest lịch sử.

Cache chỉ tồn tại trong inspect, tối đa một ledger theo resolved root/path/digest, kiểm stat trên hit và hash inventory trước/sau. Inspect chỉ deepcopy header/lifecycle theo scope; API load đầy đủ vẫn trả bản sao. Mutable scope không được chia sẻ. Semantic output không đổi; thêm PERFORMANCE/PIN_SOURCES riêng và tùy chọn --no-ledger-cache.

Tester độc lập trên code cuối: **37/37 PASS**, 15.568s, gồm toàn bộ 28 ca a1, resolver, hai format lịch sử, nguồn sai, cache nóng/lạnh/disabled và output equality. Main chạy lại rehearsal CLI a1: **PASS cả hai format**, giữ null/ordered refs/boundary/recovery/isolation; không cấp grant, không READY. Log và source SHA ở [VALIDATION.json](VALIDATION.json).

Benchmark subprocess mới mỗi ô, một mẫu/scope synthetic mỗi format:

| Format | Parse off → on | Bytes parse off → on | CPU off → on (s) | Wall off → on (s) | Peak RSS off → on (bytes) |
|---|---|---|---|---|---|
| M6 journal | 3 → 1 | 53.355 → 17.785 | 0,469 → 0,469 | 0,466 → 0,477 | 76.984.320 → 77.504.512 |
| Compute cache | 6 → 1 | 106.710 → 17.785 | 0,484 → 0,469 | 0,505 → 0,474 | 78.000.128 → 77.901.824 |

Bốn output ngữ nghĩa bằng nhau giữa hai chế độ. Đây là fixture nhỏ, một mẫu, không kết luận tăng tốc hoặc RAM trên dữ liệu thật. Peak RSS là high-water mark process; cache vẫn giữ một raw+parsed ledger trong RAM. Không bật tracemalloc mặc định. Chưa tối ưu hash toàn inventory/raw SHA hoặc parse streaming; số 36 GB trong diagnostic AG là ước lượng đọc lặp, không phải RAM đo. Xem [BENCHMARK.json](BENCHMARK.json) và lệnh tái lập trong [AG_HANDOFF.md](AG_HANDOFF.md).

Đã đọc diagnostic AG theo yêu cầu: bypass cho 102 observations/51 scopes và 5 prefix simulated chỉ là bằng chứng nguyên nhân, không nghiệm thu chính thức. Codex không đọc DB, score/gold thật, không chạy lại 51 nhóm, không prepare/inference. AG kiểm nguồn read-only bằng CLI chính thức ngay sau bàn giao, không chờ các phần runner độc lập.

Không thay state probe READY. Pilot chưa chạy được bằng CLI inspect/state. Theo chỉ đạo, tiếp tục ngay R3.2b.1 cách ly và R3.2b.2 runtime riêng; không mở rộng scope pilot.
