# Audit gen300 để chuyển tài khoản Modal — 30/11/2026

Backup đã có local. DB thật xác nhận request cuối **đã success/received nhưng action chưa chạy**. Không cần gửi lại model hoặc tạo receipt `request_reconciled` mới. Việc chuyển tài khoản chưa thực hiện.

## Kết quả từ DB và raw

Source `cpu-recovery-20261130-01`, generation300 SHA `b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014`. Có1.583 event:

Full audit đã PASS:2.870 file/533.013.483 byte,907 conventional seals,0 thiếu/sai/thừa. DB SHA `b28036033d5f410a416c17b8b07284bcbb2d16464131e5646c502dc19ccb9f08`. Canonical event-prefix SHA `e706cbed7c3c892ce2fb412934743a8df8c0f94bec30ef5f9a81e90ff481ab2f`.

- Seq1582: admit request398 `3326113e3662912520e94e043ad5218c51a53a07da3b3ae2b100f8176cd3707e`.
- Seq1583: receipt success, received_response=true, schema passed; call `fc-01M8N7R9G7FZW1P9X4TP338STQ`.
- Chưa có action_started/action_result cho request này. Không in-flight, active action hoặc final; có đúng pending action `conclude_candidate`, `cites_other` cho043919.txt.

Raw cuối có6.959 input/136 output, finish stop. Schema/wire aliases/receipt/model policy/call binding và source refs đã đối chiếu; tokenizer recount cho request98 khớp6.959. Offsets:

| Vai trò | Case | Byte span |
|---|---|---|
| A | 065831.txt | [12878,13146) |
| B identity | 043919.txt | [0,1211) |
| B passage | 043919.txt | [21827,22693) |

Đầy đủ hashes, refs, raw bindings và cost trong [audit.json](audit.json). Đây là host validation, không xác nhận model kết luận đúng ngữ nghĩa hoặc gold COLIEE.

Context durable khác frozen prepared context đúng empty progress entry cho current pair. `Engine._sync_missing()` tái tạo đúng entry này; review độc lập đã kiểm bằng actual context. Không cần sửa accepted receipt hoặc tạo event ghi nhận exposure lần nữa. Normal `execute_pending` phải chạy kết luận local trước model request mới sau import.

## Kế toán và cache

Effective ledger có398 requests/392 actions,18 tool calls; reported=charged1.804.152 input/42.170 output, unknown_receipts0. Current citation state141 decisions/125 unresolved, prediction004268.txt; pending action chưa làm thay đổi các số này.

98 provider outputs mới:424.864 input/8.422 output;97 action đã commit. Cả32 helper records được carry nguyên byte,0 helper mới. Campaign source spec đã bao gồm helpers cũ và raw call300; chỉ cộng delta98 controller để ra **2.726.808 input/56.375 output**, không cộng helper32 thêm lần nữa. Unknown lịch sử cjson1/dee22 vẫn giữ riêng.

| Còn lại trước pending dispatch | Giá trị |
|---|---:|
| Controller requests | 931 |
| Actions | 932 |
| Controller input | 9.023.597 |
| Controller total tokens | 10.230.142 |
| Embedding requests / input tokens | 7 /259.863 |
| Reranker requests / reserved tokens | 8 /66.469.888 |

Pending local dispatch thành công sẽ dùng một action slot, không dùng request mới. Chưa thực thi action đó trong audit.

Durable cache matching, được reviewer độc lập xác nhận: legacy4 materialized/2 consumed/2 chưa; wave16/7 consumed/9 chưa. Không ambiguous matches. Cache chưa consume chỉ dùng khi current need/closure/decision/source binding vẫn khớp, không bảo đảm mọi cache còn phù hợp với revision tương lai.

## Phạm vi kiểm và giới hạn

Main đã tính lại SHA toàn snapshot5.054.873.088 byte, khớp `d224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7`, cùng verified receipt và source manifest;13,474s. Audit script ghi riêng rằng nó chỉ kiểm snapshot size/metadata, không claim đã tự hash5GB lần nữa.

Review độc lập đã đọc DB, phân loại request98 và kiểm raw schema/aliases/3 source refs, usage/caps và cache consumption. Audit Main kiểm toàn bộ inventory và98 captures. Tokenizer recount chỉ làm cho request98, không nhận là retokenize98 requests. Ba lỗi giả định của bản audit đang viết đã được sửa trong review tool, không phải sửa dữ liệu nguồn: special generation.sha256 trỏ generation.json; wire search_cases_by_issue được host translate thành search_corpus; menu source permits được ưu tiên bởi paid cache trước cap5.

4 test phân loại/translation PASS7,271s, gồm đối chiếu actual5 search translations và bác foreign gate. Source DB/sealed artifacts giữ nguyên;0 remote/Modal/inference/dispatch. Backup thời gian AG báo: checkpoint1.105,793s và snapshot359,437s, tổng timer1.465,230s; wall CLI/provenance checks khác phạm vi. Billing unknown, không coi backup time là model tokens hoặc inference speed.

Tester cuối review phép translate5 searches với engine/cache adapter, source pins và guard tools, không thấy blocker trong phạm vi đã kiểm; không chạy lại inventory full audit. [Validation](validation.json) pin code/proof hashes và ghi rõ việc nào Main kiểm, việc nào reviewer kiểm. Source fence, target login/deploy/capture và migration thực tế đều chưa được Codex chạy.

## Bước tiếp theo

[AG_NEXT.md](../cm4_modal_account_migration_20261130/AG_NEXT.md) chỉ chuẩn bị chuyển tài khoản: fence input cũ với audit, user login, xác minh workspace/environment, deploy bốn app và capture IDs metadata. Chưa cho submit pipeline account mới. Cần adapter migration1583 giữ accepted pending receipt/exposure/cost nguyên và current execution target IDs tách historical provenance trước khi chuyển dữ liệu/chạy tiếp.
