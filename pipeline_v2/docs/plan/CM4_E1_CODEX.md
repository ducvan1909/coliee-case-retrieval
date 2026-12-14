# Pipeline E1 độc lập · Chỉ dẫn triển khai cho Codex

**14/12/2026 · PLAN_ONLY.** [Bản ngắn](CM4_E1_OVERVIEW.md). Kế hoạch này thay thế phạm vi chỉ sửa prototype. Khi được giao thực hiện kế hoạch, Codex tạo nhánh riêng và xây pipeline E1 có thể chạy từ query case đến kết quả cuối. Không triển khai vào pipeline hiện hành.

## 1. Phạm vi và nguyên tắc tách biệt

- **Đối chứng** là phiên bản `pipeline_v2/` tại commit gốc và kết quả lịch sử có provenance riêng. Chỉ đọc code, contract và số liệu để đối chiếu hoặc chuyển phần cần thiết sang E1. Không sửa, thêm cờ, đăng ký plugin, gọi CLI cũ, import runtime cũ hoặc dùng nó làm fallback. Giữ nguyên checkout và campaign AG đang dùng.
- **Thử nghiệm** nằm trên nhánh Git `codex/cm4-e1`, trong package mới `pipeline_e1/`. Có CLI, cấu hình, prompt, manifest, ledger, checkpoint, log và kết quả riêng. Mọi bản sửa tiếp theo chỉ nằm ở E1. Không merge về `main` trong nhiệm vụ này.
- **Biến thay đổi duy nhất về thuật toán là Phase 1.** Dùng E1-Compact thay vòng survey cũ. Chuyển nguyên hành vi cần thiết của các bước sau vào nhánh mới để chạy trọn luồng. Không thiết kế lại retrieval, embedding, chunking, reranker, review, scoring hoặc đổi model, caps, corpus, tập query case. Không sao chép nguyên repo, lịch sử thử nghiệm hay toàn bộ controller cũ.
- Codex triển khai, kiểm local và chuẩn bị bàn giao. Codex không gọi inference, deploy, dịch vụ ngoài hoặc tạo run thật. Chạy thật do người dùng hoặc AG đảm nhiệm riêng theo phân công hiện hành. Nếu có vướng mắc, ghi rõ bước bị chặn và tiếp tục phần độc lập.

## 2. Khởi tạo nhánh mà không làm gián đoạn đối chứng

Thực hiện tại checkout gốc. Đọc quy định hiện hành và ghi lại các đường dẫn tuyệt đối trước khi chuyển thư mục.

```powershell
git rev-parse --show-toplevel
git status --short --branch
git rev-parse HEAD
git worktree list
git branch --list codex/cm4-e1
git branch --remotes --list origin/codex/cm4-e1
Get-Content AGENTS.md -Encoding UTF8
Get-Content pipeline_v2/docs/CM4_CURRENT.md -Encoding UTF8
Get-Content pipeline_v2/docs/CASE_TERMINOLOGY.md -Encoding UTF8
$root = git rev-parse --show-toplevel
$base = git rev-parse HEAD
$python = Join-Path $root '.venv/Scripts/python.exe'
$target = Join-Path $HOME '.codex/worktrees/cm4-e1/coliee-case-retrieval'
$p = Join-Path $root 'pipeline_v2/experiments/cm4_phase1_batch_prototype'
$r = Join-Path $root 'pipeline_v2/reviews/cm4_phase1_e1_refinement_20261214'
Get-Content "$r/INTEGRATION_INPUTS.md" -Encoding UTF8
Import-Csv "$r/BENCHMARK_V2_METRICS.csv" | Where-Object { $_.config_label -eq 'E1_Compact_flat_hybrid' -and $_.data_tag -like 'HISTORICAL*' }
```

