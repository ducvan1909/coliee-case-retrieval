# CM4 · Kế hoạch triển khai hiệu năng review

**15/12/2026 · M1 hoàn tất offline · Chỉ giao M2a** · [Bản ngắn](CM4_REVIEW_EFFICIENCY_OVERVIEW.md) · [Điểm vào](../CM4_CURRENT.md)

## 1. Base và phạm vi

Đọc kế hoạch này từ checkout main, kể cả khi nhánh thử chưa chứa tài liệu. Đọc AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md của checkout triển khai. Kiểm tra Git root, worktree, HEAD, trạng thái và đường dẫn import. Base bắt buộc cho M2a là `53761fc5801dcd7b1dcf92b3a73ed31838c5e533` trên `codex/review-efficiency-m1`, kế thừa compact-survey `34dd508`. Dùng nhánh và worktree cách ly `codex/review-efficiency-m2a` từ commit này, kiểm tra trước nếu đã tồn tại. Không merge main hoặc sửa checkout đối chứng. Nếu đã có công việc tương thích, tiếp tục từ trạng thái đã xác minh.

M1 đã thêm `StateView.request_budget_limits`. Báo cáo `pipeline_v2/reviews/cm4_review_efficiency_m1/REPORT.md` ghi 32/32 tests, 10.000 ca đối chiếu, fixture 535 requests giảm median kiểm usage từ 1,59 s xuống 0,022 s, số lần sao chép payload lịch sử từ 1 xuống 0. Chưa có số đo live. Giữ nguyên M1.

Codex chỉ làm code nền, fixture/mock và đọc artifact lịch sử. Không chọn tập chạy thật, prepare, pin, seal, migrate, resume run thật, inference, deploy hoặc gọi helper thật. Không đổi E1, model, caps, chunk, index, retrieval, reranker, shortlist, scoring, citation target, tiêu chí verdict, protocol lưu bền hoặc guard. Không đổi thứ tự candidate case, tự release, nén prompt, thêm profile hay batching trong M2a.

## 2. Đối chứng lịch sử và nguồn đo

Đọc tại checkout main trong `pipeline_v2/reviews/`. Các thư mục audit local có thể không nằm trong Git.

- `cm4_review_token_audit_20261215/REQUEST_LEDGER.csv` và `AUTOMATION_OPPORTUNITIES.md`, `cm4_review_runtime_audit_20261215/PROFILE_RESULTS.json`, `cm4_review_semantic_audit_20261215/GOLD_PATH_DETAILS.json`.
- `cm4_review_batching_audit_20261215/` gồm REPORT, CONTEXT_BREAKDOWN, BATCH_BENCHMARK, RECOVERY_BENCHMARK và script task5_and_task6_benchmark.py.
- `cm4_case_profile_audit_20261215/` gồm REPORT, SURVEY_COVERAGE_AUDIT, PROFILE_COST_BENCHMARK, CACHE_SIMULATION và SCRIPTS/task9_cost_model.py.
- Trace, ledger và payload của `024310.txt` trong `compact-survey-e1-2cases-v2-20261214`, `053591.txt` trong `compact-survey-e1-053591-v4-20261215`. Đây là dữ liệu lịch sử. Nếu thiếu artifact, ghi rõ phần không kiểm được. Không chạy lại để bù.

E1 có 704 physical attempts gồm 11 survey, 22 search corpus, 263 điều hướng, 406 assessment/identity và 2 terminal_stop. Phase 2 chỉ gồm 263 + 406 = 669, phí đã biết 0,241524 USD trên 0,255916 USD toàn pipeline. Báo riêng 3 unknown và Modal. Phân biệt usage provider 3.023.026 input, 52.513 output Phase 2 với 3.038.613 input đo bằng tokenizer local. Không tính lẫn hai cách đo.

## 3. M2a · Vòng đời yêu cầu đọc bằng chứng

**Câu hỏi nghiệm thu** — Khi toàn bộ khoảng yêu cầu thực sự có trong request hiện tại, model có bị buộc phải đọc lại hoặc release vì menu chỉ nhìn thấy receipt lượt trước không? 44/64 lượt release có dấu hiệu trùng excerpts. Chưa xác định bao nhiêu lượt bỏ được.

### Phân công và file được sửa

