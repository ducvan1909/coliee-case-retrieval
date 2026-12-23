# R3.6b.2 · Hiệu năng runner và kiểm kết thúc phiên

**24/12/2026 · [Quyền triển khai song song và quy trình bàn giao AG](CM4_R36B3_P1_OFFLINE.md)**. Giữ nguyên tiến trình B2 và các bước tự động đã xếp lịch. Không cần chờ B2 để viết code B3 cách ly. Các điều kiện nghiệm thu B2 giữ nguyên.

**Cập nhật 23/12 lúc 23:06**. Audit hiệu năng trung gian tại 144dbb7 đã có. Giữ suite đang chạy và kiểm độc lập bản cuối. Xem [quyết định chuyển mốc và prompt P1](CM4_R36B3_P1_OFFLINE.md). Chưa nghiệm thu R3.6b.2.

## Bốn quyết định ngày 23/12/2026

1. Codex Runtime triển khai công cụ đo và thử persistent worker theo phiên. AG chạy profiling và audit nguyên nhân chậm.
2. Cho phép thử incremental state và lightweight status trong runner offline. Giữ nguyên điều kiện an toàn.
3. AG tự tiếp tục kiểm độc lập đúng commit cuối sau bàn giao, theo dõi sáu phiên đến terminal hoặc blocker có bằng chứng.
4. Hoãn R3.6c và inference. Không tự chuyển sang vận hành thật dù đạt mục tiêu tốc độ.

## Đầu vào và giới hạn chung

Đọc AGENTS.md, CM4_CURRENT.md và [bằng chứng R3.6b.1](CM4_R36B1_OFFLINE.md) từ main. Base codex/r32b-runtime-compat tại b49f4c1f1fb50a397bdc5b01eb0ecf74bf73e245. Đọc README.md, SCHEMA.md trong pipeline_v2/experiments/cm4_r36_runner/, REPORT.md, AG_HANDOFF.md, CODE_FREEZE.json và ACCOUNTING_RECOVERY_CONTRACT.md trong pipeline_v2/reviews/cm4_r36b_1_runner/. Gói AG tham chiếu tại pipeline_v2/reviews/cm4_r36b_1_ag_verification_20261223/.

Giữ 016438 SQ5 prefix 723, 053591 SQ3 prefix 385 và SQ8 prefix 957. Mỗi nhóm gồm BASELINE và CONTEXT, tổng 29 + 29 lượt candidate case. Mỗi phiên dùng đúng prefix lịch sử. Không đưa suffix mới của SQ3 sang SQ8. Giữ Review gốc, Case Profile và Advisory OFF. Không tích hợp Targeted Read hoặc Cycle Detector.

Chỉ dùng root fixture OS-temp ngắn, mới, cách ly, HTTP giả và chặn mạng. Không dùng lại root STOP, UNKNOWN hoặc pilot thật. Không sửa runtime lịch sử, pins, guard, caps, policy quyết định, bằng chứng cũ hoặc dữ liệu nguồn. Không prepare campaign thật, seal vận hành, resume run thật, gọi provider, retrieval, rerank hoặc deploy. Giữ operational_ready=false. Không lưu credential, ledger hoặc cache lớn vào Git.

## Prompt Codex Runtime · Triển khai

Chỉ sửa pipeline_v2/experiments/cm4_r36_runner/ và thêm pipeline_v2/reviews/cm4_r36b_2_runner/. Giữ đường cold làm đối chứng và phục hồi. Main giao implementer và tester_advanced độc lập. Dùng .venv/Scripts/python.exe. Tester kiểm bản cuối.

1. Cung cấp và kiểm thử local công cụ đo cho AG. Phân tách parent, process startup, kiểm pins và assets, đọc ledger, RunState, native_factory.build, Engine, tokenizer, fitting, hành động, commit, persist, status và cleanup. Nếu không tách được thành phần thì ghi UNKNOWN. Không cộng thời gian lồng nhau. Đo CPU, wall, peak RAM và RAM còn giữ giữa các lượt.
2. Thử giữ một worker hoạt động tại một thời điểm, ràng buộc với một root, session, worker revision, runtime, observation và prefix. Controller vẫn phát lệnh từng bước, mỗi execute tối đa một request giả. Không có vòng gửi ngầm. Chỉ nhận lệnh từ chủ fixture đã xác minh. Kiểm STOP, lease, binding, head, reservation và quyền trước từng lượt. Khi đổi phiên hoặc worker chết, đóng tài nguyên và khôi phục từ registry cùng ledger. Không dùng lại Engine giữa hai phiên. Không tự gửi lại khi mất phản hồi, timeout hoặc UNKNOWN.
3. Chỉ cập nhật phần đuôi khi chứng minh được prefix cũ bất biến và event mới liên tục. So với dựng lại đầy đủ tại các checkpoint. Thử rút ngắn, sửa giữa ledger kể cả giữ metadata, đổi hash, lệch head, event trùng, thiếu hoặc sai phiên. Cache hết hiệu lực thì loại bỏ và kiểm lại từ nguồn bền vững. Nguồn không đáng tin hoặc còn in-flight thì chặn gửi. Cache không cấp quyền hoặc chứng minh delivery.
4. Thêm status nhanh chỉ đọc có phiên bản, head, nguồn và độ mới. Giữ đường kiểm đầy đủ tương đương status cũ. Khi lệch, thiếu hoặc ghi dở, báo STALE/UNKNOWN và yêu cầu đối soát. Không dùng status nhanh làm căn cứ cấp quyền execute. Giữ tương thích schema cũ hoặc tách command riêng. Lỗi tiền điều kiện trả JSON có mã lỗi và exit code khác 0, không lộ bí mật.
5. Kiểm parity cold/warm/restart theo cùng scope và chuỗi action. So payload cuối, refs, spans, quyền, verdict, receipt, trạng thái, accounting và số HTTP giả. Chỉ chuẩn hóa trường biến thiên đã liệt kê và chứng minh vô hại. Giữ prefix lịch sử 421 request gồm 3 retry, không cộng trùng. Test hai controller, đổi phiên, worker cũ còn sống, crash trước/sau send, sau receipt và commit, timeout, STOP đang xử lý, mất registry, Windows cleanup. Không bỏ kiểm pin hoặc giảm tần suất kiểm an toàn để đạt tốc độ.

