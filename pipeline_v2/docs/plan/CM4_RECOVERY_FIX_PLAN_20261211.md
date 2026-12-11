# Kế hoạch sửa và nghiệm thu pipeline CM4 sau khôi phục

Ngày 11/12/2026. Mốc rà soát là `main@531fcfe` và bản nháp trên nhánh `codex/schema-contract-recovery`. Tài liệu này dùng để giao việc. Chỉ AG chạy inference sau nghiệm thu local.

## 1. Điểm xuất phát và phạm vi

Run `selected10-fresh-20261211` có 10 query case. Query case đầu `024310.txt` đang dừng ở candidate case `049568.txt`, need `need-c0176ba84d3d020620bb6d2a`. Request `0c8f04824ebf886dc004a2f853554609b9ac41ec68179d2319c45d8489609029` nhận HTTP 200 nhưng host từ chối schema. Event 171 là receipt, chưa có action tương ứng. Chín query case sau chưa có PLAN.

Mốc đối soát là 43 controller requests, 42 actions, 194.475 input tokens, 4.407 output tokens, USD 0,01208242832 trong run này. Có 8 receipts embedding và 4 receipts reranker thành công. Toàn lineage có 56 controller requests, USD 0,01782285832 đã biết. Bảy embedding calls cũ còn unknown và chi phí Modal chưa xác định. Lần resume sau phục hồi vector thuộc cùng run.

Lỗi survey span và helper implementation pins đã có bản sửa. Dữ liệu vector đã khôi phục. Dùng lại bằng chứng và đưa các đường này vào regression. Bản nháp có sửa projection, test schema lồng, module recovery và ghi chú. Chưa nghiệm thu continuation qua entry point vận hành.

## 2. Phát hiện bổ sung qua đọc code

| Đường chạy và bằng chứng | Hậu quả hoặc điều kiện cần tái hiện | Việc giao và tiêu chí nghiệm thu |
|---|---|---|
| `train_run.status_run` gọi `read_run` trước khối bắt lỗi từng query case. Hàm này đọc cả PLAN đã tồn tại. `storage.read` ném `HarnessError(RuntimeError)` khi sai seal. Danh sách exception trong vòng lặp cũng thiếu kiểu này. | Một PLAN hỏng có thể làm mất toàn bộ báo cáo status đúng lúc AG cần chẩn đoán. | Tách xác minh định danh RUN và chẩn đoán từng artifact trong đường status. Test RUN hỏng, một PLAN hỏng, RESULT sai checksum và chín query case chưa chuẩn bị. Status phải chỉ đúng artifact lỗi. Run/resume/evaluate vẫn chặn sử dụng dữ liệu sai. |
| `train_run._saved_result` kiểm cả RESULT và seal. Evaluator dùng `campaign._result`, hàm trả về None ngay khi thiếu RESULT. | Cùng thư mục chỉ còn `RESULT.json.sha256` có thể được evaluator mô tả là chưa terminal trong khi runtime phát hiện artifact lỗi. | Dùng chung quy tắc đọc cặp file/seal. Test thiếu từng nửa, sai digest và cả hai vắng mặt qua status, resume và evaluate. Chỉ trường hợp cả hai vắng mới đủ điều kiện diễn giải là chưa xuất RESULT. |
| `compute/storage.write` tạo payload và seal qua hai lần mở file, có fsync riêng. | Ngắt giữa hai lần ghi để lại payload thiếu seal. Việc từ chối đọc là đúng. Một lệnh prepare được quảng bá là retry được cần xử lý trạng thái dở dang này. | Tiêm lỗi tại từng ranh giới ghi RUN, PLAN và marker import. Dùng staging hoặc journal cho giao dịch mới. Với artifact cũ thiếu chứng cứ, giữ nguyên và báo blocker kèm đường dẫn. Cấm tự cấp seal từ file chưa xác minh. |
| `train_run.execute_run` kiểm PAUSE cấp run rồi công bố query case đang chạy. `pause_run` chọn marker cấp query case từ STATUS tại thời điểm đọc. | Có cửa sổ cạnh tranh lúc chuyển query case. Cần thử liệu yêu cầu pause rơi vào query case trước trong khi runner mới tiếp tục admit. | Test đồng bộ bằng barrier tại thời điểm giữa kiểm marker và cập nhật STATUS, thêm trường hợp pause đồng thời với resume. Quy định ranh giới pause, kiểm marker đúng tại admission và ghi nhận rõ request đã in-flight. |
| `train_run._check_plan_identity` đòi mọi PLAN đều fresh và không inherited. Nó được gọi cả khi đọc manifest trong status/evaluate. | Run con có thể import thành công nhưng bị từ chối ngay khi mở lại hoặc đánh giá. | Kiểm PLAN inherited đúng một query case có descriptor đã xác minh. Chín PLAN còn lại theo cơ chế fresh hiện có. Test qua CLI status, resume và evaluate, gồm cả PLAN inherited đặt nhầm query case. |
| `evaluate_local_campaign._evaluate_cases` nhận cả COMPLETE và ACCEPTED_PARTIAL để tính micro khi mọi hàng có metrics. | Micro có thể bao gồm query case partial. Đây là vấn đề diễn giải chất lượng khi so hai campaign có độ phủ khác nhau. | Giữ số liệu tương thích và báo mẫu số COMPLETE, PARTIAL, query case chưa xong, số có gold và số được chấm. Test hai campaign có cùng prediction nhưng khác số partial, cùng trường hợp gold thiếu một query case. |