Xác minh HEAD là commit gốc dự định trên `main` chứa kế hoạch này. Ghi riêng commit, pins và lineage của từng run đối chứng, vì chúng có thể khác HEAD. Khi chuyển máy, đọc mục phục hồi trong `CODEX_HANDOFF.md`. Chỉ khi chưa có nhánh local/remote và đường dẫn đích chưa tồn tại, dùng lệnh sau để tạo worktree.

```powershell
git worktree add -b codex/cm4-e1 $target $base
```

Nếu đã tồn tại, kiểm tra nhánh, base và trạng thái rồi tiếp tục từ worktree hợp lệ. Nếu chỉ có nhánh remote, lấy đúng nhánh đó để tiếp tục. Không reset, force, stash, checkout đè hoặc tạo nhánh trùng. Gắn worktree mới vào chat theo công cụ Codex Desktop hiện hành. Từ đây mọi lệnh sửa, test, commit và push thực hiện trong worktree E1. Kiểm tra lại `git rev-parse --show-toplevel` và `git branch --show-current` trước khi sửa.

**Đầu vào local cần bảo toàn.** Lúc lập kế hoạch, prototype AG và ba thư mục review audit, prototype, refinement chưa được Git theo dõi. Worktree mới không tự có các file này. Đọc qua đường dẫn gốc `$p`, `$r`, ghi hash trước khi chuyển code. Đọc `REPORT.md`, `COVERAGE_GAP_AUDIT.md`, `SOURCE_GATE_READINESS.json`, `REQUEST_ACCOUNTING.md`. Nếu thiếu dữ liệu, ghi blocker cụ thể, không dựng đáp án từ báo cáo. Không symlink ngược về code cũ. Chỉ dùng chung đầu vào bất biến như corpus, tokenizer và tài sản index theo đường dẫn cấu hình, kiểm hash và mở chỉ đọc. Không commit cache, credential hay nguyên văn án.

## 3. Phân công và giới hạn ghi

Main giữ base SHA, giao theo AGENTS.md, review diff và nghiệm thu. Tối đa hai subagent, implementer và tester độc lập. Mỗi lần giao nêu input, file được sửa, đầu ra và tiêu chí. Tester kiểm tra lại bản code cuối. Toàn bộ đường dẫn sau tính từ worktree mới.

| Chủ trách | Được ghi | Trách nhiệm |
|---|---|---|
| Implementer | `pipeline_e1/__init__.py`, `__main__.py` trong package, `configs/`, `survey/`, `runtime/`, `downstream/` bên trong `pipeline_e1/` | CLI, điều phối, E1-Compact, lưu trạng thái, kết nối các bước sau |
| Tester | `pipeline_e1/tests/` | Test độc lập, fixture giả lập, kiểm tra cách ly và hồi quy |
| Main | `pipeline_e1/README.md`, `pipeline_e1/docs/`, `pipeline_e1/reviews/` | Bảng nguồn gốc code, trạng thái, hướng dẫn AG và kết quả nhỏ |
| Runtime và kiểm thử | `cache/cm4-e1/<run_id>/` trong worktree mới, ngoài Git | Trace, ledger, receipts, checkpoint, báo cáo theo run |

Chỉ commit file thuộc `pipeline_e1/`. Tài liệu kế hoạch ở checkout gốc là đầu vào chỉ đọc trong đợt triển khai. Ghi trạng thái riêng tại `pipeline_e1/docs/CURRENT.md`. Không sửa `pipeline_v2/docs/CM4_CURRENT.md` để đổi campaign. Không sửa dependency hay cấu hình toàn repo. Nếu cần vượt phạm vi, ghi lý do và dừng riêng phần đó.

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

### 5.1. Tạo đường chạy E1 độc lập

