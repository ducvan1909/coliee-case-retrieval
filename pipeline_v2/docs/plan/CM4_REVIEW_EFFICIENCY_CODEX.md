# CM4 · Kế hoạch kỹ thuật tối ưu review sau M2a

**Dự thảo để duyệt · 15/12/2026** · [Bản ngắn](CM4_REVIEW_EFFICIENCY_OVERVIEW.md) · [Điểm vào CM4](../CM4_CURRENT.md)

Tài liệu này chưa giao triển khai. Khi người dùng giao M2b.1, chỉ thực hiện mục 3–5 và dừng. Mục 6–7 mô tả các quyết định sau đó. Giữ một candidate case mỗi lượt đánh giá, cho phép đọc bổ sung và giữ quyết định riêng theo mục tiêu viện dẫn.

## 1. Trạng thái và đối chứng

- **M1** trên `codex/review-efficiency-m1` tại `53761fc` kế thừa `compact-survey` tại `34dd508`. Kiểm offline 32/32 tests, 10.000 ca đối chiếu. Trên fixture 535 requests, median kiểm usage từ 1,59 s xuống 0,022 s. Giữ `StateView.request_budget_limits` và guard hiện hành.
- **M2a** trên `codex/review-efficiency-m2a` tại `e6a5a15c8e056c8bda724ec6a8943580103db607` là base cố định cho M2b.1. Đọc `pipeline_v2/reviews/cm4_review_efficiency_m2a/REPORT.md` tại commit này. 27/27 lifecycle tests đạt. Trong 114 tests hồi quy có 5 skip và 3 lỗi thiếu fixture `Q22_032817`, `Q49_087624`, `Q47_018712` đã tái hiện trên M1. Chưa xác nhận hiệu năng hoặc chất lượng live.
- **Bất biến M2a** — Phân biệt bằng chứng lịch sử có receipt, nguyên văn thực sự trong payload cuối và trạng thái received lưu bền. Không ghi delivery lúc prepare. Fit menu thận trọng trước, chỉ thử mở rộng khi đủ coverage, kiểm lại sau fit và quay về menu an toàn nếu cần. Tối đa hai lần fit cho mỗi cửa sổ byte. Khi commit kiểm lại request, revision, manifest, schema, aliases, nguồn và receipt.
- **Replay 64 release** — 44 đủ trong lượt hiện tại, 3 đủ khi hợp với lịch sử, 17 vẫn thiếu. Replay dùng nội dung lịch sử với menu và renderer fixture. 47 phạm vi đủ byte không chứng minh model sẽ chọn kết luận hoặc bỏ được 47 request.

## 2. Nguồn số liệu và cách đọc audit

Đọc các thư mục local dưới `pipeline_v2/reviews/` tại checkout main. Chúng có thể không có trong Git. Đối chiếu `cm4_review_token_audit_20261215/REQUEST_LEDGER.csv` và `cm4_single_review_audit_20261215/` gồm REPORT, ABLATION_INDEPENDENT, ABLATION_CUMULATIVE, CONTRACT_BENCHMARK, EVIDENCE_PRESERVATION, RECOVERY_SENSITIVITY, PROFILE_ACCOUNTING_CORRECTED và `SCRIPTS/task3_and_task8_ablation.py`. Trace lịch sử dùng `024310.txt` trong `compact-survey-e1-2cases-v2-20261214` và `053591.txt` trong `compact-survey-e1-053591-v4-20261215`. Không tạo lại campaign để bù artifact thiếu.

E1 có 704 physical attempts gồm 11 survey, 22 search corpus, 263 điều hướng, 406 assessment/identity và 2 terminal_stop. Phase 2 có 669 lượt, trong đó 203 kết luận gồm 198 assessment và 5 identity. Phí OpenRouter đã biết 0,241524 USD trên 0,255916 USD toàn pipeline. Báo riêng 3 unknown và Modal. Usage Phase 2 từ provider là 3.023.026 input và 52.513 output, tokenizer local đo 3.038.613 input. Không trộn hai cách đo.

