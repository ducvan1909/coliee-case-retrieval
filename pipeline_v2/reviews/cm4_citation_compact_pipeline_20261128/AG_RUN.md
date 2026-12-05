# AG — tiếp tục pipeline với compact JSON, 28/11/2026

> **ĐÃ THỰC THI — KHÔNG CHẠY LẠI.** `cache/c3c2` terminal `partial/budget/controller_request_cap`: 60/60 lượt controller mới success, không length; toàn chiến dịch đã dùng 200/200 controller slot (199 known + 1 unknown). Không run/recover, prepare/fork hoặc tăng cap theo lệnh lịch sử bên dưới. [Kết quả actual và audit](../cm4_citation_compact_pipeline_actual_20261128/REPORT.md). Phần còn lại của file chỉ lưu quy trình đã chạy; validator pre-first-run không còn áp dụng sau run.

Namespace hiện hành **cache/c3c2**, query065831/citation_native_v2, một job. Đã fork từ checkpoint terminal c3c1 sang namespace mới và pin policy/deployment đã kiểm bằng cjson2canary. Không import action của canary, không làm lại survey/retrieval. Codex chỉprepare/kiểm local; AG/user chạy inference.

`--limit 1` là **một job pipeline**, không phải chỉ một request. Job có tối đa **60controller requests mới,14embedding,7reranker**, payload8500/output1024/retry0. Hết cap báo partial, không tự tăng cap hoặc mở thêm run. Không run/recover các namespace terminal trước hoặc gửi lại cjson1/cjson2.

## Preflight read-only trước run đầu

Trong G:\Git\coliee-case-retrieval, kiểm profileaitestvip1, current deployedversionv3/moduleidentitypipeline_v2.deployments.modal_qwen36_27b.app, controllerfu-sCh7xIUzGXV26SRHi0gRBi; embeddingfu-kux9tS4zahyx6OgQXrhfN5, rerankerfu-iyM7JdEhLXeZ7H2d7LqDN9; Qdrantcollectioncoliee_m3_full_ef2f4d6950a5b9fdgreen/ready. Không deploy lại hoặc sửa model/pins khi mismatch; gửi báo cáo.

Policy đích đã có actualcanary: xgrammar/disable_any_whitespaceTrue, installed0.1.33/appsourcef75ce64a5c39a58660b0bcb8c64fc59f405a6a40207120a78efe09d9c22b887e. Worker kiểm exactpolicy/sha/version trên từngresponse trước nhận action; sai policy vẫn ghi raw/usage rồi bác. Không dùng functionID giữ nguyên để suy policy đúng.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_citation_compact_pipeline_20261128.validate
if ($LASTEXITCODE -ne 0) { throw 'Pre-first-run validation failed; do not run.' }
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/c3c2
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not run.' }
```

Mong đợi executionready/prepared,0newadmission/cost; nativeledger có69requests/64actions kế thừa,5decisions/fullsurvey21403bytes/1query9candidates/predictionpartial004268. Firstcandidate047054/input6717. Validator chỉ dùng trước lần run đầu; sau run không dùng assertion0newadmission để đánh giá model.

Không prepare lại cache/c3c2. Chỉchildsnapshotdeploymentapp đổi so c3c1; baseline/engine/evidence/model/phases giữ. Cjson1cancelAPIack và clientstoppedattestation được pin trongancestry, usage vẫnunknown, khôngrelease slot cũ.

## Chạy pipeline một job

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/c3c2 --limit 1
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/c3c2
```

Giữ cùng process/call dù chờ GPU lâu, không fixedhostdeadline hoặc kill/resend theo thời gian. Failure/unknown/length/policymismatch/partial: giữ admission/result/raw, báo lại, không tự retry/recover/fork hoặc redeploy. Nếu phát hiện startupimportfailure thì gửi log trước, không tự gửi probe thay thế.

Đây là request mới để model quyết định phầnreview còn dở, không gọi lại callID cũ hoặc commit cites_other từ canary. Firstnewrequest có thể có cùngpayload cũ; budget đã tính cả các attempt trước. Chỉlastknownlength69 được cấp quyềncontinuation trong child; các lỗi mới không tự được quyền này.

## Báo kết quả và chi phí

- Status/stopdetail, newrequests/actions so với imported69/64, sourcecoverage/searchneeds/querycandidates/decisions/unresolved/prediction/fullcasecomplete. Không gọi budgetpartial là complete, không dùng protocolPASS làm semantic/F1PASS. P2reasoningrisk đãchấpnhận, không prompt/judge repair loop.
- `components/cost` là **freshdelta**; `cumulative_native_components/cost` và inherited riêng. Không cộng nativecumulative vào campaignfloor lần nữa. Raw/providerpolicy/finish/tokens/callID và seals tại native/raw_requests/<id>; nếu length vẫn không parse/dispatch, giữrawđểchẩnđoán.
- Knownfloor trướcchild: **139controller cóusage +1controller submission unknown +2embedding +1reranker**, **779428input/28775output/componentlatency3921391.614698ms**. cjson1usage **null**, reservation1/max6717input/1024outputgiữ. Tổngcostcomplete vẫnunknown; cộng freshdeltachild vào knownfloor và báo oldunknown riêng, không coi nó0.
- Chargedcontroller trướcchild140/200,cho phép60mới;14embed/7rank mới. Globalnewreservation81requests/19728432input/61440output nằm trong cap gốc khi tính cả unknownreservation. Báo providerlatency và observedtransport riêng; startup/deployresource riêng nếu có, không cộng chồng.

[Actualcanaryaudit](../cm4_citation_compact_actual_20261128/REPORT.md),[localvalidation](validation.json),[implementationreport](REPORT.md).