1. Xác định đường đi thật từ `cm4_local_runtime/runner.py` qua `context_manager_v2/engine.py`, Source Gate, retrieval, review đến kết quả cuối. Lập bảng module nguồn, SHA, phần chuyển sang E1, khác biệt được phép và test tương ứng. Chuyển tối thiểu code cần thiết, thay đường import và đường dẫn bằng nội bộ E1. Các hằng, khóa protocol lịch sử chỉ giữ ở biên tương thích theo quy ước dự án.
2. Xây CLI `python -m pipeline_e1` với `preflight`, `run`, `status`, `pause`, `resume`, `compare`. Phân biệt phạm vi `survey-only` và `full`. Mặc định offline, không tự chuyển sang live khi thiếu fixture. Dùng cùng đường điều phối cho replay và live, thay transport ở biên. Cô lập trình đọc quyết định lịch sử trong test hoặc replay. Cấm runtime live đọc nhãn, gold hay đáp án đối chứng.
3. Mỗi run có manifest ghi phiên bản E1, commit, hash code/config/model/tokenizer/corpus, query case, phạm vi và đường dẫn output. Từ chối đường dẫn ngoài root E1 khi ghi, kể cả junction, đường tương đối thoát root và đích trùng run cũ. Không nhập state, dùng lại permit hay nối ledger của đối chứng. Giữ một writer, ghi nguyên tử và từ chối resume nếu pins khác. Không dựa vào CWD hoặc `PYTHONPATH` để tìm code cũ.
4. Kiểm tra CLI khởi động và chạy fixture từ bản chỉ chứa `pipeline_e1/`, môi trường Python và đầu vào cho phép. Không có `pipeline_v2` trong module đã nạp, đường dẫn cấu hình mặc định hay thư mục ghi. Nếu kiểm tra thất bại, sửa trong E1.

### 5.2. Xây Phase 1 từ prototype đã kiểm chứng

