# Phase 1 E1-Compact trên nhánh `compact-survey` · Chỉ dẫn triển khai cho Codex

**14/12/2026 · PLAN_ONLY.** [Bản ngắn](CM4_E1_OVERVIEW.md). Khi được giao triển khai, tạo worktree riêng cho `compact-survey` từ `main`. Kế thừa toàn bộ `pipeline_v2/`, chỉ thay Phase 1 và các điểm nối tối thiểu để chạy được đến kết quả cuối.

## 1. Phạm vi và nguyên tắc tách biệt

- **Đối chứng** là `pipeline_v2/` tại commit gốc trên `main` cùng kết quả lịch sử có provenance riêng. Giữ nguyên checkout, code và campaign AG đang dùng. Mọi thay đổi triển khai, kể cả sửa lỗi phát hiện trong thử nghiệm, chỉ thực hiện trên `compact-survey` trong phạm vi mục 3.
- **Thử nghiệm** sử dụng chính `pipeline_v2/` trong worktree `compact-survey`. Tái sử dụng trực tiếp CLI, runtime, transport, kiểm soát ngân sách, ledger, checkpoint và evaluation. Tách dữ liệu ghi theo run. Không tạo package pipeline thứ hai, sao chép downstream, đổi hàng loạt import hoặc merge về `main`.
- **Biến thay đổi duy nhất về thuật toán là Phase 1.** Dùng E1-Compact thay vòng survey cũ cho workload thử nghiệm. Giữ nguyên code retrieval, embedding, chunking, reranker, candidate case review, scoring và các giá trị model, caps, corpus, tập query case. Nếu phát hiện lỗi ngoài Phase 1, ghi nhận riêng, không sửa trong mốc này.
- Codex chỉ triển khai code nền/phần cơ bản, kiểm local bằng fixture/mock và bàn giao commit, cách dùng CLI, giới hạn kỹ thuật. AG chọn query case, chuẩn bị campaign/continuation, chốt và khóa cấu hình/pins, prepare/preflight/verify/seal rồi deploy/chạy/giám sát/đánh giá theo phạm vi được giao. Codex không thực hiện các bước chuẩn bị run thật kể cả offline; không cần đợi AG chọn query case để hoàn tất code. Nếu có vướng mắc, ghi rõ bước bị chặn và tiếp tục phần độc lập.

## 2. Khởi tạo nhánh mà không làm gián đoạn đối chứng

Thực hiện tại checkout gốc. Đọc quy định hiện hành và ghi lại các đường dẫn tuyệt đối trước khi chuyển thư mục.

```powershell
git rev-parse --show-toplevel
git status --short --branch
git rev-parse HEAD
git worktree list
git branch --list compact-survey
git branch --remotes --list origin/compact-survey
Get-Content AGENTS.md -Encoding UTF8
Get-Content pipeline_v2/docs/CM4_CURRENT.md -Encoding UTF8
Get-Content pipeline_v2/docs/CASE_TERMINOLOGY.md -Encoding UTF8
$root = git rev-parse --show-toplevel
$base = git rev-parse HEAD
$python = Join-Path $root '.venv/Scripts/python.exe'
$target = Join-Path $HOME '.codex/worktrees/compact-survey/coliee-case-retrieval'
$p = Join-Path $root 'pipeline_v2/experiments/cm4_phase1_batch_prototype'
$r = Join-Path $root 'pipeline_v2/reviews/cm4_phase1_e1_refinement_20261214'
Get-Content "$r/INTEGRATION_INPUTS.md" -Encoding UTF8
Import-Csv "$r/BENCHMARK_V2_METRICS.csv" | Where-Object { $_.config_label -eq 'E1_Compact_flat_hybrid' -and $_.data_tag -like 'HISTORICAL*' }
```

Xác minh HEAD là commit gốc dự định trên `main` chứa kế hoạch này. Ghi riêng commit, pins và lineage của từng run đối chứng, vì chúng có thể khác HEAD. Khi chuyển máy, đọc mục phục hồi trong `CODEX_HANDOFF.md`. Chỉ khi chưa có nhánh local/remote và đường dẫn đích chưa tồn tại, dùng lệnh sau để tạo worktree.

