# Nghiệm thu bản sửa phục hồi CM4 ngày 12/12/2026

Runtime sửa schema release ở nhánh lồng và hướng dẫn compact, lý do khi đóng search query trong passage review, marker generation repair, đọc artifact UTF-8, provider theo cấu hình, cặp RESULT/seal, metadata exit/log, status khi PLAN hỏng và pause ở thời điểm chuyển query case. Preflight kiểm local lexical, sparse postings và shard theo lịch đã seal. Evaluator bổ sung mẫu số complete/partial/chưa xong và shortlist recall khi có gold cùng ledger.

## Bằng chứng continuation thực tế

Run con `selected10-schemafix-20261211` được nhập từ `selected10-fresh-20261211`. Review độc lập đã gọi validate_import, status và evaluate trên artifact thật. Prefix 171 events giữ 43 controller requests, 42 actions, 194.475 input và 4.407 output tokens. Status có 10 query case, drift và artifact_errors đều rỗng. Fence cha trỏ đúng run con. Rehearsal đã seal PASS_OFFLINE_READY, input 4.841 tokens, dựng request 44 mang ID `506303913c4004e693c159096bbe449b9f0eab7a46c511a03d124137af011288`. Rehearsal có 0 controller calls và 0 Modal calls mới. Cost USD 0,01208242832 trong run được bảo toàn. Evaluate hiện có 0 query case được chấm.

Docker Desktop đã được khởi động lại ngày nghiệm thu. Container Qdrant hiện có hoạt động, kiểm read-only snapshot và point count thành công.

Tester độc lập chạy bộ local runtime 40/40 qua. Bộ kiểm train/evaluator và tích hợp context/passage/citation chạy 115 tests, 1 skipped, kết quả OK. Các suite có phần giao nhau. Kiểm Windows atomic replace dùng quyền ngoài sandbox để tránh lỗi quyền trên thư mục tạm.

Quét retrieval thật PASS trong 548,5 giây, kiểm vector shards, sparse assets và lịch 415.693 passages. Bằng chứng local ở `cache/CM4_ASSET_PREFLIGHT_RESULT.json`, bind PLAN hash `d5833b38798ed0e4d417441d3d36fe9a0bac0829070fc142409820e0437fafb8`. Code được lưu tại commit `b428619`, đã push lên origin/main. Sau commit, source pins của run con vẫn khớp.

## Phạm vi còn cần nghiệm thu

Khả năng prepare tự tiếp tục sau mọi gián đoạn ghi chưa đạt. Payload/seal được ghi riêng và copied artifact ghi trực tiếp vào đích. Gián đoạn đúng lúc có thể để lại file thiếu seal hoặc copy dở. Lần chạy sau sẽ chặn theo checksum và giữ evidence. Cần giao dịch staging hoặc journal có fault-injection để bảo đảm hội tụ sau lỗi ghi. Run con hiện tại đã vượt bước import và rehearsal.

Chưa diễn tập reopen sau khi tiêu thụ thêm wave cache trên run con. Kiểm binding và prefix đã qua review. AG cần giám sát mốc request 44 và cache reuse theo [hướng dẫn vận hành](CM4_AG_SCHEMA_CONTINUATION.md).

Gold train hiện thiếu. Các kiểm schema, offsets, provenance và workflow chưa đủ kết luận chất lượng ngữ nghĩa của kết quả tập 10. Giữ metrics null cho đến khi có gold đúng phiên bản hoặc review ngữ nghĩa được ghi nhận. Retrieval policy hiện hành là retrieval_query_plus_attributed_source_v3.

Các file runtime đã nằm trong pins của run con. Đợt sửa runtime tiếp theo cần continuation đã review, bảo toàn lịch sử và cost theo [kế hoạch](plan/CM4_RECOVERY_FIX_PLAN_20261211.md).
