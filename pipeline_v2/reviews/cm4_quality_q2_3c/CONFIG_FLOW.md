# Q2.3c — sơ đồ cấu hình và quan sát host

Khảo sát trước sửa: base `5bcc30c`, tài liệu main `a4ef456`. Named run thực tế dùng local runtime; đường Modal cũ không phải điểm khởi tạo của named run này. Không chạy bất kỳ lệnh prepare/train thật nào khi khảo sát.

```mermaid
flowchart TD
  CLI["pipeline_v2.run.main: train --config entry.json"] --> Train["cm4_local_runtime.train_run.train / create_run"]
  Train --> Entry["plan._entry: strict entry schema"]
  Entry --> Run["RUN.json: entry + input/source pins"]
  Run --> Plan["plan.prepare: tự dựng PLAN.json + options"]
  Plan --> Guard["train_run.read_run / _check_plan_identity / _drift; plan.inspect"]
  Guard --> Factory["cm4_local_runtime.runner.runtime: Engine factory"]
  Factory --> Engine["context_manager_v2.Engine.prepare"]
  Engine --> Freeze["Q2.3b final fit / frozen body / existing transport"]
  Freeze --> Checkpoint["native ledger / manifests / attempt receipts + checkpoint"]
  Checkpoint --> Guard
```

`plan.prepare` tự dựng PLAN, không gọi `cm4_modal_runtime.configured.build_spec` để tạo SPEC cho named run. Nó tái dùng các helper/configured version/runtime profile đã có. `cm4_modal_runtime.configured → worker.Engine` là đường khác; tùy chọn không được âm thầm nhận rồi bỏ trên đường chưa hỗ trợ.

| File / symbol hiện có | Vai trò trước Q2.3c | Phần thiếu cần nối |
|---|---|---|
| `pipeline_v2/run.py:main` | Parser train/status/resume, đã có `--config` | Không cần thêm cờ mode thứ hai; config entry là nguồn duy nhất |
| `cm4_local_runtime/train_run.py:_runtime_inputs/create_run/read_run/_check_plan_identity` | Lưu entry/pins, kiểm identity trước thực thi | Kiểm policy mới tại biên đọc, không nới code digest/resume |
| `cm4_local_runtime/plan.py:_entry/prepare/inspect` | Schema chặt, PLAN/options/entry binding | Optional policy version/mode; thiếu/OFF chuẩn hóa bỏ key; ON vào entry/options |
| `cm4_local_runtime/__main__.py:main` | CLI case-level, inspect | Hiện mode hiệu lực ở host; không override mode trên run đã lưu |
| `cm4_local_runtime/runner.py` | Factory Engine thật và callback checkpoint | Truyền option đúng Engine; checkpoint summary host |
| `context_manager_v2.Engine` | Q2.3b đã nhận policy nhưng chưa có đường config vận hành | Giữ nguyên payload/selector; chỉ quan sát kết quả host tối thiểu |
| `case_profile_projection.py:project/augment` | Có outcome enum và baseline/final token count | Quan sát field enums/counts, omission/fallback, CPU/wall; không tokenize thêm |
| Ledger/manifests + OpenRouter attempt receipts | Identity request/revision, physical retry/error/unknown | Consumer host tổng hợp, không ghi raw text/profile/person names |

Định hướng đã duyệt: entry-only qua `--config` sẵn có. ON chỉ trên full-case path được hỗ trợ, lưu mode/version trong identity/config/pins hiện hành. Đổi mode/version không phải một resume tương thích. OFF không thay legacy entry/options hoặc body. Telemetry là dữ liệu quan sát host, không trở thành model context, evidence receipt hay cost authority.

File/symbol và interface cuối cùng được đối chiếu trong REPORT.md, TELEMETRY_SCHEMA.md và AG_HANDOFF.md sau kiểm code cuối. Đây là bản đồ khảo sát, không tuyên bố đã vận hành campaign.