```powershell
git worktree add -b compact-survey $target $base
```

Nếu đã có nhánh, kiểm tra base và trạng thái, tiếp tục từ worktree hợp lệ. Nếu chỉ có nhánh remote, lấy đúng nhánh đó. Không reset, force, stash, checkout đè hay tạo nhánh trùng. Gắn worktree vào chat theo công cụ Codex Desktop. Chạy `Set-Location -LiteralPath $target` với đường dẫn worktree đã xác minh. Kiểm tra `git rev-parse --show-toplevel`, `git branch --show-current` và đường dẫn `pipeline_v2.__file__` trước khi sửa. Dừng nếu nhánh khác `compact-survey` hoặc Python nạp code từ checkout đối chứng.

**Đầu vào local cần bảo toàn.** Lúc lập kế hoạch, prototype AG và ba thư mục review audit, prototype, refinement chưa được Git theo dõi. Worktree mới không tự có các file này. Đọc qua đường dẫn gốc `$p`, `$r`, ghi hash trước khi chuyển code. Đọc `REPORT.md`, `COVERAGE_GAP_AUDIT.md`, `SOURCE_GATE_READINESS.json`, `REQUEST_ACCOUNTING.md`. Nếu thiếu dữ liệu, ghi blocker cụ thể, không dựng đáp án từ báo cáo. Không symlink ngược về code cũ. Chỉ dùng chung đầu vào bất biến như corpus, tokenizer và tài sản index theo đường dẫn cấu hình, kiểm hash và mở chỉ đọc. Không commit cache, credential hay nguyên văn án.

## 3. Phân công và giới hạn ghi

Main giữ base SHA, giao theo AGENTS.md, review diff và nghiệm thu. Tối đa hai subagent, implementer và tester độc lập. Mỗi lần giao nêu input, file được sửa, đầu ra và tiêu chí. Tester kiểm tra lại bản code cuối. Toàn bộ đường dẫn sau tính từ worktree mới.

| Chủ trách | Được ghi | Trách nhiệm |
|---|---|---|
| Implementer | `pipeline_v2/experiments/context_manager_v2/compact_survey/` mới, phần điều phối survey trong `context_manager_v2/engine.py` | Chỉ chuyển logic E1-Compact cần dùng từ prototype, nối vào vòng lặp sẵn có |
| Implementer, khi có bằng chứng cần sửa | Trong `pipeline_v2/experiments/` chỉ phần chọn survey và kiểm tra cấu hình, pins, resume ở `cm4_local_runtime/runner.py` và `context_manager_v2/live.py`. Cho phép một cấu hình thử nghiệm riêng dưới `pipeline_v2/configs/runtime/` | Tận dụng cơ chế cấu hình hiện có, không viết lại CLI, transport, storage hoặc runtime |
| Tester | `pipeline_v2/experiments/context_manager_v2/tests/test_compact_survey*.py` mới | Test độc lập, fixture giả lập, cách ly và hồi quy |
| Main | `pipeline_v2/docs/CM4_CURRENT.md` **trên nhánh thử nghiệm** và `pipeline_v2/reviews/compact_survey/` mới | Trạng thái riêng, lệnh đã kiểm, hướng dẫn AG và số liệu nhỏ |
| Runtime và kiểm thử | Root run chuẩn của CM4 trong worktree mới, ID có tiền tố `compact-survey-`, ngoài Git | Cache ghi, trace, ledger, receipts, checkpoint, kết quả theo run |

Chỉ commit file trong phạm vi trên. Không sửa prototype gốc, báo cáo cũ, Source Gate, `survey_completion.py`, dependency hay cấu hình chung. Nếu cơ chế pin hoặc kiểm tra cấu hình yêu cầu file khác, ghi rõ symbol và lý do, dừng riêng phần đó để Main đánh giá, không tự mở rộng.

## 4. Giữ cố định điều kiện so sánh

