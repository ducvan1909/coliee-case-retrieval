# Prompt Codex Retrieval · R3.1.1 và R3.1.2 offline

Đọc AGENTS.md, CM4_CURRENT.md và [mục 6.6](CM4_QUALITY_EXPERIMENTS_CODEX.md) từ main. Làm trên codex/retrieval-quality từ b52f366faf98f9da71712e12339766d13f087d60. Đọc REPORT và AG_HANDOFF ở pipeline_v2/reviews/cm4_quality_r3_1/. Tách hai commit và báo SHA từng mốc. Chỉ fixture/mock, không mở DB thật, không inference, harness B2, chuẩn bị campaign, đổi pins hoặc production.

## R3.1.1 · Tương thích evaluation có UTF-8 BOM

Trong pipeline_v2/experiments/cm4_r31_shortlist/core.py dùng reader cục bộ cho evaluation ở cả reconstruct và audit_refs. Contract read hiện được import từ cm4_controlled_rerank. Không đổi parser dùng chung. Chấp nhận một BOM đầu file bằng utf-8-sig, giữ kiểm trùng khóa và lỗi encoding. Kiểm SHA-256 trên bytes gốc trước decode. Không sửa nguồn hoặc chuẩn hóa bytes khi lập provenance.

Thêm test trong tests/ của module cho hai đường đọc. JSON không BOM và có BOM phải cho cùng ordered refs và cùng HITS, PAIR_DELTA khi reconstruct. Hash nguồn phải khác đúng theo bytes. Hai BOM, UTF-8 lỗi, key trùng, đổi byte sai digest, sai binding và sai thứ tự phải bị phát hiện. Chạy bộ R3.1 và regression liên quan bằng .venv/Scripts/python.exe. Bàn giao AG lệnh dùng manifest nguyên bản, báo cáo tại pipeline_v2/reviews/cm4_quality_r3_1_1/. Commit và push trước khi chuyển mốc.

## R3.1.2 · Khả năng dựng đầu vào Review

Main giao implementer module offline mới pipeline_v2/experiments/cm4_r31_observation/ và tester độc lập phụ trách tests/ trong đó. Không sửa DualSearch, Engine, source_gate, quyền đọc hoặc policy. Báo cáo tại pipeline_v2/reviews/cm4_quality_r3_1_2/.

1. Lần producer và validator thật của origins, open_ref, observation, passage_session, cm4-source-bound-v5 và trạng thái trước Review. Liệt kê nguồn bắt buộc, phiên bản, nơi sinh và trường không thể suy từ bundle. Không suy open_ref từ hit_ref, text trùng, rank hoặc quyền cũ.
2. Dựng CLI kiểm offline trên fixture, tái dùng hàm thuần hiện có. Chỉ dựng observation nếu đủ liên kết tới nguồn, hash, offsets, lineage và đúng phiên. Báo riêng dữ liệu có thể dựng trước inference và dữ liệu chỉ phát sinh sau action như receipt. Không tạo receipt hoặc state giả để qua gate. Nếu thiếu producer, xuất bảng thiếu theo ref và dừng đúng lớp.
3. Kiểm BASELINE trước, CONTEXT sau. Test trùng văn bản khác ID, đảo thứ tự, scope sai, hash/offset sai, stale session, ref ngoài phiên, mất origin, alias và lịch sử phân kỳ. Yêu cầu không có cấp quyền sai, không sửa source và không lấy verdict lịch sử.
4. Bàn giao CLI PowerShell, schema, ma trận từng lớp theo mục 6.5, test, giới hạn và đề xuất cách xác lập cùng trạng thái ban đầu. Review diff, commit và push. Không mở R3.2.
