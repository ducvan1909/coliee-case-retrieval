# Chuyển toàn bộ runtime sang tài khoản Modal mới

> Cập nhật30/11 sau backup: nguồn đã có local. DB thật1583 events xác nhận request398 có receipt success1583/received và pending local conclusion043919.txt, không có action_started cho request cuối; không dùng request_reconciled hoặc gọi lại model. Remaining931 controller requests/932 actions trước pending dispatch, helper7/8. Cache legacy2/4 và wave7/16 đã consume. Snapshot5.054.873.088 byte đã được Main hash lại khớp. [AG_NEXT.md](AG_NEXT.md) thay bước backup cũ: fence đúng old input → người dùng login mới → verify workspace/environment → deploy và capture4 endpoint IDs rồi dừng. Chưa upload dữ liệu hoặc submit migration. Mô tả “chưa export/chưa phân loại” bên dưới là các gate ban đầu; [báo cáo audit mới](../cm4_gen300_migration_audit_20261130/REPORT.md) ghi kết quả hiện hành.

Người dùng xác nhận tài khoản mới chưa tạo và sẽ đăng nhập sau. Codex chỉ sửa/kiểm local, AG chạy remote. Không tự đăng nhập, đổi profile, deploy hoặc gọi inference. Backup tools đã triển khai; phần cutover/runtime migration dưới đây còn phụ thuộc checkpoint thật và tài khoản đích.

## Trạng thái nguồn theo báo cáo AG

Source `cpu-recovery-20261130-01`, CPU call `fc-01M8N28TZ6B67MDT50NG2YKYSP`, source bundle `9f6f805280ee903bdb28f204d52eb6c7649049b83a99a827e7edc8dea553304b`. Gen300 sealed SHA `b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014`,2.870 file/533.013.483 byte. SIGINT khi tài khoản cũ hết usage. Poll local đã hủy, backend CPU call vẫn pending,0 app task/container theo AG; không nhận pending là terminal.

Recovery377 đã qua source proof, nhận raw call300 và thực thi local conclusion trước provider mới. AG báo98 controller outputs mới hoàn tất,424.864 input/8.422 output,0 helper mới. Known campaign floor theo báo cáo là2.726.808 input/56.375 output; DB/effect98 chưa có local để xác nhận effective receipt/action. Không sửa báo cáo lịch sử hoặc sealed artifacts.

## A. Backup và phân loại trạng thái cuối

1. AG export gen300 và snapshot theo [AG_RUN.md](AG_RUN.md). Nguồn/read-only tools kiểm profile/token override, exact pins, hash/size; không gỡ owner/grants hoặc gửi lại request.
2. Codex đọc DB và bind effect98/raw/frozen manifest. Có thể là admission in-flight, unknown receipt, success receipt/pending action, action_started chưa result, hoặc action đã commit. Không suy ra từ trace thiếu `execute_action`. Chỉ nhánh unknown+transport stop mới phù hợp event `request_reconciled` hiện hành; không ép các nhánh khác vào schema377.
3. Đối soát cache consume từ durable matching receipts. AG ước tính legacy2/4 và wave7/16, chưa phải số local đã xác minh. Giữ mọi kết quả đã materialize và32 helper records.
4. Trước cutover, fence đúng old CPU input. SDK hiện hành có `FunctionCall.cancel(terminate_containers=False)` để hủy input không retry; đây là bước AG cần có audit riêng sau backup/quiescence, chưa thực hiện trong backup read-only. Không xóa owner để giả terminal hoặc stop app rộng. Kiểm lại old latest/seal và không có worker cạnh tranh; nếu cancellation/terminal không xác nhận được thì chưa cấp target execution.

## B. Đăng nhập và xác lập tài khoản đích

Profile chỉ là alias local, không đủ xác nhận account. Capture target workspace, profile và environment bằng CLI/SDK, không lưu credentials. Reject token environment override trong preflight để tránh vô tình thao tác account khác.

Deploy lại3 GPU apps và1 CPU app trên tài khoản đích sau khi migration source đã được kiểm. Giữ app/class/Volume names và model/revision/torch/vLLM/protocol cấu hình hiện hành. Tài nguyên cùng tên thuộc namespace tài khoản mới; không đổi tên model profile theo username vì có thể đổi embedding fingerprint/data key.

Các deployment nguồn:

- Controller: `pipeline_v2/deployments/modal_qwen36_27b/app.py`.
- Embedding: `pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py`.
- Reranker: `pipeline_v2/deployments/modal_cm4_reranker/app.py`.
- CPU coordinator: `pipeline_v2/deployments/modal_cm4_runtime/app.py`.

