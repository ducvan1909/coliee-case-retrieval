# R3.6b.1 · Vòng đời runner và hai lượt kiểm độc lập

## Cập nhật 23/12 · AG tiếp tục lượt 2 theo quyền đã duyệt

Lượt 1 tại d329af7 đã bàn giao trong pipeline_v2/reviews/cm4_r36b_ag_verification_20261222/, 11/11 checksum khớp. SQ8 BASELINE gặp timeout ở lần thử 12 bước, không dùng lại root đó. Lượt 2 dùng riêng `b49f4c1f1fb50a397bdc5b01eb0ecf74bf73e245`. Đọc REPORT.md, AG_HANDOFF.md, BLOCKERS_AND_LIMITS.json và CODE_FREEZE.json tại pipeline_v2/reviews/cm4_r36b_1_runner/ trên bản mới.

Main kiểm 105/105 checksum Git blob và đếm lại 58 dòng INDEPENDENT_NATIVE_AUDIT.csv. Codex kiểm ba vòng với 18 execute thành công, 6 CONCLUDED dạng unresolved và 52 PENDING, sáu phiên còn ACTIVE. Hai runtime đạt terminal trên fixture bổ sung riêng. Giới hạn ba vòng không chứng minh lỗi kết thúc. Chưa dùng kết quả này để suy chất lượng citation hoặc sẵn sàng vận hành.

AG tái hiện ba vòng trên root thử mới. Sau khi đối soát, nếu state còn hợp lệ và sạch, tiếp tục bằng execute từng bước theo CLI đã duyệt để kiểm đường kết thúc. Không dùng resume để tạo tiến triển. Theo dõi bằng chứng từng bước, dừng khi terminal, blocker, lỗi, UNKNOWN, lặp vô ích hoặc hết giới hạn thử. Không chạy lại prepare trên root đã dùng. Không coi BOUNDED_LIFECYCLE_VERIFIED là COMPLETE. Tách thử STOP và fault trên fixture khác. Giữ nguyên mọi root đã cách ly.

Theo RESOURCE_SUMMARY.json, trên 18 execute mock, trung vị startup_seconds 102,02 giây và total_worker_wall_seconds 134,65 giây. Đo riêng thời gian khởi tạo native, execute và status theo prefix. Không quy sang độ trễ provider. Báo riêng mức độ tái hiện timeout SQ8, lặp đọc và coverage terminal. Dừng trước R3.6c.

## Quyết định đã duyệt ngày 22/12/2026

1. AG kiểm độc lập R3.6b trên worker cuối tại `d329af7c91b71fcbec852eb47ca71a9938a5b97d`.
2. Codex Runtime đồng thời triển khai R3.6b.1 từ commit này trên codex/r32b-runtime-compat.
3. AG tự tiếp tục kiểm R3.6b.1 khi nhận đủ full commit và bàn giao. Không cần xin duyệt giữa hai lượt kiểm. Ghi riêng hai gói kết quả.
4. Giữ ba search query, sáu phiên. Dừng trước R3.6c. Chưa cấp quyền prepare campaign thật, seal vận hành, inference hoặc deploy kể cả khi mọi kiểm tra offline đạt.

## Phạm vi và đầu vào chung

Đọc AGENTS.md, CM4_CURRENT.md và [phạm vi R3.6](CM4_R36AB_OFFLINE.md) từ main. Tại d329af7 đọc REPORT.md, AG_HANDOFF.md, VALIDATION_MATRIX.json và SESSION_MATRIX.csv trong pipeline_v2/reviews/cm4_r36b_runner/, README.md và SCHEMA.md trong pipeline_v2/experiments/cm4_r36_runner/. Dùng git show nếu checkout riêng chưa có tài liệu. Không merge nhánh khác.

| Query case | SQ | Prefix cuối | BASELINE | CONTEXT |
|---|---:|---:|---:|---:|
| 016438.txt | 5 | 723 | 10 | 10 |
| 053591.txt | 3 | 385 | 10 | 10 |
| 053591.txt | 8 | 957 | 9 | 9 |

Khóa theo full descriptor của approved.json. SQ8 dùng prefix lịch sử riêng. Không chuyển kết quả mới của SQ3 sang SQ8. Giữ Review gốc, Case Profile và Advisory OFF. Không tích hợp Q4.3c hoặc Q4.4b. Không đổi model, quyền, caps, guard, pins, gold, mã runtime lịch sử hay báo cáo cũ. Không retrieval hoặc rerank mới.

Chỉ dùng HTTP giả với mạng bị chặn, root thử nghiệm ngắn, mới, riêng từng nhóm kiểm trong OS temp. Nguồn đã khóa chỉ đọc. Không ghi vào root pilot thật, không tái sử dụng root cũ hoặc root timeout UNKNOWN có reservation 6.081 input / 1.024 output. Không xóa, reset hoặc gửi lại attempt chưa rõ kết quả. Không ghi credential hoặc ledger thô vào Git.

## Prompt Codex Runtime · R3.6b.1