| Biến thể độc lập | Ước giảm phí Phase 2 | Giới hạn áp dụng |
|---|---:|---|
| S2 · Gộp đoạn candidate case | 2,18% | Prototype có thể thay span của ref cũ. Đo lại với ánh xạ đúng M2a |
| S3 · Chọn ngữ cảnh query case | 10,90% | Gồm cả thu hẹp theo heuristic. Không gán toàn bộ cho M2b.2 |
| S5 / S6b / S4 | 4,69% / 10,16% / 3,16% | Instructions, compact schema, refs. Đo riêng và cộng dồn trên cùng workload |
| S7 · Điều hướng có một lựa chọn | 2,75% | 42 lượt tiềm năng cần xác minh trên state thực |
| S10 · CPU Profile sau gộp đoạn | −0,73% | Chi phí tăng theo giả định tránh được 70% lượt yêu cầu kiểm định danh |

Không cộng các tỷ lệ độc lập. S11 bỏ 44 release và 42 lượt điều hướng, còn 583 lượt. Bảng cộng dồn giữ phí đã biết và tính delta theo tỷ lệ cache lịch sử (44,70%). Bảng sensitivity tính lại tổng với cache bằng 0 (43,54%). So sánh lại với cùng biểu phí và cơ sở cache cho cả hai vế. S11 còn bỏ một số trường cấu trúc và vùng nguồn, không tương đương phạm vi triển khai bên dưới. S12 bỏ cả 64 release, kể cả 17 lượt thiếu. Không lấy các kịch bản này hoặc khoảng tham khảo 35–45% làm ngưỡng PASS.

## 3. M2b.1 · Phạm vi khi được giao

Mục tiêu duy nhất là giảm phần nguyên văn **candidate case** gửi trùng trong cùng request review. Giữ nguyên toàn bộ thông tin model được đọc, refs được chọn, khả năng đọc thêm và quyết định của host với cùng action. Không thu gọn query case ở mốc này.

Đọc AGENTS.md, CM4_CURRENT.md và CASE_TERMINOLOGY.md của checkout triển khai cùng kế hoạch này trên main. Kiểm tra Git root, HEAD, worktree, trạng thái và import. Đề xuất nhánh, worktree cách ly `codex/review-efficiency-m2b1` từ đúng M2a. Nếu đã tồn tại, kiểm tra lịch sử trước khi tiếp tục. Không merge main, không lấy HEAD mới của compact-survey thay base và không ghi đè thay đổi có sẵn.

**Danh sách file dự kiến** trong `pipeline_v2/experiments/context_manager_v2/` khi được giao M2b.1

| Phụ trách | File | Giới hạn |
|---|---|---|
| Implementer | `model_view.py` | Biểu diễn đoạn dùng chung sau khi định danh refs, chỉ cho review candidate case |
| Implementer | `action_contract.py` | Xác minh từng ref từ nội dung đã render trong `visible_refs` và `visibility`. Dùng cùng logic cho prepare và commit |
| Implementer | `engine.py` | Chỉ phần kết nối projection, tính token và fallback trong `_fit_review_payload`, `_fit_review_evidence_payload` nếu cần. Giữ nguyên admission, receipt, budget và giới hạn fit |
| Tester hoặc tester_advanced | `tests/test_review_evidence_dedup.py` | Fixture độc lập, kiểm payload cuối, commit, hồi quy M2a và đo trước/sau |
| Main | `pipeline_v2/reviews/cm4_review_efficiency_m2b1/REPORT.md` và `pipeline_v2/docs/CM4_CURRENT.md` trên nhánh thử | Nghiệm thu, kết quả, giới hạn và lệnh tái hiện |

Tối đa hai subagent. Đọc cả đường normal, frozen packet, input policy, renderer, restore_action và commit trước khi sửa. Nếu renderer hoặc consumer bắt buộc nhận nguyên văn trên từng record, xác định điểm không tương thích bằng fixture. Giữ dạng cũ cho trường hợp đó. Nếu không còn đường tích hợp an toàn trong phạm vi, bàn giao ca tái hiện và vị trí cần mở rộng. Không lách validator.

Không đổi source, canonical rows, writer snapshot, schema hành động, tập enum, quy tắc verdict, retrieval, chunk, E1, model, caps, guard, ledger hay protocol lưu bền. Không đổi thứ tự xử lý, tự release, nén instructions, rút gọn tên ref, thêm profile hoặc batching.

## 4. M2b.1 · Cách làm và điều kiện quay về dạng cũ

