# AG — native smoke4 bằng model thật trên cloud checkpoint đã đạt

User yêu cầu lệnh chạy smoke. Codex đã chuẩn bị `cache/cm4-cloud-native-smoke4-20261129` và kiểm5tests dispatch offline; **chưa upload config, admission, submit, deploy hoặc gọi model**. Chỉ tối đa4controllercall mới;0embedding/0reranker mới, cache-only, materializationfalse. Không chuẩn bị lại namespace, không đổi budget/model/prompt hoặc chạy full16.

## 1. Preflight read-only

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_native_smoke4_20261129.cli check --run-dir cache/cm4-cloud-native-smoke4-20261129
if ($LASTEXITCODE -ne 0) { throw 'Smoke config or deployed source binding changed; stop.' }
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list
```

Profile phải `aitestvip1`. CPU app `coliee-cm4-full-runtime-v1` deploymentv3/function `fu-O4N52KjXa9x8FWLc9H4EeP` phải còn đúng bản đã preflight; không redeploy. Xác nhận không worker khác dùng CPU/GPU pools, không global CPU owner đang giữ và chưa có native grant cho parent. Submit helper cũng kiểm owner/grant trước admission, không tự pop. Giữ snapshot/tar/Input/State Volume.

Bundle `188d41bd41447fa4647d689a`, manifest `188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a`; dùng **cùng run `cpu-mount-20261129-201223` và cloud checkpoint preflight**, không tạo run ID khác. Native job chưa từng chạy, preview state ở native-preview được giữ. Config chỉ bật providerexecution và xác nhận fresh_case_restartfalse; worker/runtime đã seal mặc địnhmax_new_controller_calls4 vàallow_materializationfalse.

## 2. Submit đúng một native CPU job và collect cùng call

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_native_smoke4_20261129.cli submit --run-dir cache/cm4-cloud-native-smoke4-20261129
if ($LASTEXITCODE -ne 0) { throw 'Admission/submission may be uncertain; preserve artifacts and do not resubmit.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_cloud_native_smoke4_20261129.cli collect --run-dir cache/cm4-cloud-native-smoke4-20261129
```

Submit ghi local admission trước remote effect, upload đúng một configJSON nhỏ vào `/specs/cm4-native-smoke4-20261129.json`, sau đóspawnCPUexecute stage native và lưucallID. Không upload bundle19MB/tar12GB, không deploy/scaler/gold. Restore/extract/snapshot/startupCPU có thể mất vài phút trước controllercall đầu; không biến thời gian đó thành GPUlatency.

Mất terminal/chờ GPU lâu: chỉ chạy lại **collect** trên cùng thư mục, pollcùngcall không fixed host deadline. Nếu admission đã tồn tại nhưng chưa có submission/callID, gửi report và dừng; không prepare namespace mới, retry upload/spawn hoặc pop owner. Nếu config path remote đã có, không force overwrite.

Không dùng `cm4_modal_runtime.cli collect` cho native vì error receipt CLI đó được viết cho CPU0model; collector smoke mới ghi đúng allowance4 và unknownusage khi lỗi. Giữ raw result, admission, submission, configupload, mọi collectfailure kể cả khi có kết quả sau đó.

## 3. Báo rồi dừng ở clean boundary hoặc lỗi đầu

Báo CPUcallID và controllercallIDs/rawreceipt, requests/actions/input/output/providerlatency/transportwait mới; tách phần kế thừa220/215 và campaignknownfloor1.622.433in/41.336out. Nativecontext có69olddecisions/unknownblock vẫn không được tính là suy luận mới. Tối đa4controllercall, không phải4query hoặc4candidate.

Đốisoát `new_controller`, `components.controller`, `cache.components` (helpersphysical0), `cache_reads`, consumed vs4materialized, result.error/status, prefix/unknown/sourcehash, effects/admissions chưa có receipt, checkpoint mới. Provider0mà dừng sớm thì báo đúnglỗi, khônggọi smokePASS; partial với4call có thể là scopepause bình thường, khôngwholecasecomplete. Cache_reads có thể vẫn0 nếu4action chưa chạm search; không tự mở thêmturn để đạt cachehit.

Giữ blockdee22/reserve69 và cjson1unknown. Báo timing hostinit/compile/progressguard/action/checkpoint/remote/provider nếu logs có, startup/queue tách riêng và billingunknown nếu chưa đo. Sau terminal kiểm tasks/container/globalowner/nativegrant; nativegrant vẫn tồn tại để không resetallowance. Không xóa grant hoặc mởfull16 sau smoke.

Worker hiện fail-closed với native state đã tồn tại, chưa có auto-resumelive được nghiệmthu. Sau4call hoặc lỗi, **gửi artifacts về Codex rồi dừng**, không submit lầnhai để chạy tiếp. Smoke kiểmruntime/modelintegration, không chứng minh citationsemantics/F1 hoặc throughput của scheduler16query.