Chuyển phần cần thiết của `source_repr.py`, `planner.py`, `prompts.py`, `schemas.py`, `arch_e.py`, validator và state machine sang `pipeline_e1/survey/`. Không mang D, E1-Full, E1-Minimal, nghiên cứu so sánh hay responder giả vào luồng live.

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
& $python -B -m unittest discover -s pipeline_e1/tests -p "test_*.py" -v
& $python -B -m pipeline_e1 --help
```

### 5.6. Đối soát replay trước và sau bản sửa

Tạo test replay riêng trong E1, chuyển logic đọc fixture cần thiết vào test. Dùng `benchmark_v2.run_task11_end_to_end` làm tham chiếu cấu hình, chỉ chạy tổ hợp `E1_Compact_flat_hybrid` theo cấu hình của `studies_stage2._run_sim` qua CLI E1 offline với `checkpoint_dir=None` hoặc cache mới. Không gọi bộ tạo báo cáo vòng 2. Dùng `load_historical_decisions_for_case` và `make_historical_responder` ở mode `historical_decision`, giữ `strict_no_fake_negatives=True`. Riêng `006926.txt` bật `include_sqlite_survey_only=True` và báo tách riêng.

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

## 6. Nối đầy đủ các bước còn lại trong E1

**Biên kết thúc survey.** Chuyển logic cần thiết của `evidence_gate.py`, `source_gate.py`, `survey_completion.py` vào E1, giữ contract `cm4-source-bound-v5`. Dựng proposition từ nguyên văn, gắn SHA, offsets, stable source ID, revision, attribution và `retrieval_query`. Đối soát hợp khoảng byte đã xử lý với miền yêu cầu. Kiểm tra readiness và quyền tìm kiếm từng need độc lập. Nếu còn khoảng trống, draft hoặc context chưa giải quyết, ghi pending/blocked. Không tự sinh negative. Khi chạy `survey-only`, đóng checkpoint tại biên này trước mọi thao tác tìm candidate case, materialize cache hay gọi helper.

**Luồng đầy đủ.** Với `full`, chỉ chuyển các permit hợp lệ sau khi survey đóng sang phần retrieval của E1. Giữ nguyên cách lập search query, giới hạn embedding, index, top-k, reranker, shortlist, candidate case review, quyết định viện dẫn và cách chấm hiện hành. Không đưa survey cũ trở lại khi resume. Lưu liên kết từ need gốc tới search query, candidate case và prediction. Không nhập kết quả lịch sử vào đường live để làm cho hai nhánh giống nhau.

**Kiểm tra cô lập thay đổi.** Với cùng permit và cùng fixture phản hồi retrieval, reranker và review, so sánh thứ tự candidate case, shortlist, quyết định và prediction với kết quả đối chứng đã lưu. Chuẩn hóa riêng ID run và timestamp khi so sánh, giữ nguyên ID nguồn và offsets. Tách phép kiểm này khỏi phép đo chất lượng khi đầu vào Phase 1 khác nhau. Nếu thiếu fixture thực, kiểm bằng dữ liệu giả và đánh dấu đối soát lịch sử còn thiếu.

**Vận hành an toàn.** Giữ guard, giới hạn request/token/cost và quy tắc dừng từ workload đã xác minh. Bắt buộc cấu hình riêng cho E1 trước khi cho phép live, không tự suy caps từ số lượt replay. Kiểm tra pause/resume và chống gửi trùng xuyên biên survey → retrieval với transport giả. Lưu riêng logical request, physical attempt, request/call ID, retry, lỗi, unknown, token, chi phí và latency. Không áp dụng hồi tố các bản sửa cho run đã pin.

## 7. Nghiệm thu và điểm dừng

| Điều kiện | Bằng chứng cần nộp |
|---|---|
| Nhánh độc lập | SHA gốc, SHA E1, bảng nguồn gốc module, kiểm tra chạy thiếu checkout cũ và kiểm tra đường ghi. Không đổi file đối chứng hoặc run đang hoạt động |
| Phase 1 | Test âm/dương và resume PASS. Đích replay giữ đúng 51/51 needs trên 5 query case và 19/19 bổ sung, 0 byte chưa đánh giá, readiness 5/5 và 6/6. Không tạo negative giả. Nếu thiếu căn cứ ghi ID, byte và blocker |
| Hai phạm vi chạy | `survey-only` dừng đúng biên, 0 helper. `full` ra kết quả cuối và đối soát được downstream bằng fixture. Không còn đoạn chưa triển khai hoặc fallback về CM4 cũ |
| So sánh | Báo riêng replay, synthetic và dữ liệu đã đo. Khi sau này có inference, so theo cùng query case về requests, token, thời gian, chi phí, recall trước/sau rerank, precision, recall và F1. Không chấm gold trong lúc chọn vùng hoặc tạo search query |
| Bàn giao | README có lệnh offline đã chạy, test log, manifest mẫu không chứa dữ liệu nhạy cảm, báo cáo hạn chế và trạng thái từng tiêu chí. Chưa có bằng chứng live thì ghi chưa xác minh |

Trước commit chạy `git status --short --branch`, `git diff --cached --check` và xem từng file đã stage. Kiểm tra cả đường dẫn mới. Sau commit kiểm tra `git diff --name-only "$base...HEAD"` chỉ chứa `pipeline_e1/`. Chỉ push `git push -u origin codex/cm4-e1`, không push main hoặc force. Báo commit và kết quả push thật.

Bàn giao riêng cho AG theo [quy trình giám sát](../CM4_AG_MONITORING.md) và [runbook](../CM4_AG_RUNBOOK.md). Trước khi cấp lệnh chạy thật phải xác minh CLI E1, tập query case, pins, preflight, guard và ngưỡng, tổng caps, log/trace/ledger/checkpoint, cách pause/stop và xử lý unknown. Không sao chép lệnh của campaign đối chứng. Không có đủ thông tin thì ghi blocker. **Dừng sau triển khai, kiểm offline và bàn giao trên nhánh riêng.** Chưa chạy inference, chưa đưa E1 thành mặc định, chưa hợp nhất hai pipeline.
