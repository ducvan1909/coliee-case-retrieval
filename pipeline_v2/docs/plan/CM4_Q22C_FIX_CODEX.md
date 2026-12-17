# Prompt Codex Review Quality · Q2.2c sửa lỗi Case Profile

Tiếp tục worktree C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval, nhánh codex/review-quality, base `e21ea8456323bd8dbe1c411333e294f16491f829`. Đọc [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2–5 và 8 từ main E:/Git/coliee-case-retrieval. Kiểm Git root, status, HEAD, import path, AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md. Không merge main. Làm ngay, độc lập với R2.6 và AG.

## Phạm vi

Đọc báo cáo cm4_quality_q2_2b và cm4_quality_q2_3a. Từ pipeline_v2/reviews ở main, dùng cm4_profile_reference_offline_20261216, cm4_profile_eval_f03d4a1, cm4_profile_reference_q22b_20261217 và cm4_profile_eval_q22b_20261217. Kiểm checksum, SCORING_PROTOCOL, REGRESSIONS, FIELD_READINESS, EVIDENCE_AUDIT và các ca gốc trước khi sửa. Giữ nguyên các bộ nhãn, scorer và kết quả cũ. Cả hai tập nay dùng cho hồi quy.

- Implementer chỉ sửa case_identity_profile.py và case_identity_rules.py trong pipeline_v2/experiments/context_manager_v2. Giữ API build_profile, validate_profile, resolve_ref, tăng EXTRACTOR_VERSION, kiểm từ chối ref sai phiên bản.
- Tester độc lập tạo tests/test_case_identity_q22c.py trong package trên, tái hiện lỗi trước sửa, kiểm bản cuối. Main quản lý script so sánh, báo cáo tại pipeline_v2/reviews/cm4_quality_q2_2c/ và cập nhật CM4_CURRENT.md trên nhánh. Tối đa hai subagent.
- Không sửa index, source store, Q2.3a, serializer model, prompt, tool, cache production hoặc pipeline chạy thật. Không dùng ID bản án làm ngoại lệ. Giữ byte nguồn, hash, offsets, role, version và evidence riêng từng giá trị.

## Thực hiện theo nhóm, đo sau từng nhóm

1. Tái hiện Q2.2b ở base so với artifact đã chấm. Kiểm đúng 24 regression reporter_citations gồm 21 claim chứa ngày bị che và 3 lần loại quá mức. Tách 19 hallucination và 2 Missing → Incorrect trong 21 ca. Xác định nguyên nhân từ nguyên văn, không ép số nếu dữ liệu khác.
2. P0 sửa nhận diện marker dạng `[DATE_SUPPRESSED]` và `<FRAGMENT_SUPPRESSED>` theo ranh giới giá trị. Không coi marker là năm hoặc citation hoàn chỉnh. Không khôi phục ký tự ẩn. Giữ citation nguyên vẹn bên cạnh khi có bằng chứng độc lập. Kiểm Temp. Cite, Cite As, neutral và reporter song song, nhiều citation một dòng, ngoặc năm bình thường, EN/FR, CRLF, marker sát biên hoặc giữa giá trị, citation lồng. Không bỏ cả dòng chỉ vì có marker.
3. P0 sửa nhận diện cấp tòa nối dòng Federal Court of Canada và Trial Division. Kiểm đối chứng khi dòng kế là tòa bị xét lại hoặc án trích. P0 tách style of cause, Indexed As và running header. Giữ nguyên mạo từ và tên gốc. Chỉ đưa tên chính thức đủ căn cứ vào case_name. Không tự nâng alias thành tên chính. Chỉ ghi alias và running header vào chẩn đoán host khi cần, giữ P1 unchecked. Thiếu căn cứ thì từ chối, không đoán.
4. P1 sửa judges ở đoạn đầu nhiều dòng và khi tên bên bị che nằm cạnh tên thẩm phán. Giới hạn phạm vi đoạn, kiểm người viết, người ký, clerk, trích dẫn và hội đồng. Không gộp người được nhắc trong body. Không mở rộng sang trích toàn body hoặc suy luận court.
5. Đo lại bằng venv repo, cùng scorer từng tập. So trước/sau theo từng split cũ 50/40/30 và mới 60/60. Giữ cách chấm khử trùng hồi quy cũ. Kiểm toàn bộ 45 và 56 bẫy, tách chưa hỗ trợ, từ chối đúng và bỏ sót. Báo TP/FP/FN, exact set, precision, recall, coverage, trường đổi đúng thành sai, suppressed, conflicting, lỗi ref và sai chủ thể. So CPU/wall p50/p95, memory, bytes, fresh/reuse, cả query case và candidate case.

## Điều kiện nghiệm thu

- Đối chiếu từng ca trong 24 regression. Không còn phát marker thành explicit. Khôi phục các citation đầy đủ có căn cứ, ghi riêng ca chưa xử lý. Không chấp nhận PASS chỉ vì ngừng trích toàn bộ trường. Giữ TP đã xác minh, kiểm FP mới trên từng split và không thêm lỗi sai chủ thể, suppression hoặc provenance. Cô lập thay đổi gây lỗi, ghi rõ phần chưa đạt.
- Thêm fixture tổng hợp chưa dùng khi sửa. Chạy test mới và regression Q2.2b, index, routing, lifecycle, prototype Q2.3a trên code cuối. Không sửa test hoặc fingerprint cũ để ép khớp. Phân biệt thay đổi version dự kiến với regression.
- Giao REPORT.md, REGRESSION_24.csv, FIELD_DELTA.csv, ERROR_TRANSITIONS.csv, FIELD_ELIGIBILITY.csv, PERFORMANCE.csv, script và lệnh tái hiện. Field eligibility chỉ là đề xuất offline. Neutral citation và ngày có uncertainty là ứng viên, judges explicit thử riêng. Không tự bật trường khác, không dùng profile làm chứng cứ đã delivery.
- Main review diff, commit/push nhánh riêng, báo commit và giới hạn. Không inference, retrieval mới, deploy, chuẩn bị hoặc sửa campaign/pins. **Dừng sau Q2.2c.**
