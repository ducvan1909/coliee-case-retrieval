# Giữ context hai phía và tách cảnh báo lặp — 05/12/2026

Phạm vi được chốt: triển khai **1, 2, 3, 4, 6**, bỏ **5**. Đây là thay đổi code và kiểm chứng local. Chưa deploy, gọi inference hoặc chuẩn bị gói execution mới cho AG; không thay run đã cancel, gold, checkpoint hoặc seal lịch sử.

## Thay đổi đã triển khai

| Phần | Hành vi mới | Giới hạn và cách kiểm |
|---|---|---|
| 1. Context hai phía | Khi đổi phía đọc, giữ cửa sổ query case và candidate case đã thực sự nhận; opening của candidate case vẫn hiện trong review và bước quyết định cuối. | Mỗi phía giữ cửa sổ gần nhất, tối đa 5.000 byte theo cửa sổ đọc hiện có. Bind theo need, search query, case và source hash; dựng lại nguyên văn từ nguồn. Không giữ cả vùng chưa đọc. |
| 2. Trạng thái đọc | Phân biệt `new_content`, `revisit`, `currently_visible`, `previously_delivered`. Evidence có trong lịch sử nhưng đang vắng khỏi prompt có thể mở lại; không tính revisit là coverage mới. | Không tiếp tục mời đọc identity đang hiện đủ. Nhánh query context cũng áp dụng khi identity check tắt. Kiểm qua Engine.step, receipt history và checkpoint reconstruction. |
| 3. Context survey | Khi primary bắt đầu ở câu sau của cùng paragraph, giữ câu đầu và câu ngay trước/prefix cần thiết bằng boundary hiện có. Context chỉ đọc, không trở thành primary survey mới. | Không gộp hai paragraph xa nhau, không đoán authority hay thêm lượt phân tích. Context có thể giúp hiểu “She” nhưng host không kết luận người nói. |
| 4. Cảnh báo | Progress warning có hướng dẫn riêng; không còn mặc nhiên thêm hướng dẫn sửa validation/tool schema. Khi cả hai lỗi cùng có thì giữ cả hai hướng dẫn. | Runtime guard vẫn `warn`. Không tự gác, chuyển candidate case, ép unresolved hoặc tự kết luận. Không bỏ progress warning để làm packet vừa trần ở policy mới. |
| 6. Theo dõi AG | Thêm quy trình bắt buộc cho prompt AG mới: lưu/đọc full logs, theo dõi canonical need–candidate và tiến triển evidence, dừng đúng run khi xác nhận lặp vô ích. | Đây là giám sát bên ngoài của AG, không phải phần 5 trong runtime. Giữ owners/grants/call IDs/unknown costs và đối soát child calls khi cancel. |

Không thêm field output bắt model giải thích, không thêm lượt model. Một số metadata trạng thái do host tạo được đưa vào input. Model, dual retrieval, reranker, shortlist top 10 passages, token caps và allowance giữ nguyên.

## Bật cấu hình và tương thích

- `cm4-configured-fresh-v3` là mặc định cho spec mới; profile nền v8 bật `evidence_continuity_policy=paired_source_v1` cùng `writer_source_v1` hiện có.
- Spec v2 tiếp tục shared writer context; v1 tiếp tục policy cũ. Các đường native/coordinator/worker/restart nhận v3 và kiểm cấu hình đóng; không diễn giải v1/v2 thành v3.
- Engine, InputPolicy, fingerprint và source binding cùng mang policy mới. Module mới cũng có trong code binding và recursive source closure.
- Không resume checkpoint cũ bằng code/policy mới. Muốn chạy thay đổi này cần namespace/package mới được chuẩn bị và bàn giao riêng.

## Bằng chứng trên nguồn thật

`053591.txt`, primary `[4178,4256]` có câu “She concluded…”. Policy mới giữ nguyên văn `[3940,4178]`, trong đó có “the officer decided…”. Probe dùng hash và offsets gốc; context không chồng primary và không nối sang primary `[10475,10691]`. Xem [SURVEY_PREFIX_VALIDATION.json](SURVEY_PREFIX_VALIDATION.json). Đây là kiểm literal-prefix helper trên nguồn thật; phép chiếu full survey và tính chỉ đọc được kiểm riêng bằng Engine regression.

Replay offline hai review request cũ dùng manifest/events gốc chỉ đọc, production compiler/projection/InputPolicy và tokenizer Qwen3.8 đã pin:

| Request | Policy cũ: input token | Policy mới: input token | Context nhận diện query case | Opening candidate case |
|---|---:|---:|---|---|
| 237 | 5.093 | 5.677 | Có ở cả hai | Cũ thiếu → mới có |
| 238 | 5.002 | 5.645 | Cũ thiếu → mới có | Có ở cả hai |

