# P1.1a.1 — Source Readiness Checker

Kế hoạch đã đọc tại main `04bfdbd`: `pipeline_v2/docs/plan/CM4_P11_READINESS.md`, cùng AGENTS.md và CM4_CURRENT.md tại revision đó. Triển khai tiếp nhánh `codex/p11-context-profiling` từ `20dd9daa15e61954da057d12bf757fda60fbd496` trong worktree độc lập đã có.

Phạm vi là kiểm nguồn bằng metadata, schema và provenance. Codex chỉ kiểm fixture/mock, không chạy checker trên 48 mẫu lịch sử, không dựng Engine/prepare, không viết bundle builder/native adapter, không inference/retrieval/deploy và không thay production hoặc B2/B3. Controlled replay đã được người dùng chấp nhận; thiếu trạng thái cache nóng nguyên bản không tự chặn phép đo được kiểm soát.

## Cách đọc kết quả

Mỗi thành phần có một trong bốn trạng thái AVAILABLE, DERIVABLE_WITH_PROVENANCE, MISSING, INCOMPATIBLE. Bằng chứng dữ liệu bắt buộc để bảo toàn semantics phải tách khỏi hỗ trợ của adapter hiện có và trạng thái tạm thời chỉ ảnh hưởng timing. Cache visibility tác động quyền đọc/quyết định thuộc nhóm bắt buộc; cache residency chỉ ảnh hưởng chi phí được báo UNKNOWN khi thiếu.

Kết quả kiểm nguồn không chứng nhận parity, không tạo READY vận hành và không mở quyền chạy campaign. Một mẫu đủ bằng chứng nguồn vẫn có thể bị adapter hiện tại chặn. Không được trộn số mẫu thiếu nguồn với các hạn chế adapter chung.

## Nguyên tắc provenance

Giữ nguyên từng sample object và vị trí trong danh sách AG. Full request ID phải được liên kết duy nhất bằng query case/mode/compile span/req_prefix, ledger và manifest; không ghép các luồng theo thứ tự. Điểm cắt là ngay trước request_admitted, giữ seq và digest canonical prefix. Git SHA của runtime và source_revision digest trong manifest là hai miền riêng.

Admission payload/manifest của request đang xét chỉ là đối chứng đầu ra, không phải trạng thái đầu vào. Header code, RUN source pins, PLAN manifest code và continuation epoch có thể khác miền; phải kiểm với lineage tương ứng. File cache cuối phiên không tự chứng minh nó đã hiện diện và được phép đọc ở điểm cắt.


## Bản triển khai và đầu ra

Implementation full SHA: `73c8f4af83b18315ec2f5878d804a1ba91468b5b`. Gói bàn giao có commit tài liệu riêng sau SHA này; toolkit bytes được khóa bằng CHECKSUMS.sha256 trong gói mới.

Thêm `check-source` và `make-source-fixture`; các lệnh cũ giữ contract. Thay đổi toolkit chỉ gồm CLI lazy dispatch, ba module readiness/fixture/IO, hai schema, SOURCE_READINESS.md/README và test mới. Checker chỉ parse metadata/AST; Git plumbing cố định xác minh local commit/tree và working bytes, không fetch/execute runtime. Bộ đọc SQLite hash theo chunk, mở read-only immutable, từ chối WAL/journal chưa bound và kiểm lại các input đã đọc trước khi ghi output.

Kết quả gồm SOURCE_CHECK.json, SAMPLES.csv, FIELDS.csv, CHECKSUMS.json. Mỗi mẫu giữ nguyên original object, pointer, index và extra keys. Các trường có trạng thái, nhóm, required flag, evidence, derivation và blocker. Output chứng minh cutoff seq-1/digest, đồng thời giữ mode trước và sau prepare riêng khi automatic view có bằng chứng. Git revision không bị nhầm với event-prefix source_revision.

So sánh đầu–giữa–cuối đòi ba boundary phân biệt; ba bản lặp cùng request vẫn được giữ nguyên nhưng không được coi là so sánh dọc phiên. Việc phân giải prefix dùng giao các bằng chứng, không lấy phần tử đầu khi có va chạm.