| Thuộc tính | Giá trị |
|---|---|
| Contract | `E1_Compact`, `cm4-batch-e1-compact-v2`, `allow_subspan=False`, `allow_same_unit_continuation=True` |
| Văn bản | `existing_domain`, `flat_sentence`, giữ nguyên ID, SHA-256, offsets UTF-8 và provenance |
| Planner | `hybrid_planner`, `on_demand`, `overflow_policy='hybrid'` |
| Token | 3.800 token nguồn mỗi batch theo planner, mục tiêu đầu ra 720, trần input 8.500, output 1.024, context 12.288 |
| Giới hạn recovery hiện có | 2 repair/batch, độ sâu split 6, 2 mở rộng context/unit, 6 continuation/batch |
| Số cuộc gọi thật khi Codex kiểm thử | 0 provider, 0 helper, chi phí phát sinh 0 |

Không mở sang `full_source` hoặc miễn trừ 9.108 byte ngoài miền trên 5 query case. Không thay D, E1-Full, E1-Minimal, bản đồ điều hướng hay cách chia câu. Không dùng gold hoặc số nhu cầu lịch sử để chọn batch. Giữ `rq` là search query tách biệt với căn cứ nguyên văn của query case.

## 5. Các mốc triển khai theo thứ tự

### 5.1. Tìm điểm thay survey trong runtime kế thừa

1. Lần theo luồng `cm4_local_runtime/runner.py` → `context_manager_v2/engine.py` → Source Gate → retrieval. Ghi rõ symbol bắt đầu survey, nơi nhận response, nơi lưu state và biên chuyển bước. Chỉ đọc phần sau đủ để kiểm chứng contract.
2. Chọn E1-Compact bằng cấu hình workload thử nghiệm, không đổi mặc định chung. Giữ CLI và đường gọi provider hiện hành. Đưa payload và schema mới qua cơ chế request, guard, receipt và checkpoint sẵn có. Khi E1 bị lỗi, pause theo quy tắc hiện hành, không tự chuyển sang survey cũ. Responder lịch sử chỉ nằm trong test offline.
3. Triển khai cơ chế đưa phiên bản E1 và cấu hình vào pins khi AG tạo run mới; Codex chỉ kiểm cơ chế bằng fixture/mock, không tạo hoặc khóa run thật. Dùng cơ chế lưu trạng thái hiện có để giữ batch, coverage, cursor và revision. Không tạo ledger song song. Từ chối resume checkpoint đối chứng, sai pins hoặc sai phiên bản. Không dùng lại permit, writer lock hay thư mục ghi của run cũ.
4. Kiểm tra đường dẫn tuyệt đối sau khi resolve, kể cả junction. Mọi dữ liệu ghi phải nằm trong worktree thử nghiệm. Chỉ đọc corpus, tokenizer, index và bản sao bằng chứng lịch sử đã xác minh. Chạy thử bằng fixture và kiểm tra không có file đối chứng bị thay đổi.

### 5.2. Xây Phase 1 từ prototype đã kiểm chứng

Chuyển phần cần thiết của `source_repr.py`, `planner.py`, `prompts.py`, `schemas.py`, `arch_e.py`, validator và state machine sang `pipeline_v2/experiments/context_manager_v2/compact_survey/`. Không mang D, E1-Full, E1-Minimal, nghiên cứu so sánh hay responder giả vào luồng live.

- Tạo mã câu theo thứ tự nguồn, giữ bảng ID → paragraph, SHA và khoảng byte UTF-8. Không lọc bằng regex. Kiểm tra tái dựng nguồn và phân biệt primary với context chỉ đọc.
- Đóng gói câu liền nhau theo cấu hình mục 4, tokenize payload cuối gồm prompt và trạng thái động. Điều chỉnh batch kế tiếp chỉ từ các lượt đã hoàn thành của query case hiện tại. Khi cần context, chỉ mở rộng phần liên quan. Không đánh giá hộ câu bị bỏ sót.
- Giữ response `st, needs, ns, mc, cont` và mỗi need có `refs, anc, attr, rc, ok, rq`. Kiểm schema và grammar local, sau đó kiểm ngữ nghĩa của refs, trích dẫn, attribution, mâu thuẫn và trạng thái. Không dùng `rq` thay cho nguyên văn. Không coi parser PASS là quyết định đúng.

