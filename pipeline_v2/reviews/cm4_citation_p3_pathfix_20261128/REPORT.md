# P3: sửa lỗi đường dẫn Windows — 28/11/2026

Đã xử lý blocker MAX_PATH, kiểm local và chuẩn bị namespace ngắn `cache/p3c3` cho AG. Codex không gọi inference/deploy. Chưa có kết quả reranker GPU hay quyết định citation thật; chưa chốt toàn bộ P3.

## Run AG vừa gửi

Run `cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127` đã vượt lỗi tokenizer/encoding trước đó: model hoàn tất survey, embedding và Qdrant/BM25 retrieval thành công. Survey closure có 29 `search_needed`, 54 `no_search`, phạm vi partial: 21.124/21.403 bytes assessed, 279 bytes chưa assessed. Đây là model-controlled survey completion, không phải đã đọc hết án.

55 controller responses đều schema/finish stop/input parity PASS; trong đó 52 được nhận và 3 bị từ chối `invalid_survey_batch` ở lượt 20/27/29. Có 52 action starts, 51 success và 1 search action error. Ba response bị từ chối vẫn tính đủ request/token/latency.

Retrieval diagnostic dài 260 UTF-16 units ghi thất bại nhưng retrieval đã trả kết quả. Sau đó đường dẫn `reranker/<64 SHA>/budget_reservation.json` dài 266 units gây `FileNotFoundError` trước admission/provider reranker. Native terminal failure, `safe_to_resume=false`; không resume/recover/resend run này.

## Sửa gì

- Thêm `path_budget.py`: kiểm độ dài tuyệt đối theo UTF-16, giới hạn classic Windows cho file, directory và component; giữ nguyên SHA-256 đầy đủ.
- `execution.py` kiểm các đường dẫn dự kiến trước tạo namespace; gồm snapshot, worker, reranker, diagnostics, session và M3 artifacts. `native_adapter.py` và `worker.py` kiểm lại trước prepare/run và trước bootstrap/admission. Inspect lịch sử vẫn đọc được.
- Dùng namespace ngắn `cache/p3c3`: 399 file paths và 84 directories được kiểm, đường dẫn dự kiến dài nhất 214 units. Không đổi registry Windows hoặc cắt ID.
- Không sửa frozen solver, evidence/host improvements, phases, model hay suy luận P2. Baseline/treatment Python vẫn 145/150 files; toàn bộ snapshot file maps bằng run runtimefix trước.

## Kiểm chứng

`local_tests.log`: **71/71 PASS**. Năm test mới kiểm đường dẫn lỗi thật 266 units, namespace ngắn, UTF-16/directory limits, chặn adapter/worker trước thực thi và inspect lịch sử. Lần suite đầu có 16 lỗi fixture vì TEMP sandbox vốn quá dài; chuyển fixture vào `cache/p3t-*`, giữ guard bật rồi chạy toàn bộ suite. Không nới production limit để qua test.

`actual_path_flow.json`: **15 native scripted actions PASS**, replay 13 response cũ vào TEMP, sau đó survey closure và real DualSearch/BudgetedReranker wrappers quanh hybrid/RPC giả. Network bị chặn, **0 provider calls**. Ghi thật trên Windows diagnostic 216 units và reranker reservation 222 units trong layout `jobs/<64 SHA>/native`; giữ nguyên full hashes, parser ASCII footer PASS. TEMP đã cleanup; đường dẫn/hashes file ghi lưu trong receipt. Đây là xác nhận local IO, không phải GPU reranker hay semantic acceptance.

`validation.json`: strict current code binding, execution-ready, 0 admission, first input 4.289 tokens; namespace lỗi cũ 266 units bị guard chặn. Hai namespace lịch sử giữ đúng **361 + 425 hashes**. Reviewer độc lập chạy 71 tests và kiểm flow/binding/hash/budget: PASS; [nghiệm thu](independent_review.md).

## Usage thực tế, giữ đủ cả lần lỗi

| Physical attempt | Controller | Embedding | Reranker | Input | Output | Latency ms* |
|---|---:|---:|---:|---:|---:|---:|
| Lần đầu, tokenizer/encoding fail | 13 | 0 | 0 | 71.825 | 2.516 | 275.223,519111 |
| Runtimefix, MAX_PATH fail | 55 | 1 | 0 | 304.893 | 11.293 | 1.696.702,926599 |
| Tổng đã gọi thật | **68** | **1** | **0** | **376.718** | **13.809** | **1.971.926,445710** |

*Cộng controller provider latency với embedding client RPC, không phải cùng một phép đo GPU hay wall time. Riêng transport controller: lần đầu 441.179,907 ms, runtimefix 1.753.560,455 ms. Embedding RPC 492.402,1495 ms/97 input; search total 568,961 s. Không cộng transport vào provider lần nữa. Audit giữ call IDs, manifests/schema fingerprints và component receipts; không sửa outer receipt cũ từng mất known cost. Unknown counters run runtimefix đều 0. Không dedup hai physical attempts theo request ID lặp; provider call IDs riêng.

## Namespace kế tiếp và giới hạn

`cache/p3c3`: một query `065831.txt`, chỉ `citation_native_v2`, không baseline execution; hiện **0 admission/0 provider**. Nếu AG chạy thì là physical attempt thứ ba của cùng một logical query/arm.

| Component | Trần còn lại |
|---|---:|
| Controller | 132 requests / 132 actions; input 1.122.000; output/request 1.024; payload 8.500; total 1.257.168; retry 0 |
| Embedding | 15 requests / 122.880 input |
| Reranker | 8 requests / 19.660.800 reserved input |
| Global mới | 155 requests / 20.905.680 input / 135.168 output |

Đã trừ 68 controller và 1 embedding cũ: tổng actual + upper bound mới nằm trong cap request/token ban đầu. Đây là trần, không dự báo chi phí; không hứa full-case complete. 29 nhu cầu tìm kiếm trong survey cũ và cap reranker 8 có thể dẫn đến budget partial; không tự nâng cap.

**Bắt đầu survey lại.** `survey_checkpoint.json` chỉ xuất lưu chẩn đoán, chưa import. Replay adapter hiện khóa `021095` và yêu cầu completed dual retrieval, không thể reuse survey-only `065831` an toàn bằng cấu hình hiện tại. Không giả vờ resume terminal failure; việc import checkpoint cần scope riêng. Nguy cơ suy luận P2 đã được người dùng chấp nhận, không mở lại gate/repair loop.

Lệnh thực thi và quy tắc dừng: [AG_RUN.md](AG_RUN.md). Actual reranker GPU, candidate review/final citation và chất lượng end-to-end còn phải quan sát ở run tiếp theo.