Trong `pipeline_v2/experiments/context_manager_v2/`, implementer chỉ sửa `action_contract.py`, `evidence_packet.py` và phần dựng view, kiểm action liên quan pending trong `passage_review.py`. Tester hoặc tester_advanced chỉ thêm `tests/test_review_evidence_lifecycle.py`. Main kiểm diff, nghiệm thu, ghi `pipeline_v2/reviews/cm4_review_efficiency_m2a/REPORT.md` và cập nhật `pipeline_v2/docs/CM4_CURRENT.md` trên nhánh thử. Tối đa hai subagent. Chỉ đọc file khác. Nếu cần sửa fitting, receipt, ledger hoặc protocol ngoài phạm vi, báo vị trí và ca tái hiện, không bỏ qua guard.

### Trình tự

1. Trước sửa, lập bảng 64 lượt từ lịch sử. Giữ run, request/call ID, attempt, canonical pair, request key, case ID, hash, khoảng byte, trạng thái trước/sau, refs thực có, receipt và action. Phân biệt đã nhận từ trước, đủ trong lượt này, thiếu một phần, sai nguồn, bị cắt và chưa xác minh. Đối chiếu 44 lượt nghi vấn. Thiếu dữ liệu thì ghi unknown, không suy từ excerpt preview.
2. Lần theo `passage_review.delivered`, `evidence_packet.refresh/gaps`, `action_contract.pending_requests/project`, bước fit và serialize cuối, ghi receipt, kiểm action và commit. Viết test tái hiện trên base trước. Nếu không tái hiện được lỗi, chỉ bàn giao test và phân tích, không thay runtime để đạt chỉ tiêu giảm lượt.
3. Nếu xác nhận lỗi, dùng phép tính coverage dùng chung cho menu và kiểm action. Chỉ hợp các khoảng byte đúng nguồn, hash và phạm vi hợp lệ. Dữ liệu đã giao phải có receipt hợp lệ. Phần hiển thị trong lượt hiện tại chỉ được dùng tạm cho đúng request khi chứng minh nó còn trong payload cuối và contract cho phép. Không ghi received khi prepare. Không lấy handles, map, metadata hoặc span đã bị cắt làm bằng chứng. Nếu menu thay đổi làm fitting thay đổi, kiểm lại payload cuối, giữ pending khi chưa chắc.
4. Khi commit, kiểm lại đúng request, revision, receipt và binding. Không nâng trạng thái bền từ request lỗi, unknown, stale hoặc retry chưa xác nhận. Không dùng coverage để thay thế điều kiện evidence của verdict. Giữ release rõ lý do và đúng key cho phần còn thiếu. Không tự kết luận, không tạo receipt giả.
5. So sánh trước/sau trên cùng fixture. Chỉ chấp nhận thay đổi menu, pending và trạng thái dẫn xuất giải thích được từ coverage đã chứng minh. Không ép khớp action lịch sử nếu action đó đã mất hiệu lực. Ghi điểm phân kỳ và đánh dấu phần sau là mô phỏng.

### Kiểm thử và điểm dừng

- Đủ, thiếu một byte, khoảng kề/overlap/có lỗ, UTF-8, cùng chữ khác án hoặc hash, cùng span khác vai trò, nhiều pending key, release sai key, stale revision, truncation sau fit, retry, unknown, crash trước/sau receipt và replay checkpoint cách ly. Chặn kết luận sớm khi vẫn thiếu bằng chứng bắt buộc. Không ghi trùng hoặc làm mất pending.
- Chạy test mới cùng `test_evidence_packet`, `test_evidence_continuity`, `test_passage_review`, `test_merged_hardening`, `test_recovery_contract_regressions` và `test_review_budget_view` bằng Python venv repo. Kiểm tra import đúng worktree. Nêu test trước sửa bị lỗi nào, sau sửa ra sao và các test skip.
- Main so diff với M1, báo số lượt xác minh được, số bị chặn đúng, chưa rõ, thay đổi menu và giới hạn. Không biến số release tiềm năng thành savings thực. Commit và push riêng nhánh thử theo AGENTS.md, ghi lệnh tái hiện, kết quả và hạn chế. **Dừng sau M2a.**

## 4. AG · Audit độc lập song song với M2a

