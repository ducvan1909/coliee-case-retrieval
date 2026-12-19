# Q3.1 offline — bàn giao Review

19/12/2026, nhánh `codex/review-quality` từ `0fc8c7a87b1c0a49b0d8d9bce036d44351542e21`, tài liệu main tại `7dc9bd9`. Hai phân tích xuất riêng:

- [Chất lượng](REPORT_QUALITY.md): 21 fixture episodes, 9 verified controls, gợi ý span/subject/status/ref có grant; không verdict hoặc hard filter year/judge. Historical semantic quality và TP retention dưới model mới UNKNOWN.
- [Hiệu suất](REPORT_EFFICIENCY.md): xác minh 52 + 20 requests không giao nhau; kept state thay đổi ở 72/72, 32 đổi read-request lifecycle. Không có omitted trace, nên **72/72 counterfactual UNKNOWN**, phí **0,0239225926 USD chỉ là observed cost**, không savings.
- [Schema](../../experiments/cm4_q31_review/SCHEMA.md) và [CLI cho AG](AG_HANDOFF.md): hai subcommands riêng, JSON BOM-safe, labels/evaluation tách input policy, missing quyền/lớp được giữ rõ ràng.

Implementer chỉ tạo module offline mới; tester độc lập sở hữu tests và kiểm bản code cuối. **24/24 tests mới PASS**. Regression liên quan **76 run / 71 PASS / 5 SKIP** do asset lịch sử. [TEST_RESULTS.json](TEST_RESULTS.json). Main phát hiện/sửa bounded JSON type-comparison bug qua implementer, tester xác nhận true khác 1, 1 khác 1.0, nonfinite bị từ chối.

## Benchmark CPU

Năm samples mỗi batch, không provider/GPU; [PERFORMANCE.csv](PERFORMANCE.csv). Timer chỉ phần xử lý function, không CLI startup/fixture setup/đọc historical SQLite; RAM là process gồm imports/fixture helpers, không allocation thuần. CPU Windows tick thô nên sample CPU=0 không nghĩa không dùng CPU.

| Phân tích | Batch episodes | CPU p50/p95 ms | Wall p50/p95 ms |
|---|---:|---:|---:|
| Quality | 1 | 0 / 0 | 0,065 / 0,095 |
| Quality | 100 | 0 / 15,625 | 5,232 / 5,499 |
| Quality | 1.000 | 46,875 / 46,875 | 38,908 / 48,041 |
| Efficiency | 1 | 0 / 0 | 0,125 / 0,165 |
| Efficiency | 100 | 15,625 / 28,125 | 17,725 / 21,088 |
| Efficiency | 1.000 | 156,250 / 246,875 | 145,353 / 280,531 |

Working set khoảng 79,3 MiB, process peak 81,2 MiB. Không suy latency/cost/F1 live từ fixture benchmark. Hai output CLI khớp API trên fixtures, input bytes giữ nguyên; historical CLI xuất 72 UNKNOWN. [Delivery audit](DELIVERY_AUDIT.json) kiểm scope, hash code cuối, 27 checksum files và 5 native DB giữ byte, request IDs và tách nhãn.

125 episode lặp đều đổi need; 3/4 TP lịch sử chỉ thành positive ở episode sau. Không cache verdict theo candidate case. Span-change đếm theo định nghĩa episode-first union của Main là 106, khác 89 trong narrative cũ; báo sai khác, không sửa nguồn hoặc dùng số đó chọn policy. 303 redesign turns và Q3.2 ngoài phạm vi.

Không đổi bất kỳ Engine, prompt, Case Profile, gate, aggregation, cache, runtime hoặc pin hiện có. Không inference/service/retrieval/GPU/deploy/prepare campaign. Không phụ thuộc Retrieval, không sửa artifact của AG. Đã cập nhật CM4_CURRENT.md; **dừng sau Q3.1 offline**.
