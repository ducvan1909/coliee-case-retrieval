# Chuẩn bị chạy sau lỗi contract — 02/12/2026

User giao **“làm đi để chạy”** sau khi bản sửa thứ tự audit đã kiểm local. Phạm vi là chuẩn bị một lượt chạy hợp lệ với runtime mới, tiếp tục checkpoint B gen412; Codex không deploy/inference, AG/user chạy cloud. Không cứu hoặc gửi lại CPU call đã terminal.

## Trạng thái đã đọc trực tiếp

Read-only Modal RPC xác nhận:

- Call cũ `fc-01M8TQHZE99JFWHC7FEZ6AZ0HD` trả terminal `HarnessError: Live checkpoint: source changed after contract was pinned`.
- Trusted runtime input ID trong grant là `in-01M8TQHZF2AESWH8DE4P0SP7A5:1796193451510-0`; call graph thể hiện base ID `in-01M8TQHZF2AESWH8DE4P0SP7A5`. Cả hai được pin riêng theo đúng SDK, không sửa snapshot để làm trùng.
- Worker `ta-01M8TTPTF0EEAKQNQ9153XH7KR` đã finished, TaskGetInfo status `GENERIC_STATUS_SUCCESS` (container lifecycle), trong khi call là FAILURE. Không nhầm hai mức trạng thái.
- CPU endpoint idle: backlog/runners/running inputs đều0. Target `runs/cpu-survey-053591-B-continue-20261202-01` thực sự không tồn tại trên State Volume; không chỉ không có sealed generation.
- Cả5 giá trị owner/grant nguồn và2 successor grants đã claim giữ nguyên. Hai successor grants bằng nhau; takeover chain không có successor. Các metadata này ở `cache/lc412-retry/predecessor-inspection.json`.

Việc lấy proof chỉ đọc: lần đầu trong sandbox chờ kết nối đã dừng tiến trình local, sau đó read RPC qua quyền network thành công. Không hủy remote call, không thay đổi owner hoặc model. CPU startup/failed attempt vẫn là lịch sử có chi phí/latency chưa được tính đầy đủ; không ghi nó thành0 chi phí chỉ vì chưa vào model.

## Đường chạy được chuẩn bị

Stage mới **`live-checkpoint-retry`** là retry pre-execution hữu hạn cho đúng predecessor này. Nó dùng cùng targetID vì target cũ chưa có state, giữ nguyên source contract/gen412, ledger95 admissions94 actions và helpers18+18. Trần phát sinh còn **1.014 controller/5 embedding/6 reranker**, reservation unknown95 giữ nguyên. Không đổi model/chunk/reranker/corpus hoặc allowance.

Không xóa hay sửa hai fence cũ. Retry dùng một fixed once fence theo old call và một source-tip grant riêng; namespace không đổi khi bundle thay đổi nên không thể lấy thêm lượt retry chỉ bằng đóng gói lại. Ready grant và outer result có `retry_lineage` gắn predecessor attestation SHA, call/input/manifest/config/source proof.

Trước submit, preflight đọc lại old terminal call, toàn bộ task trong trusted takeover chain, các grant, target absence và CPU idle. Trong server claim, những điều kiện predecessor/grant/target được kiểm trước và sau atomic retry fence. Server không đòi CPU idle bằng0 khi chính nó đang chạy.

Target absence chỉ áp dụng lần claim đầu. Khi Modal restart **cùng input retry đã được xác thực**, target có checkpoint được phục hồi bằng same-input restart; không tạo baseline95 hoặc ngân sách mới từ state hiện tại. Input khác/config khác không được lấy lại retry fence.

Old graph taskID có thể rỗng hoặc được best-effort metadata điền đúng trusted terminal task về sau; các biểu diễn này được chấp nhận hẹp. Call/input/status/children và taskchain vẫn kiểm, TaskGetInfo là bằng chứng writer lifecycle. Source code đọc old launch dùng cả raw-file SHA và canonical config fingerprint riêng vì hai hash này khác nhau.

## Bản sửa có trong code được đóng gói