1. **Đo đối chứng trước sửa.** Lưu fingerprint payload, schema, refs, menu, coverage, số token và chi phí CPU trên cùng fixture. Phân loại trùng hệt, bao chứa, giao nhau một phần và không trùng. Đo số lượt đủ điều kiện. Không dùng evidence xuất hiện sau lượt hiện tại.
2. **Nhóm theo nguồn.** Chỉ gộp đoạn trùng trên cùng candidate case, source hash, phiên bản và phạm vi được hiển thị. Dùng khoảng byte UTF-8 nửa mở. Không lấp khoảng trống hoặc thêm byte ngoài hợp các đoạn gốc. Nếu phần giao có byte khác nhau, thiếu hash hoặc không kiểm chứng được offsets, giữ nguyên.
3. **Tách văn bản khỏi ref.** Ví dụ E01 [0,900), E02 [0,1024), E03 [800,1400) dùng chung khối T01 [0,1400). Giữ từng ref cùng khoảng gốc, vai trò, nhãn, cấu trúc, provenance và tín hiệu attribution. T01 chỉ là khối văn bản, không được dùng làm ref cho action. Không mở rộng E02 thành [0,1400). Không gộp vai trò của hai ref trùng chữ.
4. **Chứng minh trên payload cuối.** Từ alias hợp lệ và khối thực sự được gửi, cắt đúng phần byte của từng ref, kiểm lại case, nguồn, offsets, độ dài và nguyên văn với canonical record. Không suy delivery từ lookup phía host. Cùng phép kiểm phải chạy khi commit. Đường đọc payload và receipt cũ vẫn hoạt động. Không tạo proof mới cho ref bị cắt hoặc sai nguồn.
5. **Kiểm chi phí và fallback.** Tính đủ token văn bản, ánh xạ, nhãn và mọi chi phí mô tả phát sinh. Chỉ dùng dạng gộp khi ít token hơn và giữ tương đương. Nếu không chứng minh được, dùng dạng cũ trước admission trong giới hạn fit hiện có. Nếu không thể fit an toàn, giữ cơ chế chặn hiện hành. Không thử lại vô hạn, không tạo thêm admission hay provider request. Sai binding tại commit phải bị từ chối.
6. **Giữ ranh giới phép đo.** So sánh cùng cửa sổ dữ liệu trước để cô lập hiệu quả gộp. Kiểm riêng trường hợp fitting có thêm chỗ trống. Không dùng phần trống để tự thêm ngữ cảnh, đổi menu hay mở cặp mới trong mốc này.

## 5. M2b.1 · Nghiệm thu offline và điểm dừng

- Test trùng hệt, bao chứa, overlap dây chuyền, hai khoảng rời, cùng chữ khác nguồn/hash, UTF-8 nhiều byte, cùng đoạn khác vai trò, nhãn attribution và ref lặp. Test khối bị cắt, alias va chạm, ref giả, offsets vượt khối, sửa text, manifest sai, revision cũ, retry, unknown, crash/resume cách ly, normal và frozen fallback.
- Trên mọi payload đã gộp, khôi phục chính xác **100% refs gốc** cùng byte, vai trò, provenance và quyền lựa chọn. Không có byte mới hoặc mất byte. So tập visible refs, pending keys, menu, schema, quyết định validation, trạng thái sau cùng action với M2a. Payload hash có thể đổi, binding phải đúng payload mới. Khi không tương đương, không dùng dạng gộp.
- Kiểm lại nhóm 44 + 3 + 17 bằng dữ liệu hợp lệ. Không mở kết luận sớm cho 17 trường hợp thiếu. Giữ ca `053591.txt` với `030760.txt` (nguồn lồng), `086229.txt` (trùng trích dẫn), `045501.txt` (release lặp), `024310.txt` với `064454.txt` (bỏ sót). Không đưa gold vào prompt.
- Chạy test mới, `test_review_evidence_lifecycle`, `test_evidence_packet`, `test_evidence_continuity`, `test_passage_review`, `test_merged_hardening`, `test_recovery_contract_regressions` và `test_review_budget_view` bằng Python venv repo. Tester kiểm lại code cuối. Báo riêng lỗi cũ, lỗi mới, skip và artifact thiếu. Không tạo fixture giả để thay lịch sử.
- Báo tổng token trước/sau trên toàn mẫu và riêng phần đủ điều kiện, chi phí bảng ánh xạ, số fallback và nguyên nhân, latency CPU, số lần fit/tokenize, admission và deepcopy lịch sử. Không suy chi phí live từ microbenchmark. Nếu không giảm token ròng hoặc có sai khác chưa giải thích, giữ đường cũ và báo kết quả âm.
- Main kiểm diff với M2a, ghi lệnh, base, commit/push thực tế và giới hạn theo AGENTS.md. **Dừng sau M2b.1.** Không tự mở mốc kế tiếp.