Các kết luận về luồng điều khiển trên dựa vào mã hiện hành. Race, crash giữa hai lần ghi và reopen run con là kịch bản kiểm thử sắp thực hiện. Sự cố đã quan sát trên run thật là receipt 171 bị từ chối.

## 3. Thứ tự sửa

### A. Đồng bộ action contract trước khi pin runtime

1. Lấy request manifest, outbound schema và raw response thật làm fixture rút gọn có đối chiếu hash. Tái hiện nguyên nhân bằng validator của host.
2. Trong `context_manager_v2/action_contract.py`, kế thừa sửa projection qua các nhánh anyOf/oneOf/allOf trên cùng đối tượng args. Bảo toàn tham số trùng tên thuộc đối tượng con độc lập. Trong `model_view.py`, sinh hướng dẫn release theo tool đã project. Kiểm cả read_case_passages, conclude_candidate và release_requested_evidence.
3. Trong `engine.py` và `grammar_compat.py`, áp điều kiện lý do theo contract của mode. Passage review dùng reason khi đóng search query có candidate case unresolved. Mode cũ tiếp tục kiểm unresolved_reason. Test lý do hợp lệ, rỗng, sai kiểu và cả hai mode.
4. Trong `generation_recovery.py`, tái hiện truncated → action thành công → truncated trên cùng công việc. Chỉ kết thúc chuỗi repair khi có tiến triển đúng need/candidate case. Thử success của công việc khác, receipt success nhưng action chưa commit và hai lần lỗi liên tiếp.

### B. Kiểm đầu vào và đường vận hành

1. Preflight đối chiếu manifest với shard JSON/NPZ, lexical SQLite, sparse postings, tokenizer và Qdrant. Tái dùng bằng chứng full scan có kiểm freshness. Thử thiếu shard, shard sai hash, Qdrant tắt và sai corpus. Chặn trước admission trả phí. Dry-run phục vụ chọn query case cần ghi phạm vi kiểm chính xác.
2. Đọc artifact JSON theo encoding UTF-8 đã dùng khi ghi. Test phục hồi response và cost summary với văn bản Unicode trên Windows dùng code page khác UTF-8. Kiểm payload hash và số tiền sau reopen.
3. Bổ sung exit record và giữ liên kết log khi chuyển PAUSED/BLOCKED. Xử lý lỗi status và cặp artifact ở mục 2. Khi trạng thái không đọc được, báo nguyên nhân gốc và path thay vì che mất lỗi bằng lần cập nhật STATUS tiếp theo.
4. Kiểm các nhánh import successor và provider hardcode bằng cấu hình thực sự được hỗ trợ. Với version lịch sử ngoài hỗ trợ, trả lỗi ngay ở preflight. Giữ policy retrieval hiện hành cho continuation. Đánh giá grounding policy mới trong campaign độc lập.

