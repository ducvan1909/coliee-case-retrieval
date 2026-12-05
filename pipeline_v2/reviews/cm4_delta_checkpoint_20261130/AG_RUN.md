# Gate CPU cho checkpoint delta — 30/11/2026

Hướng dẫn này thay mọi AG_RUN full-checkpoint c80a9a và bundle delta thử bfb922 trước đó. **Lượt này chỉ chạy CPU persist/restore, không gọi model/solver hoặc gửi 903 controller requests.** Chưa dùng lệnh submit inference sau gate khi Codex chưa xem kết quả.

## 1. Preflight

Trong `G:\Git\coliee-case-retrieval`:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_checkpoints pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_ipc pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_rehearsal pipeline_v2.experiments.cm4_modal_runtime.tests.test_pre_effect_launch pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime pipeline_v2.experiments.cm4_modal_runtime.tests.test_checkpoint_diagnostics pipeline_v2.experiments.cm4_citation_p3.tests.test_controller_budget -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_delta_checkpoint_20261130.run inspect
```

Phải vanmmm400/main, 0 tasks/containers, không worker/operator cạnh tranh, không credential environment overrides. Tests62PASS; inspect code/artifact pinsPASS. Không cần rerun benchmark hoặc actualworker185s. Không in credential. Nếu khác scope/pin thì dừng, không sửa code/cache/gold/budget để ép qua.

Plan cuối `cache/cm4-delta-run-20261130-final`, bundle `cache/cm4-modal-overlay-20261130-delta-final`:

- Bundle ID `4e15f7e2d0ef8ef173244632`, SHA `4e15f7e2d0ef8ef1732446322178d9e4381f14e1ff02cb752fcbc924e804a5bb`,203 code pins.
- Upload29files/44.605.713bytes, có overlay nhỏ+metadata+24evidencefiles+launchconfig. Không upload tar12,4GB/snapshot5GB/backup1,15GB.
- CPU gate run `cpu-delta-rehearsal-20261130-01`, stage `delta-rehearsal`.
- Solver successor đã prepare `cpu-delta-20261130-01`/continue-pre-effect nhưng **chưa chạy ở lượt này**.
- Gen88, old grants, cjson1/dee22, reserve2325/1024, remaining903/7/8 và cache10ready/1blocked giữ nguyên.

Trước lần đầu, finalplan phải chưa admission/submission, chưa cpu-rehearsal folder hoặc upload-admission. Nếu đã admission thì chỉ collect cùng call, không tạo namespace khác/resend. Các gói cũ giữ nguyên làm lịch sử, không xóa.

## 2. Deploy CPU và upload nhỏ

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_delta_checkpoint_20261130.run upload
```

Chỉ deploy CPU app `coliee-cm4-full-runtime-v1`, endpoint `fu-jFvyrwfnzo3v2gMypEmJzj`; không redeploy GPU apps hoặc đổi model/config. Lỗi deploy thì dừng trước upload/call. Profile/main/client và endpoint được kiểm trong tool. Upload có admission/result từngfile; uncertain upload dừng, không force/overwrite. Đã complete thì tool có thể skip receipts đúng; không resetnamespace.

## 3. Một CPU rehearsal, collect cùng call

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_delta_checkpoint_20261130.run rehearse
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_delta_checkpoint_20261130.run collect-rehearsal
```

Gate tạo **1 CPU function input**, có CPU/Volume I/O/billing; **0 model/GPU/solver inputs**. Nó đọc sealed gen88 DB, tạo base1689events trong namespace riêng, thêm7events thật còn lại, commit3delta barriers và restore từ backend instance mới. Không import solver hoặc chạy search/retrieval; không claim dùng model chỉ vì fixture barrier tên attempt/submitted/returned.

Global CPU owner claim trước chạy; failure giữ owner để inspect, không tự pop/reset. Không tạo hoặc xóa campaign successor grant ở gate này. Sourcegen88/grants/cache không được sửa; targetstate rehearsal là dữ liệu mới được phép ghi. Không gọi `run submit` hoặc `run collect` inference.

Admission được ghi trước CPUspawn. MissingcallID/unknownspawn dừng và báo, không rehearse lại. Khi poll bị ngắt chỉ collect-rehearsal cùng call; không fixed local host timeout rồi resend. Không tự cancel/hardkill CPU/model để cố test preemption; test này chưa đo actualrestart kháccontainer. Nếu fail giữ mọi receipt/checkpoint/source, dừng và gửi evidence.

## 4. Báo rồi dừng

PASS phải là `PASS_CPU_DELTA_PERSIST_RESTORE_ACTUAL1696_EVENTS`, raw_rows_exact=true, events1696, sourceSHAgen88/DBkhớp, new_model_calls0. Báo:

- CPUcallID/run/bundle/walltime; status/usage/prediction từ reconstructed events (426requests/420actions, unknown cũ giữ, prediction004268).
- Metrics base và từngdelta: elapsed/commit/sql_export/blob/serialize seconds, sqlite_backup_bytes, full_scans, tail_rows, blob_bytes_written. Phase có overlap, không cộng làm wall; byte blob/local không tự là networkbilling.
- Delta sau base phải **0 SQLitebackup**, fullscans0; deltađầu7tailrows, các delta marker tiếp0tailrows. Basemộtlần backupDB~347MB là dự kiến, không coi là hồi quy mỗibarrier.
- Restore/hash/record parity và CPU/Volumebilling nếu có (không có thì unknown); cuối app/containerlist và ownerread-only. Không delete/pop grant hoặc reset state để chạy lại.

Gửi lại Codex xem kết quả rồi mới giao inference. Local benchmark62tests không thay thế CloudVolume/restore gate hoặc ngữ nghĩa COLIEE. Không chạy gold/F1 trong bước này. V2 checkpoint là base+delta, **không dùng exporter V1 để coi mỗigen là fullsnapshot**; readerrestore/compact mới mới hiểu đúng định dạng.
