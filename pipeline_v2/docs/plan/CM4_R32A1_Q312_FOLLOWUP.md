# R3.2a.1 và Q3.1.2 · Hai nhánh Codex triển khai offline

Đã duyệt ngày 19/12/2026. Hai nhánh bắt đầu song song. Đọc AGENTS.md, CM4_CURRENT.md, [mục 6.8](CM4_QUALITY_EXPERIMENTS_CODEX.md) và [kế hoạch gốc](CM4_R32_OFFLINE_PROPOSAL.md) từ main. Trong phần offline, không gọi provider, chạy retrieval, prepare, deploy, sửa runtime, pins, nguồn hoặc nhãn. Mỗi nhánh dùng fixture với .venv/Scripts/python.exe, Main giao implementer và tester độc lập theo AGENTS.md. Bàn giao REPORT.md, AG_HANDOFF.md, CLI, test và giới hạn. Commit và push nhánh riêng.

## Prompt Codex Retrieval · R3.2a.1

Base codex/retrieval-quality tại 4420be20f681fe87cdf7155ce6acfb8d06c10cad. Chỉ sửa pipeline_v2/experiments/cm4_r32_pool/, tests trong module và báo cáo mới pipeline_v2/reviews/cm4_quality_r3_2a_1/. Đọc VERIFICATION_SUMMARY.json và SPLIT_5_VS_46_AUDIT.json của AG. Không sửa Engine hoặc schema lịch sử.

1. Lần producer trong engine.py và DualSearch. Giữ kiểm ID hiện hành khi có giá trị. Chỉ chấp nhận trường action_id hiện diện và null của định dạng lịch sử đã nhận diện, gắn với capture có provenance và scope xác minh được. Phân biệt null, thiếu trường và sai ID. Đối chiếu parent action với request, branch key, text/hash, span và request_id theo nguồn độc lập. Không tin chuỗi chỉ vì khác rỗng. Nếu chỉ tính lại được ID, ghi DERIVED riêng, không ghi thành quan sát. Không tắt guard toàn cục. Thiếu binding thì trả lý do theo nhóm.
2. Tách B2 run_id và ledger identity.run_id. Kiểm bảng ánh xạ có nguồn theo campaign, query case, per-case ID, source hash, ledger và lineage continuation. Không suy từ tên file, số thứ tự hoặc chỉ query case. Chặn tráo run, sai hash, mapping mơ hồ. Giữ nguyên khóa của hai bên.
3. Xác định request dẫn tới search_corpus đầu bằng liên kết sự kiện. Cắt ngay trước request_admitted của request đó, sau khi complete_source_survey đã hoàn tất. Kiểm source gate approved và không còn in_flight, pending_action hoặc active_action. Không cắt theo số seq cố định hoặc ngay trước action_started. Không xóa state để ép qua kiểm.
4. Dựng RunState độc lập từ bản sao danh sách events mỗi phía. Kiểm response_schema_recovery như 038947.txt và không chia sẻ biến mutable. Xử lý lỗi có cấu trúc. So trạng thái ban đầu và bảo toàn Survey, kiểm thay đổi một phía không ảnh hưởng phía kia hoặc prefix gốc.
5. Test cả đường mới và cũ, sai provenance, nhánh null tráo request, identity sai, prefix dở, recovery và isolation. Phân biệt static, simulated host, quyền thực, post-fit và receipt. Không tự đặt review_ready=true. Ghi riêng phần còn thiếu để chạy pilot thật. Dừng sau R3.2a.1.

## Prompt Codex Review · Q3.1.2

Base codex/review-quality tại 4db58d34b696e0f05c1fdc7eee574fe72489ac8c. Tạo module offline pipeline_v2/experiments/cm4_q312_review/ cùng tests và pipeline_v2/reviews/cm4_quality_q3_1_2/. Dùng Q3.1.1 làm đối chứng. Không sửa logic đang chạy. Không phụ thuộc Retrieval.

1. Lần nguồn grant trong host và exporter. Phân biệt không có quyền, quyền chưa xuất được, quyền khác loại và grant xác minh được. Giữ query case và candidate case riêng. Không suy quyền từ hit_ref, open_ref, text, preview hay việc đã đọc ở thời điểm sau.
2. Dùng Source Index đã ràng buộc đúng source hash để định vị paragraph/range của đúng chủ thể, giữ offsets UTF-8. Tách tìm được span khỏi được phép đọc. Xử lý số đoạn trùng, trích án khác, nhiều ngôn ngữ, heading, thiếu marker và span ngoài quyền. Không đọc hoặc lộ nội dung ngoài quyền vào advisory. Nếu thiếu căn cứ thì trả UNKNOWN kèm nguyên nhân.
3. Tách năm quyết định khỏi năm báo cáo, người ký khỏi thẩm phán được trích, quote lồng khỏi lập luận được tòa chấp nhận. Chỉ gợi ý có evidence và chủ thể phù hợp. Kiểm trùng cảnh báo theo target và nguồn. Không dùng regex đơn lẻ làm hard reject, không điều chỉnh theo ID gold. Không có quyền thì báo thiếu, không tự cấp.
4. Xuất từng tầng cue → target → grant → span chưa thấy → gợi ý. Đo riêng theo vai trò, episode và candidate case, gợi ý dư, số byte, rủi ro TP. Tách fixture kiểm dương khỏi kết quả lịch sử. Kiểm không rò verdict tương lai. Giữ ADVISORY_ONLY, không tiếp tục cắt 12, 60 hay 303 lượt.

## Prompt AG · Kiểm từng CLI sau bàn giao

Giữ nguyên hai gói kiểm cũ và checksum. Dùng checkout cách ly, output mới. Không vá trong bộ nhớ. Ghi SHA, lệnh, nguồn, diff và lỗi từng lớp. Khi một nhánh bị chặn, tiếp tục nhánh độc lập.

- Retrieval dùng CLI chính thức kiểm 51/51 nhóm, 51 BASELINE so observation gốc, 510 refs mỗi phía, consumer diff và toàn bộ binding lịch sử. Kiểm 5 prefix đầu bằng bảng mapping có provenance, ghi seq và ID biên, trạng thái sạch, recovery và isolation từng phía. Không dùng state lịch sử của 46 nhóm sau cho CONTEXT. Phân biệt exit code với trạng thái từng hàng. Báo thiếu runtime theo quyền, fitting, receipt và khả năng chạy hai nhánh độc lập.
- Review tái hiện mốc cũ 473 episode. Khóa output trước khi nối nhãn. Đo có bao nhiêu candidate case grant được chứng minh, bao nhiêu pinpoint định vị đúng và gợi ý thực sự hợp lệ. Phân tích 3 FN đã vào Review, 7 FP, 4 TP. Kiểm 034675 và 064698 có đúng chủ thể, 040685 và 063754 có cảnh báo dư hay không. Báo 5 FN ngoài shortlist riêng. Không suy TP mới từ advisory.
- Sau kiểm Retrieval, AG chuyển sang [hướng dẫn pilot R3.2b](CM4_R32B_PILOT_AG.md). Không cần đợi kết quả Q3.1.2. Nếu thiếu công cụ chạy thật, gửi bằng chứng cho Codex. Không coi kết quả mô phỏng là bằng chứng đủ để gửi request.
