# R3.2a.2 · CLI bàn giao AG

Kế hoạch main `56235d5`, base `8f6de42`. Gói này thay hướng dẫn code pin/cache của a1, không thay observation, state READY hoặc provenance contract. Các bước export nguồn và selector v2 vẫn theo [a1 handoff](../cm4_quality_r3_2a_1/AG_HANDOFF.md).

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool inspect --manifest "<adapter-manifest.json>" --output "<new-static-output>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool.state --manifest "<adapter-manifest.json>" --state-manifest "<state-selectors-v2.json>" --output "<new-state-output>"
# Chỉ dùng khi đối chứng chi phí/cache; output khác và mới.
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pool inspect --manifest "<adapter-manifest.json>" --output "<new-uncached-output>" --no-ledger-cache
```

Đọc bốn output ngữ nghĩa cùng PERFORMANCE.json và PIN_SOURCES.json. Resolver tra từng khóa trong `config.cm23.code` và `config.cm23.run_binding.local_plan.manifest.code`; một nguồn có khóa hợp lệ là đủ, hai nguồn cùng có phải khớp. Thiếu cả hai, sai dạng, xung đột hoặc khác bytes producer/wave bị chặn. Không sửa bảng pin để tạo PASS.

Cache chỉ sống trong một inspect, khóa theo resolved root/path/digest và giữ tối đa một raw+parsed ledger. Mỗi scope vẫn kiểm source/proof/lifecycle và inventory; hot entry kiểm file stat, cuối inspect hash lại toàn bộ nguồn. Mutable lifecycle trả về là bản sao riêng. Thay đổi byte có giữ stat vẫn phải bị kiểm inventory cuối phát hiện trước khi xuất kết quả. Không coi cache là authority.

PERFORMANCE đo ledger reads/parses/bytes/cache hits, CPU/wall và peak process RSS (high-water mark toàn process, không phải delta riêng inspect; null nếu OS không hỗ trợ). Không bật allocation tracer mặc định. Cache vẫn cần giữ một ledger đầy đủ trong RAM; có thể tăng RAM với ledger lớn. Full inventory hash và kiểm raw SHA vẫn tốn CPU/I/O. Không diễn giải ước lượng đọc lặp 36 GB của AG thành RAM đã đo.

AG dùng CLI chính thức kiểm lại 51 BASELINE, 510 hit refs mỗi phía theo thứ tự, baseline diff/consumer và 5 prefix/10 nhánh simulated. Giữ artifact cũ, output mới; báo time/RAM/PIN_SOURCES/parse count. Không dùng bypass. Local Codex chỉ fixture, chưa chứng minh kết quả thật. State vẫn `review_ready=false`; pilot không được execute bằng state probe.

Kiểm local tái lập:

```powershell
& $python -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_pool/tests -t . -v
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2a_2.benchmark
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2a_1.rehearsal
```

Runner cách ly và kết nối runtime được bàn giao ở checkpoint tiếp theo; không prepare/inference trong checkpoint này.
