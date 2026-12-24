# Bàn giao AG — P1.1a.1

Đợt này bàn giao Source Readiness Checker. Kế hoạch hiệu lực được đọc tại `04bfdbd`, `pipeline_v2/docs/plan/CM4_P11_READINESS.md`. AG giữ nguyên danh sách mẫu đã khóa và tự chạy kiểm nguồn sau bàn giao. Codex chỉ kiểm fixture/mock, chưa kiểm 48 mẫu lịch sử bằng CLI này.

## Cách dùng Windows

Chạy từ checkout tooling được bàn giao; thay mọi placeholder. Runtime checkout là checkout độc lập đúng revision ứng viên, không dùng worktree B2/B3 đang chạy. Nguồn chỉ đọc; output phải là thư mục mới và tách khỏi input/runtime artifacts.

```powershell
$python = '<PRIMARY_REPO>\.venv\Scripts\python.exe'
Set-Location '<P11_TOOLING_CHECKOUT>'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --help
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --samples '<LOCKED_SAMPLE_LIST.json>' --source-root '<SOURCE_REPOSITORY_ROOT>' --runtime-checkout '<ISOLATED_RUNTIME_CHECKOUT>' --output '<FRESH_READINESS_OUTPUT>'
```

`source_run` trong danh sách mẫu được resolve dưới source root, không phải một campaign mới. Không đổi query case/mode/vị trí hoặc điền full request ID bằng suy đoán. Prefix request ID phải resolve duy nhất bằng bằng chứng; row lỗi vẫn phải có trong output. Số dòng và hash danh sách trước/sau là bằng chứng bảo toàn mẫu, không phải chứng nhận nguồn đủ.

## Diễn giải và điểm dừng

Đọc từng field AVAILABLE / DERIVABLE_WITH_PROVENANCE / MISSING / INCOMPATIBLE cùng đường dẫn, pointer/seq, hash, revision, công thức dẫn xuất và lý do. Tách số mẫu thiếu bằng chứng bắt buộc khỏi hạn chế chung của adapter. Không cộng các lỗi adapter vào số mẫu thiếu source artifact.

Controlled replay đã được chấp nhận. Thiếu cache residency, OS/process coldness hoặc index nóng chỉ phục vụ timing được báo UNKNOWN. Nếu cache ảnh hưởng quyền đọc, capacity/menu hoặc quyết định, cần bằng chứng visibility đúng cutoff; thiếu bằng chứng này vẫn chặn mẫu. Không dùng trạng thái file cuối phiên để cấp quyền cho prefix cũ.

Một mẫu đủ dữ liệu chưa chứng minh native output/admission parity và chưa cấp quyền profiling. Đợt P1.1a.1 không tạo replay.json, bundle, Engine, READY, campaign hoặc native adapter. Sau báo cáo của AG, Main mới quyết định phạm vi builder/adapter. Không inference, retrieval mới, deploy, migrate/resume hoặc thay model/policy/pins.

Khi có lỗi, giữ nguyên output và input nguồn, gửi command/exit code/row key/request ID/field/evidence path/reason về Codex; không tự viết script hay vá artifact để vượt gate. Không chạy checker tải lớn cạnh tranh với B2/B3; ưu tiên chủ tiến trình đó khi tranh chấp tài nguyên.


## Fixture smoke không cần viết script

```powershell
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling make-source-fixture --output '<FRESH_SYNTHETIC_FIXTURE>' --scenario positive
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --samples '<FRESH_SYNTHETIC_FIXTURE>\SAMPLE_LIST.json' --source-root '<FRESH_SYNTHETIC_FIXTURE>\source' --runtime-checkout '<FRESH_SYNTHETIC_FIXTURE>\runtime' --output '<FRESH_SYNTHETIC_FIXTURE>\checked'

# Diagnostic riêng, không trộn với --samples hoặc lọc mất các dòng đã khóa.
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --request-id '<FULL_64_HEX_REQUEST_ID>' --source-root '<SOURCE_REPOSITORY_ROOT>' --runtime-checkout '<ISOLATED_RUNTIME_CHECKOUT>' --source-run '<SOURCE_RUN_RELATIVE_PATH>' --case '<CASE_DIRECTORY_KEY>' --output '<FRESH_DIAGNOSTIC_OUTPUT>'
```

