# AG: đóng interrupted đúng run rồi chạy đối chứng

User đã cho phép hướng2: ngừng tiếp tục full-case để ưu tiên diagnostic. Không cần hỏi lại để thực hiện đúng gói này. Quyền chỉ gồm archive/terminal markers và nhả exact owner sau kiểm chứng; không gồm deploy, resubmit hoặc inference full-case.

Đọc REPORT.md, EVIDENCE.json, READY.json và VALIDATION.json. Giữ nguyên các checkpoint/grants/fences/callIDs. Không dùng collect_failure.py cũ, không sửa configured_version trong artifact và không chạy recovery launcher để áp code mới cho run v2.

## Kiểm local

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_fullcase_retirement_20261205.run_ag --dry-run
```

Dry-run phải exit0, không RPC. Sau đó AG thực hiện retirement:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_fullcase_retirement_20261205.run_ag --execute
```

Đợi status `FULLCASE_INTERRUPTED_OWNER_RELEASED` và lưu archive/release receipt rồi mới chạy diagnostic. Không tự ghép thao tác `owners.pop` thủ công. Nếu lệnh gián đoạn trước receipt, giữ local archive và chạy lại cùng lệnh để đối soát các bước đã ghi; không chạy lại sau khi diagnostic hoặc task khác đã chiếm slot. Owner khác xuất hiện thì dừng.

## Điều kiện thực thi

Một operator duy nhất, không chạy resume/deploy/full-case đồng thời. Retirement đọc lại remote proof: owner đúng nonce/hash/run; original và successor CPUcalls/tasks/restartchain terminal; checkpoint head2055 không đổi; final controller call SUCCESS/raw đúng request/schema/model. Đọc các cost raw bằng descriptor/hash, ghi unknown có lý do nếu usage field thiếu; không dùng raw của cùng call hai lần.

Archive interrupted và final raw trước release. Marker original chặn native claim; successor bị chặn bởi retained-owner proof khi owner không còn, không được restore owner cũ. Không xóa key nào ngoài exact global-cpu-owner. Nếu gặp mismatch/unknown writer thì dừng, giữ archive/receipts, không đổi proof/runID/reset để tiếp tục.

## Sau khi retirement thành công

Chạy diagnostic guard đã chuẩn bị:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_guard_20261205.run_ag --dry-run
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_guard_20261205.run_ag
```

Giữ nguyên Qwen3.8 và caps32controller+1runtime inspection+56embedding,0retry/reranker. Nếu pins/config drift thì dừng, không sửa READY/pins hoặc chạy wrapper cũ để né. Lần chạy diagnostic đầu là fresh diagnostic đã seal, không import full-case bị đóng.

## Theo dõi và báo cáo bắt buộc

Áp dụng [CM4_AG_MONITORING.md](../../docs/CM4_AG_MONITORING.md): theo dõi và lưu **toàn bộ** log CPU/coordinator/controller/helper/checkpoint/error/unknown, không chỉ dòng cuối. Với diagnostic hữu hạn này không có native agent progress loop:32controller cells độc lập, không diễn giải repetition đã định trước thành loop; output invalid không retry. Dừng ngay source/model/target mismatch hoặc nguy cơ gửi trùng; uncertain collect đúng saved call, không resend. Nếu phải dừng call, chỉ đúng workload/children đã chứng minh thuộc gói, không xóa owner/grant/state.

Trả log/exitcode, retirement READY+plan/archive hashes, snapshot owner trước/sau, archive/markers/release receipt, exact checkpoint/call/task proofs, request/token/provider/startup/host/billing/unknowncost riêng. Diagnostic trả full journal/effects/retrieval và semantic review vẫn pending. Archive full-case mang nhãn interrupted, không complete; chi phí cũ cộng riêng, không bỏ vì dừng.
