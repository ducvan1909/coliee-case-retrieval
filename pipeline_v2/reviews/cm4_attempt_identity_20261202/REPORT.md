# Restart sau preemption và giữ phần chạy đã trả phí — 02/12/2026

Lượt retry692 đã qua lỗi startup và source contract, chạy live thêm45 controller requests hoàn tất rồi bị Modal preempt khi request tiếp theo đang chờ kết quả GPU. Replacement CPU bị guard `Existing grant belongs to another invocation; never resend` chặn trước restore.

**Bản same-input restart trước đây chưa phủ việc ID input có hậu tố delivery/attempt thay đổi.** Code đã được sửa theo định dạng hẹp đã quan sát; giữ nguyên raw IDs và các điều kiện call/config/version/task terminal/cùng app. Code fix riêng không tự khởi động lại CPU call đã terminal.

## Bằng chứng kiểm trực tiếp

- [TaskGetInfo và graph](worker-cause-metadata.json): CPU đầu `ta-01M8TXPVGS9QG6X0VPBZG1C3RR` bị preemption, finished15:43:22+07; replacement `ta-01M8TYRD8GVECFZSV5WRWC6B1R` finished15:43:41+07. Call `fc-01M8TXPTT6X3YX76TCZ5HWPTCS` terminal failure; local collect failure giữ nguyên.
- Export read-only đầy đủ `cache/r142`:142 generations và seals,2.314 blobs/138.150.468byte đã hash-check; sealed tip SHA `0bc54049e7c0693324eb59f31f51d9414dfb92c508cf1bc7945f04f6e3b48743`. Owner snapshot trước/sau download không đổi.
- Restore/replay563 ledger events:141 requests,139 actions; không pending/active action, có1 in-flight request141. Baseline ban đầu95 vẫn giữ, helper18+18 không có RPC mới.
- Request đang dở `1fa14848887d650b7c1cb3d0ac552ef4f0e4a35a60c10f72adbf6523b3853eed`, effect `000128-0e3ede58c1395843`, có persisted GPU call `fc-01M8TYQVXFN6WXT4GFC0TSMAD4`. Effect có liên kết request ID/raw capture seal trước spawn.
- Main lấy đúng GPU call đã có, không generate:6.778 input/116 output tokens, finish_reason stop, model Qwen/Qwen3.6-27B-FP8. Raw canonical SHA `94c205cad6cf53cf1cf44c20498e086810ecf0eafab7d9eeb05baeb26ca24d4c`; raw lưu riêng ở `cache/r142/paid-provider-result.json`. Source effect chưa có returned.json/request_result, không ghi raw vào snapshot nguồn để giả đã commit.

Chỉ số input đầu trong grant có raw `in-01M8TXPTV2V0T68C54MH5YYSK9:1796199902070-0`, call graph dùng base `in-01M8TXPTV2V0T68C54MH5YYSK9`. SDK trả raw ID từ server mà không giải thích suffix. Chưa có raw ID replacement CPU trong evidence, vì vậy **suffix thay đổi là suy luận mạnh từ guard/ba trường còn lại và lỗi tái hiện, chưa có cặp raw IDs trực tiếp**. Không trình bày grammar suffix như bảo đảm SDK chính thức.

## Fix nhận diện

`stable_input_id()` dùng fullmatch `in-[A-Za-z0-9_-]+` với optional `:<ASCII digits>-<ASCII digits>`. Chuỗi colon lồng, suffix tùy ý, Unicode digits, newline hoặc partial match bị từ chối.

Chỉ so base sau khi version, function_call_id, canonical config hash và các trường authorization của grant khớp. Vẫn kiểm trusted current task đang chạy, predecessor đã terminal cùng app; immutable takeover edge chỉ có một successor, stale/superseded task không được nhận lại quyền. Grant/edge giữ raw input ID để audit, không đổi wire schema/version hoặc sửa khóa cũ.

