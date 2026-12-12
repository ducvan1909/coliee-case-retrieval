# Nghiệm thu bản sửa phục hồi CM4 ngày 12/12/2026

Runtime sửa schema release ở nhánh lồng và hướng dẫn compact, lý do khi đóng search query trong passage review, marker generation repair, đọc artifact UTF-8, provider theo cấu hình, cặp RESULT/seal, metadata exit/log, status khi PLAN hỏng và pause ở thời điểm chuyển query case. Preflight kiểm local lexical, sparse postings và shard theo lịch đã seal. Evaluator bổ sung mẫu số complete/partial/chưa xong và shortlist recall khi có gold cùng ledger.

## Bằng chứng continuation thực tế

Run con `selected10-schemafix-20261211` được nhập từ `selected10-fresh-20261211`. Review độc lập đã gọi validate_import, status và evaluate trên artifact thật. Prefix 171 events giữ 43 controller requests, 42 actions, 194.475 input và 4.407 output tokens. Status có 10 query case, drift và artifact_errors đều rỗng. Fence cha trỏ đúng run con. Rehearsal đã seal PASS_OFFLINE_READY, input 4.841 tokens, dựng request 44 mang ID `506303913c4004e693c159096bbe449b9f0eab7a46c511a03d124137af011288`. Rehearsal có 0 controller calls và 0 Modal calls mới. Cost USD 0,01208242832 trong run được bảo toàn. Evaluate hiện có 0 query case được chấm.

Docker Desktop đã được khởi động lại ngày nghiệm thu. Container Qdrant hiện có hoạt động, kiểm read-only snapshot và point count thành công.

Tester độc lập chạy bộ local runtime 40/40 qua. Bộ kiểm train/evaluator và tích hợp context/passage/citation chạy 115 tests, 1 skipped, kết quả OK. Các suite có phần giao nhau. Kiểm Windows atomic replace dùng quyền ngoài sandbox để tránh lỗi quyền trên thư mục tạm.

Quét retrieval thật PASS trong 548,5 giây, kiểm vector shards, sparse assets và lịch 415.693 passages. Bằng chứng local ở `cache/CM4_ASSET_PREFLIGHT_RESULT.json`, bind PLAN hash `d5833b38798ed0e4d417441d3d36fe9a0bac0829070fc142409820e0437fafb8`. Code được lưu tại commit `b428619`, đã push lên origin/main. Sau commit, source pins của run con vẫn khớp.

## Hoàn tất kiểm phục hồi prepare và reopen cache

Entry point offline `schema_prepare_transaction` bổ sung journal ý định và staged publication cho quá trình chuẩn bị. Fault-injection bao phủ payload trước seal, seal ghi dở, copy dở, import, rehearsal, fence ghi dở và hai lần ngắt liên tiếp khi target còn rỗng. Journal kiểm nguồn, đích và proof, giữ evidence ghi dở, chặn artifact khác đã seal hợp lệ, đường dẫn ngoài phạm vi và run con đã có event mới.

Test hàm prepare gốc sử dụng SQLite Ledger thật, ngắt sau commit import và trước marker, rồi chạy lại để xác nhận prefix giữ đúng và không nhân đôi event. Các bước kiểm nguồn và tài nguyên trong fixture này được giả lập. Review độc lập đã kiểm staged evidence để tránh mất phần ghi dở khi ngắt đúng lúc lưu evidence.

Test cache gọi reducer Engine để consume permit, lưu context và events bằng Ledger, rồi dựng lại HiddenCache và CacheRegistry. Permit consumed không còn ready, reconciliation ghi đúng một lần consume. Run con thật được kiểm mở lại riêng với prefix 171 events. Phần consume là fixture offline, run thật vẫn ở trước request 44. AG giám sát mốc này theo [hướng dẫn vận hành](CM4_AG_SCHEMA_CONTINUATION.md).

Module chuẩn bị mới đứng ngoài closure runtime đã pin. Giao dịch ghi mới dùng journal phải được bắt đầu qua entry point này. Artifact hỏng của lần chuẩn bị cũ thiếu journal tiếp tục cần điều tra bằng evidence. Phạm vi kiểm chứng là các điểm fault-injection đã nêu, cùng quy tắc giữ dữ liệu của SQLite và atomic replace trên filesystem.

Sau bổ sung, toàn bộ bộ local runtime chạy 53 tests PASS trong 213,523 giây, gồm 11 test giao dịch và 2 test cache/reopen mới.

Review độc lập chạy lại 13/13 test mới PASS. Entry point có journal đã chạy trên run con thật với socket connections bị chặn, exit 0, PREPARED_SCHEMA_CONTINUATION, giữ 43 requests và 42 actions, 0 controller/Modal calls. Sau kiểm, RUN hash vẫn là `561c1c80829310bd36e4a99c512e2129ea873224b7bbd60f4e59cea66fc79bf5`, ledger 171 events và drift rỗng. Phần hoàn tất được push ở commit `1f36165`.

Kiểm lại ngày 12/12/2026 xác nhận gold train đã có ở `data/task1_train_files_2026/clean_task1_train_labels_2026.json`, SHA-256 `4051ea64cc65153237fc7837329b994b12ba2e4ad8bf197eb8c4f166dbd914e3`. Evaluator báo gold_available=true và gold_cases=10/10. Metrics hiện null vì chưa có query case terminal được chấm, scored_cases=0. Khi có kết quả, evaluator dùng gold để tính precision/recall/F1. Retrieval policy hiện hành là retrieval_query_plus_attributed_source_v3.

Các file runtime đã nằm trong pins của run con. Đợt sửa runtime tiếp theo cần continuation đã review, bảo toàn lịch sử và cost theo [kế hoạch](plan/CM4_RECOVERY_FIX_PLAN_20261211.md).