### 5.3. Khóa lỗi anchor bằng test trước khi sửa trong E1

Dùng hai câu giả lập có ID `S001`, `S002` trong cùng batch. Gọi `validate_e_batch_response` với `st=complete`, `ns=[]`, `mc=[]`, `cont=null`. Mỗi need có `attr=court`, `rc=authority_reference`, `ok=true`, `rq` hợp lệ và khác nhau. Hai mẫu sau đã bị validator cũ chấp nhận sai.

| Mẫu | Refs của từng need | Anchor | Kỳ vọng |
|---|---|---|---|
| 1 | `[S001,S002]` | null | Từ chối vì không xác định duy nhất một câu |
| 2 | `[S001,S002]` và `[S001]` | Cả hai null | Từ chối vì nhiều refs và dùng chung S001 |
| 3 | `[S001,S002]` và `[S001]` | Need đầu có trích dẫn hợp lệ, need sau null | Từ chối vì S001 dùng chung, kể cả khi đảo thứ tự |

Lưu kết quả trước sửa. Đảm bảo lỗi đến từ quy tắc anchor, không phải JSON thiếu trường hoặc ID ngoài batch.

### 5.4. Sửa validator và xử lý tiếp

1. Trong `validate_needs_list`, kiểm tra mọi ref của mọi need, kể cả need nhiều refs. Chỉ cho phép `anc=null` khi đúng một ref là câu primary nguyên vẹn, duy nhất cho nhu cầu đó. Không áp chính sách mới cho contract khác. Không dùng sai số ±2 byte để quyết định bỏ anchor. Chỉ chấp nhận khác biệt khoảng trắng nếu mapping chuẩn chứng minh được và không nuốt ký tự nội dung.
2. Với anchor tường minh, kiểm tra khớp duy nhất trong nguồn được phép. Mọi ref dùng để xác nhận coverage phải có căn cứ tương ứng. Không mặc định mở rộng phần trích ngắn thành toàn câu. Giữ trường hợp nhiều nhu cầu có căn cứ tường minh chung hợp lệ. Nếu contract không biểu diễn được phần còn thiếu, để pending hoặc blocked.
3. Tại `validate_received_response` và trước `commit_or_recover`, đối chiếu cả quyết định đang chờ và đã nhận từ các lượt trước. Dùng danh tính nguồn, khoảng byte, ID gốc và revision phù hợp để nhận ra cùng câu qua split, continuation và resume. Không dựa riêng vào số lần ID xuất hiện trong response hiện tại.
4. Nếu lượt trước đã dùng anchor null và lượt sau phát hiện nhu cầu khác trên cùng câu, không được ghi thêm quyết định mâu thuẫn hoặc tự sửa evidence đã commit. Giữ lịch sử, chặn đóng survey và ghi lý do rõ ràng khi contract hiện tại không thể giải quyết an toàn. Với `same_unit` còn mở, không xác nhận toàn câu đã xong. Không tạo vòng repair vô hạn.
5. Response bị từ chối không được thêm accepted need, coverage, permit hoặc đánh dấu hoàn thành. Vẫn ghi attempt, usage, lý do và quan hệ request cha/con. Outcome unknown phải dừng, không gửi lại. Giữ nguyên checkpoint đã seal. Không dùng checkpoint vòng cũ để tiếp tục logic mới.

### 5.5. Kiểm thử bắt buộc

