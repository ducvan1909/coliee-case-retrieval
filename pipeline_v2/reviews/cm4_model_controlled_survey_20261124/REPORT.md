# CM4 model-controlled survey — kiểm local 24/11/2026

Triển khai [mục 5.6 và năm sửa đổi sau review](../../docs/plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#bổ-sung-quyết-định-triển-khai-sau-review-24112026), trên HEAD nền `9f75d5a`. Chỉ kiểm local/preflight; không gọi controller, embedding, reranker hay deploy Modal. Các quyết định trong fixture do script tạo, không phải kết quả đánh giá ngữ nghĩa của model.

## Hành vi và cấu hình

- Mặc định `full_coverage` giữ luồng khảo sát đầy đủ. Chỉ prepare namespace mới với `--survey-first --reranker-function-id … --survey-completion-policy model_controlled_v1` mới bật model chốt sớm.
- Model quyết định `complete_source_survey` hoặc tiếp tục đọc; host không đặt số needs hay tỷ lệ đọc tối thiểu. Chốt survey riêng khỏi hoàn thành toàn án. `resume_source_survey` mở revision khảo sát mới tại ranh giới query an toàn.
- Map/hidden/needs phân trang theo source spans tuyệt đối. Mở đoạn sau không tự skip đoạn trước. `skip_before_survey_region` ghi skip tường minh rồi mở target; skip/reopen/read không biến phần chưa xét thành đã assessed. Ghim một approved need để gom qua trang bằng quyết định model. Payload chỉ gửi số khoảng chưa xét; canonical closure/final/inspect giữ đủ offsets.
- Host kiểm nguồn, normalize/gom và kiểm rendered embedding cap trước khi chụp closure. Permit chỉ hợp lệ với closure và decision/group revisions hiện hành. Consumed query/member snapshots giữ nguyên; revise thành viên tạo revision mới.
- Prompt full và phase cùng nhận policy; phase lưu rõ trong payload. Frozen rendering/count/send tiếp tục dùng cùng request spec. Evaluator giữ scope và không coi closure là bằng chứng recall.
- Final có A chưa assessed hoặc needs/query unresolved giữ prediction và báo partial. Chốt 0 needs có thể ra prediction `[]` với scope partial khi selector hợp lệ. STOP/error/budget giữ trạng thái dừng tương ứng.

## Kiểm và giới hạn

Bản production cuối: **257/257 CM4 PASS (68,716 s) + 92/92 shared/evaluator PASS (10,687 s) = 349/349**. Acceptance độc lập có 12 ca, ngoài ra kiểm riêng cross-page grouping và consumed-member revise; tất cả nằm trong full suite cuối. Thời gian test không là benchmark pipeline. Chạy lại bằng `.venv/Scripts/python.exe pipeline_v2/reviews/cm4_model_controlled_survey_20261124/run_checks.py`.

Các receipt kiểm cuối và code binding được ghi trong [validation_final.json](validation_final.json); [preflight_final.json](preflight_final.json) kiểm byte nguồn, exact frozen count và binding. [legacy_parity_final_v2.json](legacy_parity_final_v2.json) so 10 stage với baseline `0c2da9f`, 0 provider requests. Đối chiếu này áp dụng policy mặc định; không coi model-controlled policy là byte-parity với full coverage.

Preflight cuối trên byte nguồn `021095.txt`, tokenizer pin:

| Policy và prompt | Input token | Source span |
| --- | ---: | --- |
| Model-controlled, full/full | 7.982 | `[0,927)` |
| Model-controlled, compact/phase | 4.879 | `[0,927)` |
| Full-coverage baseline, compact/phase | 3.443 | `[0,929)` |

Compact/phase giảm **38,9%** so full/full trong policy mới trên cùng raw packet. Policy mới vẫn cao hơn baseline compact/phase **1.436 token** ở packet đầu (hai packet lệch 2 byte dấu phân cách), do catalog thao tác và browser metadata bổ sung. Đây chưa là giảm input trên toàn run; số lượt đọc/tìm cần model pilot. Metadata đã bỏ danh sách 101 unassessed intervals lặp ở mỗi payload; closure/final vẫn giữ đủ nguồn. Không diễn giải token giảm ở bản trung gian là paired comparison vì planner đã chọn packet lớn hơn sau khi rút metadata.

Preflight compact mới compile **165 ms**, mở sparse/source index khoảng **33,2 s** trong lần kiểm này; ba preflight chạy đồng thời nên thời gian startup có contention, không phải benchmark speedup. Cả ba không admission và có **0 controller/embedding/reranker requests**, frozen spec/count và source bytes khớp. Namespace bản trung gian được giữ nguyên; `*-v2-final-*` mới khớp binding cuối.

Kiểm gồm source intervals, skip/reopen/exposure, closure-bound permits, consumed revisions, replay, cap và final. Acceptance độc lập có nguyên văn `[3]`, `[5]`/`[18]` để kiểm đọc/skip/offset; ca gom [5]/[18] scoped đã có trong suite baseline. X+Y → search → resume → revise Y → assess → reclose → chỉ search Y được kiểm bằng fixture. Đọc A trong lúc B active dùng đường `read_query_citation_context` hiện có; các thao tác sửa survey/map chờ kết thúc query.

Đây là nghiệm thu engineering. Chưa có số đo tốc độ end-to-end, tổng token/cost của run mới, omission, recall/F1 hay noninferiority của quyết định dừng sớm. Catalog điều hướng mới có chi phí input riêng; không lấy chốt sớm hoặc ít công việc được xét làm bằng chứng tiết kiệm. Closure/history vẫn làm ledger/RAM tăng theo run.

## Lệnh chuẩn bị pilot

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.context_manager_v2.live prepare --run-dir cache/cm4-model-survey-pilot-NEW --reranker-function-id fu-S8RKhdaJennebaBP7lTrH2 --survey-first --profile-timing --catalog-profile compact_catalog_v1 --instruction-profile phase_instructions_v1 --survey-completion-policy model_controlled_v1
```

Function ID là pin trong cấu hình local tại đợt kiểm, chưa xác minh deployment mới. Người dùng/AG chạy inference/deploy; Codex chỉ thực hiện prepare/preflight. Không resume namespace lịch sử với code/policy binding mới. Đối chứng dùng namespace riêng với `--survey-completion-policy full_coverage` và cùng cấu hình còn lại; báo cả failed/retry/unknown usage khi chạy pilot.