Implementer22 focused restart tests PASS; reviewer độc lập7 claim tests PASS và rà invariants, chưa có defect mới xác nhận. Main [identity_validation.json](identity_validation.json) chạy29 tests không failure/error/skip,27,439 giây, codehash không đổi,0 provider/remote mutations. Ca test retry cũ dùng `:0` giả không đúng grammar được cập nhật thành`:0-0`, không sửa receipt thật.

## Kế toán từ checkpoint

| Mức | Input tokens | Output tokens |
|---|---:|---:|
| Controller reported đã commit |653.799|13.331|
| Controller charged trước settle request141 |662.481|15.379|
| GPU receipt141 đã biết, chưa commit CPU |6.778|116|
| Controller reported sau settle141 dự kiến |660.577|13.447|
| Controller charged sau settle141 dự kiến |662.481|14.471|
| Helper known input đã carry |363.285|0|

Sau settle141, campaign known floor dự kiến1.023.862 input/13.447 output, gồm controller và helper; generation95 vẫn unknown với reserve1.904input+1.024output. Tổng bill/latency chưa biết đầy đủ; không coi failure/preemption hoặc missing usage là tiết kiệm.141 admissions đã chiếm slot; còn968 controller admissions trong cumulative cap1109, helpers còn5 embedding/6 reranker.

## Chuẩn bị tiếp tục phần paid state

Do event382 gắn profile fingerprint/witness spec ban đầu, không tạo header mới hoặc đổi spec để nhập lại từ95. Phương án được review là **host adoption**: control runtime mới nhận quyền chạy sau khi xác minh mọi writer cũ terminal, khôi phục nguyên execution bundle692/spec/paths/ledger/baseline95 và append checkpoint sau142 với binding692. Worker dùng lại persisted GPU call141 trước prepare; không seed source95 hoặc cấp lại allowance.

Giữ cloud-spec, ready grant, header và old fences nguyên byte. Adoption claim/lineage riêng, fixed once fence theo run/predecessor, tách control bundle với execution bundle. Same adoption input restart được dùng các tip mới của chính nó; initial adoption phải pin đúng tip142. Nếu có unknown mới thiếu call ID hoặc state không khớp, không tự áp dụng quyền bỏ generation95 cho request khác.

**[Actual paid-receipt gate](actual_paid_recovery.json) PASS**: checkpoint thật và real Engine/tokenizer với original identity/spec/profile; đọc raw đã tải từ đúng saved call bằng fixture local, không gửi provider. Sau nhận6.778/116tokens, action thực thi một lần:141requests/140actions,reported660.577input/13.447output,charged662.481/14.471,old563eventprefix giữ nguyên và delta restore khớp. Recovery lại không sinh receipt/action thứ hai. Baseline95 và historicalunknown95 không đổi, còn968 new admissions. Helper RPC mới0. Đây là kiểm protocol/replay trên dữ liệu thật, không phải inference lần hai hoặc kết quả cuối COLIEE.

Stage **paid-run-adopt** đã triển khai. Contract dùng snapshot gen142 đã xác minh; saved paths gồm Modal resolved Input Volume path, không sửa thành đường dẫn khác cho dễ chạy. Control mới giữ old execution692 và append checkpoint cùng binding692, không gọi lại old retry claim. Plan968 newcontroller/5embed/6rank, nhưng old worker giữ execution scope1014 tính từ baseline95. Outer result tách control bundle/execution bundle và adoption lineage; native new_delta cũ vẫn tính từ95 và được ghi rõ scope, adoption_delta trừ phần đã commit trước adoption. Receipt141 là phần đã generate trước adoption, không phải provider admission mới.

Guard trước claim/provider đọc đúng saved GPU call và kiểm cả canonical object hash lẫn hash encoding export đã pin. Bản export Windows dùng CRLF, raw Linux có thể LF; code mô tả rõ encoding evidence, không lấy wire bytes giả định. Recovered raw.json vẫn kiểm returned seal theo bytes thực, sau đó parse và đối chiếu object. Thay text mà giữ6.778/116 vẫn bị từ chối. Không tạo returned.json vào source snapshot hoặc bỏ unknown141 theo quyền95.