Đây là biên dịch đối chứng từ state lịch sử, có dựng retention theo evidence thật đã nhận; không phải input nguyên xi đã gửi ở run cũ và không phải chạy lại model. Xem [REVIEW_WIRE_REPLAY_FINAL.json](REVIEW_WIRE_REPLAY_FINAL.json).

Chi phí input tăng **584/643 token** ở hai packet này. Bật cảnh báo tăng thêm **105 token**, thành 5.782/5.750; đều dưới trần 8.500. Probe exact-fit chấp nhận bằng trần thực, từ chối khi trần thấp hơn đúng một token, không cắt context. Không suy ra tổng run sẽ tiết kiệm token hoặc model hết lặp. Xem [TOKEN_FEEDBACK_FINAL.json](TOKEN_FEEDBACK_FINAL.json).

Actual configured v3 worker đã prepare qua đường worker thật, cấm lookup provider: **5.462 input token, 0 provider call**, chưa admit. Proof hiện hành [ACTUAL_WORKER_0294375b1f36.json](ACTUAL_WORKER_0294375b1f36.json); các proof trước được giữ riêng, không sửa.

## Kiểm local và bằng chứng giữ lại

Kết quả cuối, counts, source pins và artifact hashes ở [VALIDATION.json](VALIDATION.json). Full logs: [CM4](TEST_CM4_FINAL.log), [configured](TEST_CONFIGURED_FINAL.log), [runtime/restart](TEST_RUNTIME_FINAL.log).

Kết quả: **572 test executions: 570 PASS, 2 skipped**. Gồm CM4 455 (2 skip), configured 74 và runtime/restart 43; mỗi nhóm chạy process riêng. Bản code production cuối khớp toàn bộ source pins của actual worker proof. Lượt này có **0 provider call**, không deploy hoặc inference.

Các regression mới kiểm: context survey chỉ đọc; không nối primary xa nhau; preview không đổi state; chỉ receipt-confirmed evidence được giữ; từ chối sai binding/mất receipt; context hai phía đồng hiện; khôi phục Engine từ checkpoint; bước identity giữ context và frozen refs; v1/v2 tái dựng policy cũ và v3 mặc định bật policy mới. Cap selected refs vẫn 8, runtime vẫn warn.

Một lượt gộp configured và runtime trong cùng process chạy 117 tests gặp một lỗi mock snapshot của test service restart không áp dụng. Test đó pass riêng; hai nhóm pass khi chạy process riêng. Giữ [log lỗi ban đầu](TEST_CONFIGURED_COMBINED_INITIAL.log), không sửa production snapshot/restart để né lỗi fixture. Các lỗi fixture lúc phát triển (so exact span sau merge, source label canonical và wire alias so với canonical refs) đã được chỉnh theo contract thật. Lượt discover ban đầu thiếu `-t .` gây relative-import errors; lệnh cuối đã sửa. Không coi các lượt lỗi là PASS.

Implementer triển khai phần review; tester viết regression nhưng chạm giới hạn sử dụng trước nghiệm thu. Main hoàn tất fixture và chạy lại code cuối; không khẳng định đã có một lượt review độc lập cuối hoàn chỉnh.

## File và đường đi chính

- `context_manager_v2/evidence_continuity.py`, `engine.py`: prefix survey, read-only dispatch, policy binding và giữ warning khi fit.
- `passage_review.py`: receipt-confirmed retained windows, candidate opening, trạng thái đọc, assessment/identity display.
- `prompt_profiles.py`, `live.py`: versioned instructions và nối policy vào Engine/InputPolicy.
- `cm4_modal_runtime/configured.py`, `runtime_profile.py`, `native.py`, `runtime.py`, `worker.py`, `worker_restart.py`: new configured v3 và compatibility routes.
- Hai file test mới; điều chỉnh test cũ để v2 được kiểm explicit, còn new default được kiểm v3.
- [CM4_AG_MONITORING.md](../../docs/CM4_AG_MONITORING.md), runbook, configuration README, PROGRESS và CODEX_HANDOFF: cách sử dụng/trạng thái mới. Không sửa AG_RUN lịch sử đã seal.

## Những điều chưa được chứng minh

Kiểm protocol, refs và token fit không chứng minh liên kết viện dẫn đúng hoặc chất lượng COLIEE tăng. Giữ câu đầu/câu trước vẫn có thể thiếu attribution xa hơn; context nhiều hơn vẫn có thể bị model hiểu sai. Cần một run hữu hạn mới để đo tỷ lệ lặp, quyết định cuối, requests/tokens/latency và chi phí cả lỗi/retry/unknown. Khi có yêu cầu chuẩn bị run đó, prompt AG phải dẫn quy trình monitoring cùng thresholds và đường stop cụ thể; không dùng lại lệnh execution cũ để áp code mới.
