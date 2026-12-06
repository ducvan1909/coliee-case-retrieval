# Source-need decision policy — triển khai và gói AG 06/12/2026

## Kết quả local

Đã triển khai policy opt-in `source_need_decision_v1`, ghi kế hoạch đầy đủ tại `pipeline_v2/docs/plan/CM4_SOURCE_NEED_DECISION_POLICY_20261206.md`, chuẩn bị24paired requests để AG chạy Qwen3.8 và chấm. Không có ví dụ trong prompt policy mới. Không deploy/inference/remote RPC từ Codex.

Policy mới tách nhu cầu nguồn, đủ để bắt đầu tìm và xác nhận candidate identity. Tên bị suppress không tự chặn search; citation hiện diện không tự thành no-search. Need-more-context phải nêu thiếu gì/ảnhhưởng/vùng đọc, phân biệt chưa được giao với thông tin vốn mất trong nguồn. Không hostregex để ép semanticdecision, không schema mới, không đổi fallback flags hoặc sourcegate/provenance.

## Thay đổi code

- `experiments/cm4_source_need_decision/policy.py`: version/guidance/toolguidance, thay câu hướng dẫn gây hiểu lầm trong registry opt-in. Legacy defaults giữ nguyên.
- `context_manager_v2/prompt_profiles.py`: InputPolicy/registry nhận tùy chọn policy, bind fingerprint/version, overlay survey/resolution/full/recovery và assessment tool descriptions trước compact rendering.
- `context_manager_v2/live.py`, `experiments/cm4_modal_runtime/worker.py`: đọc explicit session option. Không đổi current configured default/deploy; đây là khả năng opt-in ở các factory native, không tuyên bố runtime đang chạy đã được nâng cấp.
- `experiments/cm4_source_need_decision/`: native fixture, pairedprepare/run/collect/report/evaluate, actual native hostdispatch, tests và decoder audit. Không gọi search/candidate backend.

## Phép đo được đóng gói

Run `source-need-qwen38-policy-20261206-01`;12packet từ query cases053591/036378/009880, baseline/treatment.4search-ready,4contextprobes,4no-sourcecontrols. C01–C03 giao nhau/correlated, không12samplesđộc lập. Reviewer labels là assistant hypotheses, không gold và không đưa vào model.

Cả haiarms dùng cùng literal windows/focal text/physical paragraph map, selectors/schema/sampling/outputcap và compact_catalog_v2 với toàn offered native actions. Chỉ policy instructions và tool descriptions liên quan khác. Policy mới tăng504inputtokens/cell; baseline tổng59.322, treatment65.370, tổng124.692inputtokens. Min/max thực4.638..5.735, dưới nativeinputbudget; outputcap1.024/request, tổngoutput allowance24.576. Trần24generation+1runtimeinspection,0retry/embedding/reranker/deploy. Qwen3.8-27B-FP8 pins dùng snapshot deployment đã có; AG inspect exact runtime trước generation.

Fixture cố định delivery ban đầu bằng subclass chỉ dùng cho đối chứng, vẫn gọi native fitter/catalog/Engine.dispatch. Không full-case replay: model chọn một action/cell. Read/skip/closure là alternative action, không được coi là source decision, không execute để giả đã đọc context. Assessment đi qua Engine.step thật; report giữ proposedaction, flags explicit/fallback, effective sourcegate, rejected/coercedfeedback và side-by-side review_tasks. Host reject không làm mất cell/chi phí hoặc ngừng các cell độc lập khác.

Đợt2 tốiđa16additional follow-upcalls **NOT_READY_REQUIRES_STAGE1_REVIEW**,0admitted. Chưa triển khai sequence context resolution. Query-case context BM25/dense nằm ở mốcLÀM SAU, chỉ xem xét sau kết quả đánh giá policy; không có context_query/toolcontextretrieval mới trong code này.

## Kiểm chứng đã thực hiện

- Main chạy20tests PASS: policy/default parity, native flags/fallback, partial paragraphs, no labelleak, exactsource/focus delivery, factoryoption routes, actualreport reject accounting, ownerpreflight/collect và shared onceeffect reuse/tamper/uncertainnoresend.
-17tests hồi quy promptprofiles/model-surveyprompts/sourcegate PASS.
-Reviewer độc lập19tests ở checkpoint trước PASS; final freeze kiểm24native cells: source windows đúng declared, focal fullydelivered, native schema giống mỗi cặp, treatmentguidance/toolguidance hiện và baselinekhônghiện, khôngexpectedlabelsleak. Actualrequestmax5735.
-Reviewer lấy prompt_profiles.py trước thay đổi từ immutable pairedfresh overlay, verifySHA từ PREPARATION.source_pins;8so sánh exactrenderedpayload/tokens/frozenspec PASS cho legacyfull/survey/resolution/recovery. Không chỉ so currentdefault với currentexplicitlegacy.
-Actual CPU XGrammar0.1.33:384accept/rejectcases qua7schemaunique,0mismatch, bind final PLANfingerprint trong DECODER_AUDIT.json. Boundarychecks không exhaustive mọiJSONserialization và không chứng minh semanticquality.

Lỗi fixture đã phát hiện/sửa trước seal: automatic survey read từng làm C04lộlead-in và mấttail. Fixture hiện reject mọi visiblewindowdrift/focaltextundelivered và giữ C04đúng[9212,9918). Fullcatalogrepresentation ban đầu làm treatmentC04unfit; cả haiarms chuyển sang cùngcompactv2, không tăngcap/giảmcontext. Các lần chuẩn bị khôngđạt không có providercalls và không dùng làm executionplan.

## AG thực hiện và đánh giá

Dùng `AG_PROMPT.md` làm prompt giao AG, lệnh tại `AG_RUN.md`. Dry-run0RPC rồi ownerread-onlycheck trướcjournal/provider; owneractive khôngclear. Savedcallcollect/reuse, admissionwithoutcallIDunknown khôngresend, invalidđược tínhchi phí. Reporttách startup/VRAM/runtimecollection/generation/costunknown; không semanticPASS tựđộng.

AG phải chấm từngpacketpair theo REVIEW_RUBRIC và sourceevidence, nhất là suppress-onlyrefusal, citation-presentno-search, false-searchcontrols và unnecessarycontext. Contextprobes cho phép search có căn cứ; không épneedmore chỉ vì thiếu tên. Chưa đọc tiếp thì resolution ghi not_measured. Unknown/invalid giữ denominator. Không automaticPROMOTE policy/default, full-case/F1claim, retry/deploy hoặc chạyđợt2 sau khi thấy24cellscomplete.

## Giới hạn

Local schema/provenance/parity PASS chưa chứng minh model tuân thủ policy. Policy có thêm inputtoken cost nhưng không thêm modelcallproduction. Lỗi attribution/querygrounding quan sát trước đây chưa được sửa riêng hoặc chứng minh đã hết. Các run đã seal giữ pin cũ; việc sourcefile thay đổi có thể khiến wrapper lịch sử kiểm drift và dừng, không chỉnh READY cũ để ép dùng code mới. Chưa có semanticquality result hoặc inference từ gói mới này.
