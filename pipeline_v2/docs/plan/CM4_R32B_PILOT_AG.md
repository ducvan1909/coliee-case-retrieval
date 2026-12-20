# Prompt AG · R3.2b · Pilot kỹ thuật có điều kiện

Ngày 19/12/2026 người dùng đã duyệt AG chuẩn bị và chạy inference cho pilot này sau khi đạt điều kiện kỹ thuật và runtime. Không cần xin xác nhận lại khi đạt. Đọc AGENTS.md, [CM4_CURRENT](../CM4_CURRENT.md), [mục 6.8](CM4_QUALITY_EXPERIMENTS_CODEX.md), [runbook](../CM4_AG_RUNBOOK.md), [giám sát](../CM4_AG_MONITORING.md) và [kiểm từng CLI](CM4_R32A1_Q312_FOLLOWUP.md). Quyền mới chỉ áp dụng cho AG. Codex không vận hành thật.

## Phạm vi cố định

Đúng search query đầu theo PRE_REVIEW_SOURCES_51_GROUPS.csv của audit cm4_r31_ag_independent_audit_20261219. Đối chiếu đủ need_id, source hash và lineage từ inventory. Không thay bằng nhóm khác nếu lỗi.

| Run B2 | Query case | Search query ID |
|---|---|---|
| PROD_SELECTED10_EVFIX | 016438.txt | 3a111eb63a705ff7794113ab4112e9d0ebbc825a1aadecc18fbf6fbe9c431595 |
| PROD_SELECTED10_EVFIX | 024310.txt | 1817549ab2003a96c8aa1b4a2fab81476ed02aef6a56d9462d3825f195b129fd |
| PROD_CONTINUE_C74BFD | 028250.txt | 93fa25daad49ad8819d67e8bc36dec7186d07e216df96d95e1f9d258e4a1e058 |
| PROD_CONTINUE_C74BFD | 038947.txt | b2a2fa522f2ec8ed22932a95b9ed18e662adf675720d78f7828171dfa031c81f |
| PROD_SELECTED10_EVFIX | 053591.txt | f5ec8c8d69bfe189d4c5134c4fe659a5b1491af6eff6c8789f8972d0871a55f9 |

Mỗi nhóm so BASELINE và CONTEXT, tổng 10 phiên Review logic. Một phiên có thể cần nhiều request. Mốc đối chiếu đầu vào là 49 cặp BASELINE và 45 cặp CONTEXT cộng theo search query. Dùng pool và điểm B2 đã khóa, Top 10, Review gốc, cùng model, Case Profile OFF và advisory OFF. Không chạy mới Survey, retrieval, rerank hoặc PROPOSITION. Không thay production, không mở lại B2, không chạy 46 nhóm sau.

## Trước prepare

**21/12 · BLOCKED_NOT_CERTIFIED.** Chỉ chuyển sang prepare sau khi Codex và AG xác nhận [điều kiện R3.2b.5](CM4_R32B5_OPENROUTER_GUARD.md) và AG nghiệm thu tích hợp R3.2b.3b. Quyền chạy có điều kiện vẫn có hiệu lực, không cần xin lại khi đạt. Chỉ execute sau khi hoàn tất kiểm tra bên dưới.

**Cập nhật 20/12.** Prepare tại 2e852b4 đã dừng vì lệch mã nguồn. Giữ nguyên gói lỗi. [Đối chiếu pin](CM4_R32B3_RUNTIME_PINS.md) mới chứng minh có mã nguồn khớp. Chỉ thử lại bằng CLI chính thức sau khi có bản tương thích đã kiểm, dùng output mới và kiểm toàn bộ điều kiện bên dưới. Không sửa PLAN.json, đổi pin tại chỗ hoặc bỏ verify_runtime_code. Đã duyệt kiến trúc ba worker cách ly. Kiểm đủ ba bộ pin trước khi prepare mới. Giữ một registry chung và cùng phiên bản cho hai biến thể trong từng query case. Không chạy riêng nhóm dễ tương thích.

1. Sau khi sửa và nghiệm thu lỗi code pin còn lại của R3.2a.1, chạy CLI chính thức trên nguồn chỉ đọc, không vá code hoặc bỏ guard. Đối chiếu 51 BASELINE, 510 refs mỗi phía, provenance, consumer và 5 prefix đầu cho cả hai biến thể. Giải trình mọi sai lệch. Chặn khi sai binding, thiếu quyền hoặc không chứng minh được trạng thái độc lập. Ghi riêng quyền nào chỉ phát sinh khi thực thi.
2. Xác minh có đường chạy Review thật đã kiểm thử cho adapter này. Phải khởi tạo từ đúng prefix sau Survey trước request_admitted đầu tiên thuộc search, giữ source gate approved và dữ liệu Survey. Mỗi phía có state, session, ledger và đầu ra riêng. Host phải kiểm quyền, fitting, receipt và commit theo runtime gốc. Phải có cơ chế giới hạn một search query theo ID, dừng trước khi gửi cho nhóm khác và chống gửi trùng. Không đưa gold, nhãn lịch sử, verdict cũ hoặc state Review của phía kia vào model.
3. CLI inspect hay state probe trả exit 0 không tự chứng minh được các điều kiện trên. Nếu chỉ có mô phỏng, báo BLOCKED_RUNTIME với bằng chứng đường gọi và chức năng thiếu cho Codex. Không tự viết runner, sửa pins, giả grant hoặc dùng lệnh campaign toàn pipeline để thay thế. Q3.1.2 kiểm độc lập, không cần chờ.

## Prepare, thực thi và điểm dừng

Khi các bước trên đạt, AG được prepare gói pilot cách ly. Ghi commit và đường CLI, asset, pins, phạm vi ID, prefix, registry, guard, giới hạn request/token hiện hành, log, checkpoint và cách pause/stop. Không đặt trần USD. Kiểm không có phiên trùng hoặc request còn in-flight. Chỉ execute sau preflight, verify và seal thành công theo CLI đã nghiệm thu. Không tự nới guard, không tự retry.

Theo dõi từ request đầu, kiểm đúng candidate case, quyền đọc, evidence sau fit, receipt và tiến triển từng need. Dừng khi lỗi, outcome UNKNOWN, sai binding, nguy cơ gửi trùng, rò state, vượt phạm vi hoặc lặp theo quy trình giám sát. Giữ nguyên artifact và ghi request/call ID, checkpoint, usage kể cả lỗi và phí chưa biết. Không reset, fresh hoặc tự chạy lại sau sự cố.

Khi hoàn tất, báo kết quả theo từng nhóm và từng biến thể, chênh lệch cặp, số request, token, cache, thời gian, chi phí và lỗi. Chỉ chấm sau khi khóa đầu ra. Không suy F1 toàn mẫu từ pilot. Dừng và báo trước mọi mở rộng.
