> Superseded as an execution entrypoint by [CM4 completion report](../cm4_completion_20261203/REPORT.md). This file records the earlier local checkpoint; do not use its old package to submit the final consolidated runtime.

# Nâng allowance fresh CM4 —03/12/2026

User yêu cầu “nâng allowance lên”. Thay đổi này áp dụng cho fresh dual reason+source; Codex chuẩn bị code/gói và kiểm local, không inference/deploy/submit.

| Thành phần | Trước | Sau |
|---|---:|---:|
|Embedding requests|23|46|
|Embedding input tokens|261.360|522.720|
|Reranker requests|24|24|
|Reranker reserved pair tokens|74.842.112|149.684.224|
|Controller requests|1.109|1.109|

Hai query khác nhau mỗi need cần tối đa hai embedding requests. Mức46 giữ năng lực tương ứng23needs của allowance source-only cũ. Reranker vẫn gọi một lần/need sau fusion; ngân sách token tăng để có dự phòng khi nhận leads từ cả hai nhánh. Đây là trần, không tự tăng số calls thực tế.

Profile mới `cm4-consolidated-runtime-v2`, helper allowance `cm4-fresh-dual-helper-allowance-v1`, request file v2. Không đổi caps8500/1024, top-k, top10passages, model/corpus/chunk/reranker hoặc controller token budgets.

## Cách áp dụng

- Fresh builder lấy bản sao base budgets rồi áp allowance mới; base manifest vẫn giữ23/24 và token budgets cũ.
- Settings, spec, campaign remaining counters, service grant, helper journal và plan/inspect phải cùng effective allowance.
- Giữ nguyên RUN và once GRANT_KEY. New package thay gói chưa admitted; không tạo quyền submit thêm. Existing journal đổi limits vẫn bị từ chối; không clear owner/grant/unknown hoặc nâng allowance cho paid continuation.
- Gói cũ và requestv1 giữ để kiểm tra/collect. Old sealed plan phải derive theo descriptor đã seal, không theo constants mới trong checkout.

[Authorization](AUTHORIZATION.md). [Protected baseline](protected-before.json) gồm8paths: old prepared package, base/config manifests, old paid complete và historical adapter.

## Kiểm local và gói bàn giao

- Implementer: 22 focused tests, 0 failure/error, 1 skip; bổ sung float regression rồi chạy lại 4 profile tests PASS.
- Independent runner: **9/9 tests PASS**, 0 failure/error/skip,53.215s. [Receipt](independent-receipt.json), [log](independent.log). Đã kiểm lại8sourcehashes vẫn khớp receipt.
- Kiểm request46/47, token boundary522.720/522.721 và149.684.224/149.684.225; grant cũ chặn new profile; old sealed collect giữ caps23; frozen plan không đổi nếu defaults tương lai thay.
- Review phát hiện và sửa float aliases (ví dụ46.0) được dict equality chấp nhận; spec/service/profile hiện chặn ngay trước worker. Plan/inspect lấy descriptor đã seal thay vì defaults hiện hành để giữ collect compatibility.
- Gói cuối: `188531034f82aeabdb3a4ec9-97637f2e8053`, bundle `6a02714926cf58b78c4f0bcf`; 5uploadfiles/20790700byte, reuse base12.4GB, không copy/upload lại archive. [Package và argv](prepared.json).
- Lần prepare đầu bị source-drift guard chặn khi fix validator đang được áp dụng; giữ partial package, không sửa hoặc publish nó. Final package được đóng sau freeze. [Attempt record](prepare-attempts.json).

[Runbook AG cố định](../../docs/CM4_AG_RUNBOOK.md): inspect → read-only preflight → CPU deploy bằng module → upload → one submit → collect cùng saved call. Local prepare/preflight không chứng minh remote owner trống hoặc chất lượng COLIEE tăng. Codex không gọi deploy/upload/submit/inference; remote state chưa được refresh trong lượt này.

## Gate cuối trên đúng gói

**PASS_CLOUD_FRESH_CASE_PREFLIGHT**, 4526/8.500 input tokens, 58.996s. Real Engine/tokenizer/index, network bị cấm; 0 provider calls. Helper journal thực nhận đúng46/24 requests,522.720 embedding input tokens và149.684.224 reranker reserved tokens; logical items tương ứng46/24. Không mock sparse load_plan trong gate này.

Kiểm231production code pins khớp package; cả8protected paths giữ SHA/size. [Actual receipt](actual-fresh-preflight.json), [READY](READY.json). Lỗi ở script hậu kiểm đầu tiên chỉ do thiếu `max_logical_items` trong expected shape; đã sửa script, giữ workdir cũ, chạy lại bằng workdir mới, không sửa production hoặc gói đã seal.

Local gates hoàn tất. AG/user có thể dùng package mới qua runbook; chưa có remote preflight/deploy/inference trong lượt này.