- Source helper audit đọc admissions theo relative-path order; giữ nguyên pinned `RPCJournal.usage` và strict equality, có diagnostic paths/hash khi lệch.
- Deploy command dùng `modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app`.
- Retry service và dispatch/handoff kiểm predecessor proof và một lần retry; worker, model prompt và source contract không đổi hành vi ngữ nghĩa.

Pure predecessor attestation đã validate từ dữ liệu RPC thật, snapshot SHA `ca486f700f7028d4aa01bffebc22018647bd2551cfb5c57aae3c0f061ab9ae32`. Old launch raw-file SHA `2e981581ac0a7668c9aa109ef82e1c99b5f0aa1b1e262010702226e31e36649c`; canonical fingerprint `66f81822d679448fade4421c2f065d5e50b6ee043a213a896d5ea7820806af3f` khớp worker grant.

## Kiểm chứng và áp dụng

[retry_validation.json](retry_validation.json)/[log](retry_validation.log): **53 tests,0 failures/errors,1 Windows symlink skip**,61,061 giây;0 network attempts/provider/remote writes, codehash không đổi trong lượt. Phủ retry evidence/target/grants, same-input takeover, handoff/module deployment, stable source audit và generic restart.

Review độc lập cuối:7 retry tests PASS6,572 giây; thêm ca đổi manifest/call/input sau claim đầu bị chặn, fence đầu giữ nguyên. Reviewer kiểm code trong bundle khớp working tree, source contract nguyên vẹn, stage dispatch và lineage đúng; không còn P1/P2 xác nhận trong phạm vi review. Reviewer không RPC/deploy/inference; kiểm preemption trên cloud và chất lượng COLIEE ngoài phạm vi này.

Bundle mới `6920525583f690949cdc44a9`, manifest SHA `6920525583f690949cdc44a9fe045517d99e10922f1359d14e00cbc8e402460c`, package `cache/cm4-prepared/d70f011579431138b3a0f56b-887cc9818145`.225 code pins,5 uploadfiles23.223.476byte/overlay1.372.160byte, dùng base archive có sẵn. Plan SHA `2f668522a1e35aeccca705779f5309bd4a1d9d07b5c018302e27c568211ff72b`, launch SHA `9c72186687209ae0b0fba7d7594887d75c9d3a877965dcdb0c713d1df2c1c015`. Gói chứa đúng module deployment command và runtime audit fix; không sửa gói9f37 cũ.

**[Remote preflight của gói đã seal](retry_remote_preflight.json) PASS** do Main gọi read-only; default service predecessor validator cũng đã kiểm RPC thật và PASS. CPU idle, target vắng, retry fences chưa dùng;0 provider calls/remote mutations. Trạng thái này phải kiểm lại trước deploy/submit vì có thể đổi.

**[Actual-worker gate trên bundle cuối](../cm4_live_continuation_20261202/actual_approved_prefix_6920525583f6.json) PASS**: source379 events được nhập nguyên sau header mới; bootstrap382 events,95 admissions94 actions và charged465.531input/10.872output giữ; historical unknown95 còn, operational unresolved0 sau bootstrap. Helpers18+18, delta restore giữ nguyên ledger/counters. Real Engine khởi tạo request96 ID `16133ec3e4d3dd3d7b383a7c6c2109284d239eb491bcc61bc63074af8e697374`, input1.904tokens;0 provider calls. Campaign known floor826.912input/9.848output và new known floor0/0 khớp; tổng usage95 vẫn unknown/reserved. Bài kiểm local khoảng310 giây, không phải một lượt inference hoặc cloud preemption test.

**Đã sẵn cho AG chạy [AG_RUN_RETRY.md](AG_RUN_RETRY.md)**: kiểm gate/inspect → preflight đọc lại → deploy CPU bằng module mode → upload5files → một submit mới ở stage retry → collect saved call mới. Cú pháp5 PowerShell blocks đã parse thành công. Gói9f37 và mọi receipt/fence cũ giữ nguyên; không dùng old submit. Chưa có deploy/upload/submit/inference hoặc ghi owner remote bởi Codex. [Báo cáo lỗi và bản sửa](REPORT.md), [source-contract validation](validation.json).