## 6. Lộ trình sau M2b.1, chưa giao triển khai

| Thứ tự | Mốc | Điều kiện để đi tiếp |
|---|---|---|
| 1 | M2b.2 · Context theo need | Chỉ loại writer rows có quan hệ nguồn chứng minh thuộc riêng need khác. Giữ writer gốc, anchor, hỗ trợ, câu dẫn, antecedent, attribution, viện dẫn lồng, evidence dùng chung hoặc pending. Giữ phần chưa rõ. Không chọn theo label, ±300 byte hay mặc định lấy đoạn đầu |
| 2 | M2c.1 · Instructions | Xóa hướng dẫn lặp và trường Phase 1 đã chứng minh không còn consumer ở review. Giữ ràng buộc semantic, mô tả lựa chọn và tín hiệu nguồn |
| 3 | M2c.2 · Compact schema | Tách phần mô tả cần cho model khỏi schema cưỡng chế đầu ra. Kiểm các đường model/provider đang dùng, action hợp lệ, enum, validator, overflow và repair. Không giả định schema ngoài prompt thay được hướng dẫn |
| 4 | M2c.3 · Compact refs | Rút gọn ID theo request với ánh xạ hai chiều. Kiểm va chạm, stale ref, restore_action và commit. Tách riêng khỏi việc gộp nguyên văn M2b.1 |
| 5 | M3a · Điều hướng xác định | Chỉ tự thực hiện khi đúng một lựa chọn hợp lệ trên toàn search query và không cần phán đoán. Kiểm thứ tự, tiến triển, pending, crash/resume và terminal. Không tạo receipt giả |
| 6 | Đối chứng đầu tiên | AG thực hiện khi được giao riêng. So với đối chứng trên cùng workload, chỉ gộp các thay đổi đã qua kiểm tra |
| 7 | M2b.3, M2c.4, M3b | Sau đối chứng, thử riêng chọn bớt ngữ cảnh có đường đọc lại, schema tối giản và host quản lý hàng đợi. Đo đọc bù, sửa lỗi, thay đổi thứ tự và chất lượng |
| 8 | M4, M5, M6 | M4 thử CPU Profile theo nhu cầu, cache trong một query case. M5 theo [Citation Review](CM4_CITATION_REVIEW_CODEX.md) độc lập. Hoãn M6 batching tới khi có lợi ích so với single review đã tối ưu |

R1/R2 trong audit chỉ đo lượt đầu của 203 cặp. Trong 4.078 excerpts, 2.090 thuộc tập được prototype chọn, 1.988 bị bỏ và cần đường đọc lại. Bảo toàn toàn bộ tập đã chọn không chứng minh đủ ngữ cảnh. Không dùng R1/R2 nguyên trạng cho M2b.1. Không thay kết luận chưa gắn target thành âm, không cache verdict theo candidate case.

## 7. Đối chứng và phân công

Mỗi mốc báo hiệu quả độc lập và phần tăng thêm trên cùng workload. Tách MEASURED, REPLAYED, SIMULATED và UNKNOWN. Tính cả lỗi, retry, repair, đọc bù và thời gian chờ. Không tính dừng sớm, mất cặp hoặc thiếu evidence là tiết kiệm. Giữ bộ đo chi phí nhất quán, tách provider khỏi tokenizer local. So cả precision, recall, F1, số cặp hoàn thành, unresolved, false positive và false negative với gold độc lập khi có. Không suy chất lượng COLIEE từ protocol PASS.

Codex chỉ kiểm offline với fixture/mock và đọc lịch sử. AG phụ trách chọn query case, campaign, pins, prepare, seal, migrate/resume, inference, deploy và giám sát khi được giao theo [runbook](../CM4_AG_RUNBOOK.md) và [quy trình giám sát](../CM4_AG_MONITORING.md). Kế hoạch này không cho phép chạy thật.
