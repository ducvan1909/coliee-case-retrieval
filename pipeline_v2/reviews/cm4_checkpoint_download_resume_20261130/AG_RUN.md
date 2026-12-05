# AG — tải tiếp checkpoint 377, không gọi model

Call GPU cũ đã có raw; không observe lại. Đợt này chỉ đọc Volume để tải file thiếu; không spawn CPU function, deploy, inference hoặc thay owner/grants.

## 1. Kiểm trạng thái read-only

```powershell
Set-Location G:/Git/coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Profile phải là `aitestvip1`. Không chạy đồng thời exporter khác trên cùng thư mục. Tool tự kiểm latest vẫn là gen377, hash/seal `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0` và đúng binding; khác thì dừng, không rewind/rebind.

Giữ global owner nonce `f6a0f59c15bc4b3ea2eafcd8c3ed510b`, native grant và successor grant.

## 2. Tải tiếp đúng partial export

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_preemption_20261130.collect_evidence export-checkpoint --output cache/cm4-preemption-evidence-20261130/checkpoint --workers 4 --resume
```

Tool kiểm metadata/seal và hash/size của 1.049 file đã có, chuẩn bị đường dẫn/thư mục tuần tự rồi mới tải song song. Chỉ tải 443 file còn thiếu, tổng 291.574.950 byte. Không ghi đè file đã có.

Lưu audit mới `resume-admission-0001.json` và `resume-result-0001.json`; giữ failure, metadata và raw GPU cũ. Download lỗi thì lưu `resume-failure-0001.json`. Validation trước admission lỗi thì giữ stdout/stderr vì chưa có failure JSON mới. Gặp file hỏng, partial, symlink, file thừa hoặc metadata khác: dừng và báo; không force, xóa hoặc đổi output để bỏ qua guard.

## 3. Báo kết quả rồi dừng

Kỳ vọng:

- `status: EXPORTED_SEALED_GEN377_ALL_FILES`.
- Tổng 1.492 file / 302.576.874 byte.
- `verified_existing_files: 1049`, `downloaded_files: 443`, `downloaded_bytes: 291574950`.
- `source_modified: false`, `new_inference_calls: 0`, `cpu_function_spawns: 0`.

Báo thời gian mới và cả 431,977 giây của lần thất bại trước; báo network/disk/billing nếu có số đo. Gửi đường dẫn checkpoint đầy đủ, resume result và generation/seal để Codex đối soát local.

Chưa resume pipeline hoặc dispatch raw action. Giữ 16 cache đã materialize, helper journal, DB/manifests và lịch sử unknown; không release owner/grants hoặc tính lại wave. Raw stop/151 token vẫn cần kiểm binding với request/manifest gốc trước recovery.
