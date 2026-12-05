# AG chạy A/B survey 053591 — 01/12/2026

Người dùng đã giao **“cho ag chạy”** sau đề xuất A/B. Phạm vi: đúng hai run A rồi B trên cùng án 053591, full pipeline khảo sát A rồi tìm B, đánh giá offline sau mỗi terminal. Không chạy C/BM25-local, án khác, smoke hoặc model judge bổ sung. Codex chuẩn bị code/plan và kiểm local; AG deploy/upload/chạy Modal.

## 1. Cấu hình đã chốt

| Arm | Run ID | Thứ tự đọc | Packet | Boundary |
| --- | --- | --- | --- | --- |
| A | `cpu-survey-053591-A-20261201-01` | `source_order` | `single_v1` | `legacy_v1` |
| B | `cpu-survey-053591-B-20261201-01` | `mechanical_need_observe_v1` | `multi_span_v1` | `sentence_v1` |

B dùng điểm cơ học để chọn; BM25 chỉ ghi nhận, không đổi thứ tự. Group 3, primary windows tối đa 2, assessment cap vẫn 3. Cả hai dùng `model_controlled_v1`, cùng một bundle/code/model/corpus/snapshot/chunk/reranker và semantic instructions hiện hành. A là chế độ legacy dưới cùng code kiểm tra, không replay quyết định của run cũ. Phép A/B đo cả gói thay đổi, không tách đóng góp từng thành phần.

Source `053591.txt`, 13.312 byte, SHA `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989`. Đây là án hồi quy đã biết lỗi, không phải bộ đánh giá chất lượng mới độc lập.

Plan local: `cache/sab01/plan.json`; bundle: `cache/sab01-bundle/`. `inspect` xác minh hash code/operator/configs và đúng sáu upload items. Không prepare lại, sửa flags, đổi namespace hoặc rebind plan đã seal khi chạy.

Bundle **`adb4c2465cf4a340f922b0b2`**, manifest SHA `adb4c2465cf4a340f922b0b21af3ecdd6e065617b90700c1cd5b3563fa0431b3`, **214 code pins**. Upload **6 file / 20.488.385 byte**, trong đó overlay 1.167.360 byte. [Preflight](preflight.json) đã kiểm cả hai native specs bằng manifest thực, cùng fingerprint settings/model/snapshot/sources/caps/code và chỉ khác ba survey options; 0 model/deploy calls.

Mỗi arm có ngân sách độc lập hữu hạn: **1.109 controller requests/actions, 23 embedding, 24 reranker**, input tối đa 8.500/output 1.024 mỗi request. Các trần token campaign được giữ từ template hiện hành. Tổng trần hai arm: **2.218 controller / 46 embedding / 48 reranker requests**. Không phải mục tiêu phải tiêu hết; không tăng caps hoặc reset allowance/grant của run 053591 cũ.

## 2. Preflight, deploy CPU và upload một lần

Trong `G:\Git\coliee-case-retrieval`, chạy tuần tự:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run inspect
.\.venv\Scripts\python.exe -m modal profile current
.\.venv\Scripts\python.exe -m modal app list --json
.\.venv\Scripts\python.exe -m modal container list --json
```

Đúng profile/workspace `vanmmm400`, environment `main`, không có operator cạnh tranh, không đổi profile hay env token ngầm. Các lệnh operator cũng kiểm identity. A/B chưa được admitted; global CPU owner phải trống. `submit` kiểm owner/grant và stats trước admission; server có claim nguyên tử. Giữ các grants cũ, kể cả unknown.

Main đã chạy bộ kiểm local cấm network, có actual worker B + Engine/tokenizer/preview/admission và regressions legacy. Xem [validation](validation.json). Hai skip entries thiếu artifact pilot lịch sử; review độc lập cuối không khả dụng vì hai agent hết usage. Không cần chạy lại full tests/CPU gate hoặc thêm model smoke.

```powershell
.\.venv\Scripts\python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run upload
```

Chỉ deploy CPU `coliee-cm4-full-runtime-v1`, endpoint phải vẫn `fu-jFvyrwfnzo3v2gMypEmJzj`. Không deploy GPU/model/embedding/reranker. Upload đúng **6 files**: manifest, base manifest, overlay, archive reference và hai launch configs. Dùng base archive/snapshot đã có; không upload tar/snapshot nhiều GB, không tải full checkpoint, không reingest. Manifest kế thừa hashes dữ liệu; server phải xác minh đầy đủ khi extract trước provider.

## 3. Chạy A, collect cùng call và đánh giá

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run submit --arm A
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run collect --arm A
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run evaluate --arm A
```

