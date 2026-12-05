# Sửa parser của probe CPU cũ — 30/11/2026

Probe trước chưa hash được source. Local receipts xác nhận failure, không có result hoặc mounted-source-hashes; cleanup đã trả CPU min0 và xác nhận quiescent. App/function/history trước–sau không đổi, v2 deployed06:45:29Z trước cutover. Sáu receipt gốc được giữ nguyên; hashes ghi trong validation mới.

## Lỗi và thay đổi

`CLIBackend.exec_hash` thiếu dấu `--` trước `python`. Parser Click của Modal1.5.3 hiểu `-I` là option của container exec và dừng trước lệnh hash. Sửa argv thành:

```text
modal container exec --no-pty <ta-id> -- python -I -S -B -c <hash-only-script>
```

Đây là lỗi của review tool do Codex chuẩn bị. Test cũ chỉ kiểm argv/mock subprocess nên không phát hiện grammar của Click. Đã giao tester thêm regression dùng **parser Click thật**, lấy argv từ chính adapter, không invoke callback hoặc gọi remote: tái tạo missing-separator failure và kiểm command tuple sau sửa giữ nguyên flags/script/newlines/quotes.

Không sửa production pipeline, receipt unknown, guard, model, prompt, budget, owner/grants hay checkpoint nguồn. Namespace failed cũ không được ghi đè; lần probe tiếp dùng output `cache/cm4-gen88-cpu-source-probe-20261130-cli2`.

Main chạy **27 tests PASS0,235s**; tester độc lập chạy **27 PASS0,233s** (2 parser,21 probe,4 audit). Parser thật tái tạo chính xác `No such option '-I'` khi thiếu separator và giữ nguyên command tuple/script nhiều dòng sau sửa. Đây chưa phải xác nhận cloud exec/hash thành công.

## Chi phí và giới hạn

Theo AG, lần lỗi wall48,567s, có một CPU container được làm ấm rồi kết thúc, billing chưa biết. **0 function inputs / 0 model calls**, không có GPU generation/token mới. Không xem source attestation là đã đạt. Giữ gen88/seq1695unknown/reserve2325/1024, cjson1/dee22, remaining903/7/8, cache10ready/1blocked và grants.

Kiểm thử chỉ xác minh parser/adapter và cleanup offline. Real managed-loop/grpclib integration và hash probe cloud vẫn chưa PASS; phép thử loop thật trước đó bị sandbox Windows chặn ở self-pipe, không tính thành công. Không tuyên bố đã xác định chắc chắn SDK không được gọi ở lượt controller28.

## Bước tiếp theo

[AG_RUN.md](AG_RUN.md) chạy lại **probe CPU hash-only** sau khi kiểm đúng profile/idle/history và default scaler. Tạm minCPU1 rồi finally trả0, có thể phát sinh CPU billing; không deploy, gọi solver/model hoặc dùng recovery cũ. Probe PASS vẫn chỉ là attestation source của unchanged deployment, chưa tự cấp quyền resend/reconcile.