**[Adoption validation](adoption_validation.json)/[log](adoption_validation.log):63 tests,0 failures/errors,1 Windows symlink skip**,54,128 giây; codehash ổn định,0 network attempts/provider/remote mutations.9 adoption tests gồm lifecycle với DeltaCheckpoints thật; extract/Qdrant/native worker và contract audit dùng fixture để kiểm host plumbing. Nghiệm thu này bổ sung cho actual Engine gate, không tự chứng minh cloud preemption hoặc quality COLIEE.

Review độc lập cuối không còn P1/P2 xác nhận;3 ca trọng yếu PASS2,620 giây: full host lifecycle/saved-result no second runtime, raw khác nội dung trước claim, LF/CRLF không sửa byte. Default predecessor validator đã được Main gọi RPC thật: old CPU terminal/tasks finished, exact142 seal và saved GPU result hợp lệ, CPU idle, adoption fence chưa có;0 provider admission mới và remote writes.

**Đã chốt gói và [lệnh AG](AG_RUN_ADOPT.md)**: control bundle `696b5e6b7328ac4480567c2d`, manifest SHA `696b5e6b7328ac4480567c2d31747f12fb430e5ef64bc5925fed0705a9f47ae6`, package `cache/cm4-prepared/8f4baea773dfe2c99997fba6-1033aadb6851`. Stage paid-run-adopt, remaining caps968/5/6; upload5 files/26.661.741byte, archive upload0. Execution692 và original baseline95 giữ nguyên.

**Preflight chính package này PASS_REMOTE_PREFLIGHT** ngày02/12/2026: workspace vanmmm400/environment main; exact142 seal/old tasks terminal/saved GPU content/old owners/adoption fence/CPU idle đều qua; model_calls0, remote_mutations0. [Ready artifact](READY_FOR_AG_ADOPTION.json) chứa hash liên kết các gate và runbook. AG chạy lại preflight ngay trước deploy để kiểm trạng thái hiện hành.

Codex chỉ read-only RPC và kiểm local, chưa deploy/upload/submit/inference hoặc đổi owner/grants. Giữ các báo cáo run cũ và artifacts; không chạy old submit nữa. Full cloud continuation và chất lượng kết quả vẫn cần lượt AG thật.

## Đơn giản hóa thao tác theo yêu cầu người dùng

Ngày02/12/2026, user yêu cầu nhanh gọn để tập trung hiệu quả. Thêm launcher local và [AG_QUICK](AG_QUICK.md): một lệnh dùng lại package696b đã có, tự preflight/deploy/upload/submit/collect; có saved submission thì chỉ collect. Bỏ thao tác inspect riêng và kiểm gate/hash thủ công trong luồng AG thông thường. Các kiểm tra runtime hiện có vẫn giữ; chưa tối ưu chi phí kiểm nội bộ hoặc token inference. Không thêm remote locks/journals hoặc thay schema; scripts trong reviews không nằm trong code pins nên không cần repack. READY artifact và runbook chi tiết trước đó giữ nguyên để audit.

Nghiệm thu launcher: tester độc lập chạy `.venv/Scripts/python.exe -m unittest pipeline_v2.reviews.cm4_attempt_identity_20261202.test_run_ag -v`,7/7 PASS; mock subprocess,0 Modal/inference. Bao phủ fresh order, path có dấu cách/env, dry-run không ghi/chạy, orphan admission không resend, lỗi dừng chuỗi và collect-only khi có saved call. Dry-run package thật PASS; inspect_package(require_worktree=True) PASS bundle696b sau thay đổi,13 file package giữ nguyên size/mtime. Full remote run vẫn do AG/user thực hiện.