Chỉ ghi trong `pipeline_v2/reviews/cm4_single_review_audit_20261215/` tại checkout main. Dùng lịch sử E1 và source tương ứng, không phụ thuộc diff M2a. Không sửa audit cũ, production, campaign hoặc chạy inference. Bàn giao REPORT.md, bảng theo request và kịch bản, script, test, lệnh tái hiện và giả định.

- Đối soát 669 lượt, 203 lần mở, 203 lần kết luận gồm 198 assessment và 5 identity. Phát lại phân phối đọc thêm theo từng cặp, gồm cả continuation, repair và retry. Không gom theo candidate case đơn thuần. Giữ chi phí của mọi công việc chưa chứng minh loại được.
- Đo riêng mỗi thay đổi và cộng dồn trên cùng workload. Tách M2a, M2b, M2c, M3a, M3b, profile độc lập và profile sau M2b. Dùng prompt, schema, payload serialize đầy đủ và tokenizer thật. Báo số request, input/output, phí, overflow, invalid refs, coverage, thời gian có thể đo, công việc bị thay đổi. Chạy kịch bản bảo thủ nếu thiếu thông tin. Không dùng verdict hay evidence tương lai để chọn việc.
- Loại hai terminal_stop khỏi Phase 2, vẫn tính trong pipeline. Tách 5 request_identity_check khỏi 5 conclude_candidate sau đó. Không xóa lượt kết luận. Thử giả định loại 0%, 70%, 100% lượt yêu cầu kiểm định danh, chỉ tính khi đủ điều kiện. Đo chi phí chèn profile và bỏ vùng header trùng một lần. Không cộng tiết kiệm của hai biến thể trùng nhau.
- Phân biệt MEASURED, REPLAYED, SIMULATED và UNKNOWN. Chỉ so verdict lịch sử khi còn đủ bằng chứng. Không suy chất lượng COLIEE từ schema PASS. Kết quả này và báo cáo M2a là đầu vào để chốt M2b.

## 5. Các mốc chưa giao

| Mốc | Phạm vi dự kiến và điều kiện mở |
|---|---|
| M2b | Đo và loại nội dung lặp trong một payload. Giữ nguyên writer đã đóng băng, provenance, vai trò, lead-in, antecedent, trích dẫn lồng và khả năng resolve từng ref. Kiểm cả chi phí đọc bù |
| M2c | Thử riêng rút gọn refs, instructions và schema. Kiểm ánh xạ ngược, enum, validator, output cap, lỗi và recovery. Tách hiệu ứng khỏi M2b |
| M3a | Chỉ tự điều hướng khi đúng một đường hợp lệ trên toàn search query, không cần quyết định ngữ nghĩa. Chỉ 21/203 lượt mở còn một lựa chọn, 15/203 lượt chọn khác mục đầu trang. Kiểm thứ tự, guard, crash/resume và tiến triển |
| M3b | Thử riêng hàng đợi do host quản lý. Phải chứng minh không mất cặp, không đổi binding, không giả receipt. So với M3a, đo tác động thay đổi thứ tự và mọi lượt đọc thêm |
| M4 | CPU trích định danh và vị trí có source hash, offsets và trạng thái xác minh. Cache trong một query case. Tách unchecked, unknown, suppressed và conflicting. Không dùng metadata để loại án. Chỉ mở sau khi đo phần lợi ích còn lại sau khử trùng |
| M5 | [Citation Review](CM4_CITATION_REVIEW_CODEX.md) là thử nghiệm chất lượng độc lập. Giữ target chưa gắn ở unresolved, không cache verdict theo candidate case |
| M6 | Hoãn batching. Nếu có lý do thử lại, so k=1 với k=3/4 trên cùng target hợp lệ, cùng mức escalation, retry và cap. Đo cả latency, chi phí và nhầm evidence |

Giữ các ca hồi quy `053591.txt` với `030760.txt` (viện dẫn lồng), `086229.txt` (trùng trích dẫn), `045501.txt` (đọc và release lặp), `024310.txt` với `064454.txt` (bỏ sót). Không đưa gold vào prompt. Mỗi mốc cần phạm vi file và giao việc riêng. Khi được phép vận hành, AG theo [runbook](../CM4_AG_RUNBOOK.md) và [giám sát](../CM4_AG_MONITORING.md). Không tự chuyển campaign hoặc áp pins mới cho run cũ.
