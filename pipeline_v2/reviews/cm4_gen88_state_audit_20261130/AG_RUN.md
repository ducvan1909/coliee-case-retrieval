# Kiểm source của deployment CPU cũ, không gọi model — 30/11/2026

Gen 88 đã đủ, audit/replay offline đạt. **Không tải backup, cutover hoặc upload 18 GB lại.** Bản sửa checkpoint đang ở local; **chưa deploy bản sửa trước probe này**, vì cần kiểm đúng deployment đã phục vụ lượt bị lỗi.

## Phạm vi

Probe làm ấm tối đa một container của CPU app cũ bằng `min_containers=1`, không gửi function input. Chạy lệnh Python stdlib chỉ hash/đếm byte các file production Python dưới `/opt/cm4`, so với manifest f128 đã seal, rồi trả `min_containers=0` trong finally và kiểm quiescence. Không import solver, gọi execute/model/GPU hoặc đọc credential/log/prompt. Không sửa Volume/Dict/owner/grant/receipt/budget.

**Có thay đổi autoscaler tạm và có thể có CPU billing/container start; không phải read-only toàn bộ.** Không đặt min container cho bất kỳ GPU app nào. SDK không đọc được previous manual autoscaler overrides; chỉ chạy nếu operator xác nhận không có operator/worker khác và CPU app vẫn dùng cấu hình static min0/max1/window2, không có manual override.

## 1. Preflight

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_audit pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_cpu_source_probe -q
```

Phải đúng `vanmmm400/main`, tất cả apps0tasks/0containers, không operator cạnh tranh hoặc manual scaler override. Nếu không xác nhận được thì dừng và báo, không đổi setting để ép qua. Không in token/env credentials. Audit full100s đã có `audit.json`; không cần chạy lại audit full hoặc tải file nào ở bước này.

## 2. Probe một lần

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen88_state_audit_20261130.cpu_source_probe --confirm-idle-exclusive-default-scaler
```

Flag ghi nhận điều kiện operator ở trên, không cấp quyền gọi model. Output mới `cache/cm4-gen88-cpu-source-probe-20261130`. Source manifest cố định SHA `f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a`, CPU function `fu-jFvyrwfnzo3v2gMypEmJzj`, app `coliee-cm4-full-runtime-v1`. Probe bác deployment có thay đổi sau thời điểm bắt đầu cutover `2026-11-30T06:48:33.330Z`, hay đổi history/function ID giữa chừng. Không đổi code pin theo checkout mới.

Timeout300s chỉ giới hạn chờ container CPU chẩn đoán, không liên quan chính sách chờ GPU/model. Không chạy song song hoặc tự tạo namespace mới nếu lỗi. Khi muốn dừng, dùng Ctrl+C để finally trả scaler về0; tránh hard-kill. Nếu script bị hard-kill hoặc `cleanup.json` báo cleanup chưa xác nhận: giữ artifact, kiểm đúng profile/main/function ID và dùng exact `manual_cleanup_command` trong receipt hoặc hằng `MANUAL_CLEANUP` của tool để trả CPU min0; sau đó kiểm app/container list và báo. Không cancel/stop container hoặc input, không sửa grant. Nếu không thể cleanup thì báo rõ min có thể còn1/CPU có thể tiếp tục tính phí; không báo đã quiescent.

## 3. Báo lại rồi dừng

Báo result/failure/cleanup receipts, app ID/version/time, container ID, source hash record SHA, số file match/mismatch, function stats trước/trong/sau, min0 restore/quiescence và thời gian thực thi. Không dump nội dung source hoặc log dài. PASS phải là `ATTESTED_OLD_DEPLOYMENT_MOUNTED_SOURCE_ONLY_NOT_RECONCILED` với min0/quiescence xác nhận; hash khác, version drift, concurrent input hoặc cleanup thiếu đều không được coi PASS.

Probe PASS chỉ xác nhận source của unchanged deployment hiện tại; không đọc lại memory của container cũ, không tự biến unknown thành success/usage0 hoặc cấp phép resend. Giữ gen88/seq1695unknown/reserve2325/1024, cjson1/dee22, remaining903/7/8, cache10ready/1blocked và grants. Gửi evidence về Codex để chuẩn bị contract pre-effect-aborted/successor riêng; **chưa chạy inference hoặc old recovery**.
