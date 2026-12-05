# AG chạy continuation Arm B — 01/12/2026

Người dùng đã giao **“triển khai đi rồi cho ag chạy”**. Code resume, source export thật, gate local và bundle đã chuẩn bị. AG chỉ deploy CPU, upload đúng inventory, submit **một successor** và collect/evaluate/compare. Không chạy lại A/B từ đầu, không C, không cấp fresh allowance.

## 1. Đầu vào đã pin và đã kiểm

- Target `cpu-survey-053591-B-resume-20261201-01`, stage `survey-b-resume`.
- Bundle cuối **`982e108606aa4f65c34ffdb7`**, manifest SHA `982e108606aa4f65c34ffdb7f173f0cedea4fdaddddb9d60a32a185667e3aeeb`,216codepins; dùng **sbr2**, không dùng sbr1.
- Plan `cache/sbr2/plan.json`, bundle `cache/sbr2b/`, source evidence read-only `cache/sbr1e/`, source contract v2 tại `cache/sbr2/source-contract.json`. Source B tip **generation44**, SHA `26533fc62f8f059037e39a89329ee6e9dbf9d913f65c4c35b1d831de3f80fbb4`; 51events, prefix SHA `d721925014fb868b655493df2e65d11e441158a8434a9b345e02e90bad3a0401`.
- Upload **5 files / 20.582.393 byte**, overlay1.218.560byte: manifest, base-manifest, overlay, archive-reference và launch config. Config SHA `61ead96efa4feab465240211383634e051c3df4b48014b5928c3ee3f8a08d656`. Không upload source checkpoint/tar nhiều GB; service đọc B gốc trực tiếp từ State Volume.
- Local [actual_source_preflight_v2.json](actual_source_preflight_v2.json) kiểm actual B prefix + real Engine/tokenizer, tắt network/provider: source13requests/12actions → repair → execute saved action13 →13requests/13actions; token79473/2222 giữ, refs received không tăng. Delta restore giữ prefix và đủ13frozen manifests.
- [validation.json](validation.json) ghi scoped suite final, hashes và skips. Core/service/operator có independent16tests+staticreview; reviewer hết usage trước nghiệm thu integration cuối. Main kiểm actual-source gate. Đây không phải model/semantic/F1 PASS mới.

Suite cuối: **177tests,0failure,0error,2skip lịch sử**, networkcấm0connectattempt. Test bổ sung kiểm hashSQLite portable và rejectrow/schema change, không chỉ đổi header cho gate qua.

Thư mục nguồn/result/receipt/grants A/B cũ giữ nguyên. `sbr1/sbr1b` là bản trước fix portable SQLite, chỉ giữ để hậu kiểm, không upload/submit. Contract v2 dùng hash canonical SQLite schema + ordered typed raw rows cho đúng hai store, không hash header/page layout theo phiên bản SQLite; chain/blob/source prefix vẫn kiểm nguyên vẹn. Raw DB hash giữ ở source-export-provenance. Không chạy `pack`, `bind-operator`, `export-source`, `prepare-source` hoặc `prepare` lại; dùng `inspect` trên plan cuối.

## 2. Inspect, deploy CPU, upload

Tại `G:\Git\coliee-case-retrieval`, chạy tuần tự:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_b_resume_20261201.run inspect
.\.venv\Scripts\python.exe -m modal profile current
.\.venv\Scripts\python.exe -m modal app list --json
.\.venv\Scripts\python.exe -m modal container list --json
```

Profile/workspace `vanmmm400`, environment`main`; không đổi account/envtoken. CPU input phải idle, source B call terminal. **Global owner B gốc phải vẫn còn**, bằng exact `source_contract.source_owner`; B grant không thay. Không clear owner để ép inspect/submit qua. Child giữ parentowner suốt run, successorfence bảo vệ khỏi submit lần2.

Main đã hoàn tất local suite và actualsourcegate; không thêm smoke/modeljudge/CPUgate riêng. Service kiểm lại source tip/chain/contract trong cùng successor input trước provider, nên owner/tip thay thì giữ failure/evidence thay vì dùng dữ liệu mới ngầm.

```powershell
.\.venv\Scripts\python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_b_resume_20261201.run upload
```

Chỉ deploy CPU `coliee-cm4-full-runtime-v1`, endpoint giữ `fu-jFvyrwfnzo3v2gMypEmJzj`. Không deploy controller/embedding/reranker GPU, không reingest hoặc đổi model/caps/source/options. Upload đúng5items trong plan; uploadunknown giữ admission/receipt, không force overwrite.

## 3. Một successor, collect cùng call

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_b_resume_20261201.run submit
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_b_resume_20261201.run collect
```

Server không tạo lại receipt13 hay gửi request13. Nó import originalprefix với lineage, append eventrepair hẹp, execute pendingaction13, checkpointdurable, preview rồi mới mở provider cho công việc mới. Cache dànhquery053591, khôngimportlegacygw3 hoặc cacheA.

Cumulativeceiling giữ **1109requests/1109actions**, mới tối đa **1096requests**, còn23embedding/24reranker. Inputcap8500/output1024 giữ. Prefix đã tiêu79473input/2222output được tính đúng một lần; `new_delta` là phần mới, `cost` là cumulativeB. Không cộng hai trường này lại.

Admission có nhưng thiếucallID, successorfence đã có, owner/source/endpoint khác hoặc providerunknown: giữ evidence và báo, không resend/minttarget mới/resetgrant. Nếu collect local ngắt, chỉ chạy lại **collect** cho savedcall. Không hostdeadline/cancel. Failure/unknown giữ parentowner và successorgrant. Clean complete/partial chỉ releaseglobalowner sau kiểm không in-flight/active/**pending_action**/unknowneffect và đúng originalowner/grants; grants lịch sử vẫn giữ.

## 4. Evaluate/compare rồi dừng

Sau terminal response đã được lưu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_b_resume_20261201.run evaluate
.\.venv\Scripts\python.exe -X utf8 -B -m pipeline_v2.reviews.cm4_survey_b_resume_20261201.run compare
```

`evaluate` chỉ tải một terminal-review blob theo SHA, kiểm lineage/source refs rồi mở gold local; 0model. Artifacts mới `evaluation/` và `comparison_recovered.json`. Original failedB/result/evaluation/comparison giữ nguyên. Nếu không có terminal review vì failure sớm: giữ failure, báo đúng thiếu gì, không fabricate metrics/khởi chạy lại để lấy report.

Báo deployment/version,bundle/config/tip/callSHA,status/error/stopreason, pending/coverage/unresolved, cumulative/delta requests/token/providerlatency/transport/helperknown/unknown. Billing USD chưa biết giữ chưa biết. CPU/source-export thời gian/cost không có trong modelusage phải ghi riêng, không coi0model là0CPUcost.

So A gốc với recoveredB: token/requests **riêng survey**, coverage/needs, citation boundaries, duplicatequeries và shortlist/selection/P/R/F1. B là recoveredprefix có codefix và failedcost tronglineage, không giả là fresh independentreplicate; không coi ít token do partial/unread là tiết kiệm. Không tự chỉnh semanticdecisions theo gold hoặc chạy C/án khác. Kiểm apps/owner/grants cuối theo đúng outcome, báo rồi dừng.