Hydrate bốn function/method IDs **trong tài khoản mới** rồi seal một execution-target record có workspace/environment, model/protocol/code pins. Chưa có IDs mới trước deployment; không điền placeholder hoặc sửa constants theo phỏng đoán.

## C. Tách historical provenance khỏi execution target

Chỉ thay `MODAL_FUNCTION_ID` không đủ. `worker.py` còn lấy embedding ID từ immutable `cache/gw3/plan.json`; `cache_bridge.py` tạo future wave từ runtime IDs của legacy plan. Cần current target record riêng cho controller, embedding, reranker và CPU.

Giữ nguyên IDs cũ trong raw receipts, old manifests, gw3/wave plans và cache seals. Offline validation dùng model/protocol/source attestation của kết quả cũ, không hydrate old function ID từ account mới. Cache hit hợp lệ theo source/need/closure/decision binding vẫn dùng được; future provider calls và future waves phải bind IDs mới. Registry chỉ chấp nhận historical bindings từ source manifest đã attested, không whitelist tùy ý.

Đây là thay đổi chưa triển khai vào production trong bước backup; phải kiểm gen300 và actual target IDs trước khi tạo spec/overlay thực thi mới.

## D. Dữ liệu cần chuyển

| Tài nguyên | Cách giữ/tái dùng |
|---|---|
| Tar gốc12.428.840.960 byte | Có local, upload sang Input Volume account mới; không pack hoặc embed corpus lại |
| Base manifest và code overlay mới | Giữ chain/digests; target overlay tham chiếu tar thực sự có trên account mới |
| Gen300533MB | Chuyển source generation+seal+toàn bộ files/DB/helper/cache/raw; read-only source lineage |
| Snapshot Qdrant5.054.873.088 byte | Chuyển snapshot+verified.json+source bundle manifest5ac3..., giữ source hash/data key |
| Historical Input manifests9f6f...,da655... | Giữ để kiểm old cache/recovery provenance, không rewrite IDs |
| Owners/grants nguồn | Archive thành foreign-account lineage proof; new Dict rỗng không có nghĩa budget mới |
| HF model caches | Account mới có thể cần tải lại; phân biệt download/cold start với inference mới |

Archive reference cũ trỏ bundle5ac3... chỉ dùng được sau khi account đích thật sự có tar và metadata chain tương ứng. Snapshot discovery cũng cần manifest nguồn đúng dưới `/inputs/bundles/5ac3.../manifest.json` và receipt/snapshot đúng State paths. Không giả có cross-account shared private Volume.

## E. Ngân sách và kế toán

Giữ cumulative controller caps1.329 requests/1.324 actions,10.827.749 input/12.076.464 total. Nếu DB xác nhận398 requests và usage raw98 hợp lệ như AG báo, còn931 requests; action slot phụ thuộc action98 đã commit hay chưa. Chưa gán đây là số đã local xác minh.

Giữ helper cumulative caps23 embedding/24 reranker, đã dùng16/16; còn7/8,259.863 embedding input và66.469.888 reranker reserved. Không reset allowance vì thay account hoặc vì target Dict rỗng.

Cloud spec nguồn gen300 đã có campaign floor2.301.944/47.953 và đã tính32 helper cũ. Chỉ cộng delta98 controller424.864/8.422 và helper mới0 để ra2.726.808/56.375; không cộng lại321.803 reranker input và1.497 embedding input. Hai unknown lịch sử cjson1/dee22 giữ nguyên. Raw call98 known usage khác với ledger receipt/action còn cần đối soát.

## F. Điều kiện trước target inference

- Backup/source proof đầy đủ và old execution đã fence; target workspace/environment đã xác nhận.
- Branch action98 đúng DB, không resubmit hoặc blind redo action_started.
- Full replay/incremental progress, exposure, prediction, guards và effective usage khớp trước/sau import.
- Test cache hit qua account boundary không gọi GPU; các provider calls mới dùng đúng target IDs; old pins/seals không đổi.
- Campaign floor/remaining caps đúng, helper journal/grant idempotent; crash tại import/receipt/action không cấp lại ngân sách.
- Corpus/snapshot/source hashes/data key giữ; model và phases không đổi. Protocol PASS không chứng minh semantic/F1.

Sau các gate này mới chuẩn bị namespace migration mới và lệnh AG deploy/upload/submit một lần. Không dùng `recover-native`377/1029 nguyên trạng cho gen300 hoặc coi backup tools là đã đổi account thành công.
