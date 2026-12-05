# Đối soát checkpoint377 và raw call cuối — 30/11/2026

**Kiểm offline đạt; chưa dispatch hoặc resume pipeline.** Checkpoint đã tải đủ, raw call cũ có binding hợp lệ với request gốc. Phần còn phải triển khai là recovery sau preemption, không phải gửi lại call GPU hoặc tải lại checkpoint.

## Checkpoint và replay

Kiểm đủ **1.492 file / 302.576.874 byte**, 514 seal thông thường, không thiếu/thừa/sai hash. Gen377 SHA/seal `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0`. DB SHA256 `4ad9bc69b2ec8afb5fc522fd2cf006f22eb239e27895027f0b9770aed97b662b`.

Replay 1.190 event xác nhận seq1188 admit request300, seq1189 ghi unknown sau `KeyboardInterrupt`, seq1190 terminal `failure/transport_unknown`. Không có in-flight, pending action hoặc active action; final vẫn giữ. Có 100 citation decisions, 89 unresolved; prediction hiện tại `004268.txt`. Chưa đánh giá gold/F1 hoặc chất lượng suy luận COLIEE.

Main đối chiếu 193 code hash của source bundle với checkout: không có khác biệt. Script audit không gọi `Engine.reply`, không dispatch tool và không thay DB nguồn. Đây là replay/audit actual artifacts; chưa phải test tương đương full/incremental của recovery event vì event đó chưa được triển khai.

**3 test cuối PASS / 5,168 giây**: raw thật hợp lệ nhưng DB terminal giữ nguyên; duplicate role refs bị bác; ref ngoài admitted schema bị bác. Syntax PASS. Exact prompt/token parity được kiểm cho call300; không tuyên bố đã retokenize và kiểm lại đủ schema của từng call trong75 lượt thành công trước.

Reviewer độc lập kiểm code/guards và hai hash của script/proof cuối, xác nhận consumption theo durable receipts và thiết kế recovery; không thấy blocker còn lại cho phạm vi audit offline. Reviewer không chạy lại full audit hoặc nhận test do implementer chạy là test tự thực thi.

## Raw call300

Call `fc-01M8MB3VT4B96TA1X6JNY0T9SQ`, request `ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1` đã có raw từ chính call cũ. Kiểm original admission/effect/submission, prompt/schema/manifest hashes, tokenizer parity **6.401 token**, provider model/policy/finish, JSON Schema, wire aliases và source refs/hash/offsets đều đạt.

Model trả `conclude_candidate`, candidate **023642.txt**, need `need-28f767e82d1431a1443aee3d`, relation **unresolved**. Host validator cho kết luận này đạt trong projection đã nhận response ở bộ nhớ. Không đánh giá relation đó đúng ngữ nghĩa và không đổi thành nhãn khác.

| Ref nguồn | Case | Byte offsets |
|---|---|---|
| A | 065831.txt | [16080, 16287) |
| B identity | 023642.txt | [0, 900) |
| B passage | 023642.txt | [12707, 14689) |

Đầy đủ canonical refs/source hashes/text hashes và action trong [audit cuối](audit-reviewed.json). `audit.json` và `audit-final.json` là snapshot trung gian trước khi bổ sung hết validation guards, được giữ nguyên để truy vết. Manifest SHA256 `3bb905c7a5c702a081059dae9e6b0c6089fa60678f42dfb72143b2bf732c778c`; rendered prompt SHA256 `8b65f1e2fc7b3365078cc8520ded6993ffec699b74eee360e0ed57185fab5e2a`.

Provider usage đã biết là **6.401 input / 151 output**, generate function wall 18,978 giây. Reason dài đúng240 ký tự, bằng schema cap; JSON hợp lệ và finish stop. Không có bằng chứng token truncation; không sửa raw reason.

Receipt unknown chưa ghi nhận exposure của response call300. Audit mô phỏng received receipt trong bộ nhớ trước khi kiểm candidate guards, evidence packet và citation refs; DB thật vẫn giữ unknown/final. Bước này không phải semantic action đã thực thi.

Context trong frozen manifest khác durable context đúng một mục progress rỗng cho current pair, do prepare projection tạo: `active_roots={}`, `completed_roots=[]`, `next_offsets={}`, `window_offsets={}`. Audit kiểm đúng pair fingerprint và giá trị mặc định này; bỏ riêng mục đó trên bản sao trong bộ nhớ rồi yêu cầu toàn bộ context còn lại bằng nhau. Hai context hash giữ trong proof; không bỏ qua tùy ý khác biệt progress.

## Đính chính số cache đã dùng

Số liệu AG trước đây “4 cache cũ đã dùng, 0 cache mới” không khớp durable action receipts. Đối chiếu source gate, source need và `dual_retrieval` với cache result cho kết quả sau; reviewer độc lập xác nhận:

| Cache | Materialized | Đã consume từ matching receipt | Chưa consume |
|---|---:|---:|---:|
| Legacy gw3 | 4 | **1** | **3** |
| Wave mới | 16 | **3** | **13** |

Matching action/result của wave mới: 986→987, 1078→1079, 1174→1175; legacy: 874→875. Không có ambiguous match. “Chưa consume” chưa chứng minh lãng phí hoặc luôn có thể dùng với revision tiếp theo. Giữ toàn bộ cache và chi phí, không sửa báo cáo AG hoặc sealed artifacts để thay lịch sử.

32 helper admission/receipt và provider outputs đã được kiểm offline: 16 embedding +16 reranker thành công. Giữ cumulative caps23/24; còn **7 embedding /8 reranker**, embedding259.863 input token và reranker66.469.888 reserved token. Không reset journal hoặc tính lại wave.

## Đối soát chi phí dự kiến, chưa commit

Sau khi recovery đối soát raw call300 hợp lệ, requests vẫn300, actions vẫn294 trước dispatch. Charged input giữ1.379.288; charged output giảm34.621→33.748 do thay reserve1.024 bằng actual151, không phải cấp ngân sách mới. Campaign known floor dự kiến **2.301.944 input /47.953 output**; unknown cjson1/dee22 vẫn giữ. DB hiện tại chưa nhận thay đổi này.

Lượt tải tiếp của AG mất214,876 giây; lần tải thất bại trước431,977 giây, tổng646,853 giây theo hai timer export, chưa gồm mọi preflight. Đây là thời gian chẩn đoán/download, không phải tốc độ inference hoặc GPU billing. Billing chưa biết. Codex lượt này **0 remote calls /0 inference mới**, không đổi production code.

## Việc tiếp theo

[RECOVERY_PLAN.md](RECOVERY_PLAN.md) mô tả event append-only, grant lineage, 16 cache và cumulative budgets cần giữ. Không dùng resume887 cũ cho source377 và không bỏ unknown1189/stop1190. Chưa có lệnh remote resume mới; [AG_RUN.md](AG_RUN.md) chỉ cung cấp lệnh kiểm offline nếu cần xác minh lại.
