# CPU delta gate trên mốc gen272 đã audit — 30/11/2026

Backup và audit local đã xong, không tải lại gen272 hoặc chạy lại prefill. Dùng kế hoạch mới `cache/cm4-g272-gate/plan.json`. Kế hoạch delta từgen88 không còn dùng cho campaign này. Lần này **chỉ một CPU function input**, không worker/solver/model/GPU inputs. Có CPU/Volume billing, không hứa tổng chi phí0.

Gói đã prepare: bundle `d550b50cf3ed4653c7478bc2`, manifestSHA `d550b50cf3ed4653c7478bc228d0da2749122443238180f741c568d91cec9a9d`,204codepins; upload4file/**19.978.715byte**, overlay665.600byte. Final localinspectPASS, chưa admission/upload/deploy bởiCodex.

## 1. Preflight và kiểm gói đã prepare

Trong `G:\Git\coliee-case-retrieval`, chạy tuần tự, không background job cạnh tranh:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_gen272_rehearsal pipeline_v2.experiments.cm4_modal_runtime.tests.test_delta_rehearsal pipeline_v2.experiments.cm4_modal_runtime.tests.test_image_graph pipeline_v2.reviews.cm4_gen272_delta_gate_20261130.test_run pipeline_v2.reviews.cm4_gen272_state_audit_20261130.test_audit -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_delta_gate_20261130.run inspect
```

Phải đúng `vanmmm400/main`, không env token override, apps tasks0/containers rỗng và không operator khác, local tests/inspect PASS. Không in credential hoặc đổi profile ngầm. Không chạy prepare lại: bundle đã khóa code; nếu mismatch dừng báo file, không cập nhật pin để ép qua. Không chạy lại full audit/tokenizer89lượt; receipts `audit-final.json` và `inventory-main.json` đã có, inspect kiểm binding.

## 2. Deploy riêng CPU và upload gói nhỏ

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_delta_gate_20261130.run upload
```

Chỉ deploy CPU app `coliee-cm4-full-runtime-v1`; giữ endpoint `fu-jFvyrwfnzo3v2gMypEmJzj`. Không deploy GPU apps. Upload đúng4file manifest/base-manifest/overlay/archive-reference của plan. Không upload tar12GB, snapshot5GB, gen272 hoặc bộ proof cũ. Sourcegen272 lấy trực tiếp StateVolume và chỉ đọc. Nếu deploy/upload lỗi, giữ receipts/bundle và dừng; không tự tạo namespace hoặc force overwrite.

## 3. Một CPU gate rồi collect cùng call

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_delta_gate_20261130.run submit
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_gen272_delta_gate_20261130.run collect
```

Target `cpu-delta-gen272-rehearsal-20261130-01`, stage `delta-gen272-rehearsal`. Submit kiểm sourceCPUcall `fc-01M8NZKJ9X62A5AVXFSWJPQEBH`/input `in-01M8NZKJBB1RTYZ8GZR4KMVTK5` TERMINATED, oldglobalowner vẫn đúng oldrun/c80/stage và CPU idle. Gate server kiểm source latest272/seal, DB469.667.840byte SHA `55944c44aae1a8a90275267051eed23a64d9c76e146b62e53d73e8df3f5cbcd1`, grant lineage, mounted code và clean boundary515requests/509actions/2053events.

**Global owner cũ đang giữ là trạng thái mong đợi. Không pop/reset nó.** Gate chỉ thêm dedicated key `delta-gen272-rehearsal:9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11`; key mới giữ trên mọi outcome để chống gửi lại, ba oldowner/grant values phải giữ nguyên. Không gia hạn quota hoặc thay oldunknown/reserve2325/1024.

Nếu local `admission.json` đã có, không submit lại. Khi có `submission.json`, chỉ collect đúng call. Nếu admission có mà thiếu callID/submission, source/call/owner khác, grant mới đã tồn tại, hoặc CPU gate lỗi: giữ mọi receipts/grants và dừng báo, không resend/rebind/freeowner hoặc fallback sang gen88. Collect bị ngắt phía local có thể chạy lại collect cùng call, không có fixed host GPU deadline. Không cancel sourcecall hoặc gate bằng script khác.

## 4. Báo lại rồi dừng

PASS phải có `PASS_CPU_DELTA_PERSIST_RESTORE_ACTUAL2053_EVENTS`, đúng bundle/run/sourceSHA, `events:2053`, rawrows/stateprojectionexact, oldowners/sourceunchanged, newmodelcalls0/solverinputs0 và CPUinput1. Bốn checkpoint measurements gồm base và3tails; tất cả3tails phải có `sqlite_backup_bytes:0`. Báo elapsed/metrics/tailbytes/commit time và cloudbilling nếu có, chưa kết luận tốc độ solver/GPU.

Host collect phải ghi thêm `cache/cm4-g272-gate/gate-validation.json` status `PASS_GEN272_CPU_GATE_RESULT_BINDING`. Raw result luôn được giữ trước validate; nếu có `gate-validation-failure.json` hoặc validation ném lỗi, báo invalid và dừng, không dùng rawstatus để tự tuyên bố gatePASS hoặc cấp phépresend.

Giữ plan/admission/submission/result hoặc failure receipts; báo appversion/time, callID, bundleSHA, sourcepins, grant mới/oldgrants unchanged và app/container cuối. Không dump prompt/trace dài. Chờ autoscale CPU về0, không đặt min GPU hoặc xóa grant để ép sạch.

Gate chỉ kiểm actual base+suffix persist/restore trên Volume. Chưa kiểm preemption giữa hai containers hoặc chạy model. Dừng sau gate: chưa có lệnh chạy solver từgen272; bước tiếp là contract clean-boundary riêng, nhập2053events không thêm abort và không chạy lại89calls, giữ controller còn814requests/helper7embedding8reranker/cache5. Không dùng old pre_effect/gen88 seeder.
