# Query replay: sửa coordinator checkpoint — 04/12/2026

AG đã deploy/submit replay cũ nhưng call `fc-01M90204CR89Y0J40PGG1PTWQK` thất bại trước request model đầu tiên. Codex kiểm lại task/call graph, owners và bảy file state bằng thao tác chỉ đọc; bằng chứng tại `predecessor-proof.json` và `predecessor-state/`.

Nguyên nhân: coordinator truyền trực tiếp `cp.write(label)` cho generation. Sau base checkpoint, Delta yêu cầu danh sách thay đổi và barrier. Lần ghi plan đầu tiên thiếu cả hai nên poison checkpoint; nhánh xử lý lỗi lại ghi checkpoint và che lỗi gốc. Bộ local cũ dùng callback giả nên bỏ sót lỗi tích hợp này.

Đã sửa `restart_service.py`: dùng Registry/barrier cho toàn bộ prepare/generation, kết thúc Registry trước native worker; giữ lỗi gốc khi checkpoint hoặc writer bị poison; checkpoint kết quả cuối chứa cả worker và service terminal result. Không nới hợp đồng Delta.

Retry là stage `query-replay-retry`, run `cpu-query-replay-cpfix-053591-20261204-01`, fence và namespace mới. Trước/sau claim kiểm lại proof cố định: task cũ terminal, call graph không có provider child, failure và toàn bộ state đúng hash, không có takeover mới, target mới chưa tồn tại. Giữ nguyên global owner cũ trong lúc retry, không xóa grant/fence/state cũ. Chỉ kết quả complete/partial có cost xác định mới tạo terminal marker mới rồi giải phóng đúng owner đang giữ; lỗi/unknown giữ owner để kiểm tra.

Nguồn survey vẫn ở checkpoint358: 117 events, 54 choices, 21 nhu cầu search; sinh lại 21 query rồi dual retrieval/review, P10 một chiều. Không chạy lại survey, nhập old cache/decisions, đổi model/top-k hoặc tăng allowance. Cap vẫn 21 generation + 1059 review mới, 46 embedding / 24 reranker; controller tổng gồm 29 historical là 1109. Chi phí model của replay lỗi là 0; CPU run lỗi mất 153,07 giây theo receipt AG. Historical trial 2.155.721 input / 32.913 output được cộng riêng đúng một lần.

## Kiểm tra và bàn giao

70/70 test phù hợp thay đổi PASS (44 restart/Delta/service, 12 handoff/restart edges, 5 coordinator Delta, 9 retry guards); không skip/failure/error. Xem `validation.json`, `package-preflight.json`, `decoder-validation.json`, `READY.json` sau nghiệm thu. Test tích hợp dùng source thật + Delta thật, provider giả; kiểm phục hồi admission/submission/raw/đủ21 query, không gửi lại call, terminal và poison. Exact-package probe chạy generation qua coordinator thật, restore Delta rồi gọi actual worker prepare. Các phép kiểm này chưa chứng minh chất lượng retrieval hoặc inference trên Modal.

AG chạy tại root repo khi `READY.json` đạt `PASS_LOCAL_READY_FOR_AG`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_query_replay_checkpoint_20261204.run_ag
```

Lệnh kiểm seal → inspect → preflight chỉ đọc → deploy CPU → upload immutable → submit một lần → collect cùng call → lấy review/evaluate khi có. Nếu đã lưu submission, chạy lại lệnh chỉ collect; admission thiếu call ID phải dừng giữ unknown. `--dry-run` chỉ in các bước. Không chạy lại lệnh replay cũ để áp bản sửa. Codex chỉ chuẩn bị và kiểm local/đọc proof remote, chưa deploy/inference hoặc sửa owner/grant remote.
