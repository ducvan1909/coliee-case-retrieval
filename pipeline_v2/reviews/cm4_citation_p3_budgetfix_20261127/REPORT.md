# P3 — sửa cưỡng chế controller budget, 27/11/2026

> **AG đã chạy lại độc lập và nghiệm thu local:**57/57tests,12/12native-scriptedscenarios PASS. Codex đối chiếu trực tiếp hai receipt scratch của AG: byte-identical với receipts lưu tại đây, current10-filecodebinding khớp,2prepared/0submitted/executionreadyfalse. [Biên bản đối chiếu](ag_acceptance.json). Không sửa code/chạy lại tests hay gọi provider trong lượt đối chiếu này. **Chốt phần code/local preparation P3; chưa chốt actual-provider/quality/F1 hoặc paid20jobs.**

AG phát hiện đúng một lỗi nghiêm trọng sau checkpoint 49 tests/20 preflight: native `Engine.prepare` có đường admission riêng, không gọi `Harness._turn`. Ghi `Budget` hữu hạn vào `run_created` chưa cưỡng chế request/action/input/total caps. Vì vậy **rút lại kết luận trước rằng trần controller/global budget đã được chứng minh**. Local tests cũ và first-payload fit vẫn là các kết quả đã chạy, nhưng không kiểm đường model loop.

## Sửa code

- `controller_budget.py` được worker nạp ngoài snapshot solver. Guard kiểm usage từ ledger ngay trước `request_admitted` và `action_started`; chặn cả request/action cap, cộng dồn input, và total gồm output cap dự phòng của call mới. Stop được ghi sau khi writer đã đóng, tránh khóa lồng nhau. Không sửa Python bytes của hai arm.
- Request đã nhận response vẫn được thực hiện action nếu còn action cap. Resume dùng chính ledger để tính usage; không reset counters. Receipt thiếu telemetry hoặc báo vượt admission làm dừng trước action/call tiếp theo; chi phí đã phát sinh vẫn được giữ. Không thể dùng host để ngăn hồi tố một provider trả usage trái với token/cap đã pin; trường hợp đó được ghi rõ và chặn tiếp tục.
- `recover` seal cả native final partial/budget/failure/unknown, dùng receipt inspect đã đọc. Không gọi lại worker run, không tạo admission hay reservation thứ hai. In-flight/worker đang sống hoặc action chưa có terminal receipt vẫn bị chặn.
- Run và inspect dùng cùng partial reducer. Legacy giữ supported assessments có witness và `host_citation_matches`, thay vì lấy fallback prediction rỗng; citation giữ reducer citation hiện có. Không sinh thêm quyết định ngữ nghĩa.

## Kiểm chứng

**57/57 unit tests và12/12 native worker scenarios PASS**, reviewer độc lập đã nghiệm thu bản cuối trong phạm vi budget/recovery; [báo cáo độc lập](independent_review.md), [unit log](local_tests.log). Hai first-payload preflight mới cũng PASS với0provider và binding hiện hành. Những mốc này thay cho suy diễn hard-cap từ49tests/20preview trước.

Unit tests và script [worker_budget_scenarios.py](../../experiments/cm4_citation_p3/tests/worker_budget_scenarios.py) kiểm hai mức khác nhau. Script thực sự chạy `worker.execute_spec(..., "run")`, native Engine và schema/tokenizer/sources từ frozen arm; chỉ controller transport được thay bằng response giả hợp schema, mọi network connect bị cấm. Không mock toàn bộ `execute_spec` như các host lifecycle fixtures.

Mỗi arm kiểm sáu ca: request cap, action cap, input cap, total reserve, total quá nhỏ trước call đầu, và ngắt sau receipt rồi resume pending action. Mỗi ca còn chạy lại terminal ledger để kiểm không phát sinh request trùng. Action giả đi qua source-survey navigation; không giả là đã kiểm retrieval/Qdrant/reranker hoặc mọi tool branch. Các receipt scripted là số liệu kiểm thử, **không phải token/latency provider thực hoặc quality evidence**. [Citation run](citation_worker_run.json), [legacy run](legacy_worker_run.json), [local validation](validation.json).

Có một lượt fixture ban đầu dùng token từ old dry preview làm ranh exact; run frame có thể lệch vài token. Fixture cuối dùng slack128 cho ca tích hợp input/total; exact arithmetic boundary kiểm riêng bằng unit test. Không bỏ qua lỗi fixture nếu có trong run ban đầu, không dùng nó kết luận cap hỏng.

## Namespace và giới hạn

Namespace local chốt `cache/cm4-citation-p3-budgetfix-local-v2-20261127`: một query đầu tiên của cohort cũ (`065831.txt`), hai arm, mọi confirmation false, provider execution false. Đây chỉ là local preparation để khóa code binding mới, không phê duyệt paid smoke hay chọn cohort theo kết quả model. [Prepare receipt](local_preparation_v2.json). Namespace local đầu giữ làm integration checkpoint trước khi thêm chặn recovery race lúc worker vẫn sống.

Namespace 20-job trước, hai draft cũ và toàn bộ snapshots/results lịch sử giữ nguyên. Old infrastructure binding khác là dự kiến; không resume bằng code đã đổi. Baseline/treatment solver bytes mới phải bằng đúng 145/150 Python files và common config pins của namespace trước. Không resnapshot baseline theo patch.

Reranker `pool_limit=50` là 50 **case**, không phải 50 query–passage pairs. `DualSearch` có thể có tối đa 2 branches × 3 channels × 50 cases = 300 distinct leads trước dedup (source-bound một branch: tối đa150; fallback hiện tối đa2/case). Đây là upper bound theo code, chưa phải số pairs đo ở một retrieval thực. Mẫu reserve409.600 = 50 × 8.192 chỉ là fit-only config, không bảo đảm đủ search đầu. Khi đề xuất paid smoke cần định budget theo actual pair count và mọi branches; không tự tăng cap hay giảm corpus/K để vượt gate.

**P3 paid tiếp tục giữ**, chưa chốt ngân sách 10 queries/20 full jobs và không tự inference/deploy. Nếu người dùng muốn nghiệm thu đường provider, phương án tiếp theo hợp lý là smoke 1–2 query có cap được duyệt sau khi bản sửa này đạt; chưa phải đánh giá F1. P2 vẫn `NOT_PASSED_CLOSED`; không tự mở lại vòng prompt/context/judge hay đổi model/kiến trúc. [Bàn giao AG](AG_RUN.md).
