# P1.2a — Controlled Benchmark Tools

Kế hoạch đã đọc tại main `c0192668368a8f899c35a1af0424e387fe65e983`, cùng AGENTS.md và CM4_CURRENT.md tại revision đó. Tiếp tục `codex/p11-context-profiling` từ `06a79f0486c89540e814033f70d81ae7e0aeca34`. P1.1 dừng ở audit; historical bundle builder và native adapter được hoãn.

Phạm vi P1.2a là công cụ benchmark trên fixture có kiểm soát, dùng Engine.prepare thật và tái sử dụng profiling P1.1a. Codex chỉ chạy test/smoke nhẹ; AG chọn thứ tự/lặp và chạy benchmark đầy đủ sau bàn giao. Không sửa production, B2/B3, pins, policy/prompt nguồn, campaign thật hoặc dữ liệu lịch sử; không network/provider/retrieval thật/inference/deploy.

## Thiết kế phép đo

Review steady là phép đo chính, dùng cấu hình chuẩn fixture được ghi rõ. Ma trận thay từng biến quanh cấu hình chuẩn; không tạo tích mọi tổ hợp. Event targets, candidate case, evidence, context fullness, phase và lifecycle có cả mức dự kiến lẫn giá trị thực/UNSUPPORTED để phân biệt khả thi và ý định thử nghiệm.

Hai nhánh lịch sử được giữ riêng: lịch sử tăng với active working projection gần ổn định; lịch sử tăng cùng evidence/decisions/state. Cả hai phải đi qua chuyển trạng thái bình thường và reducer, không dùng event rỗng hoặc ghi đè context để đạt số lượng. Toàn bộ RunState không thể cố định khi receipts/request counters/usage tiếp tục tích lũy; report cần ghi các trường loại khỏi active projection và mọi biến đồng thay đổi.

Baseline wall/CPU không profiler là mốc latency của fixture. Profiler và allocation đo riêng trên bản sao độc lập; fitting/tokenization quan sát lời gọi sẵn có, không tokenize thêm trong root được đo. Inclusive timings chồng lấn; chỉ cộng exclusive với unallocated residual. Callback overhead làm lệch attribution, không thể coi tỷ trọng instrumented là tỷ trọng production.

Fullness tính trên cùng input cap của một series bằng tokens thực sau fit; tuning fixture nằm ngoài thời gian prepare. Mức không đạt hợp lệ phải UNSUPPORTED hoặc ghi rõ covariation, không đổi cap ngầm để gắn nhãn phần trăm. Cache CompileFrame vẫn scoped mỗi prepare. Cold process/OS cache không được suy từ việc khởi tạo Engine mới.

Kết quả fixture chỉ áp dụng cho backend/tokenizer/hook và cấu hình đã ghi. Parity không chứng minh COLIEE quality, historical runtime equivalence, live latency hay savings. Các phép đo không đạt parity, unfit và lỗi phải giữ lại cùng nguyên nhân, tách khỏi kết luận tốc độ.


## Bản triển khai bàn giao

Implementation full SHA: `a5c202886db60c268a8b9b79ef285719dc1eafa8`. Commit tài liệu sau SHA này chỉ thêm gói bàn giao; toolkit bytes được kiểm bằng CHECKSUMS.sha256 mới trong gói P1.2a này. Branch `codex/p11-context-profiling`.

Có năm CLI: matrix, build-matrix, validate-matrix, run-matrix, summarize-matrix. Ma trận mặc định lập 31 điểm theo nhóm quanh reference; build/run nhận --groups hoặc --points để AG không phải viết script. Validation kiểm checksum/schema/revision/cutoff và dựng lại metrics ngoài đường đo để đối chiếu actual counts/phase/mode/evidence/token/projection. Không tin nhãn mục tiêu hoặc số đếm khai báo đơn thuần. INVALID trả exit 2 có JSON cấu trúc; lỗi checksum/schema không phải exit 0.

Reference dùng Review/assessment/steady, 5 candidate case, seed 1729 và policy fixture cố định pool/review/search 50, input cap 8.500, output cap 1.024. Đây là lựa chọn fixture hợp lệ được công bố, khác mặc định production. Engine.prepare, DualSearch fusion, InputPolicy, selector, tokenizers library và install_controller_budget(provider_usage=True) là code thật. Raw sources, hybrid hits, reranker scores và model replies là mock local deterministic; tokenizer WordLevel là tài sản synthetic đã hash. Không cài CloudCache visibility hook và không tuyên bố historical/native production equivalence.

History đi qua admission → scripted reply với telemetry synthetic biết rõ → native action dispatch → reducer. Stable dùng navigation return/open cùng candidate; growing dùng focused reads/continuations trên raw spans thật, rồi chuyển candidate khi hợp lệ. Không padding event rỗng hoặc sửa context để đạt mốc. Mức event là target tối thiểu theo granularity action; actual được giữ riêng. Khi hết source/action/policy hợp lệ, partial ledger, setup counts/token observations/usage và lỗi được giữ cùng UNSUPPORTED.

Seed quyết định recipe/source bytes/active projection; native timestamp và action latency vẫn biến động và có thể làm artifact/prefix SHA khác giữa hai lần dựng. Không sửa ledger/manifest đã bind để ép hash giống nhau. Spec SHA, runtime hashes/revision, seed, fixed policy, controls, prefix, admission/lifecycle được ghi làm comparability identity; summary giữ hàng riêng, không tự gộp điều kiện khác nhau.