Chỉ sửa pipeline_v2/experiments/cm4_r36_runner/ và thêm pipeline_v2/reviews/cm4_r36b_1_runner/. Giữ hai command cũ làm đối chứng. Main giao implementer và tester_advanced kiểm độc lập bản cuối. Dùng .venv/Scripts/python.exe.

1. Bổ sung CLI fixture bền vững qua nhiều process cho prepare, preflight, verify, seal, status, execute theo session, stop và resume chỉ đối soát. Cô lập các lệnh khỏi campaign thật. Bắt buộc nhận diện fixture và chặn đường mạng trước mọi tác dụng phụ. Từ chối root vận hành, sai chủ sở hữu, sai binding, thay đổi sau seal và thiếu registry. Luôn giữ operational_ready=false.
2. Tách chính sách sinh action giả khỏi điều phối, giữ kiểm schema, Source Gate, fitting, receipt, quyền cite và commit native. Mỗi execute tối đa một request. Kiểm trạng thái qua restart, chuyển candidate case và conclude_search_query. Không nhận action mới sau terminal, STOP, khi còn attempt chưa đối soát hoặc khi sẽ vượt scope.
3. Kiểm đủ sáu phiên trên code cuối. Đối chiếu mỗi lượt trong 29 + 29 theo khóa session và candidate case. Phân biệt đã kết luận, chưa kết luận, bỏ qua hợp lệ có căn cứ và bị chặn. Ghi lý do và bằng chứng từng dòng. Không ép verdict hoặc thay đổi quyền để đủ 58 kết luận. ACTION thành công và hết số bước không tạo COMPLETE. Báo riêng terminal thực tế, phiên dở và blocker. Bổ sung fixture kiểm đường cite/conclusion hợp lệ và bị từ chối cho cả a250c88 lẫn 638ebda. Tách bằng chứng fixture bổ sung khỏi kết quả sáu phiên.
4. Kiểm registry dùng chung, binding receipt theo session và native ID, crash trước/sau gửi, sau receipt, sau native commit, timeout, STOP, mất registry, sai scope, hai process và chạy đảo thứ tự. Không gửi lại khi recovery hoặc UNKNOWN. Bảo toàn reservation, không cấp lại ngân sách. Đối chiếu prefix lồng nhau một lần với 421 request lịch sử gồm 3 retry. Ghi riêng usage mock, lỗi và chi phí chưa biết. Đóng kết nối SQLite tường minh, kiểm cleanup Windows và giữ bằng chứng khi lỗi.
5. Chạy regression và kiểm độc lập trên bản cuối, lưu hash code/config/worker thực thi. Nếu sửa worker sau kiểm, chạy lại phần ảnh hưởng và sáu đường thành công trên phiên bản cuối. Báo riêng chi phí startup, từng bước, thời gian tổng và RAM. Bàn giao REPORT.md, AG_HANDOFF.md, CLI, schema, ma trận phiên và 58 dòng, test, checksum và các phần còn thiếu để vận hành thật. Commit và push. Dừng sau R3.6b.1.

## Prompt AG · Lượt 1 chạy ngay

Checkout cô lập đúng d329af7. Ghi pipeline_v2/reviews/cm4_r36b_ag_verification_<date>/. Kiểm 54 checksum ở commit bàn giao, xác định hash worker thực chạy. Đối chứng cũ dùng worker 4f1e trước bản sửa recovery 481f. Không yêu cầu hai digest này giống nhau.

Theo AG_HANDOFF.md chạy kiểm registry, test độc lập và native-fixture sáu phiên trên worker cuối, trước hết tái hiện sáu bước mỗi phiên. Dùng fixture mới riêng để thử đến terminal trong giới hạn CLI 1–200 bước. Dừng sớm nếu thấy lỗi, UNKNOWN, lặp vô ích hoặc nguy cơ gửi trùng. Không tự sửa code, reset hay tăng giới hạn. Nếu đường mock không cho kết thúc, báo chính xác state, action, bằng chứng và giới hạn đó cho Codex. Kiểm crash và timeout trên root thử riêng theo handoff. Không chạy fault trên root đã cách ly của Codex.

## Prompt AG · Lượt 2 sau bàn giao

Kiểm trên đúng full SHA R3.6b.1, output mới tại pipeline_v2/reviews/cm4_r36b_1_ag_verification_<date>/. Dùng CLI mới từ đầu trên fixture mới, đối chiếu manifest với scope gốc trước seal thử nghiệm. Kiểm độc lập registry, journal, receipt, state qua nhiều process và bảng 58 lượt. Kiểm cả đường dừng, phục hồi và từ chối root sai bằng fixture âm. Không dựa riêng vào cờ PASS. Nếu commit đổi thì ghi riêng bằng chứng cho bản mới.

Mỗi lượt bàn giao REPORT.md, lệnh tái hiện, checksum, SHA, ma trận PASS/FAIL/UNKNOWN, các phiên dở, lỗi và giới hạn. Không dùng kết quả mock để chấm citation, F1, chi phí live hoặc tự chuyển sang R3.6c.