- Một câu, một need, toàn câu, null hợp lệ. Một câu nhiều need có trích dẫn rõ ràng hợp lệ. Anchor mơ hồ, refs trùng, nguồn chỉ đọc, sai hash, trích một phần và UTF-8 nhiều byte phải được kiểm đúng.
- Thử cả thứ tự null rồi explicit và explicit rồi null trên cùng câu qua hai response, cả khi restart giữa hai lượt. Thử tiếp tục hợp lệ với nhiều need có anchor rõ ràng. Đảm bảo không mất need, không nhân đôi và không đóng survey khi còn phần chờ.
- So sánh chạy liền và resume sau prepare, receive, validate, commit. Kiểm tra response cũ, trùng, bị cắt, không tiến triển, hết giới hạn. Kiểm tra batch thường sau split vẫn được đếm đúng. Không chấp nhận đủ ID như bằng chứng đủ byte.
- Chuyển các ca regression liên quan vào suite E1, không sửa test cũ. Chạy trong worktree mới bằng Python đã xác định ở mục 2.

```powershell
& $python -B -m unittest discover -s pipeline_v2/experiments/context_manager_v2/tests -p "test_compact_survey*.py" -v
& $python -B -m pipeline_v2.experiments.cm4_local_runtime --help
```

### 5.6. Đối soát replay trước và sau bản sửa

Tạo test replay riêng trong E1, chuyển logic đọc fixture cần thiết vào test. Dùng `benchmark_v2.run_task11_end_to_end` làm tham chiếu cấu hình, chỉ chạy tổ hợp `E1_Compact_flat_hybrid` theo cấu hình của `studies_stage2._run_sim` qua runtime kế thừa với transport giả với `checkpoint_dir=None` hoặc cache mới. Không gọi bộ tạo báo cáo vòng 2. Dùng `load_historical_decisions_for_case` và `make_historical_responder` ở mode `historical_decision`, giữ `strict_no_fake_negatives=True`. Riêng `006926.txt` bật `include_sqlite_survey_only=True` và báo tách riêng.

| Query case | Requests | Input | Output | Needs |
|---|---:|---:|---:|---:|
| 024310.txt | 1 | 1.560 | 365 | 4 |
| 053591.txt | 3 | 6.334 | 1.180 | 13 |
| 016438.txt | 3 | 6.015 | 739 | 6 |
| 038947.txt | 3 | 7.135 | 1.240 | 15 |
| 028250.txt | 4 | 10.073 | 1.348 | 13 |
| **5 workflow hoàn chỉnh** | **14** | **31.117** | **4.872** | **51** |
| 006926.txt, chỉ survey SQLite | 4 | 11.002 | 1.680 | 19 |
| **Tổng 6 survey** | **18** | **42.119** | **6.552** | **70** |

Đây là mốc replay trước sửa. Không ép số lượt hoặc token phải bằng bảng. Đối soát từng need bằng nguồn, evidence spans, attribution, revision và `rq`, không chỉ đếm số hàng. So sánh hợp khoảng byte negative với lịch sử, không gán phần bù thành negative. Báo riêng số request, attempts, split events, split children, retry, repair, continuation, unknown, input/output và thời gian local kể cả lỗi. Ghi rõ latency và chi phí provider của E1 chưa đo.

## 6. Kiểm chứng biên Phase 1 với các bước kế thừa

**Biên kết thúc survey.** Dùng `evidence_gate.py` của prototype làm tham khảo để ánh xạ kết quả E1 vào `source_gate.py` và `survey_completion.py` có sẵn, giữ contract `cm4-source-bound-v5`. Dựng proposition từ nguyên văn, gắn SHA, offsets, stable source ID, revision, attribution và `retrieval_query`. Đối soát hợp khoảng byte đã xử lý với miền yêu cầu. Kiểm tra readiness và quyền tìm kiếm từng need độc lập. Nếu còn khoảng trống, draft hoặc context chưa giải quyết, ghi pending/blocked. Không tự sinh negative. Khi chạy `survey-only`, đóng checkpoint tại biên này trước mọi thao tác tìm candidate case, materialize cache hay gọi helper.

**Luồng đầy đủ.** Với `full`, chỉ chuyển các permit hợp lệ sau khi survey đóng sang retrieval hiện hành. Giữ nguyên cách lập search query, giới hạn embedding, index, top-k, reranker, shortlist, candidate case review, quyết định viện dẫn và cách chấm hiện hành. Không đưa survey cũ trở lại khi resume. Lưu liên kết từ need gốc tới search query, candidate case và prediction. Không nhập kết quả lịch sử vào đường live để làm cho hai nhánh giống nhau.