`submit` chỉ một lần. Nếu local collect mất kết nối, chạy lại **collect cùng arm/call đã lưu**. Không dùng deadline host để cancel; provider timeout hiện hành giữ. Admission đã có mà thiếu call ID, owner/grant đang giữ, result unknown/failure, source/code/endpoint khác: giữ receipts/usage và báo, không resend/clear owner/grant hoặc mint run ID mới.

A có thể terminal partial vì coverage; giữ nguyên phần chưa assessed. Chỉ sang B khi A terminal `complete` hoặc `partial`, `error=null`, không có unknown token usage/call đang treo, và đã evaluate/kiểm artifact A. Không sửa model decisions/prompt/code theo gold sau A. Script B kiểm saved A và evaluation; server còn yêu cầu marker terminal A của chính bundle này.

## 4. Chạy B và so sánh

Đợi CPU A thực sự idle/scaledown trước B nếu stats còn runner; không reset owner để ép chạy. Sau đó:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run submit --arm B
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run collect --arm B
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run evaluate --arm B
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_ab_20261201.run compare
```

Áp dụng cùng quy tắc unknown/failure/collect. Không chạy C sau B. `evaluate` tải đúng terminal-review blob theo SHA, kiểm candidate source refs rồi mới mở gold local; không thêm model call. `comparison.json` giữ cả partial/errors/retries/unknown, không tự kết luận tiết kiệm. Outputs evaluation là write-once; nếu đã có thì đọc lại, không overwrite.

## 5. Báo kết quả rồi dừng

Artifacts chính:

- `cache/sab01/A/` và `B/`: admission/submission/result; mỗi arm một call.
- `evaluation/A/` và `evaluation/B/`: metrics, funnel, terminal review, survey audit, provenance.
- `comparison.json`: số liệu A/B để đối chiếu.

Báo deployment/version, bundle/source/config SHA, upload bytes, call IDs, status/error/stop reason, whole-case/workflow/semantic status và các việc unresolved. Báo request/input/output/latency/cost **cả toàn run và riêng survey**, gồm retry/malformed/unknown/helper; unknown giữ null kèm known floor, billing USD chưa biết phải nói chưa biết. `phase_first_admission_to_last_receipt_seconds` là khoảng từ admission đầu đến receipt cuối, có gaps/waits, không phải GPU idle hoặc toàn bộ wall time survey.

Thứ tự A rồi B cố định có thể làm trạng thái GPU/cache nóng khác nhau. Ghi cold start/lifecycle nếu quan sát được; không quy mọi chênh lệch latency của một cặp run cho thuật toán survey và không tự purge/deploy GPU để ép đối chứng.

Đối chiếu `survey-audit.json` với nguyên văn A: thứ tự đọc, needs, conditions/ngoại lệ/attribution, raw spans, phần chưa assessed/skip/park. Kiểm lại đoạn [21] bị cắt `risk s` và [25] reporter `D.L` xuống dòng. Host audit không tự chứng minh các needs đủ nghĩa. Đọc artifacts để báo các chỗ A-only/B-only; không dùng model judge mới hoặc đổi nhãn để làm đẹp kết quả.

Gold B chỉ chấm shortlist/selection và P/R/F1, không gán nhãn đầy đủ mọi source need trong A. Ít needs/query hơn có thể là bớt trùng hoặc bỏ sót; ít tokens do partial/đọc thiếu không tự là tiết kiệm thành công. Không kết luận chất lượng COLIEE tổng thể từ một án đã biết lỗi. Sau hai run và báo cáo thì dừng, giữ toàn bộ receipts/grants và kiểm trạng thái idle nếu quan sát được.
