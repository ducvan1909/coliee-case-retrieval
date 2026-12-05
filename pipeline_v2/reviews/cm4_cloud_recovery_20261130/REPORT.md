# Triển khai recovery gen377 — 30/11/2026

Đã triển khai đối soát same-call trong successor riêng, giữ source bất biến. **Chưa deploy hoặc chạy recovery trên Modal**; các thao tác đó do AG thực hiện theo [AG_RUN.md](AG_RUN.md).

## Thay đổi

- `request_reconciled` thay receipt hiệu lực của đúng request unknown, nhận exposure một lần, đặt pending action và gỡ đúng terminal transport failure. Không admit request mới hoặc xóa1189/1190. Original source1190 events vẫn nguyên; child có run header mới và giữ exact semantic events2–1190, kèm source-prefix/header lineage.
- Full replay, incremental runtime, query coverage, delivered spans, guard history và repair boundary đều nhận event mới. Duplicate recovery, sai call/receipt/stop, sai usage hoặc action đã bắt đầu bị bác.
- Source validator kiểm seal/inventory, frozen prompt/token/schema/aliases/model/policy, source refs/hash/offsets và native citation guards. Kết luận vẫn `unresolved` của model cho023642.txt, không bị host đổi nhãn hoặc xác nhận đúng ngữ nghĩa.
- Worker nhận raw call300 rồi thực thi local conclusion trước request model mới và trước cache installation. Nếu action bị ngắt sau started, không tự chạy lại. Không mở rộng thành exactly-once cho external effects.
- Mang32 helper records và16 cache nguyên byte; chấp nhận historical binding chỉ từ manifest nguồn đã pin. Giữ helper cumulative caps23/24, còn7/8. Active effect journal mới tách khỏi effect76 cũ trong archive. Recovered raw và metadata được lưu vào checkpoint mới, không chỉ ở scratch.
- Service/stage `recover-native` và recovery grant riêng gắn source377, không xóa grants cũ. CLI prepare/inspect/owner check/upload/submit/collect có namespace mới và no-resend gates. Collect lỗi giữ usage unknown và scope thực, không ghi0 provider cost.

## Kiểm đã chạy

| Phạm vi | Kết quả |
|---|---|
| Actual1190 history, same-call state, idempotence, invalid bindings, full/incremental parity | 6 PASS /111,405s |
| Grant một lần, carry helper/cache thật, historical bindings, mạng bị chặn | 2 PASS /9,111s |
| Worker thật nhận receipt, normal dispatch conclusion, không gọi model | 1 PASS /133,956s |
| Resume service, progress guard, citation regression | 24 PASS /5,937s |
| Dispatch scope/grant gates, failure collector giữ unknown cost | 3 PASS /0,005s |

36 test riêng biệt đạt. Worker integration dùng real Engine/dispatch/source validators và chặn socket; thay local full-plan scan bằng frozen plan để tránh quét lại corpus nhiều GB. Nó không thay kiểm toàn bộ inventory khi cloud extract. Các lượt test chẩn đoán bị ngắt trước đó đều offline,0 provider calls; không nhận là PASS. Một lỗi đọc manifest bằng hàm đòi sidecar seal đã được phát hiện ở test cache, sửa rồi kiểm lại đạt.

Worker test xác nhận requests300 giữ nguyên, actions294→295, citation decisions100→101, unresolved89→90 và prediction vẫn004268.txt. Invocation mới trong test có0 input/output; campaign floor2.301.944/47.953 giữ, không cộng lại helper cũ. Không kiểm chất lượng COLIEE/gold/F1 bằng test giao thức.

Tester độc lập review code và chạy3 test service/cache PASS14,069s, thêm3 dispatch tests PASS0,006s. Không thấy blocker đã xác nhận trong phạm vi đã kiểm. Tester không chạy full worker acceptance; kết quả worker ở trên do Main thực thi.

Một chỉnh cuối giữ `inherited_prior_allowance` và trình bày `remaining_child_allowance` đúng1029/7/8; enforcement vốn dùng cumulative caps, không đổi allowance. Đã chuẩn bị overlay và plan cuối riêng, giữ overlay/plan trung gian không có admission.

Kiểm nguồn thật cho chỉnh cuối và assertion allowance PASS68,088s. Kiểm riêng spec wiring/code pins và bác altered controller cap đạt; source hashing trong kiểm wiring được thay bằng saved actual proof, không nhận là kiểm source độc lập lần nữa. Tester độc lập review phần allowance bổ sung và xác nhận không reset enforcement.

Kiểm crash bổ sung PASS113,581s: ép lỗi sau nhập exact semantic prefix1190 nhưng trước commit receipt; child giữ terminal cũ, lần hoàn tất sau chỉ thêm một event1191 và lặp lại không thay DB. Đây là kiểm import/receipt offline, không khẳng định automatic resume external action sau crash. Dispatch tests trên **plan cuối** chạy lại3 PASS0,007s. [Validation cuối](validation.json) ghi hashes, phạm vi kiểm và giới hạn.

Bundle cuối SHA `9f6f805280ee903bdb28f204d52eb6c7649049b83a99a827e7edc8dea553304b`,195 production code pins, overlay460.800 byte. Bản cuối kế thừa inventory từ overlay trung gian đã kiểm; chỉ `recovery.py` thay reporting field, đã kiểm đúng hash mọi code và giữ mọi descriptor dữ liệu nguyên vẹn. Không quét size/hash lại46.428 file local cho sửa một field; cloud full inventory verification giữ nguyên. `final-update.json` ghi phạm vi kiểm này. Tar gốc không copy hoặc hash lại toàn bộ ở local.

Plan cuối `cache/cm4-cloud-recovery-20261130-final`: config SHA `d02962e523ed693ef68d30941ddb01e945bcccef7ccd47bf60652af10e09ccc5`, source proof SHA `0994dbd64ab76b1baac78926b70f73a6f87164dd6837ce632b6485c7d5169cf8`, target `cpu-recovery-20261130-01`,0 admission/submission. Kiểm cuối toàn195 code pins, tar overlay và nguồn DB hash đều đạt.

Reviewer độc lập đã inspect **plan cuối** và kiểm AG_RUN/hashes/target/scope sau chỉnh allowance: PASS, chưa thấy blocker cho handoff một lần. Reviewer không chạy Modal hoặc nhận local PASS là actual cloud recovery.

## Giới hạn vận hành

Recovery từ source377 này là bước tiếp tục cụ thể, chưa phải automatic resume mọi run sau preemption. Lỗi giữ owner/grant/checkpoint để kiểm, không tự retry hoặc resend. Owner handover cần operator xác nhận không worker/operator cạnh tranh vì Dict get+pop không phải CAS.

Local source proof và test PASS chưa chứng minh service mới đã chạy thành công trên Modal. Cloud vẫn phải kiểm source/corpus/snapshot và grant trước provider effect. Không có fixed host wait deadline; collect theo cùng call.

Tar dữ liệu12.428.840.960 byte được tái dùng; chỉ upload manifest/base metadata và overlay code khoảng20MB. Không redeploy GPU, đổi model/prompt/reranker/chunk hoặc reingest Qdrant. Codex chưa gọi remote/deploy/inference;0 provider tokens mới.
