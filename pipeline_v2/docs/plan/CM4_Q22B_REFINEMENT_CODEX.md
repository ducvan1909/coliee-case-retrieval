# Prompt Codex Review Quality · Q2.2b cải thiện định danh tại host

Tiếp tục `codex/review-quality` tại `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval`, HEAD `0aa5d67fb9dd60769d1664a5cbfa36891309324a`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–5, 8 từ main `E:/Git/coliee-case-retrieval`. Kiểm Git root, trạng thái, import, AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md. Không merge main. Không chờ AG.

## Dữ liệu và phạm vi sửa

- Đọc báo cáo Q2.2, cm4_quality_q2_2_extension_audit và code index, extractor, validator. Ở main chỉ dùng hai thư mục cũ dưới pipeline_v2/reviews là cm4_profile_reference_offline_20261216 và cm4_profile_eval_f03d4a1. Kiểm checksum trước khi dùng. Tập 120 án này đã dùng để thiết kế bản sửa. Không tìm, đọc hoặc lấy mẫu từ tập AG mới. Không sửa scorer, nhãn, artifact hoặc dùng ID án để tạo ngoại lệ.
- Trong pipeline_v2/experiments/context_manager_v2, implementer sửa case_identity_profile.py và nếu cần thêm case_identity_rules.py. Tester độc lập chỉ thêm tests/test_case_identity_refinement.py, kiểm lại code cuối. Main quản lý replay, bảng kết quả và REPORT.md dưới pipeline_v2/reviews/cm4_quality_q2_2b cùng CM4_CURRENT.md trên nhánh. Không sửa index, source store, prompt, tool, schema model, cache production hoặc runtime gọi model.
- Giữ API build_profile, validate_profile và resolve_ref. Tăng EXTRACTOR_VERSION, kiểm ref sai phiên bản không được chấp nhận. Giữ nguyên raw bytes, byte offsets, source_hash, ID, role, phiên bản nguồn và provenance. Không tự nâng partially_checked thành checked. Không cho model thấy dữ liệu mới.

## Hai bước triển khai

1. Tái hiện baseline `f03d4a1` trên nguồn cũ bằng venv repo. Đối chiếu predictions, lỗi và metric với AG, ghi riêng biến động thời gian. Khóa fixture đối chứng trước sửa. Nếu thiếu dữ liệu, vẫn hoàn tất phần fixture độc lập và báo rõ phần chưa nghiệm thu.
2. Sửa theo thứ tự sau, đo riêng tác động từng nhóm quy tắc trước khi giữ lại.

| Ưu tiên | Thay đổi | Ca bắt buộc kiểm |
|---|---|---|
| P0 | Khoanh marker che theo đúng trường và span | Tên thẩm phán sau marker trên cùng dòng, ngày trước marker, tên/citation chỉ bị che một phần. Không phục hồi ký tự ẩn |
| P0 | Nhận dạng caption, Indexed As, running header và role tags | Phân biệt cùng tên khác cách viết với mâu thuẫn thật. Bảo toàn nguyên văn từng ref. Không nhận tên án được trích hoặc tiêu đề luật |
| P0 | Trích neutral citation và reporter citations rõ chủ thể trong header | Citation EN/FR song song, nhiều reporter, citation bị che, docket, án cấp dưới, citation lồng |
| P0 | Phân biệt ngày quyết định, ngày xét xử, ngày ký và quyết định bị kiện | Ngày không có nhãn giữ inferred nếu có căn cứ. Năm dẫn xuất kế thừa độ chắc chắn, không tính là evidence độc lập |
| P0 | Kiểm đoạn đầu và vùng judgment/signature cho judges khi thiếu hoặc cần xác minh | Phân biệt hội đồng, người viết, người ký, clerk, lời trích và phát biểu của các bên. Không gán người ký thành toàn hội đồng |

Chỉ tra vùng có ranh giới kiểm được, không quét body rộng. Giữ unknown nếu không rõ chủ thể. Khi hai nguồn thực sự mâu thuẫn, giữ cả hai cùng evidence. Parties chỉ ghi đề xuất P1, giữ toàn bộ P1 unchecked. Chưa mở footnote, suy luận court hoặc Q2.3.

## Nghiệm thu

- Test EN, FR, song ngữ, Unicode/CRLF, nhiều thẩm phán, marker thiếu, nhầm nguồn, ref cũ, byte sai và bất đồng giữa vùng. Chạy test mới, test_case_identity_profile, test_whole_case_source_index, test_quality_review_routing, test_review_evidence_lifecycle và regression liên quan trên code cuối. Kiểm query case và candidate case, dựng index mới và dùng lại.
- Đo trước/sau bằng quy tắc chấm cũ, tách 50 đại diện, 40 thử thách, 30 hồi quy và bản khử trùng. Báo P/R/F1, exact set, FP/FN, trạng thái, coverage, sai chủ thể, hallucination, over-suppression, 28 bẫy P0 và 17 bẫy P1 chưa hỗ trợ. Phân biệt đúng chủ thể, từ chối đúng và bỏ sót. Báo cả số trường đổi từ đúng sang sai và ngược lại. Nếu ref khác span tham chiếu, kiểm nguyên văn và chủ thể riêng, không sửa nhãn.
- Không chấp nhận lỗi binding, sai chủ thể, suy đoán text bị che hoặc hạ inferred thành thông tin chắc chắn mới. Mỗi nhóm sửa cần ca cải thiện tái hiện được. Nếu giảm precision hoặc làm mất giá trị đúng, cô lập quy tắc và giữ hành vi cũ cho phần chưa giải quyết. Không coi thiếu mẫu là đạt. Đo CPU, wall p50/p95, peak memory, byte xét thêm cho fresh/reuse, giữ chi phí index riêng.
- Giao REPORT.md, FIELD_DELTA.csv, ERROR_TRANSITIONS.csv, PERF.csv, script, lệnh tái hiện và hướng dẫn chấm phiên bản cố định. Không commit dữ liệu lớn. Main review diff, commit/push nhánh riêng và báo giới hạn. Không inference, retrieval mới, deploy hoặc thao tác campaign. **Dừng sau Q2.2b.**