Dùng full request ID và case directory key mà fixture trả về khi thử diagnostic trên fixture. Fixture tạo dữ liệu synthetic và Git objects nhỏ phục vụ đọc metadata; không tạo replay.json, bản sao corpus hay campaign vận hành. Không dùng fixture để thay nguồn lịch sử bị thiếu.

Output gồm `SOURCE_CHECK.json`, `SAMPLES.csv`, `FIELDS.csv` và `CHECKSUMS.json`. JSON giữ nguyên sample objects cùng pointer/index; CSV fields chứa phân loại, nhóm, required flag, derivation, reason và evidence. `CHECKED` có nghĩa các row được kiểm đủ dữ liệu bắt buộc, không có nghĩa adapter đã hỗ trợ. `CHECKED_WITH_BLOCKERS` giữ các row có vấn đề; exit 2 là kết quả cần đọc, không phải lý do chạy lại hoặc thay mẫu. Adapter hiện tại vẫn được báo riêng và mọi parity/operational READY flags đều false.

Giữ nguyên hash danh sách mẫu trước và sau. Checker ghi hash bytes thực và digest canonical riêng; không dùng canonical digest thay hash file gốc. Hash/pointer là bằng chứng về dữ liệu đã đọc; code AST/pin checks không thực thi constructor và không thay thế native replay validation ở bước sau.


CLI từ chối output nằm trong source root hoặc runtime checkout. Khi source root là toàn bộ repository dữ liệu, dùng working output ở ngoài repository đó trong lúc kiểm. Sau khi checker kết thúc, AG mới đưa các báo cáo/checksum vào gói `pipeline_v2/reviews/cm4_p11_readiness_ag_<date>/` theo kế hoạch; không ghi vào gói nguồn/campaign và không sửa nội dung kết quả để loại mẫu bị chặn.

Git plumbing chỉ đọc commit/tree qua lệnh cố định, tắt lazy fetch, prompt, fsmonitor và optional locks; không tự checkout, fetch hay nạp code runtime. File hashes vẫn được đối chiếu riêng với từng miền pin. Checkout không có Git object hoặc thiếu source/pin/lineage sẽ được báo rõ, không suy từ chuỗi HEAD rằng dữ liệu đã hợp lệ.


## Revision, test và checksum bàn giao

Implementation SHA: `73c8f4af83b18315ec2f5878d804a1ba91468b5b`. Delivery HEAD được ghi trong phản hồi bàn giao; commit tài liệu sau implementation không đổi toolkit. Ghi `git rev-parse HEAD` cùng command và output của AG. Dùng CHECKSUMS.sha256 của **gói cm4_p11_readiness mới**; checksum P1.1a cũ thuộc snapshot lịch sử, không được ghi đè để khớp CLI mới.

Implementer 20 tests PASS; reviewer 16 tests độc lập PASS. Main đã kiểm CLI fixture/list/full-ID/warning/future-cache, hai schema và bảo toàn48dòng synthetic. Số này không phải kết quả kiểm48mẫu AG; chưa có phân bố readiness lịch sử. FIXTURE_VALIDATION.json và REPORT.md ghi rõ các vòng kiểm/giới hạn.

```powershell
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_source_readiness -v
& $python -B -c "import hashlib,pathlib; p=pathlib.Path('pipeline_v2/reviews/cm4_p11_readiness/CHECKSUMS.sha256'); rows=[s.split('  ',1) for s in p.read_text().splitlines() if s]; bad=[n for h,n in rows if hashlib.sha256(pathlib.Path(n).read_bytes()).hexdigest()!=h]; print({'files':len(rows),'mismatches':bad}); raise SystemExit(bool(bad))"
```

Đọc thêm `pipeline_v2/experiments/cm4_p11_context_profiling/SOURCE_READINESS.md` để xem schema hỗ trợ, scenario fixture và cách phân biệt lỗi nguồn/adapter/timing. Nếu nguồn dùng epoch, recovery proof hoặc asset schema chưa hỗ trợ, giữ kết quả bị chặn cùng evidence và trả Codex; không tự gán AVAILABLE hay tạo recordings để vượt gate.