## Kiểm đã thực thi và kết quả

- Implementer: 9 controlled tests PASS (22,760 giây), gồm stable/growing 50–100 event, seed repeat, checksum/count corruption, selected validation, partial unsupported và native admission/allocation parity. Sau đó thêm test mixed reference/cold accounting PASS (3,155 giây) và test subprocess checksum/schema-invalid CLI PASS (0,581 giây). Bản phân phối cuối có 11 controlled tests; các số trên là vòng kiểm khác nhau, không cộng thành một lượt suite.
- Regression triển khai: 36 tests P1.1 profiling/readiness PASS (50,417 giây). Giữ CLI cũ và checker hoạt động.
- Tester_advanced độc lập: 4 targeted tests PASS (16,957 giây) cho stable/growing50–100, metric/seed tampering, native paired parity/allocation và unsupported cold. Đọc smoke xác nhận 53 event gồm header + 13 admission + 13 receipt success + 13 action start + 13 action result; không có padding. Native _usage_reason nằm trong call profile. Native token-observation sequences giữa baseline/profiler/allocation khớp.
- Tester_advanced cuối: discover suite 46 tests PASS (76,244 giây), chạy trước bản sửa gate CLI cuối. Sau sửa, hai subprocess adversarial checksum/schema sai đều exit 2, JSON INVALID và không traceback; không lặp native workload không cần thiết. Kiểm summary synthetic riêng xác nhận loại allocation mismatch/unfit và nearest-rank p95 đúng với 20 mẫu.
- Main: chỉ lập ma trận31 điểm (không dựng toàn bộ), rồi build/validate/run/summarize **một reference point**, 1 repetition với allocation riêng. Source unchanged, payload/token/refs/menu/permissions/state/admission/error parity PASS, allocation parity PASS, cleanup PASS. Kiểm schema cùng bốn artifact matrix/fixtures/runs/summary và checksum đều PASS.
- Final diff scope/whitespace được kiểm; chỉ toolkit và gói review mới thay đổi. Không sửa production, B2/B3, pins hoặc các gói báo cáo lịch sử.

Lệnh test có thể tái hiện từ checkout bàn giao:

```powershell
$python = '<PRIMARY_REPO>/.venv/Scripts/python.exe'
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_controlled -v
# Hồi quy toàn package khi cần; không chạy benchmark matrix:
& $python -B -m unittest discover -s pipeline_v2/experiments/cm4_p11_context_profiling/tests -v
```

Smoke reference có 53 event, 5 candidate case, 3.984 byte evidence/5 span, 1.818 token sau fit trên cap 8.500 (21,388%). Fixture setup có 21 prepare calls. Baseline wall một mẫu 40,5523 ms; profiler ratio 12,7499x. Đây là smoke duy nhất, không có p95 và không đủ để kết luận tốc độ/bottleneck. Token trước fit giữ UNKNOWN vì nested planners không có điểm duy nhất; quan sát các token-call inputs/bytes/values thực được giữ riêng, không gọi tokenize thêm trong root đo. FIXTURE_VALIDATION.json ghi kết quả gọn và hash artifact local; payload/raw source/pin maps lớn không đưa vào Git.

## Chi phí và giới hạn còn lại

Với31 điểm và5 repetitions: tối đa310 root baseline/profiler prepares, hoặc465 nếu thêm allocation. Steady warmups tách riêng, upper bound bảo thủ310/465; mỗi lần validate thêm một prepare mỗi điểm supported. Build/tuning có số call thực riêng, kể cả setup lỗi. Các upper bound này không bao gồm mọi prepare xây lịch sử ở mức1.000–2.000 event; AG phải kiểm actual counts và tài nguyên trước khi chạy. Provider/helper requests, provider input/output tokens, latency và cost bằng0. Scripted synthetic telemetry phục vụ state/budget semantics, không phải usage provider thật.

Chưa chạy toàn31 điểm hoặc benchmark đầy đủ. Khả thi của các mức lớn/candidate/fullness phải do CLI kiểm và AG ghi nhận; điểm không khả thi giữ UNSUPPORTED. Cold Review/Retrieval không được giả lập bằng relabel resume; Survey initial/header-only là đại diện cold hợp lệ nếu fixture hỗ trợ. OS/process coldness, peak RSS và unique deepcopy allocation volume tiếp tục UNKNOWN. RSS samples, Python allocations và serialized bytes là các đại lượng khác nhau.

Baseline không profiler vẫn có safety guard và observer chung của replay. Callback overhead lớn làm lệch attribution; không suy tỷ trọng production hoặc giảm thời gian live từ exclusive categories/parity. Cache CompileFrame scoped theo operation; replay warmup không tái tạo cache nóng nguyên bản. Phép đo native prepare có budget hook này cũng không bao phủ cloud cache wrapper chưa cài. Không extrapolate savings hoặc legal retrieval quality.

Checksum P1.1/P1.1a.1 thuộc snapshot lịch sử được giữ nguyên, không ghi đè để khớp toolkit mới. Gói hiện hành dùng CHECKSUMS.sha256 trong cm4_p12_controlled_benchmark. CM4_CURRENT không được sửa vì kế hoạch giới hạn thư mục thay đổi; báo cáo này là điểm bàn giao scoped. AG chạy P1.2b sau khi nguồn lực rảnh, ưu tiên B2/B3. Dừng sau P1.2a; hoãn builder/native adapter lịch sử, P1.3 telemetry và tối ưu production.
