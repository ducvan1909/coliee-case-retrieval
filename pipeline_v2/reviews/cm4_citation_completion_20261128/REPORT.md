# Chuẩn bị chạy nốt án 065831 — 28/11/2026

**`cache/c3full` đã prepare và preflight local PASS, chưa gửi provider.** Người dùng giao “làm đi” sau đề xuất chạy tiếp một án với ngân sách bổ sung; phân công giữ Codex chuẩn bị/local, AG chạy Modal. [AG_RUN.md](AG_RUN.md) là hướng dẫn hiện hành. Không thêm probe/canary, không chạy lại từ survey và không đổi semantic P2.

## Thay đổi đã triển khai

- Thêm `cm4_citation_p3/budget_continuation.py` và CLI `prepare-budget-continuation`: chỉ nhận exact parent `cache/c3c2`, terminal `budget/controller_request_cap`, 508 events/129 requests/124 actions, last receipt success/usage known, không pending/inflight/active. Pin inventory đã audit, cumulative cost, helper/M3 và mọi ancestor; sai trạng thái hoặc drift dừng trước stage.
- Tái sử dụng hàm copy/seed trong `continuation.py`, nhập **507 events** trước terminal stop, giữ action result seq507. Child có run_created/config mới; parent không sửa. Không cài callback vượt lỗi known-length cho profile budget grant. Worker chỉ thêm profile compact đã khai báo, vẫn kiểm raw/policy trước nhận action.
- **Giữ nguyên solver snapshot và baseline so với c3c2**, cả model/prompt/schema/retrieval/reranker/evidence/host/phases. Giữ 31 quyết định, full survey 21.403 bytes nội dung, 4 query/39 cặp/37 candidate, prediction trung gian và refs/hash/offsets. Không import quyết định từ canary hoặc tự relabel unresolved.
- Grant nguồn [allowance.json](allowance.json) được copy/seal/pin trong child; caps phải đúng bộ allowance hữu hạn đã ghi. Delta mới và cumulative/inherited giữ riêng; cjson1 unknown usage và một reservation lịch sử vẫn còn, không reset thành 0.
- Thêm evaluator offline [evaluate_postrun.py](evaluate_postrun.py): chỉ mở gold sau terminal quiescent/result/pins; xuất P/R/F1 full denominator, funnel qua retrieval/pool/scored/shortlist/raw/decision/selection, query state, provenance/hash/offsets và chi phí campaign. Không parse output length để suy action.

## Ngân sách mới và giới hạn

Allowances mới **1.200 controller, 32 embedding, 32 rerank**. Cơ sở: actual 60 controller/3 search; 25 needs còn lại ≈500 lượt, cộng 8 cặp×2 và 4 closures =520; nhân hai rồi làm tròn 1.200. Helper 25 needs +7 dự phòng. Đây là ngoại suy để đặt trần, không bảo đảm tất cả needs có cùng chi phí hoặc whole-case complete.

Fresh controller input 10.200.000/total 11.428.800; payload8.500/output1.024/retry0 giữ. Embed input262.144; rerank reserved78.643.200 theo cùng tỷ lệ envelope cũ. Global fresh1.264requests/89.105.344reservedinput/1.228.800output. Đây là admission bounds, không dự báo token thực hoặc hóa đơn.

Combined native controller **1.329 requests/1.324 actions**, input10.827.749/total12.076.464; embed36/262.483; rerank36/80.748.544reserved. Không cộng thêm helper allowance cũ chưa dùng vào 32/32 mới.

Campaign trước child vẫn **200 controller charged (199 known+1unknown),5embed,4rank**, known1.092.647input/34.120output/7.351.790,802041ms. Grant bổ sung tạo ceilings1.400controller/37embed/36rank=1.473slots; cap gốc ghi nguyên như lịch sử. Cjson1 usage unknown/reserve1/max6.717input/1.024output vẫn giữ. Sau run chỉ cộng **fresh delta** vào known floor; không cộng native cumulative lần hai.

## Kiểm local và preflight

**97/97 test P3 PASS**, 67,642s, [local_unit_tests.log](local_unit_tests.log). Gồm kiểm actual parent, cộng charged usage, reject wrong terminal/unknown/new length, fixed allowance, idempotent seed, lỗi marker, controller/helper reservation boundaries và regression cũ. Năm acceptance tests do tester chuẩn bị trước khi hết quota, Main chạy trên code cuối. Cả implementer và tester sau đó hết quota; Main hoàn thiện code và nghiệm thu, không claim independent final review.

**Disposable integration PASS** bằng frozen constructor/native loop và fake RPC, socket bị chặn: đúng 1 request/action mới → cumulative130requests/125actions, fresh2.254input/30output/125ms;31decisions/fullsurvey/4queries39pairs giữ, exactprefix khớp, reopen không call/event mới, không error-bypass callback. [integration_validation.json](integration_validation.json), [local_integration.log](local_integration.log). Đây chỉ là kiểm protocol/state local, không phải model generation hoặc semantic acceptance. Không chạy fixture trên actual c3full. Hai fixture ban đầu phải sửa harness kiểm thử: copy riêng state trước khi thử unknown (tránh làm bẩn cache) và dùng action có trong schema hiện tại; namespace thử lỗi giữ riêng, không có provider call.

Actual c3full: [validation.json](validation.json) `PASS_COMPLETION_PRE_FIRST_RUN`, execution_ready; **0 admission/provider/fresh request/fresh cost**, first payload **2.254 tokens**. [preflight_inspect.json](preflight_inspect.json) xác nhận một job prepared, không submitted. 507 seed events/31 decisions/full survey/4 queries/39 pairs giữ; unknown external retained, snapshots giống hệt parent. Pre-first-run validator không dùng sau khi job đã chạy.

Chuẩn bị bằng CLI đã thực thi local; [preparation_manifest.json](preparation_manifest.json) và [prepare.stderr.log](prepare.stderr.log) giữ kết quả. Không prepare lại hoặc sửa code binding sau khi bàn giao namespace.

## Điều kiện nghiệm thu thực chạy

AG chạy một job theo AG_RUN, chờ cùng call dù GPU lâu. Stop/error/length/policy/schema/unknown/budget giữ receipt và báo; không tự fork/retry/tăng cap. Khi terminal quiescent có result, chạy evaluator offline rồi báo cả partial và full gold denominator. Một job có thể dừng vì unresolved/partial hoặc trần mới; không ép model kết luận để đạt complete.

Đây là absolute single-case pilot. Chỉ native complete mới là whole-case complete; protocol PASS không là semantic/gold/F1 PASS. Một án không đủ kết luận hơn baseline hoặc hoàn tất G5 multi-query. [Kế hoạch và authorization](../../docs/plan/CM4_CITATION_SINGLE_CASE_COMPLETION_20261128.md).