**Kiểm tra cô lập thay đổi.** Với cùng permit và cùng fixture phản hồi retrieval, reranker và review, so sánh thứ tự candidate case, shortlist, quyết định và prediction với kết quả đối chứng đã lưu. Chuẩn hóa riêng ID run và timestamp khi so sánh, giữ nguyên ID nguồn và offsets. Tách phép kiểm này khỏi phép đo chất lượng khi đầu vào Phase 1 khác nhau. Nếu thiếu fixture thực, kiểm bằng dữ liệu giả và đánh dấu đối soát lịch sử còn thiếu.

**Vận hành an toàn.** Giữ guard, giới hạn request/token/cost và quy tắc dừng từ workload đã xác minh. Bắt buộc cấu hình riêng cho E1 trước khi cho phép live, không tự suy caps từ số lượt replay. Kiểm tra pause/resume và chống gửi trùng xuyên biên survey → retrieval với transport giả. Lưu riêng logical request, physical attempt, request/call ID, retry, lỗi, unknown, token, chi phí và latency. Không áp dụng hồi tố các bản sửa cho run đã pin.

## 7. Nghiệm thu và điểm dừng

| Điều kiện | Bằng chứng cần nộp |
|---|---|
| Cách ly hai nhánh | SHA gốc, SHA `compact-survey`, module nạp từ worktree thử nghiệm, đường ghi riêng, diff downstream rỗng. Không đổi file đối chứng hoặc run đang hoạt động |
| Phase 1 | Test âm/dương và resume PASS. Đích replay giữ đúng 51/51 needs trên 5 query case và 19/19 bổ sung, 0 byte chưa đánh giá, readiness 5/5 và 6/6. Không tạo negative giả. Nếu thiếu căn cứ ghi ID, byte và blocker |
| Hai phạm vi chạy | `survey-only` dừng đúng biên, 0 helper. `full` ra kết quả cuối và đối soát được downstream bằng fixture. Không còn đoạn chưa triển khai hoặc fallback về CM4 cũ |
| So sánh | Báo riêng replay, synthetic và dữ liệu đã đo. Khi sau này có inference, so theo cùng query case về requests, token, thời gian, chi phí, recall trước/sau rerank, precision, recall và F1. Không chấm gold trong lúc chọn vùng hoặc tạo search query |
| Bàn giao | Báo cáo có lệnh offline đã chạy, test log, manifest mẫu không chứa dữ liệu nhạy cảm, báo cáo hạn chế và trạng thái từng tiêu chí. Chưa có bằng chứng live thì ghi chưa xác minh |

Trước commit chạy `git status --short --branch`, `git diff --cached --check` và xem từng file đã stage. Sau commit kiểm tra `git diff --name-only "$base...HEAD"` chỉ chứa các file được phép tại mục 3. Chỉ push `git push -u origin compact-survey`, không push main hoặc force. Báo commit và kết quả push thật.

Bàn giao code nền đã kiểm local cho AG theo [quy trình giám sát](../CM4_AG_MONITORING.md) và [runbook](../CM4_AG_RUNBOOK.md), kèm commit, cách dùng CLI/lệnh mẫu và hạn chế. AG chọn query case để so sánh trên cùng tập cho hai nhánh, xác minh CLI/commit/tài sản, chuẩn bị campaign, chốt và khóa pins/cấu hình, preflight/verify/seal; ghi guard/ngưỡng, tổng caps, log/trace/ledger/checkpoint, cách pause/stop và xử lý unknown trước chạy. Không sao chép lệnh của campaign đối chứng. Thiếu chức năng/lỗi code thì AG trả evidence cho Codex; thiếu authorization thì hỏi người dùng. **Codex dừng sau triển khai, kiểm offline bằng fixture/mock và bàn giao trên nhánh riêng; không đợi gói chạy thật được chuẩn bị.** Chưa chạy inference, chưa đưa E1 thành mặc định, chưa hợp nhất hai pipeline.
