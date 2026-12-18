# R2.7e — reconciliation và continuation

Parent bất biến: bundle, journal.sqlite3/WAL/SHM, pins, receipts, aliases và INTENT gốc được giữ nguyên. Mọi kiểm tra DB thực hiện trên bản sao tạm, parent được đối chiếu hash trước/sau và trước mọi thao tác tiếp tục.

## Phân loại

AUDITED chỉ xác nhận snapshot hợp lệ; không cấp quyền gửi.

- BLOCKED_UNKNOWN: thiếu/mâu thuẫn proof, không đủ nguồn độc lập, artifact/WAL/lineage sai hoặc outcome child chưa rõ. Không gửi bất kỳ phần còn lại nào.
- PRE_SEND_PROVEN: đủ proof độc lập trước spawn và capture không rollback. Giữ INTENT cha, lưu quyết định riêng; child thực hiện lần dispatch đầu tiên, retries vẫn0.
- COLLECT_ONLY: call ID đã xác minh. Chỉ đọc receipt local hoặc collect saved call; không submit. Chỉ khi receipt được xác thực và lưu bền vững mới lập phần gửi còn thiếu.
- COMPLETE: đủ153 logical arm,124 physical receipt và29 alias hợp lệ; chỉ lúc này khóa results rồi mở gold.

## Quyền sở hữu child

Một external registry cố định theo trust policy, khóa độc quyền, nhận parent key từ legacy commit + bundle + inventory. Snapshot digest là giá trị được khóa, không là cách tạo key mới. Canonical child path, config/proof/policy/code hash được bind vào claim. Đường dẫn alias, root thứ hai hoặc source drift bị từ chối.

Khởi tạo có claim trước tác động lên child và trạng thái init/READY. Crash trong init chỉ quay lại cùng child/cấu hình. READY thiếu journal/schema/manifest không được sửa hoặc tạo lại âm thầm. Registry đang tồn tại bị mất authority cũng bị chặn, không trở thành registry trống.

External dispatch fence được ghi trước child intent và trước mọi submit; child DB/artifacts phải đối chiếu hai chiều với fence. Rollback child riêng, mất WAL, orphan intent hoặc mất row không được gửi lại. Mất đồng bộ toàn bộ child và trusted registry/storage anchor là giới hạn cần bằng chứng ngoài hệ thống, không hứa exactly-once.

## Mỗi dispatch

1. Re-audit parent snapshot và proof, kiểm registry/source binding và nguồn kế thừa.
2. Dừng nếu bất kỳ outcome child nào INTENT/UNKNOWN; không tự retry.
3. Tìm SUCCESS tương đương bằng c1 signature gồm lineage. Chỉ ghi alias sau receipt hợp lệ, không tạo fake physical send.
4. Kiểm allowance đúng phần thiếu, IDs/calls không trùng nguồn cha/con. Ghi external fence, durable intent và DB INTENT trước submit.
5. Lưu raw receipt, kiểm chính dữ liệu đã lưu và nguồn request, rồi commit SUCCESS. Mọi lỗi/timeout không rõ giữ UNKNOWN cùng reservation.
6. Collect chỉ saved receipt/call ID cùng attempt, có journal latency/error riêng; không submit lại để tìm kết quả.

## Accounting

Parent gốc ghi101 intents,100 receipts và23 aliases. Reservation interrupted89pairs/12batches/39735padded giữ trong lịch sử; quyết định resolution và chuyển trách nhiệm nằm trong child, không sửa parent thành FAILED_SAFE.

Nhánh chưa gửi: child allowance24requests/1827pairs/242batches/1005272padded,6aliases. Tổng125 intent events nhưng124 physical sends; không cấp lại124 requests cho child.

Nhánh receipt recovered: kế thừa call101, child còn23requests/1738pairs/230batches/965537padded,6aliases. Tổng124 intent events/124 physical sends. Failed collects và unknown usage/cost không được biến thành0; raw/padded và inherited/child usage báo riêng, không charge alias lần hai.

## Evaluate

Hợp nhất chỉ từ parent SUCCESS đã kiểm, recovered receipt và child SUCCESS/alias đã kiểm. Alias legacy phải khớp signature cũ trước, rồi có c1 lineage không-null/equivalent; không viết lại signature hoặc receipt cha.

Khi đủ153, lưu results lock gồm binding snapshot/results. Complete-merge evaluator kiểm lại coverage, source IDs/call IDs, vector/tokens/scorer và lineage trước lần đọc gold đầu tiên. Thiếu arm hoặc source không hợp lệ thì từ chối; giữ sort(-score,case_rank,hit_ref), Top10 passages rồi dedup candidate case. Không dùng gold trong audit, proof, planning hoặc execution.