## Phép đo và tiêu chí

- Tái hiện cùng khối lượng ba vòng, 18 execute và ba status trên sáu phiên. Đối chiếu số liệu AG cũ 3.231,8 giây với số đo mới trên cùng máy khi có thể. Báo riêng lịch luân phiên sáu phiên và lịch xử lý liên tiếp trong từng phiên. Không gộp lợi ích đổi thứ tự vào lợi ích giữ worker.
- So cold và warm ở cùng bước, prefix và action, ghi số mẫu, trung vị, p95 khi đủ mẫu, thời gian lần đầu, sau restart và tổng cả giám sát. Không loại lỗi, retry hay lần cache miss. Mục tiêu trung vị warm execute giảm ít nhất 70% và status nhanh dưới 2 giây nếu khả thi. Báo cả kết quả không đạt và chi phí RAM. Không coi dừng sớm là tiết kiệm.
- Điều kiện bắt buộc là không sai lệch ngữ nghĩa, không gửi trùng, không rò state, không mất usage hoặc quyền, recovery đúng. Tốc độ không bù được lỗi an toàn. Nếu chưa đạt, giữ đường cold, báo nguyên nhân và phạm vi đã kiểm.
- Commit và push bản cuối. Bàn giao REPORT.md, AG_HANDOFF.md, CLI, schema, digest code/config, bảng parity, benchmark, ma trận lỗi và giới hạn. Dừng sau R3.6b.2.

## Prompt AG · Audit hiệu năng song song

Đối chiếu bản trung gian `144dbb7` với `b49f4c1`. Dùng code và artifact sẵn có để xác định vì sao warm chậm hơn cold. So cùng phiên, prefix, action, thứ tự và lịch chạy. Tách chi phí replay lịch sử, cách ly pilot và Review dùng chung. Ghi rõ phần đã đo, giả thuyết và phần UNKNOWN. Lưu báo cáo riêng tại `pipeline_v2/reviews/cm4_r36b_2_performance_ag_<date>/`.

Để Codex hoàn tất suite local, kiểm tương đương và recovery đang chạy. AG không gắn profiler vào tiến trình đó hoặc chạy tải nặng cạnh tranh. Nếu cần thêm script hoặc instrumentation, gửi yêu cầu cho Codex theo [quy tắc điều phối](../../../AGENTS.md#điều-phối). Kết quả trung gian không thay kiểm độc lập bản cuối.

## Prompt AG · Sau bàn giao

Checkout cô lập đúng full SHA Codex bàn giao. Dùng nguồn khóa chỉ đọc và root fixture mới cho từng phép thử. Ghi gói riêng pipeline_v2/reviews/cm4_r36b_2_ag_verification_<date>/. Không sửa code, cấu hình đã khóa hoặc bằng chứng cũ.

1. Kiểm checksum và revision thực chạy. Dùng CLI và kiểm độc lập từ SQLite, journal, HTTP mock, receipt. So cold, warm và restart theo tiêu chí trên, gồm đổi session, status nhanh so với full, dữ liệu stale, STOP, crash và UNKNOWN trên root thử riêng. Đo cả chi phí khi luân phiên.
2. Trên nhóm kiểm chính, sau đối soát ba vòng, nếu state sạch thì tiếp tục từng execute đến terminal theo contract hoặc blocker trong giới hạn fixture. Không dùng resume để tạo tiến triển. Dừng khi lỗi, UNKNOWN, lặp vô ích đã xác nhận, sai quyền, quá giới hạn hoặc nguy cơ gửi trùng. Không nới hạn mức, ép verdict hay tạo lại nhóm để né lỗi.
3. Đối soát đúng 58 khóa session và candidate case, tách đã kết luận, pending, bỏ qua hợp lệ có lý do và blocked. Chỉ công nhận COMPLETE khi có bằng chứng native kết thúc search query và registry tương ứng. Báo riêng từng phiên chưa kết thúc, bước cuối và nguyên nhân. Hoàn tất kiểm chứng không đồng nghĩa sáu phiên đều COMPLETE.
4. Bàn giao REPORT.md, lệnh, SHA, checksum, ma trận trạng thái và số đo từng prefix. Phân biệt kết quả fixture với chất lượng và chi phí live chưa biết. Chờ quyết định mới trước R3.6c.