## Kiểm đã thực thi

- Implementer: **20 tests PASS**, 9,657 giây. Bao phủ fixture dương/âm của kế hoạch, source bất biến, schema primitive/JSON, prefix/cutoff, navigation và candidate raw closure, cảnh báo/continuation, cache tương lai, diagnostic/output trùng và CLI cũ.
- Tester_advanced: **16 tests độc lập PASS**, 6,858 giây. Kiểm lại các gate từng gây false-positive/false-block; targeted cuối cho candidate chưa excerpt thiếu raw, navigation rỗng, fixture dương và schema PASS. Các vòng 18 tests trước đó là checkpoint riêng, không cộng vào số test độc lập này.
- Main: CLI thật trên fixture positive và warning khác null đều CHECKED/exit 0, diagnostic full ID CHECKED/exit 0; cache tương lai CHECKED_WITH_BLOCKERS/exit 2. Cả hai schema và năm report cuối validate; checksum output hợp lệ, source unchanged, các cờ parity/operational/profiling đều false.
- Main: kiểm bảo toàn **48 dòng synthetic**, không phải 48 mẫu lịch sử. Đầu vào cố ý chỉ có một source case fixture và lặp boundary: 48/48 original objects/keys/order được giữ, 3 dòng đủ source, 45 dòng bị chặn có lý do; không nhóm nào được gán so đầu–giữa–cuối cho boundary lặp. Đây là kiểm giao diện lỗi, không phải phân bố readiness lịch sử.
- Regression bốn CLI cũ make-fixture/inspect/profile/summarize qua fixture nhỏ đều exit 0; tester còn chạy độc lập inspect trên fixture cũ. Không benchmark/profiling lịch sử hoặc tải nặng.
- Diff/whitespace PASS; chỉ chuẩn hóa LF các file toolkit mới/được sửa. Không sửa production, schema/ledger/pins gốc, gói review lịch sử hay current entry ngoài phạm vi cho phép.

Lệnh chạy bộ test được phân phối:

```powershell
$python = '<PRIMARY_REPO>/.venv/Scripts/python.exe'
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_source_readiness -v
```

Bằng chứng gọn, đường artifact local và SHA output nằm trong FIXTURE_VALIDATION.json. Script reviewer tạm tại cache/p11-readiness-reviewer/checks.py là artifact ignored của phiên, không phải dependency bàn giao. Provider/helper requests, tokens, latency và cost của checker đều zero; không gán các số này cho lịch sử nguồn.

## Giới hạn và điểm dừng

Checker xác minh metadata/schema/pins/provenance trong phạm vi đã ghi, không chạy reducer/runtime chọn từ checkout và không chứng nhận native parity. Epoch/proof/schema hoặc closure chưa hỗ trợ được báo MISSING/INCOMPATIBLE rõ ràng, không tự mở sang builder/adapter. Với cache không rỗng, cần bằng chứng acceptance/permission đúng prefix; final file presence hoặc mtime không đủ. Khi không có approved permit hợp lệ, empty-ready-set có thể dẫn xuất từ prefix mà không bịa snapshot. Warm-process/OS residency chỉ phục vụ timing tiếp tục UNKNOWN, không chặn controlled replay chỉ vì thiếu trạng thái đó.

Output phải ở ngoài input roots. Nguồn lớn vẫn có chi phí đọc/hash metadata và các raw/navigation/tokenizer artifacts được chọn; không copy corpus/index và không tuyên bố đã revalidate toàn corpus. AG ưu tiên B2/B3 khi có tranh chấp tài nguyên, giữ nguyên danh sách đã khóa và tự kiểm nguồn thật sau bàn giao.

CHECKSUMS.sha256 mới là checksum của gói P1.1a.1 hiện hành. Manifest checksum gói P1.1a cũ giữ nguyên để tra snapshot lịch sử; README/CLI đã đổi hợp lệ ở đợt này nên không dùng manifest cũ để kiểm toolkit mới.

Dừng sau P1.1a.1. Chưa triển khai bundle builder/native adapter, chưa chạy audit readiness trên 48 mẫu lịch sử, chưa profiling lịch sử hoặc thay vận hành B2/B3.