### C. Continuation có thể kiểm toán

1. Main chốt diff theo file và ý nghĩa trước khi lập pins. Kiểm hash run cha, event prefix, receipt 171, raw attempt/response, inventory 12 helper receipts, trạng thái settle và chín query case chưa chạy. Kiểm corpus, limits, tool semantics và cấu hình provider của hai PLAN/header theo từng trường. Chỉ cho phép khác biệt đã review.
2. Tạo run con có header mới và đúng thứ tự query case. Import nguyên payload event nghiệp vụ, checkpoint, wave/cache và raw receipt có binding kiểm được. Phân biệt file bất biến, trace append-only và checkpoint sẽ được thay thế. Ghi inventory cha trước/sau. Fence mọi entry point ghi vào cha sau chuyển quyền.
3. Chỉ mở chốt schema cho đúng prefix/receipt đã xác minh. Quyết định tiếp theo mang ordinal 44. Mọi receipt bị từ chối khác đi theo quy tắc dừng hiện hành. Test sửa một byte, đổi request ID, helper unknown, thay policy và gọi thẳng runner bỏ qua CLI.
4. Diễn tập trên bản sao offline có provider/helper bị chặn. Ngắt sau fence, sau tạo header, giữa import, trước/sau marker hoàn tất. Lặp prepare, mở lại bằng tiến trình mới và chạy hai prepare đồng thời. Yêu cầu đúng một run con hợp lệ, usage 43/42, cache materialized/consumed giữ nguyên và không có admission mới. Xác minh có thể dựng payload 44 đúng schema.

### D. Chất lượng output và bàn giao AG

1. Tester chạy tích hợp offline qua entry point thật với profile vận hành và transport giả. Bao phủ survey nhiều span → embedding/reranker → đọc/release evidence → đối chiếu danh tính → kết luận candidate case → đóng search query có unresolved → finish → export → evaluate. Thêm một query case train ngoài tập 10 và test terminal ledger đã có nhưng thiếu export.
2. Đối chiếu prediction với decisions đã chấp nhận, ID, hash, offsets và evidence thực sự được cấp. Review ngữ nghĩa riêng các trường hợp trùng tên khác án, nhắc qua án thứ ba và thiếu ngữ cảnh. Báo unresolved, partial và denominator. Nếu có gold đúng version, ghi hash, recall tại shortlist và precision/recall/F1 đầu cuối. Thiếu gold thì để metrics null và ghi rõ phần đã xác minh.
3. Main chỉ bàn giao sau khi tester độc lập đã kiểm bản code cuối. Ghi commit/pins, lệnh AG theo đúng tên run con, log/trace/ledger, guard và caps từ PLAN đã seal, cách pause/stop và baseline usage gồm unknown. Mốc AG xác nhận đầu tiên là request 44 trên run con, không submit lại wave đã có receipt. Mốc kế là đóng search query có unresolved và xuất kết quả terminal đầu tiên.

## 4. Phân công và hồ sơ nghiệm thu

Implementer chịu trách nhiệm runtime và migration. Tester xây fixture lỗi theo mục 2, chạy integration và regression sau khi nhận bản cuối. Main review diff, allowlist, phép đối soát và cách đọc metrics. Dùng tester_advanced thay tester khi review state/import cần đào sâu. Chỉ song song các phạm vi độc lập.

Lưu cùng biên bản nghiệm thu các lệnh đã chạy bằng Python của .venv, test pass/fail/skip, digest hai manifest, số event/receipt trước và sau, kết quả mở lại và số model calls trong diễn tập (yêu cầu bằng 0). Mọi sai khác provenance, usage không đối soát được hoặc nguy cơ gửi trùng đều chặn bàn giao AG. Chỉ công bố chất lượng tập 10 theo số query case thực sự hoàn tất và được chấm.

Tài liệu vận hành liên quan gồm [monitoring AG](../CM4_AG_MONITORING.md), [runbook](../CM4_AG_RUNBOOK.md) và [bằng chứng phục hồi vector](../CM4_VECTOR_SHARD_RECOVERY.md). Hướng dẫn resume trong tài liệu phục hồi vector thuộc điểm dừng trước receipt 171.
