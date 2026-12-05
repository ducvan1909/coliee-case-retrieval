# AG — chỉ đọc call GPU cũ và xuất checkpoint377 sau preemption

**Đợt này 0 inference mới, 0 CPU function spawn, không deploy/resume/release owner.** Run `cpu-full-20261130-02` đã materialize16helperitems và chạy75controllercalls trước Modalpreemption. Phải giữ mọi grant/owner/reservations; không dùng lại release script của lỗi trướcprovider.

## 1. Kiểm trạng thái read-only

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Profile `aitestvip1`. Ghi tasks/containers nếu có, không cancel hoặc giải phóng khóa. Source gen377 phải vẫn latest với SHA `ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0`, run `cpu-full-20261130-02`, bundle `da6553107619334162a05817`. Nếu có activity khác/latergeneration, báo và dừng, không rewind hoặc tự rebind.

## 2. Lấy kết quả từ đúng GPU call đã gửi, tuyệt đối không gửi lại

```powershell
$preemptModule = 'pipeline_v2.reviews.cm4_cloud_preemption_20261130.collect_evidence'
$preemptEvidence = 'cache/cm4-preemption-evidence-20261130'
.venv/Scripts/python.exe -B -X utf8 -m $preemptModule observe-gpu --output "$preemptEvidence/gpu"
```

Lệnh dùng **FunctionCall.from_id + get**, call `fc-01M8MB3VT4B96TA1X6JNY0T9SQ`, request `ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1`; khôngspawn/remote/cancel. Pending thì poll cùngcall; expired/servererror thì ghi failureunknown, khôngretrygeneration.

Nếu lấy đượcraw, lưu `provider-result.json` + hash và receipt nhưng **chưa dispatch action, chưa sửa ledger**. `CAPTURED_EXISTING_GPU_RESULT_NOT_DISPATCHED` chỉ là đã lấyraw, không phải schema/semantic/recoveryPASS. Modeltoken của raw làchi phí của requestđãgửi, khôngphảicallmới vàkhôngđược tính hai lần.

Nếu failure/expired, vẫn thực hiện bước3 đọccheckpoint độc lập và báo cả hai; không bỏunknown/reserve6401/1024. Nếu bịoperatorinterrupt hoặc mấtterminal, giữ outputpartial và báo;khôngxóa/overwritecùngfolder. Không re-collect CPUcall cũ đểkhởi động lại pipeline.

## 3. Tải checkpoint377 nguyên seal về local, giữ16cache vàhelperreceipts

```powershell
.venv/Scripts/python.exe -B -X utf8 -m $preemptModule export-checkpoint --output "$preemptEvidence/checkpoint" --workers 4
```

Read-onlyVolumeRPC: kiểm latest377/metaSHA/seal/binding rồi tải toàn bộfile vào `checkpoint/restored/work` và `checkpoint/restored/m3_runtime`. Hash/size từngblob phảiđúng, nguồnremote không sửa. Tốiđa4downloadworkerđểtránh đọc1492blob tuần tự quá lâu; không phảimodelparallelism. Có thểnhiềuI/O/byteslocal,timing/bytesphảibáo; khônggọiđólà0costtổng.

Nếu hash sai/partialdownload hoặc folder đã có, dừng vàgiữ mọiartifact; không overwrite,không lấygen thấp hơn. Kỳ vọng `EXPORTED_SEALED_GEN377_ALL_FILES`,1492files,hashđúng;đây là integrityexport, chưa khẳngđịnh1190events đãđược replay/cácmodelactionđãđốisoát.

## 4. Báo rồi dừng

Gửi gpu/result hoặcfailure, checkpoint/result + generationJSON/seal vàđườngdẫn localdownload đểCodexkiểm trênrawthật. GiữuncertainGPUresult,diag/hashes/tokens/finish_reason, kểcảraw`length`/invalid/expired;không tự suyaction từJSONtruncated.

Khôngpop `global-cpu-owner` nonce `f6a0f59c15bc4b3ea2eafcd8c3ed510b`,khôngxóaoldnativegrant/native-successor,khôngresubmitfull/smoke hoặcchạy16wave nữa. Requestunknown đãcócallID nênưu tiênreconcilecùngcall;giữoriginalgen377bấtbiến. Resume mới cần kếthừa16wavebindings/journal/cost/counters/unknown vàxửlýterminalfailureevent rõràng sauaudit,khôngchỉreleaseowner.
