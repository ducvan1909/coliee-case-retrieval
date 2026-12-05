# Thu SDK PIPE thay CLI printing — 30/11/2026

Probe cli2 chưa attest source. Receipts local xác nhận ValueError failure, không có mounted-source-hashes/result; cleanup đã trả CPU min0 và xác nhận quiescent, history/function trước–sau giữ nguyên. Theo AG, cli2 wall46,609s, 0functioninputs/modelcalls, có CPUwarm/billingunknown. Cùng cli1 wall48,567s: tổng hai lần lỗi wall95,176s, không quy tổng wall thành billable CPUtime. Không sửa/ghi đè hai namespace cũ.

## Lỗi xác nhận và điều chưa biết

Installed Modal1.5.3 `cli/container.py` nhánh no-pty dựng STDOUT reader rồi chỉ await process.wait và bỏ qua exit code trả về. `io_streams.py` STDOUT reader in bằng task nền không được join trong nhánh đó. Vì vậy CLI return0 chưa chứng minh lệnh remote thành công và không bảo đảm stdout đã được thu đủ. **Nguyên nhân actual cli2 thiếu marker chưa xác định:** có thể mất output hoặc remote command lỗi cùng stderr bị mất; adapter cũ không lưu output nên không chốt được từ source SDK alone.

SDK PIPE reader còn chuyển ExecTimeoutError thành EOF/partial bytes. Chỉ đổi stdout=PIPE rồi đọc chuỗi cũng chưa đủ: một marker có vẻ hợp lệ vẫn có thể đến từ stream timeout.

## Thay đổi

Chỉ sửa review tool và kiểm thử. Metadata app/history vẫn qua CLI; exec_hash gọi SDK TaskCommandRouterClient + _ContainerProcess với stdout/stderr=PIPE, text=False, Python-I-S-B và command argv trực tiếp, không shell/CLI parser. Dùng Modal synchronizer managed loop; đồng thời đợi cả hai read và wait. Router wrapper giữ bytes có giới hạn, đánh dấu clean EOF và bắt lỗi trước khi SDK nuốt timeout.

`hash-exec.stdout.bin`, `hash-exec.stderr.bin`, `hash-exec-receipt.json` ghi bằng exclusive create **trước validation**: SHA/bytecount, actual exit code nếu có, phase/errorclass, stream complete/error flags, exec ID/start-attempted/timing. stdout tối đa200.000bytes/stderr64.000bytes. Partial/oversize/invalidUTF8/timeout/nonzeroexit/missing-or-duplicate nonce marker đều không được nhận là proof. Không lưu exception message/locals/env/token. Lệnh chỉ hash source; không đọc model payload/log/credential. Nếu handshake/start thất bại chưa có bytes, receipt vẫn giữ phase/error và output rỗng; mất return của start không tạo automatic retry.

Cleanup min0/quiescence vẫn finally, không stop/cancel input/container. SDK có retry vận chuyển nội bộ cùng exec ID; tool không retry probe hoặc gửi function input/model. Không đổi production checkpoint fix, receipt seq1695unknown/reserve2325/1024, cjson1/dee22, budget903/7/8, cache10ready/1blocked hoặc grants.

## Kiểm chứng local

**41 tests PASS0,386s**:14 mới dùng real Modal _ContainerProcess và PIPE reader với fake router,21 probe,2 historical parser regressions,4 audit. Bao gồm wait trả trước delayedstdout/stderr, nonzeroexit, timeoutSDKswallow, valid-lookingmarker-then-timeout, readfailure, boundedcapture, startfailure, localdeadline, emptychunk, missing/duplicate marker, invalidUTF8, writeonce, fullprobe success/cleanup. Fake IO tests dùng real asyncio tasks/timers trên no-socket selector; SDK loop identity được bind vào loop fixture.

Đã chạy thêm **real Modal managed loop + real process/PIPE reader** với fake client/router, không patch loop identity: exit7/stdout/stderr đến sau wait đều thu đúng. Test trong sandbox bị loopstartup timeout8s và child đã terminate; chạy ngoài sandbox được phép auto-review thì **PASS/exit0**,0 remote/RPC/credential read. Đây kiểm loop integration, chưa kiểm server/network/cloud hash source.

Subagents đã review SDK flaws trước khi triển khai, rồi cả implementer/reviewer chạm usage limit. Main hoàn tất code/test; **chưa có independent review của bản SDK cuối**, không dùng test PASS để ngụy nhận review đó. Không modelfallback âm thầm. Protocol local không chứng minh source attestation/cloud success hoặc no-RPC của controller28.

## Tiếp theo

[AG_RUN.md](AG_RUN.md) chạy offline managed-loop smoke trước khi làm ấm CPU; sau đó một probe output mới `cache/cm4-gen88-cpu-source-probe-20261130-sdk3`. Không redeploy trước probe, không tải backup/cutover/upload18GB/model/recovery. Kết quả phải có exec receipt/streams và source hash proof, history pin và min0/quiescence. Nếu lỗi dừng và báo receipts; không tiếp tục vòng retry. Probe PASS chưa tự authorize resend/reconciliation.
