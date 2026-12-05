# CM4 — sửa vòng lặp đọc A rỗng, 24/11/2026

Run nguồn `cache/cm4-model-survey-pilot-20261124-165720` chạy code model-controlled survey trên HEAD nền `9f75d5a` cùng working tree. AG đã chạy và STOP sau T25; đợt sửa này chỉ local, không inference/deploy. [Audit read-only](pilot_audit.json) giữ hash mọi artifact nguồn, không sửa ledger, manifests, receipts, result hay semantic review cũ.

## Chẩn đoán từ artifact

- T01 có `[0,927)`, T02 có `[929,1441)`. Sau T02, assessed là `[0,927)` và `[929,1302)`; phần `[1302,1441)` đã được giao nhưng chưa xét. Không gọi toàn bộ phần sau 1302 là chưa đọc.
- T03 (seq 10) thử span hiện hành với full counter **8.896 > 8.500 token**, chuyển sang navigation-only `excerpts=[]`. T04 (seq 14) sau explicit read `[1302,2326)` vẫn unfit (**9.892 token**) và lại packet rỗng. Fallback hướng dẫn `read_query_passages` trong khi catalog mới đã loại tool và query targets.
- T03–T25 gồm **23 request không có raw**, **85.776 input token**, trong tổng **25 request, 95.720 input + 1.448 output**. Không lỗi/retry/unknown controller, không embedding/reranker. Provider latency **185,519 s**, observed transport **387,671 s**; run wall-clock theo trace AG khoảng **419,591 s**. Không lấy stopped run làm tiết kiệm hay suy chất lượng retrieval.
- Model lặp read là hành vi quan sát được, nhưng host không đưa đường đọc tiến được. Lỗi chặn chính thuộc host. `LoopGuard=warn` chỉ cảnh báo, không bảo đảm thoát loop.

Đếm full trước compact là contract `legacy_evidence_plan_v1` để giữ packet baseline, không tự thân chứng minh counter sai. Sửa phải giữ policy baseline và xử lý source-bound subdivision ở nhánh model-controlled, đồng thời giữ exact frozen count/send sau chọn packet.

## Phạm vi sửa

Một đường fit vùng đọc dùng chung cho auto-next, explicit read/skip-before target và current span bị unfit do catalog/state tăng. Khi phải chia, giữ UTF-8 boundaries, requested/offered/pending tuyệt đối, source hash và provenance; phần chưa giao không bị skip hoặc assessed. `survey_browser.read_continuations` cấp ref riêng cho phần đuôi, để model đọc tiếp trước khi có thể đánh giá; không buộc model chốt phần đầu thiếu ngữ cảnh. Chỉ admission mới lưu reading overlay, exposure chờ receipt. Nếu metadata cùng raw tối thiểu không fit, trả unfit không admission/provider call, để runner dừng rõ lỗi context; không lặp packet rỗng và không tự chốt survey.

Fitter ban đầu dùng full counter vẫn chỉ cấp 256 byte ở đầu rồi 6 byte ở tail; [diagnostic](conservative_counter_probe.json) được giữ riêng, **không nghiệm thu như đọc tiến được**. Bản cuối chỉ đổi source fitter của `model_controlled_v1` có renderer sang **`model_survey_rendered_fit_v1`**: thử exact frozen prompt của candidate, accept hoặc chia theo token thực sẽ gửi. Binding gồm InputPolicy fingerprint, config và `survey_read.budget_policy`; final admission vẫn fresh-verify nguồn và render/count/freeze lại cùng body/schema. Chỉ `PromptBudgetExceeded` mới gây chia nhỏ, các lỗi binding/schema tiếp tục bị chặn. Fixture không có renderer dùng conservative fallback được gắn nhãn riêng.

Full-coverage giữ `legacy_evidence_plan_v1`, contract chọn packet và fingerprint cũ. Không đổi model, output cap, reranker, global loop guard, deployment hoặc tăng context cap. Đây là thay evidence-packet policy tường minh của nhánh opt-in, không phải byte-parity cho nhánh đó.

## Nghiệm thu

Production sửa ở `engine.py`, `survey_policy.py`, `prompt_profiles.py`; regression mới `test_survey_read_fit.py` và `test_survey_read_fit_acceptance.py`. Full suite cuối [validation_final.json](validation_final.json): **267/267 CM4 PASS (124,519 s) + 92/92 shared/evaluator PASS (18,961 s) = 359/359**. [Differential cuối](legacy_parity_rendered_final.json) giữ exact baseline 10 stage. [Preflight cuối](preflight_final.json) trên `[0,927)` là **4.919 token**, code/source/exact frozen count verified và 0 controller/embedding/reranker calls; compile khoảng 251 ms, startup source/index khoảng 51,7 s trong lần kiểm có contention. Thời gian test/preflight không là benchmark toàn pipeline. Bản prefix/full-counter trung gian có receipt riêng; số 354 PASS/4.907 token không phải binding cuối.

Các kiểm local đã qua explicit/skip read, current span tăng context, partial tail, UTF-8, preview/admission/restart và compact/phase frozen spec. Nếu minimum source window không vừa, `prepare` trả `status=unfit`, `reason=survey_minimum_source_payload_unfit`, `admitted=false`, `model_requests=0`; live runner hiện có dừng failure `context_unfit`. Không sửa global warning policy để che loop.

Kiểm hồi quy gồm multi-turn catalog growth, snapshot sau T02 trên source bytes thật, explicit read được raw fitting hoặc unfit rõ, pending không mất, preview/admission/restart, UTF-8, no-fit, exact rendered oracle và baseline parity. Kết quả cuối ghi riêng trong receipt mới; các số PASS/preflight ở báo cáo model-survey trước là bằng chứng lịch sử, chưa bao phủ lỗi live này.

Kiểm độc lập dùng snapshot context sau T02 (seq9), giữ bốn gate rows và byte gốc, query ID `021095.txt`, tokenizer Qwen pin; chạy trên Engine disposable. Đây là scripted post-T02 state trigger với tools/retrieval fixture và map dựng từ raw markers, **không phải replay toàn ledger hay toàn live runtime**. Counter full của candidate **9.900 > 8.500**, nhưng frozen compact phase prompt **6.455/8.500 token** nên giao nguyên `[1302,2326)` (**1.024 byte**), không có pending tail. Sau nhận raw, model có thể chọn vùng kế tiếp trước đánh giá; restart giữ đúng vùng mới, không thay bốn gate rows/1.300 assessed bytes. Receipt [pilot_replay_acceptance.json](pilot_replay_acceptance.json) ghi kết quả sau khi mọi assertion đạt. Main chạy lại phép thử và xác nhận raw/count này.

Raw packet của model-controlled có thể lớn hơn bản conservative trước, vẫn trong exact input cap và kích thước region được phép. Vì workload/prompt đã đổi, không lấy chênh token của hai run khác hành động để quy toàn bộ thành speedup. Không hứa rằng sửa empty loop tự giảm số lượt hoặc giữ chất lượng suy luận; profile vẫn experimental.

Chưa xác minh model tự tìm đúng nguồn, lựa chọn dừng sớm, recall/F1 hoặc số request tiết kiệm trong run mới. Pilot AG tiếp theo phải prepare namespace mới do binding thay đổi; không resume stopped run lịch sử và không cần deploy lại worker cho phần host này.

Lệnh kiểm có thể tái hiện (không provider):

```powershell
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_survey_read_fit_20261124/audit_pilot.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_survey_read_fit_20261124/run_checks.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_survey_read_fit_20261124/verify_preflight.py cache/cm4-survey-rendered-fit-final-20261124
```
