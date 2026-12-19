# Triển khai đã duyệt · Retrieval R3.2a.2 đến R3.2b.2 và Review Q3.1.3

[Kế hoạch mục 6.9](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [Phạm vi pilot đã duyệt](CM4_R32B_PILOT_AG.md). Ngày 19/12/2026 người dùng duyệt triển khai hai nhánh song song. Phạm vi pilot giữ nguyên. Đọc AGENTS.md và CM4_CURRENT.md từ main. Mỗi mốc có commit riêng, báo cáo, CLI và lệnh kiểm lại, test độc lập trên code cuối, push đúng nhánh. Codex chỉ dùng fixture/mock, không prepare hoặc chạm run thật. Không thay production.

## Prompt Codex Retrieval · R3.2a.2 trước, runner sau

Làm trên codex/retrieval-quality từ 8f6de42c95c967a1cff7e9b82782d638bec7f39b. Đọc báo cáo R3.2a.1, RUNTIME_GAPS.md và DIAGNOSTIC_COMPAT_BYPASS_SUMMARY.json trong gói AG. Main phân công implementer code và tester độc lập kiểm thử. Tách các checkpoint dưới đây để AG kiểm từng phần. Sau khi kiểm local đạt, commit, push và bàn giao AG, tiếp tục ngay mốc kế tiếp bằng fixture/mock. Không chờ người dùng duyệt lại hoặc chờ AG nếu phần việc độc lập. Nếu AG phát hiện sai lệch, xử lý trước khi nghiệm thu phần phụ thuộc. Dừng sau R3.2b.2.

### R3.2a.2 · Đọc đúng hash mã nguồn

- Chỉ sửa cm4_r32_pool và tests, báo cáo tại pipeline_v2/reviews/cm4_quality_r3_2a_2/. Tái hiện cả hai đường compat.py với config.cm23.code khác rỗng nhưng thiếu khóa producer. Một hàm dùng chung tra đúng đường dẫn trong bảng đó và run_binding.local_plan.manifest.code. Nếu cùng có khóa phải khớp, nếu cả hai thiếu hoặc giá trị sai dạng thì chặn. Ghi nguồn của từng pin. Đối chiếu bytes producer, ledger và wave_plan.bindings.code khi áp dụng. Không ghi đè xung đột, không sửa manifest hoặc guard.
- Giảm parse lặp bằng cache trong một lần inspect theo nguồn đã kiểm và digest. Phân biệt root, path, hash, không dùng riêng path. Không để mutable events lan giữa scope. Kiểm độc lập scope, digest và inventory trước/sau. Nếu bộ nhớ tăng nhiều, xử lý theo từng ledger hoặc giữ chỉ mục tối thiểu. Báo parse count, bytes, CPU, wall và peak RAM. Số 36 GB từ chẩn đoán là ước lượng đọc lặp.
- Test hai bảng đồng ý, thiếu từng phía, sai hash, producer tráo, đổi nguồn sau lần đọc đầu, cache nóng/lạnh, null branch, recovery và isolation. So output và lỗi với đường không cache trên fixture. Bàn giao AG chạy CLI chính thức ngay sau commit. Không sửa state probe để báo READY.

### R3.2b.1 · Runner cách ly và kiểm thử không mạng

- Phạm vi mới pipeline_v2/experiments/cm4_r32_pilot/ và tests, báo cáo tại pipeline_v2/reviews/cm4_quality_r3_2b_1/. Đọc luồng Engine, worker, ledger, source gate và fit hiện hành trước khi chọn điểm tích hợp. Dùng lại hàm chuẩn. Không nới LOCKED_TEN hoặc ghép pilot vào full_case_v1. Nếu cần sửa module chung, nêu rõ điểm gọi và phạm vi tối thiểu trước khi thay đổi.
- Dùng kết quả đã xác minh của R3.2a.2, không dùng output bypass. Import prefix theo sự kiện đã xác thực trước request_admitted, bảo toàn Survey và recovery. Hai ledger con, namespace, state và session riêng với provenance tới cùng nguồn bất biến. Đưa đúng observation đã tổng hợp qua host, không cấp grant từ open_ref. Không chép verdict hoặc receipt cũ. Chặn thay arm, scope, prefix và policy.
- Trước mọi hiệu ứng ra ngoài, kiểm allowlist trong hướng dẫn pilot, need, query case, search query, variant, model, trạng thái phiên và quota. Chỉ Review. Chặn search mới, query khác, helper ngoài phạm vi, gửi sau conclude_search_query, gửi trùng và yêu cầu đang UNKNOWN. Kiểm từng đường retry, recovery, fallback. Mock transport bắt toàn bộ egress. Test 5 × 2, scope sai, kết thúc sớm, crash, chạy đồng thời và khởi động lại.
- Bàn giao máy trạng thái, CLI mô phỏng và bảng chênh so với Review gốc. Chưa cho AG chạy thật bằng runner mock.

### R3.2b.2 · Nối runtime riêng và bàn giao

- Trên cùng module, dùng admission và transport chuẩn của Review gốc, kiểm schema/tokenizer, quyền, fit và evidence thực giao. Chỉ tạo receipt sau kết quả đúng binding. Có registry chống trùng trước network, reservation, journal, status, dừng và xử lý UNKNOWN. Hạch toán chi phí chung prefix một lần, tách mọi attempt mới theo phiên, giữ phí chưa biết. Không tự retry hoặc reset.
- Kiểm mock qua đúng đường gọi thật tới ranh giới transport, gồm dữ liệu fit bị loại, receipt sai, provider lỗi, timeout và state phân kỳ. Tester độc lập xác nhận không gửi ngoài phạm vi. Bàn giao CLI có prepare/preflight/verify/seal/execute/status/stop hoặc cơ chế tương đương và lệnh mẫu cho AG. Không gọi provider. Báo riêng kiểm chứng còn cần trong vận hành.

## Prompt Codex Review · Q3.1.3 offline

Bắt đầu cùng lúc với Retrieval. Chỉ triển khai và kiểm offline. Bàn giao AG rồi dừng sau Q3.1.3. Không tích hợp vào runner pilot.

Làm độc lập từ a6235f47260fa6f06b229704734fde9b0af38237 trên codex/review-quality. Main giao implementer module mới pipeline_v2/experiments/cm4_q313_review/ và tester phụ trách tests. Xuất báo cáo tại pipeline_v2/reviews/cm4_quality_q3_1_3/. Giữ Q3.1.2 làm đối chứng bất biến, không tích hợp pilot.

1. Xuất bảng theo cue và episode, xác định chỗ dừng đầu tiên từ thông tin đã thấy → chủ thể → citation và pinpoint → locator → quyền đúng tool, source, scope và span → bytes mới → gợi ý. Tách không có tín hiệu, mơ hồ, chưa định vị, không có quyền và đã đọc. Xác minh đầu vào lịch sử có đủ để kỳ vọng pinpoint hay không. Không tự biến read_passage_attribution thành quyền paragraph hoặc focus.
2. Truy vết ba FN đã vào Review sau khi khóa đầu ra. Phân biệt mục tiêu tiềm năng do người kiểm gán và tín hiệu tự động. Với mục tiêu có thể định vị nhưng thiếu quyền, chỉ ghi phân tích host. Không đưa nội dung chưa được cấp quyền vào prompt. Nếu dữ liệu chưa đủ thì báo giới hạn và đề xuất contract tối thiểu riêng, không bịa locator.
3. So gợi ý với đoạn thật sự cần đọc bằng nhãn kiểm độc lập. Kiểm cảnh báo không rõ chủ thể tại 034675, 064698 và cảnh báo dư tại 040685, 063754. Không hardcode ID, không đưa gold, verdict hoặc trace tương lai vào thuật toán. Không lấy số gợi ý làm mục tiêu. Giữ advisory OFF cho pilot, không mở lại 12/60/303 thao tác.

## Prompt AG · Sau từng checkpoint

- Giữ nguyên gói cũ, xuất mới. Sau R3.2a.2 chạy lại static và state bằng CLI chính thức không sửa bộ nhớ. Ghi hash nguồn, thời gian, RAM, kết quả 51 nhóm, 510 hit mỗi phía, diff BASELINE, 5 prefix và 10 nhánh mô phỏng. Chặn khi sai binding. Không coi 10 session mô phỏng là runtime.
- Kiểm R3.2b.1 không mạng. Chỉ sau khi có runner R3.2b.2 đã nghiệm thu và đạt các điều kiện trong hướng dẫn pilot, thực hiện theo quyền đã cấp. Khi thiếu chức năng báo BLOCKED_RUNTIME. Không dùng runner full-case để thay thế. Dừng sau 5 nhóm đầu.
- Kiểm Q3.1.3 độc lập trên 473 episode. Khóa output trước khi ghép nhãn. Báo số gợi ý phía candidate case hữu ích, thừa và chưa đánh giá được, chi phí đọc thêm dự kiến và lỗi từng tầng. Không chặn pilot vì nhánh này.
