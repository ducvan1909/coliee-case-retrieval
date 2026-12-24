# P1.1 · Kiểm đầu vào trước khi dựng lại 48 lượt xử lý

**Đã đóng ở mức audit ngày 24/12/2026.** Kết quả CHECKED_WITH_BLOCKERS tại pipeline_v2/reviews/cm4_p11_readiness_ag_20261224/. Đủ 48 dòng, 39 xác định được vị trí, 0 đủ điều kiện replay và 0/16 nhóm đủ bộ ba. Giữ nguyên bằng chứng. Hoãn builder và adapter. Chuyển sang [P1.2](CM4_P12_CONTROLLED_BENCHMARK.md).

Quyết định ngày 24/12/2026 thay bước tự chạy profiling trong [kế hoạch P1.1](CM4_P11_CONTEXT_PROFILING.md). Đọc [quy tắc phân công](../../../AGENTS.md) và [CM4 hiện hành](../CM4_CURRENT.md). Đợt này kết thúc ở báo cáo kiểm đầu vào. Không phụ thuộc tiến độ B2/B3. Ưu tiên B2/B3 nếu có tranh chấp tài nguyên.

## Prompt Codex · P1.1a.1

Tiếp tục codex/p11-context-profiling từ 20dd9daa15e61954da057d12bf757fda60fbd496. Đọc pipeline_v2/reviews/cm4_p11_context_profiling/INPUT_COMPATIBILITY.md, nhất là mục 6. Chỉ triển khai mục kiểm nguồn. Phạm vi sửa gồm pipeline_v2/experiments/cm4_p11_context_profiling/ và gói mới pipeline_v2/reviews/cm4_p11_readiness/. Giao implementer viết code và tester_advanced kiểm bản cuối. Chỉ dùng fixture/mock, không chạy audit 48 mẫu.

1. Thêm CLI check-source nhận danh sách mẫu theo định dạng AG, thư mục nguồn chỉ đọc, checkout runtime độc lập và thư mục kết quả mới. Hỗ trợ kiểm một full request ID để chẩn đoán. Không dựng Engine, không copy corpus, không tạo replay.json hoặc chạy prepare. Không truy cập mạng, dịch vụ hay credential.
2. Giữ nguyên từng dòng và khóa mẫu. Đối chiếu query case, mode, lượt compile, req_prefix với trace, ledger và manifest để tìm duy nhất full request ID. Ghi lỗi riêng nếu trùng, mơ hồ, thiếu admission hoặc không khớp. Không ghép theo thứ tự. Chứng minh điểm cắt ngay trước request_admitted bằng seq và digest prefix. Phân biệt source_revision của ledger với Git SHA. Chỉ dùng kết quả về sau làm đối chứng, không đưa vào trạng thái đầu vào.
3. Kiểm pin theo từng nguồn và phiên bản, hash, đường dẫn, schema, bằng chứng trạng thái nguồn, tokenizer, OpenRouter, MapFirstQueryTools, selector, budget/cache hooks, progress_warning, recovery và quyền continuation khi áp dụng. Kiểm cache nào đã tồn tại và được phép đọc ở điểm cắt. Không suy ra cache nóng hoặc các bước fitting từ payload cuối. Không nạp mã tùy ý từ JSON. Không sửa nguồn hay tạo sidecar SQLite trong nguồn.
4. Xuất JSON/CSV theo mẫu và trường với AVAILABLE, DERIVABLE_WITH_PROVENANCE, MISSING hoặc INCOMPATIBLE. Ghi vị trí bằng chứng, seq, hash, revision, công thức suy ra và lý do chặn. Tách dữ liệu bắt buộc, khả năng tái hiện cache lịch sử và hỗ trợ của adapter hiện có. Thiếu bằng chứng bắt buộc thì chặn mẫu. Thiếu trạng thái tạm thời chỉ phục vụ timing thì ghi UNKNOWN. Không cấp chứng nhận parity hoặc READY vận hành.
5. Test fixture dương và âm gồm prefix va chạm, sai mode, thiếu manifest, sai pin/hash, cutoff lệch một event, cache tương lai, warning khác null, nhánh continuation, dữ liệu hỏng, output trùng, nguồn bất biến và CLI cũ. Bàn giao schema, REPORT.md, AG_HANDOFF.md, CLI Windows hoàn chỉnh dùng placeholder, test, checksum và full SHA. Commit/push riêng. Dừng sau checker.

## Prompt AG · P1.1b.1

Sau bàn giao checker, tự tiếp tục kiểm offline trên đúng full SHA. Dùng pipeline_v2/reviews/cm4_p11_context_ag_20261224/SAMPLE_LIST.json và BASELINE_RECONCILIATION.md. Ghi hash danh sách trước và sau. Giữ 48 mẫu thuộc 4 query case, 4 mode, mỗi mode gồm đầu, giữa, cuối. Không bổ sung hoặc thay mẫu. Đối chiếu 203 pins với revision ứng viên a250c887cd636630c6b33bcf67c2e17d1c06d528 và báo riêng khác biệt so với a7da692. Không coi cùng Git SHA là đủ chứng minh mọi điểm cắt.

Kiểm checksum và CLI bằng fixture rồi chạy check-source trên nguồn chỉ đọc. Đối soát đủ 48 dòng kể cả mẫu bị chặn. Báo số mẫu đủ dữ liệu bắt buộc, thiếu bằng chứng hoặc bất tương thích theo query case, mode và vị trí. Tách các hạn chế chung của adapter khỏi số mẫu thiếu nguồn. Ghi riêng số mẫu có thể so đầu–giữa–cuối trong cùng mode. Nếu thiếu công cụ, trả Codex ví dụ và lệnh tái hiện, không tự viết script.

Lưu gói riêng pipeline_v2/reviews/cm4_p11_readiness_ag_<date>/ gồm bảng chi tiết, tổng hợp, REPORT.md, lệnh, SHA và checksum. Không ghi đè gói cũ. Dừng tại báo cáo, nêu đầu vào nào có thể khôi phục và chức năng tối thiểu còn thiếu. Không profiling, chạy B2/B3 thay chủ tiến trình hoặc thao tác campaign thật.

## Điều kiện cho bước sau

Đã chấp nhận phương pháp replay có kiểm soát. Muốn dùng số đo phải chứng minh trạng thái bền vững, đối số gọi, payload, token, evidence, quyền và admission tương đương trên cùng điểm cắt. Ghi rõ điều kiện cache từng phép đo, tách overhead profiler và thời gian trace lịch sử. Nếu cache ảnh hưởng quyết định hoặc quyền đọc, thiếu bằng chứng vẫn chặn. Không suy ra thời gian live hay savings từ parity.

Main xem phân bố mẫu hợp lệ và khoảng trống dữ liệu trước khi đề xuất builder, adapter hoặc benchmark tổng hợp. Chưa duyệt triển khai các phần này, sửa production hay inference.
